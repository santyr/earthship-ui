"""Snapshot-to-capsule custody for the existing shared-state publication owner.

Markers precede pointer exposure. Neither a marker nor its readback selects a
source, grants a writer lease, or confirms physical device state.
"""
from pathlib import Path
from .codec import canonical, loads, identity
from .state_fields import DIGEST, clock
from .observation_update_storage import read_observation_update, _reference
from .weather_originals import _read_input_blob
from household_observation import _private_file

BUCKET = 'observation-originals'
COMPONENT = 'observation_original'
SCHEMA = 'earthship-observation-snapshot-original/v1'
MAX_BYTES = 8192
FIELDS = set('schema marker_id snapshot_id update_id retention automatic_actuation'.split())


def validate_marker(value):
    if (not isinstance(value, dict) or set(value) != FIELDS or value['schema'] != SCHEMA
            or value['automatic_actuation'] is not False or len(canonical(value)) > MAX_BYTES
            or value['marker_id'] != identity({k:v for k,v in value.items() if k != 'marker_id'})):
        raise ValueError('closed identified observation original marker required')
    for name in ('snapshot_id', 'update_id'):
        if not isinstance(value[name], str) or not DIGEST.fullmatch(value[name]):
            raise ValueError('original observation snapshot identity required')
    reference = _reference(value['retention'])
    if reference['update_id'] != value['update_id']:
        raise ValueError('observation marker update identity differs')
    return loads(canonical(value))


def read_snapshot_original(store, snapshot_id, *, guard=lambda:None):
    if not isinstance(snapshot_id, str) or not DIGEST.fullmatch(snapshot_id):
        raise ValueError('original observation snapshot identity required')
    path = Path(store)/BUCKET/(snapshot_id+'.json')
    guard(); raw = _private_file(path, MAX_BYTES)[0]
    marker = validate_marker(loads(raw))
    if canonical(marker) != raw or marker['snapshot_id'] != snapshot_id:
        raise ValueError('original observation marker bytes or filename differ')
    update = read_observation_update(store, marker['retention'], guard=guard)
    if (update.to_dict()['snapshot']['snapshot_id'] != snapshot_id
            or update.to_dict()['update_id'] != marker['update_id']):
        raise ValueError('observation marker snapshot differs from capsule')
    guard()
    if (_private_file(path, MAX_BYTES)[0] != raw
            or _read_input_blob(store, marker['retention']) != update.content):
        raise ValueError('observation original changed during custody read')
    return marker, update


def publication_original(state, *, previous, store, reference=None, guard=lambda:None):
    """Validate a first update or an unchanged-snapshot continuation under owner exclusion."""
    snapshot = state['snapshot']; snapshot_id = snapshot['snapshot_id']
    if state['component_status'].get(COMPONENT) != dict(available=True, reason=None):
        raise ValueError('declared observation original dependency required')
    marker = None; update = None
    if reference is not None:
        update = read_observation_update(store, reference, guard=guard)
        marker = dict(schema=SCHEMA, snapshot_id=update.to_dict()['snapshot']['snapshot_id'],
            update_id=update.to_dict()['update_id'], retention=_reference(reference), automatic_actuation=False)
        marker['marker_id'] = identity(marker); validate_marker(marker)
    path = Path(store)/BUCKET/(snapshot_id+'.json')
    try: existing, retained = read_snapshot_original(store, snapshot_id, guard=guard)
    except FileNotFoundError:
        # A missing marker can be prepared. A marker whose blob is missing is
        # broken custody and must never be silently replaced.
        if path.exists() or path.is_symlink(): raise
        if marker is None: raise ValueError('retained observation original required') from None
    else:
        if update is not None and retained.content != update.content:
            raise ValueError('immutable observation original already differs')
        marker, update = existing, retained
    value = update.to_dict()
    if snapshot != value['snapshot'] or clock(marker['retention']['retained_at']) > clock(state['published_at']):
        raise ValueError('state differs from retained observation snapshot or availability')
    continuation = (previous is not None and previous['snapshot']['snapshot_id'] == snapshot_id
        and previous['component_status'].get(COMPONENT) == dict(available=True, reason=None))
    if not continuation:
        from .observation_update import validate_observation_advance
        validate_observation_advance(update,previous_state=previous,now=state['published_at'])
    if not continuation and (value['expected_previous_state_id'] != state['previous_state_id']
            or value['producer_revision'] != state['producer_revision']):
        raise ValueError('observation publication predecessor or producer differs')
    return canonical(marker)
