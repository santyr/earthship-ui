"""Actual existing PV kernels on common retained inputs; synthetic admission."""
from datetime import datetime,timedelta,timezone
from copy import deepcopy
from pathlib import Path
import pytest
from household.codec import canonical,identity
from household.state_fields import clock
from household import independent_extended_pv as extended
from test_extended_pv_backbone import future
from test_household_forecast_preparation import geometry,intake,consumer
from test_independent_weather_custody import serving,selected,retained_weather


@pytest.fixture
def case(tmp_path,monkeypatch,request):
    import learning_fixtures as learning
    import test_probabilistic as marginal
    import test_production_forecast as production
    import test_production_selection as selection
    import test_independent_weather_custody as custody
    mode=getattr(request,'param',False)
    multiday=mode in ('multiday','multiday_expired','multiday_private_error','multiday_sunlight')
    if multiday:
        import test_extended_pv_backbone as future_module
        import test_production_pv as pv
        target=datetime(2026,10,31,13,15,tzinfo=timezone.utc)
        monkeypatch.setattr(future_module,'T',target-timedelta(hours=1,minutes=15))
        monkeypatch.setattr(pv,'T',target-timedelta(hours=1,minutes=15))
        monkeypatch.setattr(pv,'CUTOFF',target-timedelta(days=2))
        monkeypatch.setattr(pv,'FINISHED',target-timedelta(hours=1))
    future=request.getfixturevalue('future')
    origin=future['origin'];base=origin.replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=15)
    for module in (learning,marginal,production,selection):monkeypatch.setattr(module,'T',base)
    for module in (production,selection,custody):monkeypatch.setattr(module,'NOW',origin)
    original=production.original
    def dated(init=None,**kw):return original(init=base+timedelta(days=15) if init is None else init,**kw)
    monkeypatch.setattr(production,'original',dated);monkeypatch.setattr(custody,'original',dated)
    retained=request.getfixturevalue('retained_weather');weather_owner=retained['owner']
    native=retained['frozen'].to_dict()['native_forecast']
    receipt=retained['receipt'];overrides={}
    if multiday:
        from test_household_independent_component_energy import snapshot
        from test_household_power_flows import declaration
        from test_household_ac_load_sources import packet,raw
        from household.power_snapshot import compile_power_inputs
        import household_ac_load_store as load_store
        private=snapshot(origin);inputs=deepcopy(private.source_receipt['inputs'])
        base=inputs['bundle']['base_inputs'];thermal=retained['receipt']['inputs']['bundle']['base_inputs']
        base['sources']+=deepcopy(thermal['sources'])
        base['policy']['max_age_seconds'].update(thermal['policy']['max_age_seconds'])
        receipt=compile_power_inputs(**inputs,runtime_manifest=private.source_receipt['runtime_manifest'])
        cutoff=origin.replace(hour=6,minute=0,second=0,microsecond=0)
        def capture_day(**kw):
            start,end=kw['start'],kw['end'];count=int((end-start).total_seconds()) if start>=cutoff-timedelta(days=3) else 1
            return packet(start=start,end=end,rows=[(start+timedelta(seconds=i),raw(start+timedelta(seconds=i),n+1))
                for n,i in enumerate(range(0,count,30))])[1]
        monkeypatch.setattr(load_store,'capture_day',capture_day)
        root=tmp_path/'load';root.mkdir(mode=0o700)
        load_store.refresh_profile(root=root,connect=None,cutoff=cutoff,clock=lambda:origin-timedelta(minutes=1),remaining=lambda:10.,guard=lambda:None)
        source=load_store.read_current(root,assessed_at=origin,guard=lambda:None)
        assert source['artifact']['profile']['status']=='profiled'
        overrides=dict(ac_load_source=source,load_topology_source=declaration(origin),energy_configuration=private.energy_configuration.to_dict())
        # The original weather-only fixture has already captured its source.
        # Give the combined source its own real numerical owner; preserve the
        # fixture's explicitly synthetic release-admission boundary and files.
        from household.cycle_weather import CycleWeather
        from test_production_selection import load_shared
        old_owner=weather_owner;weather_owner=object.__new__(CycleWeather)
        weather_owner.clock=old_owner.clock;weather_owner.guard=old_owner.guard
        weather_owner.owner=load_shared(request.getfixturevalue('serving'),request.getfixturevalue('selected'))
        weather_owner.config=old_owner.config;weather_owner.archive=old_owner.archive
        weather_owner.files=old_owner.files;weather_owner.gates=old_owner.gates;weather_owner.product=None
    c=intake(tmp_path/'common',monkeypatch,native=native,source_overrides=dict(power_receipt=receipt,**overrides))
    c.args['producer_revision']=retained['snapshot']['code_revision']
    owner=future['owner']();owner.clock=c.args['clock_now'];weather_owner.clock=c.args['clock_now'];weather_owner.owner.clock=c.args['clock_now']
    site={**{k:native['site'][k] for k in ('latitude','longitude')},'altitude_m':None}
    near=geometry(c,prepared_at=clock(native['available_by']),site=site)
    far=geometry(c,days=10,prepared_at=clock(native['available_by']),site=site)
    from household.source_handoff_worker import ForecastIntakePreparation,capture_forecast_inputs
    from household.forecast_graph import ForecastOpportunity
    solar_configuration=None
    if mode in ('sunlight','missing_sunlight','multiday_sunlight'):
        from test_household_glazing import load
        config,inventory=load()
        config.update(confirmed_on='2001-01-01',effective_at='2001-01-02T00:00:00+00:00')
        solar_configuration=dict(config=config,inventory=inventory)
        if mode=='missing_sunlight':
            def unavailable(*args,**kwargs):
                raise ValueError('temporary optical support unavailable')
            monkeypatch.setattr('household.solar_selection.prepare',unavailable)
    session=ForecastIntakePreparation(solar_configuration=solar_configuration,publication_owner=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None),clock_now=c.args['clock_now'],
        multiday_candidates=multiday,
        **(dict(extended_store=future['store'],extended_reserve=lambda n:None) if getattr(request,'param',False) else {}))
    if mode in ('multiday_expired','multiday_private_error'):
        def refused_multiday(*args,**kw):
            raise ValueError('source handoff opportunity expired or future' if mode=='multiday_expired' else 'private endpoint token=fixture-secret')
        monkeypatch.setattr(session,'retain_multiday',refused_multiday)
    captured=[];failures=[];original_prepare=session.prepare
    def observed(*args,**kw):
        try:return original_prepare(*args,**kw)
        except Exception:
            import traceback
            failures.append(traceback.format_exc());raise
    monkeypatch.setattr(session,'prepare',observed)
    def capture(item):
        try:value=capture_forecast_inputs(item,**(c.args|dict(component_owner=owner,weather_owner=weather_owner,calendar=near,extended_pv=True,extended_calendar=far)))
        except Exception:
            import traceback
            failures.append(traceback.format_exc());raise
        captured.append(value);session.adopt(value,component_owner=owner,weather_owner=weather_owner)
        return value
    result=consumer(c,session,capture,monkeypatch,publish_forecast=True)
    assert result['independent_forecast_preparation']['forecast_published'],'\n'.join(failures) or result
    value=session.prepared
    assert value['energy']['component'] is not None and value['weather_status']['available']
    frozen,reference,weather=captured[0]
    return dict(mode=mode,c=c,owner=owner,frozen=frozen,reference=reference,weather=weather,value=value,session=session,store=future['store'],result=result)


def prepare(case,**kw):
    args=dict(frozen=case['frozen'],input_retention=case['reference'],weather=case['weather'],
        weather_evidence=case['session'].weather_evidence,weather_view=case['value']['weather'],energy=case['value']['energy'],
        owner=case['owner'],store=case['store'],shared_store=case['c'].store,reserve=lambda n:None,
        clock_now=case['c'].args['clock_now'],guard=lambda:None)
    return extended.prepare(**(args|kw))


def test_independent_future_original_preserves_suffix_and_reuses_one_rollout(case,monkeypatch):
    from weather_learning.production_pv_runtime import ComponentOwner
    from household.extended_pv import _project,hourly_suffix
    calls=[];real=ComponentOwner.project
    def counted(self,**kw):calls.append(1);return real(self,**kw)
    monkeypatch.setattr(ComponentOwner,'project',counted)
    receipt=prepare(case);again=prepare(case)
    assert calls==[1]
    assert not receipt['inputs']['backbone_reused'] and again['inputs']['backbone_reused']
    assert receipt['output']==again['output']
    c=extended.context(case['frozen'],case['weather'],assessed_at=receipt['inputs']['assessed_at'])
    expected=_project(case['owner'],forecast=c['forecast'],positions=c['positions'],start=c['start'],end=c['end'])
    assert canonical(receipt['output']['intervals'])==canonical(hourly_suffix(expected['projection']['steps'],start=c['start'].isoformat(),end=c['end'].isoformat()))
    assert extended.replay(receipt,frozen=case['frozen'],weather=case['weather'],energy=case['value']['energy'],store=case['c'].store,weather_evidence_id=case['value']['weather_evidence_id'])==receipt
    before={p:p.read_bytes() for p in case['store'].iterdir()}
    # Only disposable original paths disappear; replay consumes the retained
    # capsules and never uses a new native geometry calculation or archive read.
    for p in case['frozen'].to_dict()['extended_geometry']['originals']:Path(p).unlink()
    assert extended.replay(receipt,frozen=case['frozen'],weather=case['weather'],energy=case['value']['energy'],store=case['c'].store,weather_evidence_id=case['value']['weather_evidence_id'])==receipt
    assert before=={p:p.read_bytes() for p in case['store'].iterdir()}


@pytest.mark.parametrize('case',[True],indirect=True)
def test_common_bundle_retains_extended_pv_and_exact_near_prefix(case):
    from household.state_publication import read_current
    from household.forecast_originals import read_original,replay_original
    from household.state_archive_catalog import capture
    state=read_current(case['c'].store);value=case['value'];extension=value['extended_pv']
    assert value['schema']=='earthship-independent-forecast-preparation/v4'
    assert value['extended_pv_status']==dict(available=True,reason=None)
    pv=next(p for p in state['forecast']['products'] if p['target']=='potential_pv')
    near=value['energy']['component']['steps']
    assert pv['intervals'][:len(near)]==[dict(start=r['start'],end=r['end'],value=r['potential_pv_kwh']) for r in near]
    assert pv['intervals'][len(near):]==extension['output']['intervals']
    assert extension['receipt_sha256'] in pv['parent_ids']
    assert clock(pv['horizon_end'])>clock(pv['origin'])+timedelta(hours=72)
    assert read_original(case['c'].store,state['forecast'])==value
    assert replay_original(value,case['frozen'],weather_evidence=case['session'].weather_evidence,
        weather_inputs=case['weather'],store=case['c'].store)['numerical_values_identical']
    inventory=capture(case['c'].store)
    assert inventory['internal_paths_closed']


@pytest.mark.parametrize('case',['multiday'],indirect=True)
def test_common_worker_retains_original_multiday_candidate(case):
    from household.multiday_receipt import validate_retention,replay
    result=case['result'];status=result['shared_state']['multiday_candidate']
    assert status['status']=='retained',status
    assert status['operationally_selected'] is False
    paths=list(case['store'].glob('*.multiday-retention-v2.json'))
    assert len(paths)==1
    import json
    marker=json.loads(paths[0].read_bytes())
    receipt=json.loads(Path(marker['receipt_path']).read_bytes())
    package=json.loads(Path(marker['runtime_source_path']).read_bytes())
    validate_retention(marker,receipt=receipt,package=package,store=case['store'].parent)
    assert receipt['candidate']['status']=='conditional',receipt['candidate']
    assert len(receipt['candidate']['storage']['trajectory'])==72
    assert receipt['candidate']['near_term_parity_verified']
    assert replay(receipt)==receipt


def test_negative_capacity_parent_and_rehashed_numerical_paths(case,tmp_path):
    from hashlib import sha256
    from household.pv_original_capsule import encode
    def refused(_):raise ValueError('existing original archive budget refused')
    with pytest.raises(ValueError,match='archive budget'):
        prepare(case,reserve=refused)
    assert not list(case['store'].glob('*'+extended.SUFFIX))
    receipt=prepare(case)
    args=dict(frozen=case['frozen'],weather=case['weather'],energy=case['value']['energy'],store=case['c'].store,
        weather_evidence_id=case['value']['weather_evidence_id'])
    for damage in ('input','energy','weather','clock','prefix','suffix','physics','mode'):
        value=deepcopy(receipt)
        if damage=='input':value['inputs']['inputs_id']='f'*64
        elif damage=='energy':value['inputs']['energy_receipt_sha256']='f'*64
        elif damage=='weather':value['inputs']['weather_evidence_id']='f'*64
        elif damage=='clock':value['output']['computed_at']=(clock(value['output']['origin'])+timedelta(seconds=86)).isoformat()
        elif damage=='prefix':value['inputs']['near_steps_sha256']='f'*64
        elif damage=='suffix':value['output']['intervals'][0]['value']+=1
        elif damage=='physics':value['inputs']['physics_key']='f'*64
        else:value['output']['physical_calibration_qualified']=True
        value['receipt_sha256']=identity({k:v for k,v in value.items() if k!='receipt_sha256'})
        with pytest.raises(ValueError):extended.validate(value,**args)
    record=extended.read_record(receipt['inputs']['backbone']);b=record['backbone'];window=b['window'];raw=window['raw_projection']
    row=next(r for r in raw['segments'] if clock(r['start'])>=clock(receipt['output']['start']))
    row['potential_dc_w']+=1
    raw['projection_sha256']=identity({k:v for k,v in raw.items() if k!='projection_sha256'})
    window['window_sha256']=identity({k:v for k,v in window.items() if k!='window_sha256'})
    b['backbone_id']=identity({k:v for k,v in b.items() if k!='backbone_id'})
    record['record_id']=identity({k:v for k,v in record.items() if k!='record_id'})
    blob=encode(record);path=tmp_path/'forged-original.json';path.write_bytes(blob);path.chmod(0o600)
    fake=deepcopy(receipt);fake['inputs']['backbone']=dict(path=str(path),bytes_sha256=sha256(blob).hexdigest(),record_id=record['record_id'])
    fake['output']['intervals']=extended.legacy.hourly_suffix(extended.kernels.slice_steps(b,fake['output']['start'],fake['output']['end']),
        start=fake['output']['start'],end=fake['output']['end'])
    fake['receipt_sha256']=identity({k:v for k,v in fake.items() if k!='receipt_sha256'})
    extended.validate(fake,**args)  # Consistent hashes alone are not model evidence.
    with pytest.raises(ValueError,match='numerical replay differs'):extended.replay(fake,**args)
    before=(case['c'].store/'current.json').read_bytes()
    def failed_guard():raise ValueError('original common source guard refused')
    with pytest.raises(ValueError,match='source guard'):prepare(case,guard=failed_guard)
    assert (case['c'].store/'current.json').read_bytes()==before


@pytest.mark.parametrize('case',[True],indirect=True)
def test_literal_extended_context_reuse_preserves_clock_and_caller_isolation(case,monkeypatch):
    from household.frozen_weather import retained_weather_projections
    original=extended._context;calls=[]
    def observed(*args,**kwargs):calls.append(True);return original(*args,**kwargs)
    monkeypatch.setattr(extended,'_context',observed)
    assessed=case['value']['extended_pv']['inputs']['assessed_at']
    with retained_weather_projections():
        first=extended.context(case['frozen'],case['weather'],assessed_at=assessed);expected=canonical(first)
        first['forecast']['rows'][0]['tempF']=-1000
        assert canonical(extended.context(case['frozen'],case['weather'],assessed_at=assessed))==expected
        assert len(calls)==1
        with pytest.raises(ValueError):
            extended.context(case['frozen'],case['weather'],assessed_at=(clock(assessed)+timedelta(seconds=86)).isoformat())
    assert len(calls)==2
    assert canonical(extended.context(case['frozen'],case['weather'],assessed_at=assessed))==expected
    assert len(calls)==3


@pytest.mark.parametrize('case',['multiday_expired','multiday_private_error'],indirect=True)
def test_multiday_refusal_keeps_confirmed_forecast_and_bounded_diagnostic(case):
    from household.state_publication import read_current
    result=case['result'];status=result['shared_state']['multiday_candidate']
    assert result['independent_forecast_preparation']['forecast_published'] is True
    assert read_current(case['c'].store)['state_id']==result['state_id']
    assert status['status']=='unavailable' and status['operationally_selected'] is False
    diagnostic=status['failure']
    assert diagnostic['phase']=='multiday_retention'
    assert diagnostic['code']==('source_opportunity_expired' if case['mode']=='multiday_expired' else 'unclassified')
    assert 1<=len(diagnostic['frames'])<=4
    assert diagnostic['frames'][-1]['function']=='refused_multiday'
    assert all('/' not in frame['module'] for frame in diagnostic['frames'])
    assert b'fixture-secret' not in canonical(result)


@pytest.mark.parametrize('case', ['sunlight', 'missing_sunlight'], indirect=True)
def test_sunlight_confirmation_is_optional_and_uses_selected_prefix(case):
    from household.state_confirmation import read_confirmed_state
    from household.state_publication import read_current
    from household.forecast_originals import read_original
    from household.state_archive_catalog import capture
    from household.solar_selection import RULE
    from household.preparation_contract import SUNLIGHT
    from household.state_views import openhab_projection

    store = case['c'].store
    current = read_current(store)
    marker, state = read_confirmed_state(store, current['state_id'], guard=lambda: None)
    assert marker['issued'] and current == state and len(canonical(current)) <= 512*1024
    forecast = state['forecast']
    value = read_original(store, forecast)
    assert value == case['value'] and value['schema'] == SUNLIGHT
    assert forecast['component_status']['pv']['available']
    assert forecast['component_status']['extended_pv']['available']
    products = [p for p in forecast['products'] if p['model_id'] == RULE]
    assert openhab_projection(state, now=marker['confirmed_at'], version=2)['state_id'] == state['state_id']
    if case['mode'] == 'missing_sunlight':
        assert value['sunlight'] is None and products == []
        assert not forecast['component_status']['site_sunlight']['available']
    else:
        assert forecast['component_status']['site_sunlight']['available']
        sunlight = value['sunlight']
        first = sunlight['resource']
        assert first['forecast_sha256'] == value['energy']['native_forecast']['forecast_sha256']
        assert {'array_irradiation', 'horizontal_irradiation'} <= {p['target'] for p in products}
        assert all(p['feature_set_id'] == first['solar_resource_id'] for p in products)
        assert all(p['parent_ids'][0] == sunlight['selection_id'] for p in products)
        assert all(clock(p['valid_until']) <= clock(forecast['valid_until']) for p in products)
        assert case['owner'].solar.counts()['planes'] == 2
    assert capture(store)
    import json
    import os
    from pathlib import Path
    import shutil
    import subprocess
    node = shutil.which('node')
    if not node:
        pytest.skip('consumer interoperability requires Node')
    data = subprocess.check_output([node, 'tests/read-solar-issue.mjs', str(store/'current.json'),
                                    marker['confirmed_at'], case['mode']],
                                   cwd=Path(__file__).resolve().parents[2], timeout=8)
    proof = json.loads(data)
    assert proof['prior'] == bool(os.environ.get('EARTHSHIP_PREVIOUS_UI_TEST_ROOT'))
    assert proof['support'] == (case['mode'] == 'sunlight')
    assert 0 < proof['bytes'] <= 32768
    print('consumer', proof, 'root', len(canonical(state)))


@pytest.mark.parametrize('case', ['multiday_sunlight'], indirect=True)
def test_sunlight_does_not_widen_battery_support_or_rewrite_a_scored_origin(case):
    from datetime import timedelta
    from household.state_publication import read_current
    from household.forecast_views import select_state_product
    from household.shared_energy_origin import read_shared_energy_origin
    from household.shared_energy_outcomes import seal_shared_outcomes, replay_shared_outcomes
    from test_household_shared_energy_outcomes import observations

    store = case['c'].store
    state = read_current(store)
    original = read_shared_energy_origin(store,state['state_id'],guard=lambda:None)
    at = original['publication_confirmed_at']
    assert original['bundle_id'] == state['forecast']['bundle_id']
    assert state['forecast']['component_status']['site_sunlight']['available']
    pv, load, soc = (select_state_product(state,target=k,now=at)
                     for k in ('potential_pv','household_demand','reported_soc'))
    origin = clock(state['forecast']['origin'])
    assert clock(pv['horizon_end'])>origin+timedelta(hours=72)
    assert clock(load['horizon_end'])==clock(soc['horizon_end'])==origin+timedelta(hours=24)
    assert select_state_product(state,target='reported_soc',now=soc['valid_until']) is None
    before = case['owner'].solar.counts()
    sealed = seal_shared_outcomes(store=store,state_id=state['state_id'],guard=lambda:None,
                                  **observations(original))
    one = sealed['output']['by_horizon']['1']
    assert sealed['inputs']['forecast_origin']==original
    assert one['soc']['status']==one['load']['status']=='scored'
    assert not sealed['output']['automatic_actuation']
    assert replay_shared_outcomes(sealed,store=store,guard=lambda:None)==sealed
    assert before==case['owner'].solar.counts()
    assert read_current(store)==state
