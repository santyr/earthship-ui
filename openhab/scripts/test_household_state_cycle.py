"""Exercise real existing kernels and replay receipts through shared assembly."""
from test_household_energy_forecast import fixture,originals
from household.state_cycle import assemble_cycle_state
from household.codec import canonical
import pytest


@pytest.mark.parametrize('update_asof',[False,True])
def test_forecast_attaches_to_newer_physical_state_without_rewriting_its_inputs(tmp_path,monkeypatch,originals,update_asof):
    from copy import deepcopy
    from datetime import datetime,timedelta
    from household.codec import identity,canonical
    from household.state_publication import assemble_household_state,publish_household_state,read_current
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    now=datetime.fromisoformat(energy['inputs']['assessed_at'])+timedelta(seconds=2)
    baseline=assemble_cycle_state(record=plan,energy=energy,producer_revision='d'*40,now=now.isoformat())
    snapshot=deepcopy(baseline['snapshot'])
    newer=(datetime.fromisoformat(snapshot['as_of'])+timedelta(seconds=1)).isoformat()
    if update_asof:snapshot['as_of']=newer
    snapshot['known_at']=newer;snapshot['code_revision']='a'*40
    snapshot['snapshot_id']=identity({k:v for k,v in snapshot.items() if k!='snapshot_id'})
    physical=assemble_household_state(snapshot=snapshot,forecast=None,advisories=None,history={},applicability={},previous_state=None,now=now.isoformat())
    store=tmp_path/'shared';publish_household_state(physical,store=store,expected_current_id=None,guard=lambda:None)
    original=canonical(physical)
    state=assemble_cycle_state(record=plan,energy=energy,previous_state=physical,producer_revision='d'*40,now=(now+timedelta(seconds=1)).isoformat())
    assert state['snapshot']==snapshot and state['producer_revision']=='d'*40
    assert state['forecast']==baseline['forecast']
    assert state['applicability']['same_snapshot'] is False
    assert state['applicability']['forecast_input_snapshot_id']==baseline['snapshot']['snapshot_id']
    assert state['applicability']['current_snapshot_id']==snapshot['snapshot_id']
    publish_household_state(state,store=store,expected_current_id=physical['state_id'],guard=lambda:None)
    assert read_current(store)==state
    assert (store/'objects'/(physical['state_id']+'.json')).read_bytes()==original
def test_real_energy_receipt_adapter_preserves_numbers_and_clocks(tmp_path,monkeypatch,originals):
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    state=assemble_cycle_state(record=plan,energy=energy,now=energy['inputs']['assessed_at'])
    bundle=state['forecast'];pv=next(p for p in bundle['products'] if p['target']=='potential_pv')
    assert sum(p['value'] for p in pv['intervals'])==sum(p['potential_pv_kwh'] for p in energy['output']['array_pv']['steps'])
    assert bundle['origin']==energy['output']['array_pv']['origin']
    assert bundle['input_snapshot_id']==state['snapshot']['snapshot_id']
    assert 'raw' not in state['snapshot'] and state['automatic_actuation'] is False

def test_shared_numerical_graph_matches_existing_sealed_baseline_and_reuses_nodes(tmp_path,monkeypatch,originals):
    from household.model_snapshot import restore_snapshot
    from household.forecast_compute import evaluate_cycle_baseline
    import household_pv_model
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    snapshot=restore_snapshot(plan['inputs']['snapshot'],plan['inputs']['source_contexts'])
    calls=[];real=household_pv_model.project_pv
    def counted(**kw):calls.append(1);return real(**kw)
    monkeypatch.setattr(household_pv_model,'project_pv',counted);cache={}
    kw=dict(snapshot=snapshot,system_source=args['system_source'],horizon_source=args['horizon_source'],topology_source=args['topology_source'],metric_source=plan['inputs'].get('energy_persistence_source'),now=args['now'],cache=cache,guard=lambda:None)
    a=evaluate_cycle_baseline(**kw);b=evaluate_cycle_baseline(**kw)
    assert a==b and len(calls)==1
    assert canonical(a['array_pv']['value'])==canonical(energy['output']['array_pv'])
    assert canonical(a['nominal_storage']['value'])==canonical(energy['output']['nominal_storage'])

def test_pending_component_retains_independent_weather_and_thermal_without_raw_fallback(tmp_path,monkeypatch,originals):
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    state=assemble_cycle_state(record=plan,energy=energy,component_required=True,now=energy['inputs']['assessed_at'])
    targets={p['target'] for p in state['forecast']['products']}
    assert {'air_temperature','mass_temperature','outdoor_temperature','solar_radiation'}<=targets
    assert 'reported_soc' not in targets and 'potential_pv' not in targets

def test_cycle_binds_observational_history_without_new_acquisition_or_clock_rewrite(tmp_path,monkeypatch,originals):
    from household.state_history import HistoryStore
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    now=energy['inputs']['assessed_at'];path=tmp_path/'shared-history'
    a=assemble_cycle_state(record=plan,energy=energy,history_directory=path,now=now)
    b=assemble_cycle_state(record=plan,energy=energy,history_directory=path,previous_state=a,now=now)
    assert a['forecast']==b['forecast'] and a['snapshot']==b['snapshot']
    assert a['history']==b['history'] and a['component_status']['history']['available']
    assert a['history']['event_count']==HistoryStore(path).count()
    assert a['history']['event_count']>0

def test_history_failure_does_not_erase_valid_weather_pv_or_thermal(tmp_path,monkeypatch,originals):
    import household.action_history as history
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    def fail(*a,**kw):raise OSError('synthetic history disk refusal')
    monkeypatch.setattr(history,'record_snapshot_facts',fail)
    state=assemble_cycle_state(record=plan,energy=energy,history_directory=tmp_path/'shared-history',now=energy['inputs']['assessed_at'])
    assert state['component_status']['history']=={'available':False,'reason':'history_ingestion_unavailable'}
    assert {'potential_pv','air_temperature'}<={p['target'] for p in state['forecast']['products']}


def test_missing_selected_weather_detail_does_not_erase_numeric_weather_or_energy(tmp_path,monkeypatch,originals):
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    status={'available':False,'reason':'selected_weather_preparation_unavailable'}
    state=assemble_cycle_state(record=plan,energy=energy,weather_status=status,now=energy['inputs']['assessed_at'])
    assert state['forecast']['component_status']['weather_detail']==status
    assert state['forecast']['component_status']['pv']['available']
    assert state['forecast']['component_status']['weather']['available']


def test_raw_graph_ignores_room_updates_and_rebinds_current_lineage(tmp_path,monkeypatch,originals):
    from copy import deepcopy
    from household.model_snapshot import restore_snapshot
    from household.forecast_compute import evaluate_cycle_baseline
    import household_pv_model,household.power_flows,household_energy_forecast
    api,args,plan=fixture(tmp_path,monkeypatch,originals)
    snapshot=restore_snapshot(plan['inputs']['snapshot'],plan['inputs']['source_contexts'])
    doc=snapshot.to_dict();sid=snapshot.snapshot_id
    calls=[]
    for module,name,label in ((household_pv_model,'project_pv','pv'),
        (household.power_flows,'project_power_flows','flows'),(household_energy_forecast,'_storage','storage')):
        original=getattr(module,name)
        def wrap(*a,_original=original,_label=label,**kw):calls.append(_label);return _original(*a,**kw)
        monkeypatch.setattr(module,name,wrap)
    kw=dict(snapshot=snapshot,system_source=args['system_source'],horizon_source=args['horizon_source'],
        topology_source=args['topology_source'],metric_source=plan['inputs'].get('energy_persistence_source'),
        now=args['now'],cache={},guard=lambda:None)
    first=evaluate_cycle_baseline(**kw)
    # A synthetic view change tests dependency selection, not sensor qualification.
    changed=deepcopy(doc);changed['domains']['thermal']['air_temperature']['value']=999
    monkeypatch.setattr(type(snapshot),'to_dict',lambda self:deepcopy(changed))
    monkeypatch.setattr(type(snapshot),'snapshot_id',property(lambda self:'c'*64))
    second=evaluate_cycle_baseline(**kw)
    assert calls==['pv','flows','storage']
    assert first['array_pv']==second['array_pv']
    assert first['nominal_storage']==second['nominal_storage']
    assert first['power_flows']['value']['snapshot_id']==sid
    assert second['power_flows']['value']['snapshot_id']=='c'*64
    assert first['power_flows']['numerical_key']==second['power_flows']['numerical_key']


def test_snapshot_keeps_constructor_validated_weather_context(tmp_path,monkeypatch,originals):
    from household.model_snapshot import restore_snapshot
    import household.weather_context as module
    api,args,plan=fixture(tmp_path,monkeypatch,originals)
    calls=[];project=module.project_thermal
    def count(value):calls.append('audit');return project(value)
    monkeypatch.setattr(module,'project_thermal',count)
    snapshot=restore_snapshot(plan['inputs']['snapshot'],plan['inputs']['source_contexts'])
    constructor_calls=len(calls);assert constructor_calls>0
    first=snapshot.weather
    assert snapshot.weather is first and first.prepared is first.prepared
    assert len(calls)==constructor_calls
