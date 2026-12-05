"""Read-only interpretation of retained Night Load owner evidence."""
from datetime import datetime, timedelta, timezone
import json
import re

from .codec import canonical, identity, loads
from .state_fields import DIGEST, clock
from .weather_blob_storage import _original_blob

SCHEMA = 'earthship-night-load-owner-original/v1'
OWNER = 'night_load_override'
MAPPING = 'night_load_override_jdbc/v1'
KINDS = ('request_observed', 'transport_accepted')
SOURCE_POINTS = ('accepted', 'running', 'completed_request', 'completed_result')
MAX_POINT_BYTES = 8192
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_REQUEST = re.compile(r'override-switch:(ON|OFF):[0-9]+:[0-9]+')


def _point(value):
    if (not isinstance(value, dict) or set(value) != {'persisted_at_ms', 'blob'}
            or type(value['persisted_at_ms']) is not int
            or not 0 <= value['persisted_at_ms'] <= 253402300799999):
        raise ValueError('exact original Night Load persistence point required')
    blob = value['blob']
    if (not isinstance(blob, dict) or type(blob.get('uncompressed_bytes')) is not int
            or not 0 < blob['uncompressed_bytes'] <= MAX_POINT_BYTES
            or not isinstance(blob.get('bytes_sha256'), str) or not DIGEST.fullmatch(blob['bytes_sha256'])):
        raise ValueError('bounded original Night Load payload required')
    return loads(_original_blob(canonical(blob), blob['bytes_sha256'])), (
        _EPOCH + timedelta(milliseconds=value['persisted_at_ms'])
    )


def _entry(ledger, request_id, expected_status):
    if (not isinstance(ledger, dict) or set(ledger) != {'version', 'entries'}
            or ledger['version'] != 'night-load-request-ledger/v1'
            or not isinstance(ledger['entries'], list) or not 1 <= len(ledger['entries']) <= 32
            or not all(isinstance(entry, dict) for entry in ledger['entries'])):
        raise ValueError('bounded original Night Load request ledger required')
    matches = [entry for entry in ledger['entries'] if entry.get('requestId') == request_id]
    fields = {'requestId', 'identity', 'at', 'status', 'reason'}
    if expected_status == 'completed':
        fields.add('updatedAt')
    if len(matches) != 1 or set(matches[0]) != fields or matches[0]['status'] != expected_status:
        raise ValueError('unique original Night Load request transition required')
    return matches[0]


def _result(value, status):
    if (not isinstance(value, dict) or set(value) != {'requestId', 'status', 'reason', 'command', 'at'}
            or value['status'] != status or not isinstance(value['requestId'], str)
            or not _REQUEST.fullmatch(value['requestId'])
            or value['command'] != value['requestId'].split(':')[1]):
        raise ValueError('original legacy Night Load owner result required')
    return value


def replay_night_load_owner_receipt(capsule):
    """Recover the observed request and transport acceptance without inferring physical state."""
    if (not isinstance(capsule, dict) or set(capsule) != {'schema', 'owner_source_sha256', 'captured_at', 'points'}
            or capsule['schema'] != SCHEMA or not isinstance(capsule['owner_source_sha256'], str)
            or not DIGEST.fullmatch(capsule['owner_source_sha256'])
            or not isinstance(capsule['points'], dict) or set(capsule['points']) != set(SOURCE_POINTS)):
        raise ValueError('closed Night Load owner receipt required')
    points = capsule['points']
    accepted_ledger, accepted_jdbc = _point(points['accepted'])
    completion_ledger, completion_jdbc = _point(points['completed_request'])
    running, running_jdbc = _point(points['running'])
    result, result_jdbc = _point(points['completed_result'])
    _result(running, 'running')
    _result(result, 'completed')
    request_id = result['requestId']
    if running['requestId'] != request_id:
        raise ValueError('Night Load owner result request identities differ')
    accepted = _entry(accepted_ledger, request_id, 'accepted')
    complete = _entry(completion_ledger, request_id, 'completed')
    if (complete['identity'] != accepted['identity'] or complete['at'] != accepted['at']
            or not isinstance(accepted['identity'], str)):
        raise ValueError('Night Load owner request identity changed')
    request = json.loads(accepted["identity"])
    if (not isinstance(request, list) or len(request) != 3
            or request[1] is not None or request[2] != result['command']):
        raise ValueError('original Night Load command correlation required')
    requested, accepted_at, running_at, completed_at, result_at, captured = map(clock, (
        request[0], accepted['at'], running['at'], complete['updatedAt'], result['at'], capsule['captured_at'],
    ))
    if (not requested <= accepted_at <= running_at <= result_at
            or not accepted_at <= completed_at <= result_at
            or not accepted_at <= accepted_jdbc <= captured
            or not running_at <= running_jdbc <= captured
            or not completed_at <= completion_jdbc <= captured
            or not result_at <= result_jdbc <= captured):
        raise ValueError('Night Load request, owner result and capture clocks differ')
    source = identity(capsule)
    events = []
    for kind, at in zip(KINDS, (requested, accepted_at), strict=True):
        row = dict(schema='earthship-household-action-event/v1', event_kind=kind,
                   episode_id=None, entity_id='night_load/override', event_at=at.isoformat(),
                   received_at=accepted_jdbc.isoformat(), available_at=captured.isoformat(),
                   source_ref=source, source_sequence=identity([request_id, kind]), recommendation_id=None,
                   request_id=request_id, owner_id=OWNER, scenario_id=None, requested_value=result['command'],
                   confirmed_value=None, evidence_class='owner_report', reason_code='legacy_override_switch',
                   supersedes_event_id=None, mapping_epoch=MAPPING)
        row['event_id'] = identity(row)
        events.append(row)
    return tuple(events)


def import_night_load_owner_receipt(capsule, *, store, guard):
    """Index a private receipt through the existing ledger with at-least-once semantics."""
    events = replay_night_load_owner_receipt(capsule)
    return tuple(store.append_action_event(event, source_original=capsule, guard=guard) for event in events)
