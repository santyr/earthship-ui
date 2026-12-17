"""Real synthetic weather arithmetic with frozen source/model selection.

No live collector, thermal plan, inference service, device or publication.
"""
from datetime import timedelta
from types import SimpleNamespace
import pytest
from test_production_forecast import serving, original, NOW
from test_production_selection import selected, load_shared as load
from learning_fixtures import SITE, receipt, EPOCH
from household.codec import canonical, identity
from household.cycle_weather import CycleWeather, FrozenWeatherInputs
from weather_learning.native_forecast import make_native_forecast
from weather_learning.probabilistic_issue import temperature_context, wind_context
from weather_learning.production_forecast import prepare_production_forecast


def test_original_astro_survives_frozen_restart_without_archive_or_item_refresh(cycle,monkeypatch):
    from astro_serving_fixtures import astro_source
    from hashlib import sha256
    from weather_learning.provider import forecast_payloads
    from household.cycle_weather import _frozen_provider
    source=astro_source(NOW)
    frozen=cycle.owner.capture_inputs(**cycle.arguments,astro_source=source)
    body=frozen.to_dict()
    assert body['schema']=='earthship-frozen-cycle-weather-inputs/v2'
    assert body['astro_source']==dict(raw=source['raw'],available_at=source['available_at'].isoformat())
    assert body['native_forecast']==cycle.arguments['native_forecast']
    def forbidden(*args,**kwargs):raise AssertionError('current archive or Item refresh forbidden')
    monkeypatch.setattr(cycle.archive,'eligible_snapshot',forbidden)
    monkeypatch.setattr(cycle.archive,'read',forbidden)
    monkeypatch.setattr('urllib.request.OpenerDirector.open',forbidden)
    restarted=FrozenWeatherInputs(frozen.content)
    # A clean process cannot reuse an in-memory projection or this owner.
    import subprocess,sys
    code=('import sys; from household.cycle_weather import FrozenWeatherInputs,_frozen_provider; '
          'from household.codec import canonical; '
          'f=FrozenWeatherInputs(sys.stdin.buffer.read()); '
          'sys.stdout.buffer.write(canonical(_frozen_provider(f.to_dict()).to_dict()))')
    cold=subprocess.run([sys.executable,'-B','-c',code],input=frozen.content,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15,check=True)
    assert cold.stdout==canonical(body['provider'])
    hours,_,detail=forecast_payloads(_frozen_provider(restarted.to_dict()),now=NOW)
    assert detail['solarSource']['status']=='AVAILABLE'
    assert detail['solarSource']['sourceSha256']==sha256(source['raw'].encode()).hexdigest()
    assert detail['solarSource']['availableAt']==source['available_at'].isoformat()
    assert all(type(row['isDay']) is bool for row in hours)
    cycle.now[0]=NOW+timedelta(seconds=1)
    prepared=cycle.owner.prepare_inputs(restarted)
    assert prepared['weather']['detail']['solarSource']==detail['solarSource']
    assert any(row['isDay'] is True for day in detail['days'] for row in day['hours'])
    assert any(row['isDay'] is False for day in detail['days'] for row in day['hours'])


@pytest.mark.parametrize('damage',['future','expired','site','version','duplicate','late_cutoff','source_after_acquisition'])
def test_unqualified_astro_withholds_daylight_without_losing_numerical_weather(cycle,damage):
    from astro_serving_fixtures import astro_source
    source=astro_source(NOW,damage)
    if damage=='late_cutoff':source['available_at']=NOW-timedelta(seconds=29)
    if damage=='source_after_acquisition':source['available_at']=NOW-timedelta(hours=1)
    frozen=cycle.owner.capture_inputs(**cycle.arguments,astro_source=source)
    body=frozen.to_dict()
    assert body['schema']=='earthship-frozen-cycle-weather-inputs/v1'
    assert 'astro_source' not in body and body['provider']['solar_context'] is None
    cycle.now[0]=NOW+timedelta(seconds=1)
    prepared=cycle.owner.prepare_inputs(frozen)
    assert prepared['weather']['detail']['solarSource']['status']=='UNAVAILABLE'
    assert prepared['weather']['production']['selected_row_count']>0


@pytest.mark.parametrize('damage',['raw','availability','late_cutoff','expired','missing','extra','null'])
def test_reidentified_capsule_cannot_forge_original_astro(cycle,damage):
    from astro_serving_fixtures import astro_source
    body=cycle.owner.capture_inputs(**cycle.arguments,astro_source=astro_source(NOW)).to_dict()
    if damage=='raw':body['astro_source']['raw']+=' '
    elif damage=='availability':body['astro_source']['available_at']=(NOW-timedelta(minutes=9)).isoformat()
    elif damage=='late_cutoff':body['astro_source']['available_at']=(NOW-timedelta(seconds=29)).isoformat()
    elif damage=='expired':body['astro_source']['raw']=astro_source(NOW,'expired')['raw']
    elif damage=='missing':body.pop('astro_source')
    elif damage=='extra':body['astro_source']['latest']=True
    elif damage=='null':body['astro_source']=None
    body['inputs_id']=identity({k:v for k,v in body.items() if k!='inputs_id'})
    with pytest.raises(ValueError):FrozenWeatherInputs(canonical(body))


def test_one_capture_cannot_add_remove_or_replace_original_astro(cycle):
    from astro_serving_fixtures import astro_source
    source=astro_source(NOW)
    frozen=cycle.owner.capture_inputs(**cycle.arguments,astro_source=source)
    assert cycle.owner.capture_inputs(**cycle.arguments,astro_source=source).content==frozen.content
    for replacement in (None,source|dict(available_at=source['available_at']+timedelta(seconds=1))):
        with pytest.raises(ValueError,match='one original'):
            cycle.owner.capture_inputs(**cycle.arguments,astro_source=replacement)


def test_original_astro_only_changes_daylight_metadata_not_forecast_numbers(cycle):
    from copy import deepcopy
    from astro_serving_fixtures import astro_source
    baseline=cycle.owner
    treatment=object.__new__(CycleWeather)
    treatment.owner=type(baseline.owner)()
    treatment.archive=baseline.archive
    treatment.files=dict(baseline.files)
    treatment.gates=dict(baseline.gates)
    treatment.config=deepcopy(baseline.config)
    treatment.clock=baseline.clock
    treatment.guard=baseline.guard
    treatment.product=None
    plain=baseline.capture_inputs(**cycle.arguments)
    daylight=treatment.capture_inputs(**cycle.arguments,astro_source=astro_source(NOW))
    assert plain.to_dict()['schema']=='earthship-frozen-cycle-weather-inputs/v1'
    assert daylight.to_dict()['schema']=='earthship-frozen-cycle-weather-inputs/v2'
    cycle.now[0]=NOW+timedelta(seconds=1)
    a=baseline.prepare_inputs(plain)
    b=treatment.prepare_inputs(daylight)
    # Only provider/issue identities change when the original daylight context
    # becomes part of input custody; retain every numerical row and model field.
    identifiers={'provider_snapshot_sha256','issue_sha256'}
    assert a['production']['provider_snapshot_sha256']!=b['production']['provider_snapshot_sha256']
    assert {k:v for k,v in a['production'].items() if k not in identifiers}=={k:v for k,v in b['production'].items() if k not in identifiers}
    assert len(a['weather']['detail']['days'])==len(b['weather']['detail']['days'])
    solar={row['day']:row for row in daylight.to_dict()['provider']['solar_context']['days']}
    for old,new in zip(a['weather']['detail']['days'],b['weather']['detail']['days']):
        assert old['date']==new['date']
        assert old['summary']['daylightSeconds'] is None
        assert new['summary']['daylightSeconds']==solar[new['date']]['daylightSeconds']
        assert {k:v for k,v in old['summary'].items() if k!='daylightSeconds'}=={k:v for k,v in new['summary'].items() if k!='daylightSeconds'}
        assert len(old['hours'])==len(new['hours'])
        for x,y in zip(old['hours'],new['hours']):
            assert x['isDay'] is None and type(y['isDay']) is bool
            assert {k:v for k,v in x.items() if k!='isDay'}=={k:v for k,v in y.items() if k!='isDay'}
    for key in ['origin','computed_at','available_at','valid_until','input_snapshot_id']:
        assert a['weather'][key]==b['weather'][key]


@pytest.fixture
def cycle(serving):
    archive=serving['read_source'].__self__
    source=archive.read(serving['provider'].to_dict()['source']['snapshot_sha256'])
    archive.store_snapshot(original(hours=360))
    native=make_native_forecast(source,origin=NOW,available_by=NOW-timedelta(seconds=30),horizon_hours=24,site=SITE)
    context=temperature_context(receipt(NOW-timedelta(seconds=5)),sampled_at=NOW-timedelta(seconds=5),
        acquired_at=NOW-timedelta(seconds=4),sensor_epoch=EPOCH)
    now=[NOW-timedelta(seconds=1)];calls=[];fault=[False]
    def guard():
        if fault[0]:raise ValueError('original source changed')
    class Owner:
        site=SITE
        profile_sha256='e'*64
        models=serving['models']
        def verify(self,product=None):guard()
        def capture_contexts(self,**kwargs):raise AssertionError('sensor recollection forbidden')
        def prepare(self,decision,provider,*,origin_contexts,source_reader):
            calls.append('inference')
            assert decision==NOW
            return prepare_production_forecast(**(serving|dict(provider=provider,read_source=source_reader,
                contexts=dict(origin_contexts,wind=wind_context(decision=decision)),guard=guard)))
    owner=object.__new__(CycleWeather)
    owner.owner=Owner();owner.archive=archive;owner.files={};owner.gates={};owner.product=None
    from weather_learning.production_worker import runtime_manifest
    owner.config={'runtime_manifest':runtime_manifest()}
    owner.clock=lambda:now[0];owner.guard=guard
    arguments=dict(native_forecast=native,origin_contexts={'temperature':context},
        inputs_available_by=(NOW-timedelta(seconds=4)).isoformat(),input_snapshot_id='a'*64,source_receipt_sha256='b'*64)
    return SimpleNamespace(owner=owner,archive=archive,arguments=arguments,now=now,calls=calls,fault=fault)


def test_capture_has_no_inference_and_later_weather_needs_no_thermal_or_archive(cycle,monkeypatch):
    frozen=cycle.owner.capture_inputs(**cycle.arguments)
    assert cycle.calls==[]
    assert len(frozen.to_dict()['source_originals'])==2
    def forbidden(*args,**kwargs):raise AssertionError('archive selection or source read after issue')
    monkeypatch.setattr(cycle.archive,'eligible_snapshot',forbidden)
    monkeypatch.setattr(cycle.archive,'read',forbidden)
    cycle.now[0]=NOW+timedelta(seconds=1)
    prepared=cycle.owner.prepare_inputs(frozen)
    assert cycle.calls==['inference']
    assert prepared['weather']['origin']==NOW.isoformat()
    assert prepared['weather']['computed_at']==cycle.now[0].isoformat()
    assert prepared['weather']['input_snapshot_id']=='a'*64
    assert prepared['source_receipt_sha256']=='b'*64
    assert prepared['weather']['production']['selected_row_count']>0
    assert any(r['kind']=='temperature' and r['prediction'] is not None for r in prepared['production']['rows'])
    assert prepared['weather']['detail']['version']==3
    assert prepared['automatic_actuation'] is False
    assert cycle.owner.capture_inputs(**cycle.arguments).content==frozen.content
    assert cycle.owner.prepare_inputs(frozen)==prepared and cycle.calls==['inference']
    prepared['weather']['detail']['days'].clear()
    assert cycle.owner.prepare_inputs(frozen)['weather']['detail']['days']


def test_missing_temperature_retains_independent_wind_and_explicit_raw_temperature(cycle):
    frozen=cycle.owner.capture_inputs(**(cycle.arguments|dict(origin_contexts={})))
    cycle.now[0]=NOW+timedelta(seconds=1)
    prepared=cycle.owner.prepare_inputs(frozen)
    rows=prepared['production']['rows']
    assert all(r['prediction'] is None and r['reason']=='origin_measurement_context_unavailable' for r in rows if r['kind']=='temperature')
    assert any(r['prediction'] is not None for r in rows if r['kind']=='wind')


@pytest.mark.parametrize('damage',['provider_value','source_value','extra_field','future_cutoff','future_capture','future_context','missing_source'])
def test_reidentified_frozen_inputs_cannot_hide_source_clock_or_projection_damage(cycle,damage):
    value=cycle.owner.capture_inputs(**cycle.arguments).to_dict()
    if damage=='provider_value':
        value['provider']['near_term']['hours'][0]['cloud_pct']=99
        near=value['provider']['near_term'];near['provider_snapshot_sha256']=identity({k:v for k,v in near.items() if k!='provider_snapshot_sha256'})
        value['provider']['provider_snapshot_sha256']=identity({k:v for k,v in value['provider'].items() if k!='provider_snapshot_sha256'})
    elif damage=='source_value':next(iter(value['source_originals'].values()))['points'][0]['value']+=1
    elif damage=='extra_field':value['thermal_plan']={}
    elif damage=='future_cutoff':value['inputs_available_by']=(NOW+timedelta(seconds=1)).isoformat()
    elif damage=='future_capture':value['captured_at']=(NOW+timedelta(seconds=1)).isoformat()
    elif damage=='future_context':value['inputs_available_by']=(NOW-timedelta(seconds=5)).isoformat()
    elif damage=='missing_source':value['source_originals'].pop(next(iter(value['source_originals'])))
    value['inputs_id']=identity({k:v for k,v in value.items() if k!='inputs_id'})
    with pytest.raises(ValueError):FrozenWeatherInputs(canonical(value))


@pytest.mark.parametrize('at',[NOW+timedelta(seconds=1),NOW+timedelta(seconds=85)])
def test_selection_cannot_start_after_issue(cycle,at):
    cycle.now[0]=at
    with pytest.raises(ValueError,match='after issue'):cycle.owner.capture_inputs(**cycle.arguments)
    assert cycle.calls==[]


@pytest.mark.parametrize('at',[NOW-timedelta(microseconds=1),NOW+timedelta(seconds=85)])
def test_preparation_respects_original_issue_opportunity(cycle,at):
    frozen=cycle.owner.capture_inputs(**cycle.arguments);cycle.now[0]=at
    with pytest.raises(ValueError,match='opportunity'):cycle.owner.prepare_inputs(frozen)
    assert cycle.calls==[]


def test_changed_selected_model_authority_cannot_replace_frozen_selection(cycle):
    frozen=cycle.owner.capture_inputs(**cycle.arguments);cycle.now[0]=NOW
    cycle.owner.owner.profile_sha256='f'*64
    with pytest.raises(ValueError,match='authority changed'):cycle.owner.prepare_inputs(frozen)
    assert cycle.calls==[]


def test_guard_refusal_aborts_and_cannot_be_cleared_in_the_same_owner(cycle):
    frozen=cycle.owner.capture_inputs(**cycle.arguments);cycle.now[0]=NOW
    cycle.fault[0]=True
    with pytest.raises(ValueError,match='source changed'):cycle.owner.prepare_inputs(frozen)
    assert cycle.calls==[]
    cycle.fault[0]=False
    with pytest.raises(ValueError,match='source changed'):cycle.owner.prepare_inputs(frozen)
    assert cycle.calls==[]


def test_cached_result_cannot_renew_opportunity(cycle):
    frozen=cycle.owner.capture_inputs(**cycle.arguments);cycle.now[0]=NOW
    prepared=cycle.owner.prepare_inputs(frozen)
    cycle.now[0]=NOW+timedelta(seconds=85)
    with pytest.raises(ValueError,match='opportunity'):cycle.owner.prepare_inputs(frozen)
    assert cycle.calls==['inference'] and prepared['weather']['computed_at']==NOW.isoformat()


def test_one_capture_cannot_be_rebound_to_new_snapshot_or_source_receipt(cycle):
    cycle.owner.capture_inputs(**cycle.arguments)
    for key in ('input_snapshot_id','source_receipt_sha256'):
        with pytest.raises(ValueError,match='one original'):cycle.owner.capture_inputs(**(cycle.arguments|{key:'c'*64}))


def test_registered_owner_uses_frozen_originals_and_preserves_admission_checks(cycle,serving,selected,monkeypatch):
    cycle.owner.owner=load(serving,selected)
    cycle.owner.owner.clock=cycle.owner.clock
    frozen=cycle.owner.capture_inputs(**cycle.arguments)
    def forbidden(*args,**kwargs):raise AssertionError('source acquisition after frozen selection')
    monkeypatch.setattr(cycle.archive,'eligible_snapshot',forbidden)
    monkeypatch.setattr(cycle.archive,'read',forbidden)
    cycle.now[0]=NOW+timedelta(seconds=1)
    prepared=cycle.owner.prepare_inputs(frozen)
    assert any(r['prediction'] is not None for r in prepared['production']['rows'])
    assert cycle.owner.owner.verify(cycle.owner.product)
    path,profile,state=selected
    path.write_bytes(path.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='profile'):cycle.owner.prepare_inputs(frozen)


@pytest.mark.parametrize('reason',['NO_ELIGIBLE_SOURCE','ARCHIVE_UNAVAILABLE','INVALID_SOURCE'])
def test_unavailable_extended_profile_keeps_near_original_and_reason(cycle,monkeypatch,reason):
    def unavailable(*args,**kwargs):
        if reason=='ARCHIVE_UNAVAILABLE':raise OSError('synthetic archive unavailable')
        if reason=='INVALID_SOURCE':raise ValueError('synthetic invalid archive source')
        return None
    monkeypatch.setattr(cycle.archive,'eligible_snapshot',unavailable)
    frozen=cycle.owner.capture_inputs(**cycle.arguments)
    assert frozen.to_dict()['provider']['extended_reason']==reason
    cycle.now[0]=NOW+timedelta(seconds=1)
    prepared=cycle.owner.prepare_inputs(frozen)
    assert prepared['weather']['detail']['profiles']['nearTerm']['status']=='AVAILABLE'
    assert prepared['weather']['detail']['profiles']['extended']['reason']==reason


@pytest.mark.parametrize('damage',['model_reference','authority_type','native_type','provider_type','source_type'])
def test_malformed_nested_capsules_refuse_with_contract_error(cycle,damage):
    value=cycle.owner.capture_inputs(**cycle.arguments).to_dict()
    if damage=='model_reference':value['authority']['models'][0]['admission_sha256']=True
    elif damage=='authority_type':value['authority']['runtime_manifest']=[]
    elif damage=='native_type':value['native_forecast']=None
    elif damage=='provider_type':value['provider']=None
    elif damage=='source_type':value['source_originals']=[]
    value['inputs_id']=identity({k:v for k,v in value.items() if k!='inputs_id'})
    with pytest.raises(ValueError):FrozenWeatherInputs(canonical(value))


@pytest.mark.parametrize('when',['before_capture','before_prepare'])
def test_runtime_change_cannot_be_frozen_as_the_selected_runtime(cycle,monkeypatch,when):
    import household.cycle_weather as module
    frozen=None if when=='before_capture' else cycle.owner.capture_inputs(**cycle.arguments)
    original=module.cycle_weather_runtime()
    changed=dict(original)
    pin=next(iter(cycle.owner.config['runtime_manifest']))
    changed[pin]='f'*64 if original[pin]!='f'*64 else 'e'*64
    monkeypatch.setattr(module,'cycle_weather_runtime',lambda:dict(changed))
    with pytest.raises(ValueError,match='runtime changed'):
        if when=='before_capture':cycle.owner.capture_inputs(**cycle.arguments)
        else:
            cycle.now[0]=NOW
            cycle.owner.prepare_inputs(frozen)
    assert cycle.calls==[]


def test_native_solar_component_parent_preserves_the_same_frozen_selection(cycle):
    from weather_learning.native_forecast import make_native_component_forecast
    native=cycle.arguments['native_forecast']
    source=cycle.archive.read(native['snapshot_sha256'])
    component=make_native_component_forecast(source,origin=NOW,available_by=NOW-timedelta(seconds=30),horizon_hours=24,site=SITE)
    frozen=cycle.owner.capture_inputs(**(cycle.arguments|dict(native_forecast=component)))
    cycle.now[0]=NOW+timedelta(seconds=1)
    prepared=cycle.owner.prepare_inputs(frozen)
    assert component['schema']=='earthship-weathernext-native-forecast/v2'
    assert prepared['weather']['native_forecast_id']==component['forecast_sha256']
    assert prepared['weather']['native_source_id']==native['snapshot_sha256']


def test_freeze_cannot_complete_after_issue_even_if_selection_started_before(cycle):
    moments=iter([NOW-timedelta(seconds=1),NOW-timedelta(seconds=1),NOW+timedelta(seconds=1)])
    cycle.owner.clock=lambda:next(moments)
    with pytest.raises(ValueError,match='completed after issue'):cycle.owner.capture_inputs(**cycle.arguments)
    assert getattr(cycle.owner,'_captured_inputs',None) is None and cycle.calls==[]


def test_original_provider_rederivation_reused_only_for_identical_scoped_bytes(cycle,monkeypatch):
    import household.cycle_weather as api
    from household.cycle_weather import retained_weather_projections
    frozen=cycle.owner.capture_inputs(**cycle.arguments);value=frozen.to_dict();calls=[]
    original=api._rederive_frozen_provider
    def observed(body):calls.append(True);return original(body)
    monkeypatch.setattr(api,'_rederive_frozen_provider',observed)
    with retained_weather_projections():
        first=api._frozen_provider(value).to_dict()
        changed=api._frozen_provider(value).to_dict();changed['hours'].clear()
        with retained_weather_projections():assert api._frozen_provider(value).to_dict()==first
        assert len(calls)==1
        damaged=frozen.to_dict();damaged['provider']['near_term']['hours'][0]['cloud_pct']=99
        near=damaged['provider']['near_term'];near['provider_snapshot_sha256']=identity({k:v for k,v in near.items() if k!='provider_snapshot_sha256'})
        damaged['provider']['provider_snapshot_sha256']=identity({k:v for k,v in damaged['provider'].items() if k!='provider_snapshot_sha256'})
        with pytest.raises(ValueError):api._frozen_provider(damaged)
    assert cycle.calls==[]
    api._frozen_provider(value)
    assert len(calls)==3
def test_three_origin_projection_slots_keep_byte_bound_and_scope_cleanup(monkeypatch):
    from household import cycle_weather as api
    monkeypatch.setattr(api,'FROZEN_MAX_BYTES',100)
    with pytest.raises(RuntimeError):
        with api.retained_weather_projections():
            for origin in range(3):
                for kind in ('provider','extended_context','thermal_forcing'):
                    api._remember_projection(kind,str(origin).encode(),b'{}')
            with api.retained_weather_projections():
                for origin in range(3):
                    for kind in ('provider','extended_context','thermal_forcing'):
                        assert api._read_projection(kind,str(origin).encode())==b'{}'
            api._remember_projection('provider',b'extra',b'{}')
            assert api._read_projection('provider',b'extra') is None
            raise RuntimeError('scope ends')
    assert api._ORIGINAL_PROJECTIONS.get() is None
    monkeypatch.setattr(api,'FROZEN_MAX_BYTES',18)
    with api.retained_weather_projections():
        api._remember_projection('provider',b'oversize',b'x'*19)
        assert api._read_projection('provider',b'oversize') is None
        api._remember_projection('provider',b'exact',b'x'*18)
        api._remember_projection('provider',b'extra',b'x')
        assert api._read_projection('provider',b'exact')==b'x'*18
        assert api._read_projection('provider',b'extra') is None


def test_restored_packet_has_one_complete_native_validation_per_distinct_weather_input(cycle,monkeypatch):
    """A selected provider must still reconstruct the source, including on cache misses."""
    from hashlib import sha256
    from astro_serving_fixtures import astro_source
    from household.cycle_weather import _frozen_provider,retained_weather_projections
    from weather_learning import native_forecast,selected_publication
    frozen=cycle.owner.capture_inputs(**cycle.arguments,astro_source=astro_source(NOW))
    body=frozen.to_dict()
    checks=[]
    original=native_forecast.validate_native_forecast
    def record(value):
        checks.append(sha256(canonical(value)).hexdigest())
        return original(value)
    monkeypatch.setattr(native_forecast,'validate_native_forecast',record)
    monkeypatch.setattr(selected_publication,'validate_native_forecast',record)
    with retained_weather_projections():
        restored=FrozenWeatherInputs(frozen.content)
        assert restored.to_dict()==body
        assert _frozen_provider(restored.to_dict()).to_dict()==body['provider']
        assert checks==[sha256(canonical(body['native_forecast'])).hexdigest()]
        # Even a newly sealed outer packet and row digest cannot substitute
        # synthetic temperatures for the immutable Google source.
        bad=frozen.to_dict()
        native=bad['native_forecast']
        native['rows'][0]['tempF']+=1
        native['rows_sha256']=identity(native['rows'])
        native['forecast_sha256']=identity({k:v for k,v in native.items() if k!='forecast_sha256'})
        bad['inputs_id']=identity({k:v for k,v in bad.items() if k!='inputs_id'})
        with pytest.raises(ValueError):
            FrozenWeatherInputs(canonical(bad))
        assert len(checks)==2 and checks[0]!=checks[1]
        assert FrozenWeatherInputs(frozen.content).to_dict()==body
        assert len(checks)==2
    assert FrozenWeatherInputs(frozen.content).to_dict()==body
    assert len(checks)==3 and checks[-1]==checks[0]
