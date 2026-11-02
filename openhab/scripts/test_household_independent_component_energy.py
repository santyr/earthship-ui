"""Existing selected energy kernels remain usable without thermal preparation."""
from copy import deepcopy
from datetime import timedelta
import json
import pytest
from test_production_pv_runtime import owner_files
from test_component_pv_model import ORIGIN,forecast
from native_solar_fixtures import geometry
from test_household_model_snapshot import source_at
from test_household_energy_configuration import BANK,TOPOLOGY
from test_household_power_flows import declaration
from household.power_snapshot import compile_power_inputs
from household.energy_configuration import prepare_energy_configuration
from household.energy_source_snapshot import bind_independent_energy_snapshot
from household_component_energy import project,project_independent_inputs


def snapshot(origin=ORIGIN,*,created=None):
    at=origin-timedelta(seconds=1);receipt=source_at(at)
    inputs=deepcopy(receipt['inputs'])
    inputs['bundle']['base_inputs']['sources'][0]['source_identity']='BMS_SOC_Evidence_JSON'
    receipt=compile_power_inputs(**inputs,runtime_manifest=receipt['runtime_manifest'])
    bank=deepcopy(BANK);bank['epochs'][0]['end_local_date_exclusive']='2026-01-01'
    bank['epochs'][1]['start_local_date']='2026-01-01'
    topology=deepcopy(TOPOLOGY)
    topology['cutover']=topology['topology']['effective_from']=(at-timedelta(days=1)).isoformat()
    configuration=prepare_energy_configuration(bank_config_raw=json.dumps(bank),ac_policy_raw=json.dumps(topology),
        bank_available_at=at,topology_available_at=at,as_of=at,created_at=at)
    return bind_independent_energy_snapshot(source_receipt=receipt,energy_configuration=configuration,
        issue=origin.isoformat(),created_at=(created or origin).isoformat(),code_revision='e'*40)


def run(owner,**changes):
    args=dict(snapshot=changes.get('snapshot') or snapshot(),forecast=changes.get('forecast') or forecast(hours=24),positions=geometry(start=ORIGIN-timedelta(minutes=5),count=289),
        topology_source=declaration(ORIGIN),load_source=None,now=ORIGIN)
    return project_independent_inputs(owner,**(args|changes))


def test_selected_pv_matches_existing_kernel_without_thermal(owner_files):
    owner,path,profile,_=owner_files
    result=run(owner)
    assert result['component_status']['pv']==dict(available=True,reason=None)
    assert result['component_status']['load']==dict(available=False,reason='load_model_unavailable')
    assert result['component_status']['storage']['available'] is False
    assert result['component']['constant_load_storage']['status']=='conditional_nominal_simulation'
    from weather_learning.production_pv_runtime import ComponentOwner
    independent=ComponentOwner(path,expected_sha256=__import__('hashlib').sha256(path.read_bytes()).hexdigest(),clock=lambda:ORIGIN)
    expected=project(independent,forecast=result['native_forecast'],positions=geometry(start=ORIGIN-timedelta(minutes=5),count=289),
        storage_inputs=result['storage_initial_conditions'],load_forecast=None)
    assert result['component']==expected
    assert result['automatic_actuation'] is False


def test_geometry_unavailable_is_explicit_and_requires_no_pv_execution(owner_files,monkeypatch):
    owner,_,_,_=owner_files
    def forbidden(*a,**kw):pytest.fail('PV without retained geometry')
    monkeypatch.setattr(owner,'project',forbidden)
    result=run(owner,positions=None)
    assert result['component'] is None
    assert result['component_status']['pv']['reason']=='native_geometry_unavailable'
    assert result['component_status']['storage']['reason']=='required_pv_unavailable'
    assert result['storage_initial_conditions']['initial_soc_pct'] is not None


def test_load_only_opportunity_also_binds_the_original_owner_issue(owner_files):
    owner,_,_,_=owner_files
    run(owner,positions=None)
    later=ORIGIN+timedelta(seconds=5)
    from weather_learning.native_forecast import make_native_component_forecast
    from native_solar_fixtures import snapshot as native_snapshot,SITE,T
    forcing=make_native_component_forecast(native_snapshot(hours=30),origin=later,available_by=T+timedelta(hours=1),horizon_hours=24,site=SITE)
    owner.clock=lambda:later
    with pytest.raises(ValueError,match='one original component publication opportunity'):
        run(owner,snapshot=snapshot(later),forecast=forcing,positions=None,now=later)


def test_invalid_load_does_not_erase_selected_pv(owner_files):
    owner,_,_,_=owner_files
    result=run(owner,load_source={'unidentified_model':{}})
    assert result['component_status']['load']==dict(available=False,reason='retained_load_source_unavailable')
    assert result['component_status']['pv']['available'] is True
    assert result['component']['calibrated_potential_kwh']>0


def test_snapshot_wrapper_changes_do_not_repeat_selected_pv(owner_files,monkeypatch):
    owner,_,_,_=owner_files;calls=[];original=owner.project
    def project_once(**kw):calls.append(kw);return original(**kw)
    monkeypatch.setattr(owner,'project',project_once)
    first=run(owner)
    owner.clock=lambda:ORIGIN+timedelta(seconds=1)
    second=run(owner,snapshot=snapshot(created=ORIGIN+timedelta(seconds=1)),now=ORIGIN+timedelta(seconds=1))
    assert len(calls)==1 and first['component']==second['component']
    assert first['input_snapshot_id']!=second['input_snapshot_id']


def test_admitted_unsupported_load_retains_its_actual_reason(owner_files,tmp_path,monkeypatch):
    from test_household_ac_load_store import prepared,NOW
    import native_solar_fixtures as native
    from weather_learning.native_forecast import make_native_component_forecast
    owner,_,_,_=owner_files
    store=tmp_path/'load';store.mkdir(mode=0o700)
    api,_,_=prepared(store,monkeypatch)
    source=api.read_current(store,assessed_at=NOW,guard=lambda:None)
    monkeypatch.setattr(native,'T',NOW-timedelta(hours=2))
    forcing=make_native_component_forecast(native.snapshot(hours=30),origin=NOW,available_by=NOW,horizon_hours=24,site=native.SITE)
    owner.clock=lambda:NOW
    result=run(owner,snapshot=snapshot(NOW),forecast=forcing,positions=None,load_source=source,now=NOW)
    assert result['load_forecast']['status']=='unavailable'
    assert result['component_status']['load']['reason']=='load_model_support_unavailable'
    assert result['component_status']['pv']['reason']=='native_geometry_unavailable'


@pytest.fixture
def supported_inputs(owner_files,tmp_path,monkeypatch):
    from test_household_ac_load_store import NOW,CUTOFF
    from test_household_ac_load_sources import packet,raw
    import household_ac_load_store as store
    import native_solar_fixtures as native
    from weather_learning.native_forecast import make_native_component_forecast
    def capture(**kw):
        start,end=kw['start'],kw['end']
        count=int((end-start).total_seconds()) if start>=CUTOFF-timedelta(days=3) else 1
        rows=[(start+timedelta(seconds=i),raw(start+timedelta(seconds=i),sequence+1)) for sequence,i in enumerate(range(0,count,30))]
        return packet(start=start,end=end,rows=rows)[1]
    monkeypatch.setattr(store,'capture_day',capture)
    root=tmp_path/'load';root.mkdir(mode=0o700)
    store.refresh_profile(root=root,connect=None,cutoff=CUTOFF,clock=lambda:NOW-timedelta(minutes=1),remaining=lambda:10.,guard=lambda:None)
    source=store.read_current(root,assessed_at=NOW,guard=lambda:None)
    assert source['artifact']['profile']['status']=='profiled'
    owner,_,_,_=owner_files;owner.clock=lambda:NOW
    monkeypatch.setattr(native,'T',NOW-timedelta(hours=2))
    forcing=make_native_component_forecast(native.snapshot(hours=30),origin=NOW,available_by=NOW,horizon_hours=24,site=native.SITE)
    return owner,source,NOW,forcing


def test_calendar_pv_steps_are_split_at_original_elapsed_load_hours(supported_inputs):
    import native_solar_fixtures as native
    from weather_learning.native_forecast import make_native_component_forecast
    owner,source,at,_=supported_inputs;issue=at+timedelta(seconds=15);owner.clock=lambda:issue
    forcing=make_native_component_forecast(native.snapshot(hours=30),origin=issue,available_by=at,horizon_hours=24,site=native.SITE)
    result=run(owner,snapshot=snapshot(issue),forecast=forcing,
        positions=geometry(start=at-timedelta(minutes=5),count=290),load_source=source,now=issue)
    assert result['component_status']['pv']['available']
    assert result['component_status']['load']['available']
    assert result['component_status']['storage']['available']
    component=result['component']
    for key in ('constant_load_storage','profiled_storage','uncalibrated_profiled_storage'):
        assert len(component[key]['trajectory'])==24
        assert [row['at'] for row in component[key]['trajectory']]==[(issue+timedelta(hours=i+1)).isoformat() for i in range(24)]
    assert component['profiled_storage']['potential_pv_kwh']==pytest.approx(component['calibrated_potential_kwh'],abs=1e-12)


@pytest.mark.parametrize('kind',['projection','raw_projection'])
def test_storage_alignment_keeps_closed_original_step_contract(supported_inputs,monkeypatch,kind):
    owner,source,at,forcing=supported_inputs;original=owner.project
    def changed(**kwargs):
        window=deepcopy(original(**kwargs));window[kind]=deepcopy(window[kind])
        window[kind]['steps'][0]['unrecognized']=1
        return window
    monkeypatch.setattr(owner,'project',changed)
    result=run(owner,snapshot=snapshot(at),forecast=forcing,
        positions=geometry(start=at-timedelta(minutes=5),count=289),load_source=source,now=at)
    assert result['component_status']['pv']['available']
    if kind=='projection':assert not result['component_status']['storage']['available']
    else:
        assert result['component_status']['storage']['available']
        assert result['component']['uncalibrated_profiled_storage'] is None


def test_supported_demand_survives_missing_geometry_and_reuses_original_projection(supported_inputs,tmp_path,monkeypatch):
    import household_ac_load_model as loads
    owner,source,NOW,forcing=supported_inputs
    original_project=loads.project_load;calls=[]
    def project_load(*a,**kw):calls.append(kw);return original_project(*a,**kw)
    monkeypatch.setattr(loads,'project_load',project_load)
    args=dict(snapshot=snapshot(NOW),forecast=forcing,positions=None,load_source=source,now=NOW)
    result=run(owner,**args)
    assert result['component_status']['load']==dict(available=True,reason=None)
    assert result['component_status']['pv']['available'] is False
    assert result['load_forecast']==original_project(source['artifact']['profile'],origin=NOW,now=NOW)
    owner.clock=lambda:NOW+timedelta(seconds=1)
    again=run(owner,**(args|dict(snapshot=snapshot(NOW,created=NOW+timedelta(seconds=1)),now=NOW+timedelta(seconds=1))))
    assert len(calls)==1 and again['load_forecast']==result['load_forecast']
    assert again['input_snapshot_id']!=result['input_snapshot_id']
    assert again['assembled_at']!=result['assembled_at']
    with_geometry=run(owner,**(args|dict(positions=geometry(start=NOW-timedelta(minutes=5),count=289),now=NOW+timedelta(seconds=1))))
    assert with_geometry['component_status']=={name:dict(available=True,reason=None) for name in ('pv','load','storage')}
    assert with_geometry['component']['calibration_mode']=='raw_component_fallback'
    assert with_geometry['component']['component_window']['reason']=='registered_model_expired'
    from household_profiled_storage import simulate_profiled_storage
    expected=simulate_profiled_storage(steps=with_geometry['component']['steps'],
        initial_soc_pct=with_geometry['storage_initial_conditions']['initial_soc_pct'],
        nominal_bank_kwh=with_geometry['storage_initial_conditions']['nominal_bank_kwh'],load_forecast=result['load_forecast'])
    actual=with_geometry['component']['profiled_storage']
    assert actual['trajectory']==expected['trajectory']
    assert actual['modeled_captured_pv_kwh']==expected['modeled_captured_pv_kwh']
    assert len(calls)==1
    from household.state_sources import snapshot_from_legacy
    from household.state_cycle import bundle_from_independent_energy
    private=args['snapshot'];original=private.source_receipt['snapshot']
    public=snapshot_from_legacy(original,known_at=original['created_at'],code_revision='e'*40,include_unavailable=True,source_only=True).to_dict()
    forecast=bundle_from_independent_energy(snapshot=public,energy_snapshot=private,energy=with_geometry,available_at=(NOW+timedelta(seconds=2)).isoformat())
    products={p['target']:p for p in forecast['products']}
    assert {'potential_pv','household_demand','reported_soc','captured_pv'}<=set(products)
    assert sum(row['value'] for row in products['household_demand']['intervals'])==result['load_forecast']['total_ac_kwh']
    assert [row['value'] for row in products['reported_soc']['intervals']]==[row['nominal_soc_pct'] for row in actual['trajectory']]
    assert sum(row['value'] for row in products['captured_pv']['intervals'])==actual['modeled_captured_pv_kwh']
    assert products['reported_soc']['initial_value']==actual['initial_soc_pct']
    from household.state_publication import assemble_household_state
    from household.codec import canonical
    state=assemble_household_state(snapshot=public,forecast=forecast,advisories=None,history={},applicability={},previous_state=None,now=forecast['available_at'])
    (tmp_path/'common-energy-state.json').write_bytes(canonical(state))


@pytest.mark.parametrize('failure',['pv','constant','profiled','raw_profiled','load'])
def test_numerical_failure_only_withholds_its_descendants(supported_inputs,monkeypatch,failure):
    import household_ac_load_model as demand
    import household_profiled_storage as storage
    import household_pv_model as constant
    owner,source,now,forcing=supported_inputs
    def refused(*a,**kw):raise ValueError('synthetic numerical failure')
    if failure=='pv':monkeypatch.setattr(owner,'project',refused)
    elif failure=='constant':monkeypatch.setattr(constant,'simulate_storage',refused)
    elif failure=='load':monkeypatch.setattr(demand,'project_load',refused)
    elif failure=='profiled':monkeypatch.setattr(storage,'simulate_profiled_storage',refused)
    else:
        original=storage.simulate_profiled_storage;calls=[]
        def raw_only(**kw):
            calls.append(kw)
            if len(calls)==2:raise ValueError('synthetic raw diagnostic failure')
            return original(**kw)
        monkeypatch.setattr(storage,'simulate_profiled_storage',raw_only)
    private=snapshot(now)
    result=run(owner,snapshot=private,forecast=forcing,positions=geometry(start=now-timedelta(minutes=5),count=289),load_source=source,now=now)
    assert result['component_status']['pv']['available'] is (failure!='pv')
    assert result['component_status']['load']['available'] is (failure!='load')
    assert result['component_status']['storage']['available'] is (failure in ('constant','raw_profiled'))
    if failure=='constant':assert result['component']['constant_load_storage']['reason']=='selected_constant_storage_evaluation_unavailable'
    if failure=='profiled':
        assert result['component']['profiled_storage']['reason']=='selected_profiled_storage_evaluation_unavailable'
        assert result['component']['constant_load_storage']['status']=='conditional_nominal_simulation'
    if failure=='raw_profiled':assert result['component']['uncalibrated_profiled_storage'] is None
    from household.state_sources import snapshot_from_legacy
    from household.state_cycle import bundle_from_independent_energy
    original=private.source_receipt['snapshot']
    public=snapshot_from_legacy(original,known_at=original['created_at'],code_revision='e'*40,include_unavailable=True,source_only=True).to_dict()
    bundle=bundle_from_independent_energy(snapshot=public,energy_snapshot=private,energy=result,available_at=(now+timedelta(seconds=1)).isoformat())
    targets={p['target'] for p in bundle['products']}
    assert ('potential_pv' in targets) is (failure!='pv')
    assert ('household_demand' in targets) is (failure!='load')
    assert ('reported_soc' in targets) is (failure in ('constant','raw_profiled'))


@pytest.mark.parametrize('exception_type',[ValueError,ArithmeticError])
def test_one_shot_guard_failure_inside_kernel_cannot_become_partial_output(owner_files,monkeypatch,exception_type):
    owner,*_=owner_files;error=exception_type('original guard refused once');calls=[]
    def once():
        calls.append(1)
        if len(calls)==1:raise error
    def inside_kernel(**kw):
        owner.guard=once
        owner.verify()
        pytest.fail('original one-shot guard must refuse')
    monkeypatch.setattr(owner,'project',inside_kernel)
    with pytest.raises(exception_type) as caught:run(owner)
    assert caught.value is error
    assert not owner.numerical_cache
    with pytest.raises(exception_type) as repeated:owner.verify()
    assert repeated.value is error and len(calls)==1


def test_refused_owner_cannot_revive_but_new_verified_owner_can_recover(owner_files):
    from hashlib import sha256
    from weather_learning.production_pv_runtime import ComponentOwner
    owner,path,*_=owner_files;original=path.read_bytes()
    path.write_bytes(original+b'\n')
    with pytest.raises(ValueError) as caught:owner.verify()
    path.write_bytes(original)
    with pytest.raises(ValueError) as repeated:owner.verify()
    assert repeated.value is caught.value
    fresh=ComponentOwner(path,expected_sha256=sha256(original).hexdigest(),clock=lambda:ORIGIN)
    result=run(fresh)
    assert result['component_status']['pv']['available'] is True


def test_legacy_complete_receipt_still_refuses_any_kernel_failure(owner_files,monkeypatch):
    import household_pv_model
    from test_component_household_projection import state,load
    owner,*_=owner_files
    def refused(**kw):raise ValueError('synthetic diagnostic integrator failure')
    monkeypatch.setattr(household_pv_model,'simulate_storage',refused)
    with pytest.raises(ValueError,match='selected component numerical graph unavailable'):
        project(owner,forecast=forecast(hours=24),positions=geometry(count=324),storage_inputs=state(),load_forecast=load())


@pytest.mark.parametrize('damage',['empty_geometry','deadline','profile','guard'])
def test_owner_and_original_opportunity_refusals_abort_emission(owner_files,damage):
    owner,path,_,_=owner_files;changes={}
    if damage=='empty_geometry':changes['positions']=[]
    elif damage=='deadline':owner.clock=lambda:ORIGIN+timedelta(seconds=86)
    elif damage=='profile':path.write_bytes(path.read_bytes()+b'\n')
    else:
        def refused():raise ValueError('original source changed')
        owner.guard=refused
    with pytest.raises(ValueError):run(owner,**changes)
