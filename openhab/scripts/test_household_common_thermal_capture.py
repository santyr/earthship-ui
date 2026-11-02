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
