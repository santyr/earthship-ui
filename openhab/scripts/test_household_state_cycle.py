"""Exercise real existing kernels and replay receipts through shared assembly."""
from test_household_energy_forecast import fixture,originals
from household.state_cycle import assemble_cycle_state
from household.codec import canonical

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
