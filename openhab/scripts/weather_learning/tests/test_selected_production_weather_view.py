"""Existing fitted weather survives shared projection without refitting."""
from copy import deepcopy
from datetime import timedelta
import pytest
from test_production_forecast import serving,prepare,original,NOW
from learning_fixtures import SITE
from weather_learning.native_forecast import make_native_forecast
from weather_learning.selected_publication import load_selected_publication_forecast
from weather_learning.production_forecast import production_payloads
from household.weather_view import build_weather_view,validate_weather_view
from household.forecast_contracts import seal_bundle
from household.codec import identity,canonical


@pytest.fixture
def selected(serving):
    archive=serving['read_source'].__self__
    source=archive.read(serving['provider'].to_dict()['source']['snapshot_sha256'])
    archive.store_snapshot(original(hours=360))
    native=make_native_forecast(source,origin=NOW,available_by=NOW-timedelta(seconds=30),horizon_hours=24,site=SITE)
    provider=load_selected_publication_forecast(archive,native_forecast=native)
    product=prepare(serving,provider=provider)
    view=build_weather_view(provider=provider,native_forecast=native,production=product,production_available_by=NOW.isoformat(),
        input_snapshot_id='a'*64,computed_at=(NOW+timedelta(seconds=1)).isoformat(),available_at=(NOW+timedelta(seconds=2)).isoformat(),
        valid_until=(NOW+timedelta(minutes=15)).isoformat())
    return view,provider,product,native


def reseal(value):
    value['weather_id']=identity({k:v for k,v in value.items() if k!='weather_id'})
    return value


def test_exact_existing_fitted_payload_and_lineage_survive_shared_projection(selected):
    view,provider,product,native=selected
    assert view['schema']=='earthship-selected-weather-view/v2'
    assert view['detail']==production_payloads(product,provider=provider,now=NOW)[2]
    assert view['detail']['version']==3 and len(view['detail']['days'])==10
    assert view['detail']['days'][0]['hours'][0]['tempF']!=native['rows'][1]['tempF']
    assert view['production']['selected_row_count']>0 and len(view['production']['models'])==2
    assert view['production']['issued'] is False
    assert len(canonical(view))<512*1024
    assert all(word not in canonical(view) for word in (b'latitude',b'longitude',b'source_originals',b'password',b'state_directory'))
    bundle=seal_bundle(dict(weather=view,input_snapshot_id=view['input_snapshot_id'],selection_id='b'*64,scenario_id='baseline',
        origin=view['origin'],computed_at=view['computed_at'],available_at=view['available_at'],valid_until=view['valid_until'],products=[],component_status={}))
    assert bundle['weather']['production']['issue_id']==product.to_dict()['issue_sha256']


def test_corrected_hour_mean_wind_remains_separate_from_native_instantaneous_wind(selected):
    view,_,_,_=selected;hours=view['detail']['days'][0]['hours']
    assert hours[0]['windMph']==hours[1]['windMph']
    assert 'windMeanMph' not in hours[0] and hours[1]['windMeanMph']!=hours[1]['windMph']
    assert not any(p['kind']=='wind_hour_mean' and p['at']==hours[0]['at'] for p in view['production']['points'])


@pytest.mark.parametrize('damage',['changed_value','missing_point','wrong_model','wrong_admission','wrong_source','renewed_fit','future_context','wrong_cutoff','native_as_mean','qualified'])
def test_reidentified_view_still_rejects_broken_model_source_clock_or_target_semantics(selected,damage):
    view=deepcopy(selected[0]);p=view['production'];h=view['detail']['days'][0]['hours'][0]
    first=next(x for x in p['points'] if x['kind']=='temperature_point' and x['model_id'] is not None)
    if damage=='changed_value':h['tempF']+=1
    elif damage=='missing_point':p['points'].pop()
    elif damage=='wrong_model':first['model_id']='c'*64
    elif damage=='wrong_admission':first['admission_id']='c'*64
    elif damage=='wrong_source':first['source_id']='c'*64
    elif damage=='renewed_fit':p['models'][0]['valid_until']=(NOW+timedelta(minutes=1)).isoformat()
    elif damage=='future_context':p['contexts']['temperature']['available_at']=(NOW+timedelta(seconds=1)).isoformat()
    elif damage=='wrong_cutoff':p['inputs_available_at']=(NOW-timedelta(seconds=1)).isoformat()
    elif damage=='native_as_mean':h['windMeanMph']=h['windMph']
    elif damage=='qualified':view['detail']['productionModel']['localCoverageQualified']=True
    with pytest.raises(ValueError):validate_weather_view(reseal(view))


def test_missing_temperature_context_keeps_explicit_raw_fallback_and_independent_wind(serving,selected):
    _,provider,_,native=selected
    product=prepare(serving,provider=provider,contexts={'wind':serving['contexts']['wind']})
    view=build_weather_view(provider=provider,native_forecast=native,production=product,production_available_by=NOW.isoformat(),
        input_snapshot_id='a'*64,computed_at=(NOW+timedelta(seconds=1)).isoformat(),available_at=(NOW+timedelta(seconds=2)).isoformat(),
        valid_until=(NOW+timedelta(minutes=15)).isoformat())
    assert all(p['model_id'] is None and p['reason']=='origin_measurement_context_unavailable'
        for p in view['production']['points'] if p['kind']=='temperature_point')
    assert any(p['kind']=='wind_hour_mean' and p['model_id'] is not None for p in view['production']['points'])


def test_production_projection_requires_original_context_cutoff(selected):
    _,provider,product,native=selected
    with pytest.raises(ValueError,match='context cutoff'):
        build_weather_view(provider=provider,native_forecast=native,production=product,input_snapshot_id='a'*64,
            computed_at=(NOW+timedelta(seconds=1)).isoformat(),available_at=(NOW+timedelta(seconds=2)).isoformat(),
            valid_until=(NOW+timedelta(minutes=15)).isoformat())


def test_compact_lineage_is_lossless_and_keeps_original_detail_models_ranges_and_clocks(selected):
    from household.weather_production_view import compact_production_lineage,expand_production_lineage
    view,provider,product,native=selected
    compact=build_weather_view(provider=provider,native_forecast=native,production=product,production_available_by=NOW.isoformat(),
        input_snapshot_id=view['input_snapshot_id'],computed_at=view['computed_at'],available_at=view['available_at'],
        valid_until=view['valid_until'],compact_lineage=True)
    assert compact['production']['schema']=='earthship-selected-weather-model-lineage/v2'
    assert expand_production_lineage(compact['production'])==view['production']
    assert compact_production_lineage(view['production'])==compact['production']
    assert len(canonical(compact))<len(canonical(view))
    assert {k:v for k,v in compact.items() if k not in ('production','weather_id')}=={k:v for k,v in view.items() if k not in ('production','weather_id')}
    assert len(compact['production']['references'])<=32
    assert validate_weather_view(view)==view  # Original expanded replay remains supported.


@pytest.mark.parametrize('damage',['unknown_reference','boolean_reference','duplicate_reference','unused_reference','extra_point_field','wrong_source','wrong_model','reversed_raw_ranges'])
def test_compact_lineage_rejects_broken_references_or_semantics_even_when_reidentified(selected,damage):
    from household.weather_production_view import compact_production_lineage
    view=deepcopy(selected[0]);p=compact_production_lineage(view['production']);view['production']=p
    first=p['points'][0]
    if damage=='unknown_reference':first['reference']=len(p['references'])
    elif damage=='boolean_reference':first['reference']=True
    elif damage=='duplicate_reference':p['references'].append(deepcopy(p['references'][0]))
    elif damage=='unused_reference':p['references'].insert(0,dict(source_id='0'*64,model_id=None,admission_id=None));[r.update(reference=r['reference']+1) for r in p['points']]
    elif damage=='extra_point_field':first['source_id']='c'*64
    elif damage=='wrong_source':p['references'][first['reference']]['source_id']='c'*64
    elif damage=='wrong_model':p['references'][first['reference']]['model_id']='c'*64
    elif damage=='reversed_raw_ranges':first['raw'].update(p10=2,p50=1,p90=0)
    with pytest.raises(ValueError):validate_weather_view(reseal(view))
