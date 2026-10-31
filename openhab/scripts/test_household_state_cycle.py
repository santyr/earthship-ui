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
