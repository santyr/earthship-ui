"""Original generation minima are proposals, not availability or collection."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.state_fields import clock
from household.state_blob_lifecycle import DERIVED_ANCHORS
from household.state_archive_lifecycle import SCHEMA_V3,snapshot_policy,assess_lifecycle
from household.state_archive_lifecycle_segments import begin_assessment
from household.state_archive_catalog import protected_plan
from household.state_original_parent_custody import OriginalParentCustody
from test_household_thermal_custody_results import checked_stream_hash,complete,retained,energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake,case,source_context,originals,orphan


def repin(value):
    value['policy_id']=identity({k:v for k,v in value.items() if k!='policy_id'});return value


def policy(at):
    return repin(dict(schema=SCHEMA_V3,created_at=at,rules=[dict(bucket='weather-blobs',
        schema='earthship-weather-original-blob/v1',payload_schema=schema,minimum_retention_seconds=60)
        for schema in sorted(DERIVED_ANCHORS)]))


def request(args):return {k:v for k,v in args.items() if k not in ('catalog','now')}


def assess(args,*,configured=None,**options):
    return assess_lifecycle(args['catalog'],policy=policy(args['now']) if configured is None else configured,
        now=args['now'],derived_custody=request(args),**options)


def boundaries(value):
    for key in ('policy_operationally_selected','live_consumer_inventory_qualified','lifecycle_qualified',
                'execution_authorized','automatic_actuation','result_availability_inferred',
                'publication_or_delivery_qualified','complete_live_ownership_qualified',
                'numerical_inference_executed','original_signatures_substituted'):
        assert value[key] is False
    assert value['derived_clock_basis']=='original_generation_not_availability'
    assert value['assessment_id']==identity({k:v for k,v in value.items() if k!='assessment_id'})


def test_preparation_minimum_uses_original_prepared_clock_without_inference(complete,retained,monkeypatch):
    monkeypatch.setattr(retained[0].owner,'project',lambda *a,**k:pytest.fail('energy inference'))
    monkeypatch.setattr('household_ac_load_model.project_load',lambda *a,**k:pytest.fail('load inference'))
    value=assess(complete);boundaries(value)
    assert value['preparation_count']==1 and value['thermal_result_count']==0
    assert value['derived_clock_assignments']==len(value['assignments'])==1
    row=value['assignments'][0];original=complete['batches'][0]['proofs'][0]
    assert row['anchor_field']=='payload.prepared_at' and row['anchor_at']==original['prepared_at']
    assert row['retain_until']==(clock(original['prepared_at'])+timedelta(seconds=60)).isoformat()
    assert value['unknown_lifecycle_objects']==len(complete['catalog']['objects'])-1


def test_independent_thermal_minimum_does_not_invent_availability(orphan,monkeypatch):
    monkeypatch.setattr('native_thermal_forecast._numeric',lambda *a,**k:pytest.fail('thermal inference'))
    value=assess(orphan);boundaries(value)
    assert value['preparation_count']==0 and value['thermal_result_count']==1
    assert value['derived_clock_assignments']==len(value['assignments'])==1
    assert value['assignments'][0]['anchor_field']=='payload.computed_at'
    assert not any('available' in k for k in value['assignments'][0])


def test_mixed_existing_and_derived_clock_contracts(complete):
    configured=policy(complete['now'])
    configured['rules'].extend([
        dict(bucket='weather-blobs',schema='earthship-weather-original-blob/v1',
            payload_schema='earthship-frozen-forecast-intake/v1',minimum_retention_seconds=60),
        dict(bucket='objects',schema='earthship-household-state/v1',minimum_retention_seconds=60)])
    repin(configured);value=assess(complete,configured=configured);boundaries(value)
    fields={row['anchor_field'] for row in value['assignments']}
    assert fields=={'payload.prepared_at','payload.captured_at','published_at'}
    assert value['derived_clock_assignments']==1 and len(value['assignments'])>1


@pytest.mark.parametrize('version',[1,2])
def test_legacy_policy_cannot_acquire_derived_clock_contracts(version):
    configured=policy('2026-11-06T00:00:00+00:00');configured['schema']=SCHEMA_V3[:-1]+str(version);repin(configured)
    with pytest.raises(ValueError):snapshot_policy(configured,now=configured['created_at'])


@pytest.mark.parametrize('damage',['unknown','zero','boolean','duplicate','extra'])
def test_derived_policy_is_explicit_closed_and_bounded(damage):
    configured=policy('2026-11-06T00:00:00+00:00');row=configured['rules'][0]
    if damage=='unknown':row['payload_schema']='earthship-thermal-result-original/v99'
    elif damage=='zero':row['minimum_retention_seconds']=0
    elif damage=='boolean':row['minimum_retention_seconds']=True
    elif damage=='duplicate':configured['rules'].append(deepcopy(row))
    else:row['anchor']='available_at'
    repin(configured)
    with pytest.raises(ValueError):snapshot_policy(configured,now=configured['created_at'])


def test_complete_custody_is_required_and_legacy_segments_cannot_substitute(complete):
    configured=policy(complete['now'])
    with pytest.raises(ValueError,match='complete original derived custody'):
        assess_lifecycle(complete['catalog'],policy=configured,now=complete['now'])
    with pytest.raises(ValueError,match='not legacy segments'):
        begin_assessment(complete['catalog'],policy=configured,now=complete['now'])
    legacy=repin(dict(schema='earthship-household-archive-lifecycle-policy/v2',created_at=complete['now'],rules=[]))
    with pytest.raises(ValueError,match='explicit v3'):
        assess(complete,configured=legacy)


@pytest.mark.parametrize('damage',['clock','missing','bytes'])
def test_qualified_metadata_must_rebind_to_actual_payload(complete,monkeypatch,damage):
    import household.state_derived_lifecycle as module
    original=module.assemble_thermal_custody
    def changed(*a,**kw):
        result=original(*a,**kw);rows=result['preparation_assessment']['preparations']
        if damage=='missing':rows.clear()
        elif damage=='clock':rows[0]['prepared_at']='2030-01-01T00:00:00+00:00'
        else:rows[0]['payload_bytes_sha256']='f'*64
        return result
    monkeypatch.setattr(module,'assemble_thermal_custody',changed)
    with pytest.raises(ValueError,match='exact qualified original derived clock'):
        assess(complete)


def test_planner_integrates_proposals_and_detaches_inputs_before_callbacks(complete):
    configured=policy(complete['now']);supplied=request(complete)
    options=dict(now=complete['now'],lifecycle_policy=configured,derived_custody=supplied)
    expected=protected_plan(complete['catalog'],**options)
    def mutate():configured['rules'].clear();supplied['index']['targets'].clear();supplied['batches'].clear()
    value=protected_plan(complete['catalog'],**options,guard=mutate)
    assert value==expected and value['derived_custody_assessment_id']
    assert not value['execution_authorized'] and not value['live_root_inventory_qualified']
    assert not value['lifecycle_policy_operationally_selected'] and not value['lifecycle_qualified']


def test_planner_closes_original_namespace_after_graph_callbacks(complete,monkeypatch):
    import household.state_archive_catalog as module
    binding=complete['index']['binding']
    context=OriginalParentCustody(complete['catalog'],snapshot_path=binding['snapshot_path'],snapshot_sha256=binding['snapshot_sha256'])
    path=context.live/context.ids[complete['index']['targets'][0]['object_id']]
    original=module.plan_retention
    def rewrite(*a,**kw):
        result=original(*a,**kw);path.write_bytes(path.read_bytes());return result
    monkeypatch.setattr(module,'plan_retention',rewrite)
    with pytest.raises(ValueError,match='parent changed|signature changed'):
        protected_plan(complete['catalog'],now=complete['now'],lifecycle_policy=policy(complete['now']),derived_custody=request(complete))
