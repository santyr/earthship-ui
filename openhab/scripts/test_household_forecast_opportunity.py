"""Shared publication authority/cache does not depend on a specialist's fit."""
from datetime import timedelta
import pytest
from test_production_pv_runtime import owner_files
from test_household_independent_component_energy import supported_inputs,snapshot,run,geometry
from household.forecast_graph import ForecastOpportunity


def arguments(supported_inputs):
    owner,source,now,forcing=supported_inputs
    return owner,now,dict(snapshot=snapshot(now),forecast=forcing,positions=geometry(start=now-timedelta(minutes=5),count=289),load_source=source,now=now)


def test_missing_pv_owner_keeps_admitted_demand_and_common_bundle(supported_inputs,monkeypatch):
    owner,now,args=arguments(supported_inputs)
    def forbidden(**kw):pytest.fail('missing specialist cannot run a PV model')
    monkeypatch.setattr(owner,'project',forbidden)
    common=ForecastOpportunity(clock=lambda:now,guard=lambda:None)
    result=run(None,publication_owner=common,**args)
    assert result['component_status']['load']==dict(available=True,reason=None)
    assert result['component_status']['pv']==dict(available=False,reason='selected_component_owner_unavailable')
    assert result['component'] is None and result['native_forecast'] is None
    assert len(common.numerical_cache)==1
    from household.state_cycle import bundle_from_independent_energy
    from household.state_sources import snapshot_from_legacy
    private=args['snapshot'];original=private.source_receipt['snapshot']
    public=snapshot_from_legacy(original,known_at=original['created_at'],code_revision='e'*40,include_unavailable=True,source_only=True).to_dict()
    bundle=bundle_from_independent_energy(snapshot=public,energy_snapshot=private,energy=result,available_at=(now+timedelta(seconds=1)).isoformat())
    assert [p['target'] for p in bundle['products']]==['household_demand']
    assert sum(r['value'] for r in bundle['products'][0]['intervals'])==result['load_forecast']['total_ac_kwh']


def test_specialists_share_one_guarded_cache_and_reuse_numerics(supported_inputs,monkeypatch):
    import household_ac_load_model as load
    owner,now,args=arguments(supported_inputs);calls=[];load_calls=[]
    original=owner.project;original_load=load.project_load
    def pv(**kw):calls.append(1);return original(**kw)
    def demand(*a,**kw):load_calls.append(1);return original_load(*a,**kw)
    monkeypatch.setattr(owner,'project',pv);monkeypatch.setattr(load,'project_load',demand)
    current=[now];common=ForecastOpportunity(clock=lambda:current[0],guard=lambda:None)
    owner.clock=common.clock
    first=run(owner,publication_owner=common,**args)
    current[0]=now+timedelta(seconds=1)
    second=run(owner,publication_owner=common,**(args|dict(snapshot=snapshot(now,created=current[0]),now=current[0])))
    assert owner.numerical_cache is common.numerical_cache
    assert len(calls)==len(load_calls)==1
    assert first['component']==second['component']
    assert first['numerical_completed_at']==second['numerical_completed_at']
    observed=common.numerical_cache.observations()
    assert observed['counts']['inference_completed']>=2
    assert observed['counts']['cache_hits']>=2
    assert observed['counts']['inference_failed']==observed['counts']['graph_aborted']==0
    assert all(row['model_id'] is not None for row in observed['nodes'])
    assert all(row['available'] for row in first['component_status'].values())


@pytest.mark.parametrize('error_type',[ValueError,ArithmeticError])
def test_common_guard_refusal_inside_demand_is_fatal_without_pv_owner(supported_inputs,monkeypatch,error_type):
    import household_ac_load_model as load
    _,now,args=arguments(supported_inputs);common=ForecastOpportunity(clock=lambda:now,guard=lambda:None)
    error=error_type('common source guard refused once');calls=[]
    def once():
        calls.append(1)
        if len(calls)==1:raise error
    def project(*a,**kw):common.guard=once;common.verify()
    monkeypatch.setattr(load,'project_load',project)
    with pytest.raises(error_type) as caught:run(None,publication_owner=common,**args)
    assert caught.value is error and common.numerical_cache=={}
    with pytest.raises(error_type) as repeated:common.verify()
    assert repeated.value is error and len(calls)==1


def test_common_guard_remains_active_inside_pv_kernel(supported_inputs,monkeypatch):
    owner,now,args=arguments(supported_inputs);common=ForecastOpportunity(clock=lambda:now,guard=lambda:None)
    error=ValueError('shared authority changed inside PV')
    def guard():raise error
    def project(**kw):common.guard=guard;owner.verify()
    monkeypatch.setattr(owner,'project',project)
    with pytest.raises(ValueError) as caught:run(owner,publication_owner=common,**args)
    assert caught.value is error
    with pytest.raises(ValueError) as repeated:owner.verify()
    assert repeated.value is error


def test_common_opportunity_binds_one_issue_and_original_deadline(supported_inputs):
    _,now,args=arguments(supported_inputs);current=[now]
    common=ForecastOpportunity(clock=lambda:current[0],guard=lambda:None)
    run(None,publication_owner=common,**args)
    with pytest.raises(ValueError,match='one original shared'):common.bind(now+timedelta(seconds=1))
    current[0]=now+timedelta(seconds=86)
    with pytest.raises(ValueError,match='expired or future'):common.verify()
    current[0]=now
    with pytest.raises(ValueError,match='expired or future'):common.verify()


def test_missing_specialist_does_not_grant_an_unguarded_publication(supported_inputs):
    _,_,args=arguments(supported_inputs)
    with pytest.raises(ValueError,match='guarded publication opportunity'):run(None,**args)
    with pytest.raises(ValueError,match='explicit common forecast opportunity'):run(None,publication_owner={},**args)
