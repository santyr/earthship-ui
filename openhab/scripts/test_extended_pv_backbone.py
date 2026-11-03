"""Synthetic numerical/custody checks; none are physical calibration evidence."""
from datetime import datetime,timedelta,timezone
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
import json
import pytest
from household.codec import canonical,identity
from household.control_contracts import instant
from household.extended_pv_backbone import descriptor,_selection,_backbone,slice_steps,read_original,window_start
from household import extended_pv as legacy
from weather_learning.native_forecast import make_native_component_forecast
from weather_learning.tests.learning_fixtures import full_snapshot,SITE
from native_solar_fixtures import T
from test_native_calendar_geometry import NATIVE,PRODUCER,capture
from astro_geometry_series import build_series_request,split_series_request,build_series
from astro_geometry import build_source
from site_daylight import calendar_points,read_selected_calendar_window


def write(path,value,mode=0o600):
    path.write_bytes(value if isinstance(value,bytes) else canonical(value));path.chmod(mode);return path


@pytest.fixture
def future(tmp_path):
    from test_production_pv import fit,rows,CONTEXT,SYSTEM,TERRAIN,MEASUREMENT
    from test_production_pv_runtime import AUTH
    from weather_learning.production_pv_runtime import ComponentOwner,runtime_manifest
    from household_native_geometry_prepare import prepare_calendar_cache
    origin=T+timedelta(hours=1,minutes=15);known=origin-timedelta(minutes=5);source=full_snapshot(T,hours=360)
    f=make_native_component_forecast(source,origin=origin,available_by=known,horizon_hours=65,site=SITE)
    policy=canonical(dict(synthetic_meter_policy=True));grid=f['rows'][0]['solar']['grid_sha256']
    context={**CONTEXT,'solar_grid_sha256':grid,'timezone':SITE.timezone,'power_policy_sha256':sha256(policy).hexdigest()}
    values=rows()
    for v in values:
        v['cohort_sha256']=identity(dict(measurement=MEASUREMENT,solar_grid=grid));v['pair_sha256']=identity({k:x for k,x in v.items() if k!='pair_sha256'})
    model,_=fit(values,context=context,authorization=AUTH,authorization_sha256=identity(AUTH))
    model_path=write(tmp_path/'model.json',model.to_dict());system=write(tmp_path/'system.json',SYSTEM,0o644);horizon=write(tmp_path/'horizon.json',TERRAIN,0o644);power=write(tmp_path/'power.json',policy,0o644)
    profile=dict(schema='earthship-component-pv-production-profile/v1',model_path=str(model_path),model_file_sha256=sha256(model_path.read_bytes()).hexdigest(),calibration_sha256=model.to_dict()['calibration_sha256'],measurement_cohort_sha256=MEASUREMENT,
        system_path=str(system),horizon_path=str(horizon),power_policy_path=str(power),runtime_sha256=identity(runtime_manifest()),authorization_policy_sha256=identity(AUTH),parallel_shadow_required=False,automatic_actuation=False)
    profile_path=write(tmp_path/'profile.json',profile);pin=sha256(profile_path.read_bytes()).hexdigest()
    def owner(at=origin):return ComponentOwner(profile_path,expected_sha256=pin,clock=lambda:at+timedelta(seconds=10))
    geometry=tmp_path/'geometry';geometry.mkdir(mode=0o700);settings=dict(geometry_directory=str(geometry),artifact_sha256='a'*64,runtime_sha256='b'*64)
    day=origin.astimezone(__import__('zoneinfo').ZoneInfo(SITE.timezone)).date().isoformat()
    request=build_series_request(calendar_points(day),requested_at=known,latitude=SITE.latitude,longitude=SITE.longitude,timezone_name=SITE.timezone)
    chunks=[]
    for q in split_series_request(request):
        s=build_source(q,observed_at=known,native_runtime=NATIVE,source_status='ONLINE',latitude=SITE.latitude,longitude=SITE.longitude,altitude_m=None,timezone_name=SITE.timezone)
        chunks.append(capture(q,s,clock=lambda:known))
    series=build_series(request,chunks,expected_native_runtime=NATIVE)
    for _ in range(3):prepare_calendar_cache(settings,series,library_paths={},producer_sources=PRODUCER,guard=lambda:None,clock=lambda:known,days=3,capture=capture)
    config=write(tmp_path/'config.json',settings);stage=tmp_path/'stage';stage.mkdir(mode=0o700)
    cycle=write(stage/'cycle.json',dict(schema='earthship-household-cycle-config/v1',forecast_config=str(config)))
    deploy=write(stage/'deployment.json',dict(schema='earthship-household-cycle-deployment/v3',stage=str(stage),automatic_actuation=False,cycle_sha256=sha256(cycle.read_bytes()).hexdigest(),original_bindings={str(config):sha256(config.read_bytes()).hexdigest()},artifact_sha256='a'*64,runtime_sha256='b'*64,source_manifest=PRODUCER))
    dates=[(datetime.fromisoformat(day).date()+timedelta(days=i)).isoformat() for i in range(3)]
    calendar=read_selected_calendar_window(dates,known,selection_reader=lambda:(str(stage),sha256(deploy.read_bytes()).hexdigest()))
    points=legacy._calendar_positions(calendar['source'],forecast=f,expected_native_runtime=NATIVE)
    end=instant(calendar['series'][-1].to_dict()['request']['instants'][-1]);store=tmp_path/'forecasts';store.mkdir(mode=0o700)
    def current(at=origin,forcing=None):
        if forcing is None:forcing=make_native_component_forecast(source,origin=at,available_by=known,horizon_hours=65,site=SITE)
        return dict(forecast=forcing,positions=points,native_runtime=NATIVE,origin=at,now=at+timedelta(seconds=10),start=at+timedelta(hours=24),end=end,source=calendar['source'])
    return dict(owner=owner,current=current,store=store,source=source,origin=origin,points=points,calendar=calendar,profile=profile_path)


def test_repeated_and_next_issue_reuse_one_numerical_original_and_original_clocks(future,monkeypatch):
    from weather_learning.production_pv_runtime import ComponentOwner
    calls=[];original=ComponentOwner.project
    def count(self,**kw):calls.append(1);return original(self,**kw)
    monkeypatch.setattr(ComponentOwner,'project',count);reserved=[]
    a,ar,reused=_backbone(future['current'](),future['owner'](),future['store'],reserved.append,lambda:None)
    assert not reused and len(calls)==1 and len(reserved)==1
    later=future['origin']+timedelta(minutes=5)
    b,br,reused=_backbone(future['current'](later),future['owner'](later),future['store'],reserved.append,lambda:None)
    assert reused and a==b and ar==br and len(calls)==1 and len(reserved)==1
    assert b['computed_at']==(future['origin']+timedelta(seconds=10)).isoformat()
    assert b['available_at']==b['computed_at']
    assert b['availability_scope']=='original_model_result_in_memory'
    assert len(list(future['store'].iterdir()))==1
    assert future['store'].joinpath(Path(ar['path']).name).stat().st_size<len(canonical(a))


def test_shared_future_slice_is_literal_incumbent_native_energy(future):
    c=future['current']();o=future['owner']();b,ref,_=_backbone(c,o,future['store'],lambda n:None,lambda:None)
    selected=o.project(forecast=c['forecast'],positions=c['positions'],start=c['start'],end=c['end'])
    assert canonical(slice_steps(b,c['start'].isoformat(),c['end'].isoformat()))==canonical(selected['projection']['steps'])
    assert read_original(ref)==b


@pytest.mark.parametrize('change',['temperature','wind','solar','geometry','native_runtime','numerical_runtime','model','regime'])
def test_consumed_dependency_or_admission_change_invalidates_key(future,change):
    c=future['current']();o=future['owner']();s=_selection(o);start=window_start(c['forecast']['origin'],c['start'].isoformat(),SITE.timezone).isoformat()
    first=descriptor(s,c['forecast'],c['positions'],NATIVE,start,c['end'].isoformat())
    if change in ('temperature','wind','solar'):
        # Rebuild a genuine new source packet rather than asserting a new hash
        # over rows which differ from their retained original.
        source=deepcopy(future['source']);variable={'temperature':'station_head_temperature_2m_mean','wind':'wind_speed_10m_mean','solar':'surface_solar_radiation_downwards_1hr_mean'}[change]
        from weather_learning.weathernext_ee import parse_collection_response,make_snapshot
        from weather_learning.config import COLLECTIONS
        parsed=[]
        for original in source['source_originals']:
            raw=deepcopy(original['payload']);bands=raw['region'][0][4:]
            if variable in bands:raw['region'][-1][4+bands.index(variable)]+=1
            # The changed last row lies outside this short window; choose a
            # consumed future hour too.
            if variable in bands:raw['region'][25][4+bands.index(variable)]+=1
            parsed.append(parse_collection_response(raw,collection=original['collection'],bands=bands,site=SITE,initialized_at=T,horizon=360))
        new=make_snapshot(parsed,site=SITE,initialized_at=T,first_seen_at=instant(source['first_seen_at']),completed_at=instant(source['ingestion_completed_at']))
        c['forecast']=make_native_component_forecast(new,origin=c['origin'],available_by=instant(c['forecast']['available_by']),horizon_hours=65,site=SITE)
    elif change=='geometry':c['positions']=deepcopy(c['positions']);next(r for r in c['positions'] if instant(r['at'])>instant(start))['elevation_degrees']+=1
    elif change=='native_runtime':c['native_runtime']={**NATIVE,'collector_sha256':'f'*64}
    elif change=='numerical_runtime':s['numerical_environment']['python']='different interpreter build'
    elif change=='model':s['model_body_sha256']='f'*64
    else:s['expires_at']=c['origin'].isoformat()
    assert descriptor(s,c['forecast'],c['positions'],c['native_runtime'],start,c['end'].isoformat())!=first


@pytest.mark.parametrize('kind',['capacity','future','corrupt','missing_parent'])
def test_cache_refusal_preserves_originals_and_does_not_recompute(future,monkeypatch,kind):
    c=future['current']();o=future['owner']()
    if kind=='capacity':
        def refuse(n):raise ValueError('capacity exhausted')
        with pytest.raises(ValueError,match='capacity'):_backbone(c,o,future['store'],refuse,lambda:None)
        assert not list(future['store'].iterdir());return
    b,ref,_=_backbone(c,o,future['store'],lambda n:None,lambda:None)
    from weather_learning.production_pv_runtime import ComponentOwner
    monkeypatch.setattr(ComponentOwner,'project',lambda *a,**kw:pytest.fail('invalid cache triggered hidden recomputation'))
    if kind=='future':c['now']=c['origin']
    elif kind=='corrupt':p=Path(ref['path']);p.write_bytes(p.read_bytes()+b' ')
    else:Path(b['calendar_source']['packets'][0]['path']).unlink()
    with pytest.raises((ValueError,FileNotFoundError)):_backbone(c,future['owner'](),future['store'],lambda n:None,lambda:None)


@pytest.mark.parametrize('origin,expected',[
    ('2026-11-01T06:00:15+00:00','2026-11-02T06:00:00+00:00'),
    ('2026-11-01T12:35:15+00:00','2026-11-02T07:00:00+00:00'),
    ('2026-03-08T07:00:15+00:00','2026-03-09T06:00:00+00:00')])
def test_backbone_start_covers_exact_join_on_both_dst_days(origin,expected):
    join=(instant(origin)+timedelta(hours=24)).isoformat()
    assert window_start(origin,join,'America/Denver').isoformat()==expected



def test_issue_and_provenance_wrappers_do_not_invalidate_identical_physics(future):
    from weather_learning.weathernext_ee import parse_collection_response,make_snapshot
    c=future['current']();o=future['owner']();start=window_start(c['forecast']['origin'],c['start'].isoformat(),SITE.timezone).isoformat()
    first=descriptor(_selection(o),c['forecast'],c['positions'],NATIVE,start,c['end'].isoformat())
    parsed=[]
    for original in future['source']['source_originals']:
        raw=deepcopy(original['payload']);bands=raw['region'][0][4:]
        # A changed source point beyond the consumed window changes the original
        # packet identity, but contributes no values to these numerical inputs.
        raw['region'][-1][4]+=1
        parsed.append(parse_collection_response(raw,collection=original['collection'],bands=bands,site=SITE,initialized_at=T,horizon=360))
    source=make_snapshot(parsed,site=SITE,initialized_at=T,first_seen_at=instant(future['source']['first_seen_at']),completed_at=instant(future['source']['ingestion_completed_at']))
    later=future['origin']+timedelta(minutes=5)
    f=make_native_component_forecast(source,origin=later,available_by=instant(c['forecast']['available_by']),horizon_hours=65,site=SITE)
    assert f['snapshot_sha256']!=c['forecast']['snapshot_sha256'] and f['forecast_sha256']!=c['forecast']['forecast_sha256']
    assert descriptor(_selection(o),f,c['positions'],NATIVE,start,c['end'].isoformat())==first


def test_final_original_guard_detects_missing_backbone_and_old_profile(future):
    from household.extended_pv_backbone import _body
    c=future['current']();b,ref,_=_backbone(c,future['owner'](),future['store'],lambda n:None,lambda:None)
    assert _body(read_original(ref))==b
    p=Path(ref['path']);raw=p.read_bytes();p.unlink()
    with pytest.raises(FileNotFoundError):read_original(ref)
    p.write_bytes(raw);p.chmod(0o600)
    # Independent replay and publication both reopen this literal profile; a
    # valid numerical packet cannot rescue changed original model custody.
    from component_household_receipt import read_reference
    profile=Path(b['profile']['path']);profile.write_bytes(profile.read_bytes()+b' ')
    with pytest.raises(ValueError):read_reference(b['profile'],limit=32768)


def test_interrupted_atomic_write_leaves_no_visible_or_temporary_original(future,monkeypatch):
    import household_ac_load_store
    attempts=[]
    def interrupt(*args):
        attempts.append(1)
        raise OSError('synthetic interrupted original rename')
    monkeypatch.setattr(household_ac_load_store,'_move_no_replace',interrupt)
    with pytest.raises(OSError,match='interrupted'):
        _backbone(future['current'](),future['owner'](),future['store'],lambda n:None,lambda:None)
    assert attempts==[1]
    assert not list(future['store'].iterdir())


def test_interrupted_guard_before_persistence_does_not_reserve_or_write(future):
    checks=[];reserved=[]
    def guard():
        checks.append(1)
        if len(checks)==2:raise TimeoutError('synthetic publication deadline')
    with pytest.raises(TimeoutError,match='deadline'):
        _backbone(future['current'](),future['owner'](),future['store'],reserved.append,guard)
    assert len(checks)==2 and not reserved and not list(future['store'].iterdir())


def test_descriptor_scope_binds_all_originals_and_returns_detached_results(future,monkeypatch):
    from household import extended_pv_backbone as module
    from household.weather_originals import retained_input_reads
    c=future['current']();selection=_selection(future['owner']())
    start=window_start(c['forecast']['origin'],c['start'].isoformat(),SITE.timezone).isoformat()
    args=[selection,c['forecast'],c['positions'],c['native_runtime'],start,c['end'].isoformat()]
    calls=[];real=module._descriptor
    def counted(*args,**kw):calls.append(1);return real(*args,**kw)
    monkeypatch.setattr(module,'_descriptor',counted)
    with retained_input_reads():
        expected=module.descriptor(*args);changed=module.descriptor(*args)
        changed['selection']['gain']=-100
        assert module.descriptor(*args)==expected and len(calls)==1
        changed_args=deepcopy(args);changed_args[0]['model_body_sha256']='f'*64
        assert module.descriptor(*changed_args)!=expected and len(calls)==2
        invalid=deepcopy(args);invalid[1]['rows'][0]['tempF']+=1
        for _ in range(2):
            with pytest.raises(ValueError):module.descriptor(*invalid)
        assert len(calls)==4
    assert module.descriptor(*args)==expected and len(calls)==5
