"""Energy conservation, custody and independent horizons; no physical qualification."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from math import fsum
import pytest
from household.codec import identity,canonical
from household.extended_pv import hourly_suffix


def steps(start,end):
    at=start;rows=[]
    while at<end:
        stop=min(end,at.replace(second=0,microsecond=0)+timedelta(minutes=5-at.minute%5))
        # Hour boundaries are explicit in the actual component kernel too.
        rows.append(dict(start=at.isoformat(),end=stop.isoformat(),potential_pv_kwh=(stop-at).total_seconds()/3600))
        at=stop
    return rows


@pytest.mark.parametrize('begin,end,hours',[
    ('2026-11-01T06:00:00+00:00','2026-11-02T07:00:00+00:00',25),
    ('2026-03-08T07:00:00+00:00','2026-03-09T06:00:00+00:00',23),
    ('2026-11-02T11:30:15+00:00','2026-11-04T07:00:00+00:00',43.49583333333333),
])
def test_hour_aggregation_preserves_native_energy_and_dst_midnight(begin,end,hours):
    native=steps(datetime.fromisoformat(begin),datetime.fromisoformat(end))
    result=hourly_suffix(native,start=begin,end=end)
    assert result[0]['start']==begin and result[-1]['end']==end
    assert fsum(r['value'] for r in result)==pytest.approx(hours)
    assert fsum(r['value'] for r in result)==fsum(r['potential_pv_kwh'] for r in native)
    assert len(result)<=round(hours)+1


@pytest.mark.parametrize('damage',['gap','overlap','cross_hour','negative','nan','truncated','empty'])
def test_aggregation_refuses_missing_or_invalid_native_support(damage):
    start=datetime(2026,11,1,6,tzinfo=timezone.utc);end=start+timedelta(hours=2);native=steps(start,end)
    if damage=='gap':native.pop(3)
    elif damage=='overlap':native.insert(3,native[2])
    elif damage=='cross_hour':native[11]['end']=(start+timedelta(hours=1,minutes=1)).isoformat()
    elif damage=='negative':native[0]['potential_pv_kwh']=-1
    elif damage=='nan':native[0]['potential_pv_kwh']=float('nan')
    elif damage=='truncated':native.pop()
    else:native=[]
    with pytest.raises(ValueError):hourly_suffix(native,start=start.isoformat(),end=end.isoformat())


from test_household_energy_forecast import fixture,originals


def assembled_fixture(tmp_path,monkeypatch,originals):
    from household.state_cycle import assemble_cycle_state
    api,args,plan=fixture(tmp_path,monkeypatch,originals);energy=api.seal_energy_forecast(**args)
    out=energy['output'];origin=out['array_pv']['origin'];now=energy['inputs']['assessed_at']
    component=dict(inputs=dict(original_energy_receipt_sha256=energy['receipt_sha256'],plan_receipt_sha256=plan['receipt_sha256'],
        assessed_at=now,owner_profile=dict(bytes_sha256='d'*64),context=dict(prepared=dict(load_forecast=None),producer=dict(stage='/fixture',deployment_sha256='e'*64))),
        runtime_manifest={'fixture':'original'},native_forecast=dict(snapshot_sha256='a'*64,available_by=origin,site=dict(timezone='America/Denver')),output=dict(issued_at=origin,
        steps=out['array_pv']['steps'],profiled_storage=out['nominal_storage'],calibration_model_sha256='b'*64,calibration_sha256='c'*64))
    from google_weather_fixtures import forecast as source_forecast
    component['native_forecast']=source_forecast(datetime.fromisoformat(origin),horizon_hours=72)
    component['receipt_sha256']=identity(component)
    start=component['output']['steps'][-1]['end']
    from zoneinfo import ZoneInfo
    from datetime import time
    zone=ZoneInfo(component['native_forecast']['site']['timezone'])
    end=datetime.combine(datetime.fromisoformat(start).astimezone(zone).date()+timedelta(days=2),time.min,zone).astimezone(timezone.utc).isoformat()
    native=steps(datetime.fromisoformat(start),datetime.fromisoformat(end))
    from household.extended_pv import _forecast
    from weather_learning.native_forecast import _snapshot,_decode
    forcing=_forecast(_snapshot(_decode(component['native_forecast']['source_original'])),component['native_forecast'],datetime.fromisoformat(end))
    extension=dict(schema='earthship-selected-extended-pv-receipt/v1',issued=False,automatic_actuation=False,native_forecast=forcing,
        inputs=dict(component=dict(document_sha256=identity(component)),near_term_receipt_sha256=component['receipt_sha256'],near_term_steps_sha256=identity(component['output']['steps']),
            native_snapshot_sha256=component['native_forecast']['snapshot_sha256'],weather_selection=dict(extended_snapshot_sha256=forcing['snapshot_sha256'],weather_id='9'*64),available_by=component['native_forecast']['available_by'],assessed_at=now,owner_profile_sha256='d'*64,runtime_sha256=identity(component['runtime_manifest']),calendar_source=dict(selection=dict(stage='/fixture',deployment_sha256='e'*64))),
        output=dict(origin=origin,start=start,end=end,calibration_sha256='c'*64,model_id='b'*64,
            forecast_sha256=forcing['forecast_sha256'],component_window=dict(calibration_sha256='c'*64,projection=dict(steps=native,forecast_sha256=forcing['forecast_sha256'],origin=start,through=end)),intervals=hourly_suffix(native,start=start,end=end),
            aggregation='exact_native_energy_by_utc_hour/v1',physical_calibration_qualified=False))
    extension['receipt_sha256']=identity(extension)
    kw=dict(record=plan,energy=energy,component=component,now=now)
    return assemble_cycle_state,kw,extension


def test_extended_selected_product_keeps_prefix_and_every_other_product_literal(tmp_path,monkeypatch,originals):
    assemble,kw,e=assembled_fixture(tmp_path,monkeypatch,originals)
    base=assemble(**kw);extended=assemble(**kw,extended_pv=e,extended_pv_status=dict(available=True,reason=None))
    before={p['target']:p for p in base['forecast']['products']};after={p['target']:p for p in extended['forecast']['products']}
    prefix=before['potential_pv']['intervals']
    assert canonical(after['potential_pv']['intervals'][:len(prefix)])==canonical(prefix)
    assert after['potential_pv']['intervals'][len(prefix)]['start']==prefix[-1]['end']
    assert len(after['potential_pv']['intervals'])<=576
    assert after['reported_soc']==before['reported_soc']
    for k in before.keys()-{'potential_pv','remaining_day_potential_pv'}:assert after[k]==before[k]
    assert after['potential_pv']['horizon_end']==e['output']['end']
    assert after['reported_soc']['horizon_end']==before['reported_soc']['horizon_end']
    assert base['forecast']['bundle_id']!=extended['forecast']['bundle_id']


def test_unavailable_extension_preserves_selected_near_term_product(tmp_path,monkeypatch,originals):
    assemble,kw,e=assembled_fixture(tmp_path,monkeypatch,originals)
    base=assemble(**kw);partial=assemble(**kw,extended_pv_status=dict(available=False,reason='selected_extended_pv_unavailable'))
    assert base['forecast']['products']==partial['forecast']['products']
    assert partial['forecast']['component_status']['extended_pv']['available'] is False


@pytest.mark.parametrize('damage',['parent','prefix','model','origin','energy','expired'])
def test_extension_cannot_borrow_other_issue_or_model_or_renew_expiry(tmp_path,monkeypatch,originals,damage):
    assemble,kw,e=assembled_fixture(tmp_path,monkeypatch,originals);e=deepcopy(e)
    if damage=='parent':e['inputs']['near_term_receipt_sha256']='f'*64
    elif damage=='prefix':e['inputs']['near_term_steps_sha256']='f'*64
    elif damage=='model':e['output']['model_id']='f'*64
    elif damage=='origin':e['output']['origin']='2026-01-01T00:00:00+00:00'
    elif damage=='energy':e['output']['intervals'][0]['value']+=1
    else:kw['available_at']=(datetime.fromisoformat(e['output']['origin'])+timedelta(minutes=15)).isoformat()
    e['receipt_sha256']=identity({k:v for k,v in e.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError):assemble(**kw,extended_pv=e)


@pytest.mark.parametrize('damage',['none','late','missing','literal_bytes','mixed_site','source_identity','mixed_native_runtime'])
def test_extended_geometry_uses_original_available_packets_without_selection_or_capture(tmp_path,damage):
    from test_native_calendar_geometry import reader_fixture,NOW
    from site_daylight import read_selected_calendar_window
    from household.extended_pv import _calendar_positions
    from pathlib import Path
    settings,config,horizon,selected=reader_fixture(tmp_path)
    window=read_selected_calendar_window(['2026-11-01'],NOW,selection_reader=lambda:selected)
    source=deepcopy(window['source']);forecast=dict(available_by=NOW.isoformat(),site=dict(latitude=40.,longitude=-105.,timezone='America/Denver'))
    if damage=='late':forecast['available_by']=(NOW-timedelta(seconds=1)).isoformat()
    elif damage=='missing':Path(source['packets'][0]['path']).unlink()
    elif damage=='literal_bytes':
        p=Path(source['packets'][0]['path']);p.write_bytes(p.read_bytes()+b'\n')
    elif damage=='mixed_site':forecast['site']['latitude']=39.
    elif damage=='source_identity':source['artifact_sha256']='f'*64
    if damage=='mixed_native_runtime':
        from test_native_calendar_geometry import NATIVE
        with pytest.raises(ValueError):_calendar_positions(source,forecast=forecast,expected_native_runtime={**NATIVE,'collector_sha256':'f'*64})
        return
    if damage=='none':assert len(_calendar_positions(source,forecast=forecast))==300
    else:
        with pytest.raises((ValueError,FileNotFoundError)):_calendar_positions(source,forecast=forecast)


@pytest.mark.parametrize('damage',['none','different_near','different_extended','late_availability','changed_provider'])
def test_extension_reuses_the_central_composite_without_archive_reselection(damage):
    from weather_learning.tests.learning_fixtures import full_snapshot,SITE,T
    from weather_learning.native_forecast import make_native_component_forecast
    from weather_learning.selected_publication import load_selected_publication_forecast,_FrozenArchive
    from household.extended_pv import _selected_source
    short=full_snapshot(T+timedelta(hours=6),hours=48);long=full_snapshot(T,hours=360)
    origin=T+timedelta(hours=8);known=origin-timedelta(minutes=5)
    native=make_native_component_forecast(short,origin=origin,available_by=known,horizon_hours=24,site=SITE)
    provider=load_selected_publication_forecast(_FrozenArchive(long,known),native_forecast=native).to_dict()
    component=dict(native_forecast=native,inputs=dict(plan_receipt_sha256='a'*64))
    selection=dict(weather_id='b'*64,evidence_id='c'*64,provider=provider,near_snapshot_sha256=native['snapshot_sha256'],extended_snapshot_sha256=identity(long),plan_receipt_sha256='a'*64)
    if damage=='different_near':selection['near_snapshot_sha256']='f'*64
    elif damage=='different_extended':selection['extended_snapshot_sha256']='f'*64
    elif damage=='late_availability':
        long['first_seen_at']=(origin+timedelta(minutes=1)).isoformat();long['ingestion_completed_at']=(origin+timedelta(minutes=2)).isoformat()
    elif damage=='changed_provider':provider['hours'][0]['temp_f']+=10
    if damage=='none':assert _selected_source(component,selection,long)==long
    else:
        with pytest.raises(ValueError):_selected_source(component,selection,long)



@pytest.mark.parametrize('damage',['none','calendar','component','symlink'])
def test_late_original_mutation_is_refused_by_publication_guard(tmp_path,damage):
    from hashlib import sha256
    from household.extended_pv import verify_originals
    paths=[]
    for name in ['component','calendar']:
        p=tmp_path/(name+'.json');p.write_bytes(canonical({'original':name}));p.chmod(0o600);paths.append(p)
    component,calendar=paths
    receipt=dict(inputs=dict(component=dict(path=str(component),bytes_sha256=sha256(component.read_bytes()).hexdigest()),calendar_source=dict(packets=[dict(path=str(calendar),original_file_sha256=sha256(calendar.read_bytes()).hexdigest())])))
    assert verify_originals(receipt)
    if damage=='none':return
    if damage=='symlink':
        link=tmp_path/'other';link.write_bytes(component.read_bytes());component.unlink();component.symlink_to(link)
    else:
        p=component if damage=='component' else calendar;p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError):verify_originals(receipt)



def test_remaining_day_cannot_precede_its_extended_pv_parent_computation(tmp_path,monkeypatch,originals):
    assemble,kw,e=assembled_fixture(tmp_path,monkeypatch,originals)
    later=(datetime.fromisoformat(e['inputs']['assessed_at'])+timedelta(seconds=1)).isoformat()
    e['inputs']['assessed_at']=later;e['receipt_sha256']=identity({k:v for k,v in e.items() if k!='receipt_sha256'})
    state=assemble(**{**kw,'now':later,'available_at':later},extended_pv=e)
    products={p['target']:p for p in state['forecast']['products']}
    assert products['remaining_day_potential_pv']['computed_at']==products['potential_pv']['computed_at']==later
