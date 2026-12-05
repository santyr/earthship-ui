"""Replay retained feeder owner receipts without inferring equipment feedback."""
import base64
import gzip
import io
import re

from .codec import canonical, identity, loads
from .state_fields import DIGEST, clock

SCHEMA = 'earthship-feeder-owner-original/v1'
OWNER = 'goat_feeder_manual'
MAPPING = 'goat_feeder_manual_jdbc/v1'
POINT_ITEMS = {
    'accepted_request': 'GoatFeeder_ManualRequest',
    'running_result': 'GoatFeeder_ManualResult',
    'completed_request': 'GoatFeeder_ManualRequest',
    'completed_result': 'GoatFeeder_ManualResult',
}
MAX_POINT_BYTES = 8192
MAX_POINTS_BYTES = 4 * (2 * MAX_POINT_BYTES + 256)
_REQUEST_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{7,127}')
_RESULT_FIELDS = {'requestId', 'at', 'status', 'reason'}


def feeder_owner_capsule(points, *, captured_at, owner_source_sha256):
    """Keep the four exact String Item values, Item names, and JDBC clocks."""
    raw = canonical(points)
    if len(raw) > MAX_POINTS_BYTES:
        raise ValueError('bounded feeder owner points required')
    return dict(schema=SCHEMA, owner_source_sha256=owner_source_sha256,
                captured_at=captured_at, gzip_base64=base64.b64encode(gzip.compress(raw, mtime=0)).decode())


def _points(capsule):
    encoded = capsule['gzip_base64']
    if not isinstance(encoded, str) or not 0 < len(encoded) <= 8192:
        raise ValueError('bounded feeder owner receipt required')
    try:
        compressed = base64.b64decode(encoded, validate=True)
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
            raw = stream.read(MAX_POINTS_BYTES + 1)
    except (OSError, EOFError, ValueError) as error:
        raise ValueError('invalid compressed feeder owner receipt') from error
    if len(raw) > MAX_POINTS_BYTES:
        raise ValueError('bounded feeder owner points required')
    points = loads(raw)
    if not isinstance(points, dict) or set(points) != set(POINT_ITEMS):
        raise ValueError('four original feeder owner points required')
    originals = []
    persisted = []
    for role, item in POINT_ITEMS.items():
        point = points[role]
        if (not isinstance(point, dict) or set(point) != {'item', 'time', 'value'}
                or point['item'] != item or not isinstance(point['value'], str)
                or not 0 < len(point['value'].encode()) <= MAX_POINT_BYTES):
            raise ValueError('exact original feeder persistence point required')
        originals.append(loads(point['value']))
        persisted.append(clock(point['time']))
    return originals, persisted


def _result(value, status, reason):
    if (not isinstance(value, dict) or set(value) != _RESULT_FIELDS
            or value['status'] != status or value['reason'] != reason
            or not isinstance(value['requestId'], str) or not _REQUEST_ID.fullmatch(value['requestId'])):
        raise ValueError('original feeder owner result required')
    return value


def _entry(ledger, request_id, status):
    if (not isinstance(ledger, dict) or set(ledger) != {'version', 'entries'}
            or ledger['version'] != 'feeder-request-ledger/v1'
            or not isinstance(ledger['entries'], list) or not 1 <= len(ledger['entries']) <= 32
            or not all(isinstance(entry, dict) for entry in ledger['entries'])):
        raise ValueError('bounded original feeder request ledger required')
    matches = [entry for entry in ledger['entries'] if entry.get('requestId') == request_id]
    fields = _RESULT_FIELDS | {'updatedAt'} if status == 'complete' else _RESULT_FIELDS
    if (len(matches) != 1 or set(matches[0]) != fields
            or matches[0]['status'] != status or matches[0]['reason'] != status):
        raise ValueError('unique original feeder request transition required')
    return matches[0]


def replay_feeder_owner_receipt(capsule):
    """Index owner acceptance, retaining completion in the private original."""
    if (not isinstance(capsule, dict)
            or set(capsule) != {'schema', 'owner_source_sha256', 'captured_at', 'gzip_base64'}
            or capsule['schema'] != SCHEMA or not isinstance(capsule['owner_source_sha256'], str)
            or not DIGEST.fullmatch(capsule['owner_source_sha256'])):
        raise ValueError('closed feeder owner receipt required')
    originals, persisted = _points(capsule)
    accepted_ledger, running, completion_ledger, result = originals
    _result(running, 'running', 'pulse_started')
    _result(result, 'complete', 'complete')
    request_id = result['requestId']
    if running['requestId'] != request_id:
        raise ValueError('feeder owner result request identities differ')
    accepted = _entry(accepted_ledger, request_id, 'accepted')
    completed = _entry(completion_ledger, request_id, 'complete')
    if completed['at'] != accepted['at']:
        raise ValueError('feeder owner request acceptance clock changed')
    original_times = list(map(clock, (accepted['at'], running['at'], completed['updatedAt'], result['at'])))
    captured = clock(capsule['captured_at'])
    if (original_times != sorted(original_times) or persisted != sorted(persisted)
            or any(not at <= jdbc <= captured for at, jdbc in zip(original_times, persisted, strict=True))):
        raise ValueError('feeder owner result and capture clocks differ')

    kind = 'transport_accepted'
    row = dict(schema='earthship-household-action-event/v1', event_kind=kind,
               episode_id=None, entity_id='goat_feeder/manual', event_at=original_times[0].isoformat(),
               received_at=persisted[0].isoformat(), available_at=captured.isoformat(),
               source_ref=identity(capsule), source_sequence=identity([request_id, kind]),
               recommendation_id=None, request_id=request_id, owner_id=OWNER, scenario_id=None,
               requested_value=None, confirmed_value=None, evidence_class='owner_report',
               reason_code='legacy_feeder_request', supersedes_event_id=None, mapping_epoch=MAPPING)
    row['event_id'] = identity(row)
    return row


def import_feeder_owner_receipt(capsule, *, store, guard):
    """Append using the existing ledger's custody and replay semantics."""
    event = replay_feeder_owner_receipt(capsule)
    return store.append_action_event(event, source_original=capsule, guard=guard)
