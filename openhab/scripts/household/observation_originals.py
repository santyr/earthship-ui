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
PREDECESSOR_SCHEMA = 'earthship-observation-snapshot-original/v2'
MAX_BYTES = 8192
MAX_FORECAST_OBSERVATION_ADVANCES = 32
FIELDS = set('schema marker_id snapshot_id update_id retention automatic_actuation'.split())


def verify_observation_successors(store, previous_state_id, current_state_id, *, guard=lambda:None, return_state_ids=False):
    """Verify a bounded immutable observation-only path, without inference.

    This checks historical objects, not current selection or writer authority.
    The caller still owns source/deadline checks and publication CAS.
    """
    from .state_contracts import MAX_STATE_BYTES,validate_household_state
    if type(return_state_ids) is not bool:raise ValueError('explicit observation dependency result required')
    for pin in (previous_state_id,current_state_id):
        if not isinstance(pin,str) or not DIGEST.fullmatch(pin):
            raise ValueError('exact observation continuation state identities required')
    originals=[];chain=[];pin=current_state_id
    for _ in range(MAX_FORECAST_OBSERVATION_ADVANCES+1):
        guard();path=Path(store)/'objects'/(pin+'.json')
        raw=_private_file(path,MAX_STATE_BYTES)[0];state=loads(raw)
        validate_household_state(state,now=state['published_at'])
        if state['state_id']!=pin:raise ValueError('observation continuation object identity differs')
        originals.append((path,raw))
        if pin==previous_state_id:break
        chain.append(state);pin=state['previous_state_id']
        if pin is None:raise ValueError('observation continuation does not reach original predecessor')
    else:raise ValueError('bounded observation continuation required')
    previous=state;baseline=state['forecast'];markers=[]
    for child in reversed(chain):
        guard()
        if (child['previous_state_id']!=previous['state_id'] or child['forecast']!=baseline
                or child['generation_sequence']!=previous['generation_sequence']+1
                or clock(child['published_at'])<clock(previous['published_at'])
                or clock(child['snapshot']['as_of'])<=clock(previous['snapshot']['as_of'])):
            raise ValueError('only newer observations may advance the forecast predecessor')
        marker=publication_original(child,previous=previous,store=store,guard=guard)
        markers.append((child,previous,marker));previous=child
    guard()
    for path,raw in originals:
        if _private_file(path,MAX_STATE_BYTES)[0]!=raw:
            raise ValueError('observation continuation original changed')
    for child,parent,raw in markers:
        if publication_original(child,previous=parent,store=store,guard=guard)!=raw:
            raise ValueError('observation continuation custody changed')
    guard();return tuple(path.stem for path,raw in originals) if return_state_ids else previous


def validate_marker(value):
    contextual=isinstance(value,dict) and value.get('schema')==PREDECESSOR_SCHEMA
    if (not isinstance(value, dict) or set(value) != (FIELDS|{'predecessor_context'} if contextual else FIELDS) or value['schema'] not in (SCHEMA,PREDECESSOR_SCHEMA)
            or value['automatic_actuation'] is not False or len(canonical(value)) > MAX_BYTES
            or value['marker_id'] != identity({k:v for k,v in value.items() if k != 'marker_id'})):
        raise ValueError('closed identified observation original marker required')
    for name in ('snapshot_id', 'update_id'):
        if not isinstance(value[name], str) or not DIGEST.fullmatch(value[name]):
            raise ValueError('original observation snapshot identity required')
    reference = _reference(value['retention'])
    if contextual:
        from .observation_predecessor import _reference as context_reference
        context_reference(value['predecessor_context'])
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
    if marker['schema']==PREDECESSOR_SCHEMA:
        from .observation_predecessor import read
        context=read(store,marker['predecessor_context'],guard=guard)
        if context.to_dict()['retention']!=marker['retention']:raise ValueError('observation predecessor original differs')
    guard()
    if (_private_file(path, MAX_BYTES)[0] != raw
            or _read_input_blob(store, marker['retention']) != update.content
            or marker['schema']==PREDECESSOR_SCHEMA and _read_input_blob(store,marker['predecessor_context'])!=context.content):
        raise ValueError('observation original changed during custody read')
    return marker, update


def publication_original(state, *, previous, store, reference=None, guard=lambda:None,predecessor=None):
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
        if predecessor is not None:
            marker.update(schema=PREDECESSOR_SCHEMA,predecessor_context=predecessor)
            marker['marker_id']=identity({k:v for k,v in marker.items() if k!='marker_id'});validate_marker(marker)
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
        if marker is not None and marker!=existing:raise ValueError('immutable observation publication context differs')
        marker, update = existing, retained
    value = update.to_dict()
    if snapshot != value['snapshot'] or clock(marker['retention']['retained_at']) > clock(state['published_at']):
        raise ValueError('state differs from retained observation snapshot or availability')
    continuation = (previous is not None and previous['snapshot']['snapshot_id'] == snapshot_id
        and previous['component_status'].get(COMPONENT) == dict(available=True, reason=None))
    contextual=marker['schema']==PREDECESSOR_SCHEMA
    if not continuation and contextual:
        from .observation_predecessor import read,applicable
        context=read(store,marker['predecessor_context'],guard=guard)
        applicable(context,update,previous)
        if context.to_dict()['retention']!=marker['retention']:raise ValueError('observation predecessor retention differs')
    elif not continuation:
        from .observation_update import validate_observation_advance
        validate_observation_advance(update,previous_state=previous,now=state['published_at'])
    if not continuation and ((not contextual and value['expected_previous_state_id'] != state['previous_state_id'])
            or value['producer_revision'] != state['producer_revision']):
        raise ValueError('observation publication predecessor or producer differs')
    return canonical(marker)
