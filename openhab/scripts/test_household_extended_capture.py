"""Extended calendar custody is a separate versioned preissue input."""
from copy import deepcopy
from pathlib import Path
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.source_handoff import FrozenForecastIntake
from household.source_handoff_worker import capture_forecast_inputs
from household.weather_originals import read_forecast_inputs
from test_household_forecast_intake import intake
from test_household_forecast_preparation import geometry
from test_household_forecast_preparation import energy_case,supported_inputs,consumer
from test_production_pv_runtime import owner_files


def captured(tmp_path,monkeypatch,*,missing=False,thermal=False):
    from test_component_pv_model import forecast,ORIGIN
    from weather_learning.native_forecast import make_native_component_forecast,_snapshot,_decode
    from weather_learning.config import Site
    old=forecast(hours=24)
    native=make_native_component_forecast(_snapshot(_decode(old['source_original'])),origin=ORIGIN,
        available_by=ORIGIN-timedelta(seconds=1),horizon_hours=24,site=Site(**old['site']))
    c=intake(tmp_path,monkeypatch,native=native)
    near=geometry(c);extended=None if missing else geometry(c,days=10)
    def forbidden(*a,**kw):pytest.fail('preissue geometry capture executed a forecast')
    monkeypatch.setattr('household_component_energy.project_independent_inputs',forbidden)
    frozen,reference,weather=capture_forecast_inputs(c.item,**(c.args|dict(calendar=near,extended_pv=True,
        extended_calendar=extended,thermal_capture=thermal)))
    return c,near,extended,frozen,reference


@pytest.mark.parametrize('thermal',[False,True])
def test_capture_keeps_near_inputs_and_ten_literal_calendar_originals(tmp_path,monkeypatch,thermal):
    c,near,extended,frozen,reference=captured(tmp_path,monkeypatch,thermal=thermal)
    body=frozen.to_dict()
    assert body['schema']=='earthship-frozen-forecast-intake/v3'
    assert body['geometry']['source']==near['source']
    assert body['extended_geometry']['source']==extended['source']
    assert body['thermal_retention'] is None
    for ref in extended['source']['packets']:
        assert body['extended_geometry']['originals'][ref['path']].encode()==Path(ref['path']).read_bytes()
    assert len(body['geometry']['source']['packets'])<=3
    assert len(body['extended_geometry']['source']['packets'])==10
    near_positions=frozen.positions();extended_positions=frozen.positions(extended=True)
    assert all(p in extended_positions for p in near_positions)
    assert read_forecast_inputs(c.store,reference).content==frozen.content
    assert not (c.store/'current.json').exists()
    # Retained originals, not latest paths, remain the replay authority.
    for ref in extended['source']['packets']:Path(ref['path']).unlink()
    assert frozen.positions(extended=True)==extended_positions


def test_missing_extended_calendar_preserves_near_term_inputs(tmp_path,monkeypatch):
    c,near,extended,frozen,reference=captured(tmp_path,monkeypatch,missing=True)
    assert frozen.to_dict()['extended_geometry'] is None
    assert frozen.positions() and frozen.positions(extended=True) is None
    assert read_forecast_inputs(c.store,reference).content==frozen.content


@pytest.mark.parametrize('damage',['bytes','foreign_owner','future','short','reordered','duplicate','unknown_field','runtime','overlap'])
def test_changed_extended_originals_refused_after_consistent_rehash(tmp_path,monkeypatch,damage):
    c,near,extended,frozen,reference=captured(tmp_path,monkeypatch)
    value=frozen.to_dict();g=value['extended_geometry'];source=g['source']
    if damage=='bytes':g['originals'][source['packets'][0]['path']]+='\n'
    elif damage=='foreign_owner':source['selection']['deployment_sha256']='f'*64
    elif damage=='future':source['requested_at']=(c.origin.replace(year=c.origin.year+1)).isoformat()
    elif damage=='short':
        removed=source['packets'].pop();g['originals'].pop(removed['path'])
    elif damage=='reordered':source['packets'].reverse()
    elif damage=='duplicate':source['packets'][1]=deepcopy(source['packets'][0])
    elif damage=='runtime':source['runtime_sha256']='f'*64
    elif damage=='overlap':
        from hashlib import sha256
        ref=source['packets'][0];g['originals'][ref['path']]+='\n'
        ref['original_file_sha256']=sha256(g['originals'][ref['path']].encode()).hexdigest()
    else:g['unexpected']=True
    source['source_id']=identity({k:v for k,v in source.items() if k!='source_id'})
    value['inputs_id']=identity({k:v for k,v in value.items() if k!='inputs_id'})
    with pytest.raises(ValueError):FrozenForecastIntake(canonical(value))


def test_extended_capture_requires_explicit_boolean(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match='explicit extended'):
        capture_forecast_inputs(c.item,**(c.args|dict(extended_pv='yes')))


def test_disappearing_extended_file_does_not_discard_near_inputs(tmp_path,monkeypatch):
    from test_component_pv_model import forecast,ORIGIN
    from weather_learning.native_forecast import make_native_component_forecast,_snapshot,_decode
    from weather_learning.config import Site
    old=forecast(hours=24)
    native=make_native_component_forecast(_snapshot(_decode(old['source_original'])),origin=ORIGIN,
        available_by=ORIGIN-timedelta(seconds=1),horizon_hours=24,site=Site(**old['site']))
    c=intake(tmp_path,monkeypatch,native=native);near=geometry(c);extended=geometry(c,days=10)
    Path(extended['source']['packets'][-1]['path']).unlink()
    frozen,reference,_=capture_forecast_inputs(c.item,**(c.args|dict(calendar=near,extended_pv=True,extended_calendar=extended)))
    assert frozen.to_dict()['extended_geometry'] is None and frozen.positions()
    assert read_forecast_inputs(c.store,reference).content==frozen.content


def test_extended_originals_preserve_actual_near_term_kernels_and_archive_edges(energy_case,monkeypatch):
    from household.source_handoff_worker import ForecastIntakePreparation
    from household.forecast_graph import ForecastOpportunity
    from household.forecast_originals import read_original,replay_original
    from household.state_publication import read_current
    from household.state_archive_catalog import capture as catalog
    case=energy_case;c=case.c
    old,_,_=case.capture(c.item)
    near=dict(source=old.to_dict()['geometry']['source']);extended=geometry(c,days=10)
    session=ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None),clock_now=c.args['clock_now'])
    originals=[]
    def capture(item):
        value=capture_forecast_inputs(item,**(c.args|dict(component_owner=case.owner,calendar=near,
            extended_pv=True,extended_calendar=extended)))
        originals.append(value);session.adopt(value,component_owner=case.owner,weather_owner=None)
        return value
    result=consumer(c,session,capture,monkeypatch,publish_forecast=True)
    assert result['independent_forecast_preparation']['forecast_published'] is True
    state=read_current(c.store);original=read_original(c.store,state['forecast'])
    from household.state_cycle import THERMAL_FORCING_PROJECTION
    assert original['schema']=='earthship-independent-forecast-preparation/v4'
    assert original['projection_contract']==THERMAL_FORCING_PROJECTION
    assert original['extended_pv_status']==dict(available=False,reason='selected_independent_extended_pv_unavailable')
    diagnostic=result['independent_forecast_preparation']['extended_pv_failure']
    assert diagnostic['phase']=='extended_pv_preparation'
    assert diagnostic['code']=='extended_pv_support_unavailable'
    assert 1<=len(diagnostic['frames'])<=4
    assert diagnostic['frames'][-1]['module']=='source_handoff_worker.py'
    assert 'extended_pv_failure' not in original and 'extended_pv_failure' not in state['forecast']['component_status']
    assert originals[0][0].to_dict()['schema']=='earthship-frozen-forecast-intake/v3'
    assert all(state['forecast']['component_status'][key]['available'] for key in ('pv','load','storage'))
    assert replay_original(original,originals[0][0],store=c.store)['numerical_values_identical']
    assert catalog(c.store)['internal_paths_closed']


def test_literal_geometry_validation_reused_only_inside_original_scope(tmp_path,monkeypatch):
    from household.source_handoff import retained_geometry_reads
    from household import extended_pv
    c,near,extended,frozen,reference=captured(tmp_path,monkeypatch)
    original=extended_pv._calendar_positions;calls=[]
    def observe(*args,**kwargs):
        calls.append(True);return original(*args,**kwargs)
    monkeypatch.setattr(extended_pv,'_calendar_positions',observe)
    with retained_geometry_reads():
        frozen.positions();points=frozen.positions(extended=True);first=points[0]['at']
        points[0]['at']='caller mutation'
        with retained_geometry_reads():
            assert frozen.positions(extended=True)[0]['at']==first
            frozen.positions()
        assert len(calls)==2
    frozen.positions(extended=True)
    assert len(calls)==3
    with pytest.raises(RuntimeError):
        with retained_geometry_reads():
            frozen.positions(extended=True)
            raise RuntimeError('end original scope')
    with retained_geometry_reads():frozen.positions(extended=True)
    assert len(calls)==5


def test_warm_geometry_validation_refuses_rehashed_foreign_runtime(tmp_path,monkeypatch):
    from household.source_handoff import retained_geometry_reads
    c,near,extended,frozen,reference=captured(tmp_path,monkeypatch)
    with retained_geometry_reads():
        assert frozen.positions(extended=True)
        value=frozen.to_dict();source=value['extended_geometry']['source']
        source['runtime_sha256']='f'*64
        source['source_id']=identity({k:v for k,v in source.items() if k!='source_id'})
        value['inputs_id']=identity({k:v for k,v in value.items() if k!='inputs_id'})
        with pytest.raises(ValueError):FrozenForecastIntake(canonical(value))


def test_geometry_reuse_keeps_actual_retained_blob_custody_checks(tmp_path,monkeypatch):
    from household.weather_originals import retained_input_reads
    c,near,extended,frozen,reference=captured(tmp_path,monkeypatch)
    with retained_input_reads():
        again=read_forecast_inputs(c.store,reference)
        assert again.positions(extended=True)
        path=c.store/'weather-blobs'/(reference['blob_sha256']+'.json')
        path.write_bytes(path.read_bytes()+b' ')
        with pytest.raises(ValueError):read_forecast_inputs(c.store,reference)
