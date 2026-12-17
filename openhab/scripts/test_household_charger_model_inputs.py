"""Actual existing energy kernels consume the retained charger-stage context."""
from datetime import timedelta
from copy import deepcopy
import pytest
from household.control_contracts import instant
from household.codec import canonical
from household.model_snapshot import restore_snapshot
from household.forecast_compute import evaluate_cycle_baseline
from test_household_energy_forecast import fixture,originals
from test_household_native_weather import made
from test_household_charger_context import source


def bind_source(monkeypatch,choice):
    import test_household_model_snapshot as module
    from household.power_snapshot import compile_power_inputs
    original=module.source_at
    def enriched(at):
        value=original(at);inputs=deepcopy(value['inputs']);bundle=inputs['bundle']
        bundle.update(schema='earthship-household-power-inputs/v2',charger_source=source(code=choice[0],label=choice[1],
            stamp=(at-timedelta(seconds=5)).isoformat(),at=at))
        return compile_power_inputs(bundle,managed=inputs['managed'],ownership=inputs['ownership'],
            code_revision=inputs['code_revision'],runtime_manifest=value['runtime_manifest'])
    monkeypatch.setattr(module,'source_at',enriched)


def test_native_energy_and_component_initial_conditions_keep_float_distinct_from_soc(tmp_path,monkeypatch,originals):
    bind_source(monkeypatch,['773','Float'])
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    context=energy['output']['nominal_storage']['charge_context']
    assert context['phase']=='float' and context['acceptance_regime']=='regulated_acceptance_unqualified'
    assert context['completion']=='unknown' and context['completion_eta_minutes'] is None
    assert energy['output']['nominal_storage']['initial_soc_pct']==plan['inputs']['snapshot']['domains']['energy']['battery_soc']['value']
    assert energy['output']['nominal_storage']['nominal_bank_kwh']==20.48
    assert api.replay_energy_forecast(energy,plan_receipt=plan,runtime_manifest=args['runtime_manifest'])==energy
    from household_calibrated_energy import storage_inputs
    from weather_learning.scenario_worker import _storage_inputs
    snapshot=restore_snapshot(plan['inputs']['snapshot'],plan['inputs']['source_contexts']);origin=instant(snapshot.to_dict()['as_of'])
    a=storage_inputs(snapshot,topology_source=args['topology_source'],origin=origin)
    b=_storage_inputs(snapshot,topology_source=args['topology_source'],origin=origin)
    assert a==b and a['charge_context']==context


def test_phase_changes_invalidate_storage_context_but_reuse_independent_pv_and_flows(tmp_path,monkeypatch,originals):
    choice=['773','Float'];bind_source(monkeypatch,choice)
    native=made(tmp_path,monkeypatch,originals)
    api,args,a=fixture(tmp_path,monkeypatch,originals,native_context=native)
    choice[:]=['769','Bulk']
    _,_,b=fixture(tmp_path,monkeypatch,originals,native_context=native)
    first=restore_snapshot(a['inputs']['snapshot'],a['inputs']['source_contexts'])
    second=restore_snapshot(b['inputs']['snapshot'],b['inputs']['source_contexts'])
    import household_pv_model,household.power_flows,household_energy_forecast
    calls=[]
    for module,name,label in ((household_pv_model,'project_pv','pv'),(household.power_flows,'project_power_flows','flows'),(household_energy_forecast,'_storage','storage')):
        original=getattr(module,name)
        def counted(*args,_original=original,_label=label,**kw):calls.append(_label);return _original(*args,**kw)
        monkeypatch.setattr(module,name,counted)
    kw=dict(system_source=args['system_source'],horizon_source=args['horizon_source'],topology_source=args['topology_source'],
        metric_source=a['inputs']['energy_persistence_source'],now=args['now'],cache={},guard=lambda:None)
    x=evaluate_cycle_baseline(snapshot=first,**kw);y=evaluate_cycle_baseline(snapshot=second,**kw)
    assert calls==['pv','flows','storage','storage']
    assert x['nominal_storage']['value']['charge_context']['phase']=='float'
    assert y['nominal_storage']['value']['charge_context']['phase']=='bulk'
    assert canonical(x['nominal_storage']['value']['trajectory'])==canonical(y['nominal_storage']['value']['trajectory'])
    assert x['array_pv']['numerical_key']==y['array_pv']['numerical_key']
