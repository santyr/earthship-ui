"""Original payload clocks and complete inspections, without collection authority."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import identity
from household.state_fields import clock
from household.state_archive_catalog import capture
from household.state_archive_lifecycle import snapshot_policy,assess_lifecycle
from household.state_archive_lifecycle_segments import begin_assessment,assess_segment,finish_assessment
from household.state_publication import assemble_household_state,publish_household_state
from household.source_handoff_worker import capture_forecast_inputs
from household.forecast_opportunity import _blob
from test_household_forecast_intake import intake
from test_frozen_cycle_weather_inputs import cycle,serving,selected


def repin(value,key):
    value[key]=identity({k:v for k,v in value.items() if k!=key});return value


def configured(at,schema):
    return repin(dict(schema='earthship-household-archive-lifecycle-policy/v2',created_at=at,rules=[dict(
        bucket='weather-blobs',schema='earthship-weather-original-blob/v1',payload_schema=schema,
        minimum_retention_seconds=60)]),'policy_id')


def original(tmp_path,monkeypatch,version=1):
    c=intake(tmp_path,monkeypatch);frozen,_,_=capture_forecast_inputs(c.item,**c.args)
    at=frozen.to_dict()['captured_at']
    if version==2:frozen=frozen.bind_thermal(None,None,captured_at=at)
    if version==3:frozen=frozen.bind_extended_geometry(None,captured_at=at)
    for value in (frozen.to_dict(),dict(schema='unregistered-original/v1',captured_at=at)):
        pin,raw=_blob(value);path=c.store/'weather-blobs'/(pin+'.json');path.write_bytes(raw);path.chmod(0o600)
    state=assemble_household_state(snapshot=frozen.to_dict()['input_snapshot'],forecast=None,advisories=None,
        history={},applicability={},previous_state=None,now=at)
    publish_household_state(state,store=c.store,expected_current_id=None,guard=lambda:None)
    return c,capture(c.store),frozen,configured(at,frozen.to_dict()['schema']),(clock(at)+timedelta(days=1)).isoformat()


@pytest.mark.parametrize('version',[1,2,3])
def test_intake_clock_contract_is_schema_specific_and_read_only(tmp_path,monkeypatch,version):
    c,catalog,frozen,policy,now=original(tmp_path,monkeypatch,version)
    before={p:p.read_bytes() for p in c.store.rglob('*') if p.is_file()}
    result=assess_lifecycle(catalog,policy=policy,now=now)
    assert len(result['assignments'])==1
    row=result['assignments'][0]
    assert row['anchor_field']=='payload.captured_at'
    assert row['anchor_at']==frozen.to_dict()['captured_at']
    assert row['retain_until']==(clock(row['anchor_at'])+timedelta(seconds=60)).isoformat()
    assert result['unknown_lifecycle_objects']==len(catalog['objects'])-1
    assert not result['execution_authorized'] and not result['lifecycle_qualified']
    assert before=={p:p.read_bytes() for p in c.store.rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage',['v1','implicit','unknown','duplicate','bool','zero','extra'])
def test_blob_policy_requires_explicit_registered_payload(tmp_path,monkeypatch,damage):
    _,_,_,policy,now=original(tmp_path,monkeypatch)
    if damage=='v1':policy['schema']='earthship-household-archive-lifecycle-policy/v1'
    elif damage=='implicit':policy['rules'][0].pop('payload_schema')
    elif damage=='unknown':policy['rules'][0]['payload_schema']='unregistered-original/v1'
    elif damage=='duplicate':policy['rules'].append(deepcopy(policy['rules'][0]))
    elif damage=='extra':policy['rules'][0]['anchor']='valid_until'
    else:policy['rules'][0]['minimum_retention_seconds']=True if damage=='bool' else 0
    repin(policy,'policy_id')
    with pytest.raises(ValueError):snapshot_policy(policy,now=now)


def segments(catalog,policy,now):
    index=begin_assessment(catalog,policy=policy,now=now)
    parts=[assess_segment(index,catalog=catalog,start=i,stop=i+1) for i in range(len(index['eligible_ids']))]
    return index,parts


def test_complete_inspection_includes_unknown_payloads(tmp_path,monkeypatch):
    _,catalog,_,policy,now=original(tmp_path,monkeypatch)
    index,parts=segments(catalog,policy,now)
    assert any(not p['assignments'] for p in parts)
    assert all(p['inspected_object_ids']==index['eligible_ids'][p['start']:p['stop']] for p in parts)
    assert finish_assessment(index,catalog=catalog,segments=list(reversed(parts)))==assess_lifecycle(catalog,policy=policy,now=now)


@pytest.mark.parametrize('damage',['missing-inspection','omitted-assignment','wrong-clock','foreign-assignment','gap'])
def test_resealed_incomplete_or_false_inspection_refused(tmp_path,monkeypatch,damage):
    _,catalog,_,policy,now=original(tmp_path,monkeypatch);index,parts=segments(catalog,policy,now)
    assigned=next(p for p in parts if p['assignments']);unknown=next(p for p in parts if not p['assignments'])
    if damage=='gap':parts.remove(unknown)
    elif damage=='missing-inspection':unknown['inspected_object_ids']=[]
    elif damage=='omitted-assignment':assigned['assignments']=[]
    elif damage=='wrong-clock':assigned['assignments'][0]['anchor_at']=now
    else:unknown['assignments']=deepcopy(assigned['assignments'])
    for part in parts:repin(part,'segment_id')
    with pytest.raises(ValueError):finish_assessment(index,catalog=catalog,segments=parts)


def assigned_payload(root,value):
    from household.state_archive_catalog import signature
    from household.state_blob_lifecycle import assignment
    from hashlib import sha256
    pin,raw=_blob(value);folder=root/'weather-blobs';folder.mkdir(exist_ok=True,mode=0o700)
    path=folder/(pin+'.json');path.write_bytes(raw);path.chmod(0o600)
    row=dict(id='a'*64,path='weather-blobs/'+path.name,signature=signature(path),bytes_sha256=sha256(raw).hexdigest())
    rule=configured(value.get('captured_at',value.get('recorded_at')),value['schema'])['rules']
    return assignment(dict(store=str(root)),row,rule,validate=True)


@pytest.mark.parametrize('astro',[False,True])
def test_original_weather_capture_clock_validates_without_inference(tmp_path,cycle,astro):
    from astro_serving_fixtures import astro_source
    from test_production_forecast import NOW
    args=dict(astro_source=astro_source(NOW)) if astro else {}
    frozen=cycle.owner.capture_inputs(**cycle.arguments,**args)
    result=assigned_payload(tmp_path,frozen.to_dict())
    assert result['anchor_at']==frozen.to_dict()['captured_at']
    assert result['payload_schema']==f'earthship-frozen-cycle-weather-inputs/v{2 if astro else 1}'
    assert not cycle.calls


def test_checkpoint_uses_original_recorded_clock(tmp_path,monkeypatch):
    from test_household_forecast_opportunity_storage import captured
    from household.forecast_opportunity import transition
    c,args=captured(tmp_path,monkeypatch);_,checkpoint=transition(**args)
    result=assigned_payload(c.store,checkpoint)
    assert result['anchor_field']=='payload.recorded_at'
    assert result['anchor_at']==checkpoint['recorded_at']


def test_declared_schema_and_clock_do_not_replace_complete_payload_validation(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch);frozen,_,_=capture_forecast_inputs(c.item,**c.args)
    value=frozen.to_dict();value['input_snapshot']['snapshot_id']='f'*64
    value['inputs_id']=identity({k:v for k,v in value.items() if k!='inputs_id'})
    with pytest.raises(ValueError):assigned_payload(c.store,value)
