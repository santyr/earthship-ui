"""Synthetic native packets exercise ownership/custody, not astronomy accuracy."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from hashlib import sha256
import json
import pytest
from household.codec import canonical,identity,loads
from astro_geometry import build_source,build_cache
from astro_geometry_series import build_series_request,split_series_request,build_series
from site_daylight import calendar_points,calendar_name,validate_calendar,read_selected_day,CALENDAR_SOURCES
from household_native_geometry_prepare import prepare_calendar_cache

NOW=datetime(2026,11,1,6,1,tzinfo=timezone.utc)
SITE=dict(latitude=40.,longitude=-105.,altitude_m=None)
NATIVE=dict(binding_version='5.2.3',collector_sha256='e'*64,libraries={'astro_binding':'a'*64,'openhab_core':'b'*64})
PRODUCER={n:str(i+1)*64 for i,n in enumerate(CALENDAR_SOURCES)}


def capture(request,source,**kw):
    output=''.join(at+'\t20\t180\n' for at in request['instants']).encode()
    return build_cache(request,source,native_output=output,computed_at=kw['clock']())


def packet(day,now=NOW,*,site=None):
    site=SITE if site is None else site
    request=build_series_request(calendar_points(day),requested_at=now,
        latitude=site['latitude'],longitude=site['longitude'],timezone_name='America/Denver')
    caches=[]
    for chunk in split_series_request(request):
        source=build_source(chunk,observed_at=now,native_runtime=NATIVE,source_status='ONLINE',
            **site,timezone_name='America/Denver')
        caches.append(capture(chunk,source,clock=lambda:now))
    return build_series(request,caches,expected_native_runtime=NATIVE)


def owner(tmp_path):
    root=tmp_path/'geometry';root.mkdir(mode=0o700)
    return dict(geometry_directory=str(root),artifact_sha256='a'*64,runtime_sha256='b'*64)


def prepare(settings,**kw):
    return prepare_calendar_cache(settings,packet('2026-11-01'),library_paths={},producer_sources=PRODUCER,
        guard=lambda:None,clock=lambda:NOW,capture=capture,**kw)


@pytest.mark.parametrize('day,count',[('2026-03-08',276),('2026-11-01',300),('2026-11-02',288)])
def test_calendar_endpoints_cover_exact_local_days(day,count):
    points=calendar_points(day)
    assert len(points)==count and all(b-a==timedelta(minutes=5) for a,b in zip(points,points[1:]))


@pytest.mark.parametrize('issue,expected', [
    ('2026-03-08T07:00:15+00:00', '2026-03-08'),
    ('2026-11-01T06:00:15+00:00', '2026-11-01'),
    ('2026-11-20T07:00:15+00:00', '2026-11-20'),
])
def test_pre_midnight_run_prepares_target_issue_day_with_actual_packet_clocks(tmp_path, issue, expected):
    issue = datetime.fromisoformat(issue)
    before = issue - timedelta(seconds=130)
    settings = owner(tmp_path)
    result = prepare_calendar_cache(
        settings, packet(expected, before), issue=issue, clock=lambda: before,
        guard=lambda: None, days=10, library_paths={}, producer_sources=PRODUCER,
        legacy_root=tmp_path/'absent', capture=capture,
    )
    assert result['days'][0]['day'] == expected
    assert result['days'][-1]['day'] == (datetime.fromisoformat(expected) + timedelta(days=9)).date().isoformat()
    assert len(result['days']) == 10 and result['native_days_calculated'] == 1
    path, = Path(settings['geometry_directory']).glob('*.json')
    original = loads(path.read_bytes())
    assert original['day'] == expected
    assert datetime.fromisoformat(original['prepared_at']) == before < issue


def test_rollover_fills_only_new_far_date_when_current_window_is_warm(tmp_path):
    settings = owner(tmp_path)
    before = datetime.fromisoformat('2026-11-20T06:58:05+00:00')
    issue = datetime.fromisoformat('2026-11-20T07:00:15+00:00')
    geometry = packet('2026-11-19', before)
    options = dict(library_paths={}, producer_sources=PRODUCER, guard=lambda: None,
                   clock=lambda: before, capture=capture, legacy_root=tmp_path/'absent')
    for _ in range(10):
        prior = prepare_calendar_cache(settings, geometry, **options)
    assert prior['status'] == 'ready'
    root = Path(settings['geometry_directory'])
    earlier = {f.name: f.read_bytes() for f in root.glob('*.json')}
    result = prepare_calendar_cache(settings, geometry, issue=issue, **options)
    assert result['status'] == 'ready' and result['native_days_calculated'] == 1
    assert [r['day'] for r in result['days']] == [
        (issue.date() + timedelta(days=i)).isoformat() for i in range(10)]
    assert len(earlier) == 10 and all((root/name).read_bytes() == data for name, data in earlier.items())
    new, = [f for f in root.glob('*.json') if f.name not in earlier]
    original = loads(new.read_bytes())
    assert original['day'] == '2026-11-29' and datetime.fromisoformat(original['prepared_at']) == before


def test_cold_preparation_is_bounded_and_warm_reuse_preserves_original_bytes(tmp_path):
    s=owner(tmp_path);result=prepare(s,days=2)
    assert result['native_days_calculated']==1 and [r['status'] for r in result['days']]==['ready','pending']
    path=next(Path(s['geometry_directory']).glob('*.json'));raw=path.read_bytes()
    value=loads(raw);assert value['custody_kind']=='native_prepared'
    assert value['geometry']['request']['requested_at']==NOW.isoformat()
    result=prepare(s,days=1)
    assert result['native_days_calculated']==0 and path.read_bytes()==raw


def test_adoption_keeps_original_native_packet_clocks_and_avoids_recalculation(tmp_path):
    s=owner(tmp_path);legacy=tmp_path/'legacy';legacy.mkdir(mode=0o700)
    old=packet('2026-11-01',NOW-timedelta(hours=1));raw=canonical(old.to_dict())
    key=identity(dict(day='2026-11-01',site=dict(latitude=40.,longitude=-105.,timezone='America/Denver'),native_runtime=NATIVE))
    p=legacy/(key+'.geometry.json');p.write_bytes(raw);p.chmod(0o600)
    result=prepare_calendar_cache(s,packet('2026-11-01'),library_paths={},producer_sources=PRODUCER,
        guard=lambda:None,clock=lambda:NOW,days=1,legacy_root=legacy,capture=lambda *a,**k:pytest.fail('adopted geometry recalculated'))
    value=loads(next(Path(s['geometry_directory']).glob('*.json')).read_bytes())
    assert result['days'][0]['custody']=='adopted_original'
    assert canonical(value['geometry'])==raw and p.read_bytes()==raw
    assert value['geometry']['request']['requested_at']==(NOW-timedelta(hours=1)).isoformat()
    p.unlink()  # Disposable fixture: the new cache has no live legacy read dependency.
    assert prepare(s,days=1)['days'][0]['custody']=='retained'


def reader_fixture(tmp_path,*,cycle_schema='earthship-household-cycle-config/v1'):
    settings=owner(tmp_path);prepare(settings,days=1)
    config=tmp_path/'config.json';config.write_bytes(canonical(settings));config.chmod(0o600)
    stage=tmp_path/'stage';stage.mkdir(mode=0o700)
    cycle=dict(schema=cycle_schema,forecast_config=str(config))
    if cycle_schema.endswith(('/v2','/v3')):cycle['source_handoff_store']=str(tmp_path/'source-handoff')
    if cycle_schema.endswith('/v3'):cycle['source_handoff_storage']=dict(encoding='gzip',maximum_store_bytes=1024**3)
    raw=canonical(cycle);p=stage/'cycle.json';p.write_bytes(raw);p.chmod(0o600)
    deployment=dict(schema='earthship-household-cycle-deployment/v3',stage=str(stage),automatic_actuation=False,cycle_sha256=sha256(raw).hexdigest(),
        original_bindings={str(config):sha256(config.read_bytes()).hexdigest()},
        artifact_sha256=settings['artifact_sha256'],runtime_sha256=settings['runtime_sha256'],source_manifest=PRODUCER)
    raw=canonical(deployment);p=stage/'deployment.json';p.write_bytes(raw);p.chmod(0o600)
    selected=(str(stage),sha256(raw).hexdigest())
    horizon=loads((Path(__file__).parents[1]/'household-solar-horizon.json').read_bytes())
    horizon['site_sha256']=identity({k:SITE[k] for k in ('latitude','longitude')})
    p=tmp_path/'horizon.json';p.write_bytes(canonical(horizon));p.chmod(0o600)
    return settings,config,p,selected


@pytest.mark.parametrize('cycle_schema',['earthship-household-cycle-config/v1','earthship-household-cycle-config/v2','earthship-household-cycle-config/v3'])
def test_http_side_reader_uses_only_selected_original_cache_without_inference(tmp_path,monkeypatch,cycle_schema):
    s,c,h,selected=reader_fixture(tmp_path,cycle_schema=cycle_schema)
    import astro_geometry_worker
    monkeypatch.setattr(astro_geometry_worker,'capture_batch',lambda *a,**k:pytest.fail('HTTP native acquisition'))
    report=read_selected_day(h,NOW,selection_reader=lambda:selected)
    assert report['daySeconds']==90000 and report['geometryAvailableAt']==NOW.isoformat()
    assert report['physical_calibration_qualified'] is False and report['automatic_actuation'] is False


@pytest.mark.parametrize('damage',['config_bytes','deployment_pin','packet_missing','selection_changed','model_binding'])
def test_reader_refuses_changed_missing_or_mixed_selected_context(tmp_path,damage):
    s,c,h,selected=reader_fixture(tmp_path)
    if damage=='config_bytes':c.write_bytes(c.read_bytes()+b' ')
    elif damage=='deployment_pin':selected=(selected[0],'f'*64)
    elif damage=='packet_missing':next(Path(s['geometry_directory']).glob('*.json')).unlink()
    elif damage=='model_binding':
        p=next(Path(s['geometry_directory']).glob('*.json'));v=loads(p.read_bytes());v['artifact_sha256']='f'*64
        v['preparation_sha256']=identity({k:v for k,v in v.items() if k!='preparation_sha256'});p.write_bytes(canonical(v))
    count=0
    def selection():
        nonlocal count
        count+=1
        return (selected[0],'f'*64) if damage=='selection_changed' and count>1 else selected
    with pytest.raises((ValueError,FileNotFoundError)):read_selected_day(h,NOW,selection_reader=selection)


def test_optional_calendar_failure_does_not_withdraw_prepared_forecast_geometry(tmp_path,monkeypatch):
    from test_native_serving_preparer import setup
    m,receipt,c,l,stage,now,ticks,calls=setup(tmp_path,monkeypatch)
    import native_thermal_live as native
    monkeypatch.setattr(native,'read_geometry',lambda *a,**k:object())
    def refuse(*a,**kw):
        assert 'prepared' in calls
        raise TimeoutError('optional calendar budget')
    monkeypatch.setattr(m,'prepare_calendar_cache',refuse)
    result=m.run(c,l,stage=stage,deployment_sha256='d'*64,clock=lambda:now[0],monotonic=lambda:ticks[0])
    assert result['status']=='prepared' and result['calendar_geometry']['status']=='unavailable'


def test_calendar_work_cannot_consume_forecast_verification_headroom(tmp_path,monkeypatch):
    from test_native_serving_preparer import setup
    m,receipt,c,l,stage,now,ticks,calls=setup(tmp_path,monkeypatch)
    import native_thermal_live as native
    def core(*a,**kw):
        kw['guard']();ticks[0]=160.;return {'status':'prepared'}
    monkeypatch.setattr(native,'prepare_geometry',core)
    monkeypatch.setattr(m,'prepare_calendar_cache',lambda *a,**k:pytest.fail('issuance headroom consumed'))
    assert m.run(c,l,stage=stage,deployment_sha256='d'*64,clock=lambda:now[0],monotonic=lambda:ticks[0])['status']=='prepared'


def test_successor_adopts_verified_incumbent_day_and_computes_one_missing_day(tmp_path, monkeypatch):
    import site_daylight

    old, _, _, selected = reader_fixture(tmp_path)
    original, = Path(old['geometry_directory']).glob('*.native-calendar-geometry-v1.json')
    original_bytes = original.read_bytes()
    new_directory = tmp_path / 'successor'
    new_directory.mkdir(mode=0o700)
    new = dict(old, geometry_directory=str(new_directory), artifact_sha256='9' * 64)
    previous = dict(stage=selected[0], deployment_sha256=selected[1])
    read_window = site_daylight.read_selected_calendar_window

    def read_incumbent(days, now, **kwargs):
        return read_window(days, now, selection_reader=lambda: selected, **kwargs)

    monkeypatch.setattr(site_daylight, 'read_selected_calendar_window', read_incumbent)
    opts = dict(library_paths={}, producer_sources=PRODUCER, guard=lambda: None,
                capture=capture, clock=lambda: NOW, days=2)
    with pytest.raises(ValueError, match='incumbent calendar selection changed'):
        prepare_calendar_cache(new, packet('2026-11-01'), previous=dict(previous, deployment_sha256='8' * 64), **opts)
    assert not list(new_directory.iterdir())
    result = prepare_calendar_cache(new, packet('2026-11-01'), previous=previous, **opts)
    assert result['native_days_calculated'] == 1 and result['status'] == 'ready'
    assert [r['custody'] for r in result['days']] == ['adopted_original', 'native_prepared']
    adopted, = new_directory.glob('2026-11-01-*.json')
    assert loads(adopted.read_bytes())['geometry'] == loads(original_bytes)['geometry']
    assert original.read_bytes() == original_bytes
