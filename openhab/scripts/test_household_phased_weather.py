"""Staged calls to real selected weather kernels; source/admission fixtures synthetic."""
from datetime import timedelta
from types import SimpleNamespace
from dataclasses import asdict
import pytest
from test_production_forecast import serving,original,NOW
from test_production_selection import selected,load_shared
from learning_fixtures import SITE,EPOCH,receipt
from weather_learning.native_forecast import make_native_forecast
from weather_learning.probabilistic_issue import temperature_context
from household.cycle_weather import CycleWeather,_frozen_provider,_restore_origin_contexts
from household.codec import canonical


@pytest.fixture(params=['different_sources','same_source'])
def case(serving,selected,request):
    archive=serving['read_source'].__self__
    source=archive.read(serving['provider'].to_dict()['source']['snapshot_sha256'])
    pin=archive.store_snapshot(original(hours=360))
    if request.param=='same_source':source=archive.read(pin)
    native=make_native_forecast(source,origin=NOW,available_by=NOW-timedelta(seconds=30),horizon_hours=24,site=SITE)
    context=temperature_context(receipt(NOW-timedelta(seconds=5)),sampled_at=NOW-timedelta(seconds=5),
        acquired_at=NOW-timedelta(seconds=4),sensor_epoch=EPOCH)
    now=[NOW-timedelta(seconds=1)];fault=[False]
    def guard():
        if fault[0]:raise ValueError('common original guard refused')
    runtime=load_shared(serving,selected);runtime.clock=lambda:now[0];runtime.guard=guard
    cycle=object.__new__(CycleWeather);cycle.owner=runtime;cycle.archive=archive
    cycle.files={};cycle.gates={};cycle.product=None;cycle.clock=lambda:now[0];cycle.guard=guard
    from weather_learning.production_worker import runtime_manifest
    cycle.config={'runtime_manifest':runtime_manifest()}
    frozen=cycle.capture_inputs(native_forecast=native,origin_contexts={'temperature':context},
        inputs_available_by=(NOW-timedelta(seconds=4)).isoformat(),input_snapshot_id='a'*64,source_receipt_sha256='b'*64)
    now[0]=NOW+timedelta(seconds=1)
    return SimpleNamespace(cycle=cycle,frozen=frozen,now=now,fault=fault,serving=serving,selected=selected)


def original_full(c):
    v=c.frozen.to_dict();owner=load_shared(c.serving,c.selected)
    return owner.prepare(NOW,_frozen_provider(v),origin_contexts=_restore_origin_contexts(v['origin_contexts']),
        source_reader=lambda pin:v['source_originals'][pin]).to_dict()


def test_near_first_then_full_is_exact_original_without_repeated_point_predictions(case,monkeypatch):
    c=case;baseline=original_full(c)
    import weather_learning.production_forecast as core
    calls=[];predict=core.predict_production
    def point(bundle,admission,frame,**kw):
        calls.append((bundle.to_dict()['bundle_sha256'],admission['admission_sha256'],canonical(asdict(frame))))
        return predict(bundle,admission,frame,**kw)
    monkeypatch.setattr(core,'predict_production',point)
    def forbidden(*a,**kw):pytest.fail('staged weather reselected or acquired an archive')
    monkeypatch.setattr(c.cycle.archive,'read',forbidden);monkeypatch.setattr(c.cycle.archive,'eligible_snapshot',forbidden)
    prefix=c.cycle.prepare_near_term_inputs(c.frozen)
    assert prefix['issued'] is False and prefix['automatic_actuation'] is False
    assert prefix['computed_at']==c.now[0].isoformat() and prefix['inputs_id']==c.frozen.to_dict()['inputs_id']
    first=list(calls);assert first and len(first)==len(set(first))
    assert c.cycle.prepare_near_term_inputs(c.frozen)==prefix and calls==first
    completed=c.cycle.prepare_inputs(c.frozen)
    assert completed['production']==baseline
    assert len(calls)==len(set(calls))
    done=list(calls);assert c.cycle.prepare_inputs(c.frozen)==completed and calls==done
    assert c.cycle.prepare_near_term_inputs(c.frozen)==prefix and calls==done
    expected=[r for r in baseline['rows'] if r['kind']=='temperature' and r['profile']=='nearTerm']
    assert [p['at'] for p in prefix['points']]==[r['at'] for r in expected]
    assert [p['value_f'] for p in prefix['points']]==[r['raw_presentation_value'] if r['prediction'] is None else r['prediction']['point_estimate']*9/5+32 for r in expected]


def test_default_unstaged_preparation_keeps_original_product_and_prefix_does_not_reinfer(case,monkeypatch):
    c=case;baseline=original_full(c)
    assert c.cycle.prepare_inputs(c.frozen)['production']==baseline
    def forbidden(*a,**kw):pytest.fail('prefix after completed weather reinferred')
    monkeypatch.setattr('weather_learning.production_forecast.predict_production',forbidden)
    assert c.cycle.prepare_near_term_inputs(c.frozen)['points']
    assert c.cycle.prepare_inputs(c.frozen)['production']==baseline


@pytest.mark.parametrize('case',['different_sources'],indirect=True)
def test_phased_preparation_preserves_original_astro_without_reacquisition(case,monkeypatch):
    from astro_serving_fixtures import astro_source
    c=case;body=c.frozen.to_dict();c.now[0]=NOW-timedelta(seconds=1)
    cycle=object.__new__(CycleWeather);cycle.__dict__=dict(c.cycle.__dict__)
    cycle.__dict__.pop('_captured_inputs',None)
    cycle.owner=load_shared(c.serving,c.selected);cycle.owner.clock=cycle.clock
    source=astro_source(NOW)
    frozen=cycle.capture_inputs(native_forecast=body['native_forecast'],
        origin_contexts=_restore_origin_contexts(body['origin_contexts']),inputs_available_by=body['inputs_available_by'],
        input_snapshot_id=body['input_snapshot_id'],source_receipt_sha256=body['source_receipt_sha256'],astro_source=source)
    def forbidden(*a,**kw):pytest.fail('phased preparation reacquired a weather source')
    monkeypatch.setattr(cycle.archive,'read',forbidden);monkeypatch.setattr(cycle.archive,'eligible_snapshot',forbidden)
    c.now[0]=NOW+timedelta(seconds=1)
    prefix=cycle.prepare_near_term_inputs(frozen)
    prepared=cycle.prepare_inputs(frozen)
    assert prefix['inputs_id']==frozen.to_dict()['inputs_id']
    detail=prepared['weather']['detail']
    assert detail['solarSource']['status']=='AVAILABLE'
    assert detail['solarSource']['availableAt']==source['available_at'].isoformat()
    assert all(type(row['isDay']) is bool for day in detail['days'] for row in day['hours'])
    assert cycle.prepare_inputs(frozen)==prepared


def test_changed_original_after_prefix_cannot_prepare_remainder(case):
    c=case;c.cycle.prepare_near_term_inputs(c.frozen)
    path=next(iter(c.cycle.owner._files));path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError):c.cycle.prepare_inputs(c.frozen)


def test_started_prefix_failure_is_terminal_without_retry(case,monkeypatch):
    c=case;calls=[]
    import household.weather_selection as source
    error=ArithmeticError('synthetic original weather numerical failure')
    def failed(**kw):calls.append(1);raise error
    monkeypatch.setattr(source,'prepare_production_forecast',failed)
    with pytest.raises(ArithmeticError) as caught:c.cycle.prepare_near_term_inputs(c.frozen)
    assert caught.value is error
    with pytest.raises(ArithmeticError):c.cycle.prepare_inputs(c.frozen)
    assert calls==[1]


def test_missing_temperature_context_keeps_declared_raw_points_and_wind(case):
    c=case;v=c.frozen.to_dict();c.now[0]=NOW-timedelta(seconds=1)
    fresh=object.__new__(CycleWeather);fresh.__dict__=dict(c.cycle.__dict__)
    fresh.__dict__.pop('_captured_inputs',None)
    fresh.owner=load_shared(c.serving,c.selected);fresh.owner.clock=fresh.clock
    frozen=fresh.capture_inputs(native_forecast=v['native_forecast'],origin_contexts={},inputs_available_by=v['inputs_available_by'],
        input_snapshot_id=v['input_snapshot_id'],source_receipt_sha256=v['source_receipt_sha256'])
    c.now[0]=NOW+timedelta(seconds=1)
    prefix=fresh.prepare_near_term_inputs(frozen)
    assert prefix['points'] and all(p['model_sha256'] is None and p['reason']=='origin_measurement_context_unavailable' for p in prefix['points'])
    completed=fresh.prepare_inputs(frozen)
    assert any(r['prediction'] is not None for r in completed['production']['rows'] if r['kind']=='wind')
    alternate=type(c)(**(c.__dict__|dict(cycle=fresh,frozen=frozen)))
    assert completed['production']==original_full(alternate)


@pytest.mark.parametrize('offset',[-1,85])
def test_prefix_does_not_execute_before_issue_or_after_original_opportunity(case,monkeypatch,offset):
    c=case;c.now[0]=NOW+timedelta(seconds=offset)
    monkeypatch.setattr('weather_learning.production_forecast.predict_production',lambda *a,**kw:pytest.fail('prediction outside original issue opportunity'))
    with pytest.raises(ValueError,match='opportunity'):c.cycle.prepare_near_term_inputs(c.frozen)


def test_weather_point_keys_keep_both_dst_hours_and_share_equal_utc_instants():
    from household.phased_weather import _key
    hour=dict(temp_f=50.,wind_mph=5.)
    first=_key('a'*64,dict(hour,at='2026-11-01T01:00:00-06:00'))
    second=_key('a'*64,dict(hour,at='2026-11-01T01:00:00-07:00'))
    assert first!=second
    assert first==_key('a'*64,dict(hour,at='2026-11-01T07:00:00Z'))
