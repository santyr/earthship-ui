"""Common preissue orchestration; synthetic native admission and source clocks."""
from copy import deepcopy
from datetime import timedelta

import pytest

from test_household_thermal_inputs import source_context,originals
from test_household_forecast_intake import intake
from test_native_thermal_forecast import ISSUE
from household.codec import loads,canonical
from household.source_handoff_worker import capture_forecast_inputs,collect_common_sources
from household.weather_originals import read_forecast_inputs,read_thermal_inputs


def capture_case(c,monkeypatch):
    model,inputs,geometry,root=c
    selected=loads(model._selection._encoded)
    common=intake(root/'common',monkeypatch,native=inputs['forecast'],
        producer={key:selected[key] for key in ('stage','deployment_sha256')})
    common.now[0]=ISSUE
    source=dict(model=model,inputs=inputs,geometry=geometry,inputs_available_by=ISSUE,
        source_profile='compressed-v2',monitoring_report=None,weather_conditioning=None)
    return common,source


@pytest.mark.parametrize('profile',['compressed-v2','segmented-v1'])
def test_capture_binds_and_retains_raw_thermal_before_any_forecast(source_context,monkeypatch,profile):
    c=source_context
    if profile=='segmented-v1':
        from test_native_temperature_segmented_integration import retained_inputs
        retained_inputs(c[3]/'segmented',c[1],monkeypatch)
    common,source=capture_case(c,monkeypatch);source['source_profile']=profile
    import native_thermal_forecast as native
    def forbidden(*a,**kw):pytest.fail('preissue intake executed a numerical forecast')
    monkeypatch.setattr(native,'_numeric',forbidden)
    monkeypatch.setattr(native,'build_serving_capture',forbidden)
    frozen,ref,weather=capture_forecast_inputs(common.item,**common.args,thermal_sources=source)
    body=frozen.to_dict()
    assert body['schema']=='earthship-frozen-forecast-intake/v2'
    assert read_forecast_inputs(common.store,ref).content==frozen.content
    thermal=read_thermal_inputs(common.store,body['thermal_retention'])
    data=thermal.to_dict()
    assert data['input_snapshot_id']==body['input_snapshot']['snapshot_id']
    assert data['source_receipt_sha256']==common.document['sources']['power_receipt']['receipt_sha256']
    assert data['inputs']['forecast']==body['native_forecast']
    assert frozen.validate_thermal(thermal,weather)
    assert len(thermal.source_buffers)==(4 if profile=='segmented-v1' else 3)


@pytest.mark.parametrize('damage',['fields','forcing','model','late'])
def test_failed_raw_thermal_capture_exposes_no_forecast_intake(source_context,monkeypatch,damage):
    c=source_context;common,source=capture_case(c,monkeypatch)
    if damage=='fields':source.pop('monitoring_report')
    elif damage=='forcing':
        from google_weather_fixtures import forecast
        source['inputs']=dict(source['inputs'],forecast=forecast(ISSUE,temperature_f=64.))
    elif damage=='model':source['model']=object()
    else:source['inputs_available_by']=ISSUE+timedelta(seconds=1)
    with pytest.raises((ValueError,TypeError)):
        capture_forecast_inputs(common.item,**common.args,thermal_sources=source)
    assert not list((common.store/'weather-blobs').glob('*.json'))
    assert not (common.store/'current.json').exists()


def test_common_raw_collection_calls_native_once_inside_original_lease(tmp_path,monkeypatch):
    from test_household_shared_thermal_collection import backend_fixture
    adapter,backend,requests,_=backend_fixture(tmp_path,monkeypatch)
    checks=[]
    def collector(*,issue,remaining,guard,native_reader):
        assert 0<remaining()<=6;guard()
        points={role:native_reader(**request) for role,request in requests.items()}
        return dict(synthetic=True,points=points)
    sources,inputs=collect_common_sources(collector=collector,native_backend=backend,
        issue=adapter.issue,remaining=lambda:6.,guard=lambda:checks.append(1))
    assert backend.calls==1 and checks
    assert set(sources['points'])=={'air','mass','outdoor'}
    assert inputs['current']['mass']['value']==99
    assert backend.budget.remaining()<=6


def test_common_raw_collection_refuses_expired_outer_lease_before_query(tmp_path,monkeypatch):
    from test_household_shared_thermal_collection import backend_fixture
    adapter,backend,_,_=backend_fixture(tmp_path,monkeypatch)
    def collector(**kw):pytest.fail('expired outer lease still invoked collector')
    with pytest.raises(ValueError):
        collect_common_sources(collector=collector,native_backend=backend,issue=adapter.issue,
            remaining=lambda:0.,guard=lambda:None)
    assert backend.calls==0


@pytest.mark.parametrize('early_owners',[False,True])
@pytest.mark.parametrize('collection',['thermal','retained_thermal','retained_without_geometry'])
def test_selected_intake_reuses_collected_forcing_without_an_archive_selection(source_context,monkeypatch,early_owners,collection):
    from household.source_handoff_worker import capture_selected_inputs,select_capture_inputs
    import household.source_handoff_worker as api
    from weather_learning.config import Site
    import weather_learning.native_backend as backend
    import weather_learning.native_forecast as forecasts
    c=source_context;common,source=capture_case(c,monkeypatch)
    retained=None
    if collection!='thermal':
        from test_household_shared_thermal_collection import backend_fixture
        from household.source_handoff_worker import collect_common_thermal
        cutoff=ISSUE-timedelta(seconds=1)
        root=c[3]/'common-query';root.mkdir(mode=0o700)
        _,raw_backend,_,query=backend_fixture(root,monkeypatch,at=cutoff)
        def collect(**kw):
            assert kw==dict(issue=ISSUE,known_at=cutoff)
            raw_backend.calls+=1;raw_backend.budget.remaining()
            return dict(source['inputs'],native_source_paths={role:str(query) for role in ('air','mass','outdoor')})
        raw_backend.collect=collect
        retained=collect_common_thermal(native_backend=raw_backend,issue=ISSUE,known_at=cutoff,remaining=lambda:8.,guard=lambda:None)
        raw_backend.budget.deadline=raw_backend.budget.clock()-1
        if collection=='retained_thermal':
            # The real admitted thermal fixture retains its own source grid;
            # only the forcing must be exactly the same common original.
            assert retained.inputs(guard=lambda:None)['forecast']==source['inputs']['forecast']
    monkeypatch.setattr(backend,'native_source',lambda value:(c[3]/'archive',Site(**c[1]['forecast']['site'])))
    def duplicate(*a,**kw):pytest.fail('selected common intake selected a second native forcing')
    monkeypatch.setattr(forecasts,'load_native_forecast',duplicate)
    owners=None
    if early_owners:
        owners=select_capture_inputs(selected=common.document['producer'],origin=ISSUE,
            profile_path=c[3]/'missing-profile.json',profile_sha256='a'*64,weather_config=None,
            clock_now=common.args['clock_now'],guard=lambda:None)
        monkeypatch.setattr(api,'select_capture_inputs',duplicate)
        monkeypatch.setattr(backend,'native_source',duplicate)
    selections={}
    frozen,ref,weather=capture_selected_inputs(common.item,selected=common.document['producer'],
        profile_path=c[3]/'missing-profile.json',profile_sha256='a'*64,weather_config=None,
        producer_revision=common.args['producer_revision'],store=common.store,maximum_store_bytes=16*1024**2,
        clock_now=common.args['clock_now'],guard=lambda:None,selection_context=selections,
        thermal_sources=None if collection=='retained_without_geometry' else source,preselected=owners,retained_thermal=retained)
    assert frozen.to_dict()['native_forecast']==c[1]['forecast']
    assert frozen.to_dict()['schema']=='earthship-frozen-forecast-intake/v2'
    assert (frozen.to_dict()['thermal_retention'] is not None)==(collection!='retained_without_geometry')
    if retained is not None:assert raw_backend.calls==1
    assert selections['weather_owner'] is None and selections['component_owner'] is None
    assert selections['verify_bindings']() is None
    assert read_forecast_inputs(common.store,ref).content==frozen.content


def test_common_raw_collection_alarm_cannot_be_swallowed_or_renewed(tmp_path,monkeypatch):
    import signal,time
    from household_cycle_deadline import ObservationDeadline
    from test_household_shared_thermal_collection import backend_fixture
    adapter,backend,_,_=backend_fixture(tmp_path,monkeypatch)
    previous=signal.getsignal(signal.SIGALRM)
    def collector(**kw):
        try:time.sleep(.2)
        except Exception:pytest.fail('outer observation deadline became swallowable')
    with pytest.raises(ObservationDeadline):
        collect_common_sources(collector=collector,native_backend=backend,issue=adapter.issue,
            remaining=lambda:.04,guard=lambda:None)
    assert backend.calls==0 and signal.getsignal(signal.SIGALRM)==previous
    assert signal.getitimer(signal.ITIMER_REAL)==(0.,0.)


@pytest.mark.parametrize('remaining',[0.,-1.,float('nan'),float('inf')])
def test_numeric_thermal_source_budget_is_not_an_admission_boolean(source_context,remaining):
    from test_household_thermal_inputs import freeze
    with pytest.raises(ValueError,match='budget unavailable'):
        freeze(source_context,guard=lambda:remaining)
