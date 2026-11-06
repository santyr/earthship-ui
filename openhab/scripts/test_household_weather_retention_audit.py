"""The existing operator command exposes complete dated consumer evidence."""
from hashlib import sha256
from pathlib import Path
import pytest
from household.codec import canonical,loads,identity
from household.shared_weather_retention import capture_database
from household.state_archive_catalog_pages import write_catalog
from household.state_archive_catalog import capture
from household_state_audit import main
from test_household_weather_observation_custody import scored,weather_queue,custody,selected,serving
from test_household_state_archive_analytics_census import census,evidence


def inputs(scored,tmp_path):
    queue,census,catalog,original=scored;folder=tmp_path/'inputs';folder.mkdir(mode=0o700)
    path=folder/'weather.json';path.write_bytes(canonical(census));path.chmod(0o600)
    pages=tmp_path/'pages';write_catalog(catalog,directory=pages,page_rows=1)
    return queue,path,pages


def args(queue,path,pages,output):
    return ['--retention-store',str(queue.shared_store),'--retention-catalog',str(pages),
        '--shared-weather-census',str(path),'--shared-weather-census-sha256',sha256(path.read_bytes()).hexdigest(),
        '--weather-observation-custody','--retention-partition-rows','2','--retention-seconds','180',
        '--retention-report-dir',str(output)]


def test_existing_command_exports_weather_and_measurement_roots_without_live_writes(scored,tmp_path,capsys):
    queue,path,pages=inputs(scored,tmp_path);output=tmp_path/'report'
    before={p:p.read_bytes() for root in (queue.shared_store,queue.state.root,path.parent,pages) for p in root.rglob('*') if p.is_file()}
    assert main(args(queue,path,pages,output))==0
    report=loads(capsys.readouterr().out)
    assert report['schema']=='earthship-state-retention-audit/v5' and report['shared_weather_registered_emissions']==1
    assert report['weather_observation_files']==report['weather_observation_score_claims']==1
    assert report['collection_candidates']==0 and not report['execution_authorized'] and not report['live_database_inventory_qualified']
    assert {p.name for p in output.iterdir()}=={'CATALOG_REFERENCE.json','PLAN.json','SHARED_WEATHER_ROOTS.json',
        'WEATHER_OBSERVATION_CUSTODY.json','WEATHER_OBSERVATION_COMPOSITION.json','WEATHER_OBSERVATION_PLAN.json','REPORT.json'}
    assert loads((output/'REPORT.json').read_bytes())==report
    assert before=={p:p.read_bytes() for p in before}
    assert all(p.stat().st_mode&0o777==0o600 for p in output.iterdir())


def test_existing_command_binds_every_analytics_census_page(census,tmp_path,capsys):
    catalog,path,manifest=census;pages=tmp_path/'pages';write_catalog(catalog,directory=pages,page_rows=1);output=tmp_path/'report'
    assert main(['--retention-store',catalog['store'],'--retention-catalog',str(pages),
        '--analytics-census',str(path),'--analytics-census-sha256',sha256(path.read_bytes()).hexdigest(),
        '--retention-partition-rows','2','--retention-report-dir',str(output)])==0
    report=loads(capsys.readouterr().out);binding=loads((output/'ANALYTICS_BINDING.json').read_bytes())
    assert report['analytics_rows']==17 and report['analytics_census_pages_complete'] and binding['census_rows']==17
    assert not report['live_database_inventory_qualified'] and report['collection_candidates']==0


def test_complete_analytics_census_weather_and_measurements_share_one_report(scored,tmp_path,capsys):
    from household.state_analytics import analytics_projection
    queue,path,pages=inputs(scored,tmp_path);state=loads((queue.shared_store/'current.json').read_bytes())
    projection=analytics_projection(state);wire=canonical(projection).decode();folder=tmp_path/'analytics-inputs';folder.mkdir(mode=0o700)
    rows=[dict(database_locator=dict(table='energy_analytics.forecast_snapshots',snapshot_id=i,source='household_shared_state_projection_v1',metric='household.shared_state.publication'),
        published_at=state['published_at'],marker_target_at=state['published_at'],captured_at=state['published_at'],projection=wire,
        projection_wire_sha256=sha256(wire.encode()).hexdigest(),state_id=state['state_id'],projection_id=projection['projection_id']) for i in range(1,18)]
    at=scored[1]['captured_at'];pins=[]
    for i in range(2):
        raw=canonical(dict(schema='earthship-analytics-database-census-page/v1',snapshot_at=at,page=i,rows=rows[i*16:(i+1)*16]))
        p=folder/('page-%04d.json'%i);p.write_bytes(raw);p.chmod(0o600);pins.append(sha256(raw).hexdigest())
    manifest=dict(schema='earthship-analytics-database-census/v1',snapshot_at=at,source='household_shared_state_projection_v1',metric='household.shared_state.publication',
        rows=17,page_sha256=pins,read_only_repeatable_read=True,complete_source_metric_at_snapshot=True,future_consumer_inventory_complete=False,collection_authorized=False)
    manifest['census_id']=identity(manifest);p=folder/'CENSUS.json';p.write_bytes(canonical(manifest));p.chmod(0o600);out=tmp_path/'report'
    assert main([*args(queue,path,pages,out),'--analytics-census',str(p),'--analytics-census-sha256',sha256(p.read_bytes()).hexdigest()])==0
    report=loads(capsys.readouterr().out)
    assert report['analytics_rows']==17 and report['shared_weather_retained_scores']==report['weather_observation_score_claims']==1
    assert report['analytics_census_pages_complete'] and not report['global_consumer_inventory_qualified']
    assert (out/'ANALYTICS_BINDING.json').exists() and (out/'WEATHER_OBSERVATION_CUSTODY.json').exists()


@pytest.mark.parametrize('extra',[
    ['--shared-weather-census','/tmp/missing'],['--shared-weather-census-sha256','a'*64],
    ['--weather-observation-custody'],['--analytics-census','/tmp/missing'],['--analytics-census-sha256','a'*64],
    ['--retention-partition-rows','0'],['--retention-partition-rows','4097'],
    ['--retention-seconds','0'],['--retention-seconds','181'],
    ['--analytics-census','/tmp/missing','--analytics-census-sha256','a'*64,'--analytics-snapshot','/tmp/other','--analytics-snapshot-sha256','b'*64],
])
def test_incomplete_or_invalid_requests_refuse_before_archive_reads(monkeypatch,extra):
    import household.state_archive_catalog as module
    monkeypatch.setattr(module,'capture',lambda *a,**k:pytest.fail('archive read before argument validation'))
    with pytest.raises(SystemExit) as result:main(['--retention-store','/tmp/missing',*extra])
    assert result.value.code==2


@pytest.mark.parametrize('pin',['short','g'*64,'A'*64])
def test_malformed_weather_pin_refuses_before_reads(monkeypatch,pin):
    import household.state_archive_catalog as module
    monkeypatch.setattr(module,'capture',lambda *a,**k:pytest.fail('archive read before pin validation'))
    with pytest.raises(SystemExit):main(['--retention-store','/tmp/missing','--shared-weather-census','/tmp/missing','--shared-weather-census-sha256',pin])


@pytest.mark.parametrize('destination',['store','pages','inputs','observer'])
def test_reports_cannot_modify_any_input_or_observer_namespace(scored,tmp_path,destination):
    queue,path,pages=inputs(scored,tmp_path)
    root={'store':queue.shared_store,'pages':pages,'inputs':path.parent,'observer':queue.state.root}[destination]
    output=root/'report'
    with pytest.raises(ValueError):main(args(queue,path,pages,output))
    assert not output.exists()


def test_changed_weather_census_refuses_before_creating_reports(scored,tmp_path,monkeypatch):
    import household.shared_weather_retention as module
    queue,path,pages=inputs(scored,tmp_path);output=tmp_path/'report';original=module.bind_census
    def changed(*a,**kw):
        result=original(*a,**kw);path.write_bytes(path.read_bytes());return result
    monkeypatch.setattr(module,'bind_census',changed)
    with pytest.raises(ValueError,match='changed'):main(args(queue,path,pages,output))
    assert not output.exists()


def test_changed_census_page_refuses_before_creating_reports(census,tmp_path,monkeypatch):
    import household.state_archive_analytics_census as module
    catalog,path,manifest=census;original=module.bind_census_roots;output=tmp_path/'report'
    def changed(*a,**kw):
        result=original(*a,**kw);page=path.parent/'page-0000.json';page.write_bytes(page.read_bytes());return result
    monkeypatch.setattr(module,'bind_census_roots',changed)
    with pytest.raises(ValueError,match='changed'):
        main(['--retention-store',catalog['store'],'--analytics-census',str(path),'--analytics-census-sha256',sha256(path.read_bytes()).hexdigest(),'--retention-report-dir',str(output)])
    assert not output.exists()


def test_expired_audit_deadline_produces_no_success_report(scored,tmp_path,monkeypatch):
    import household.state_retention_audit as module
    queue,path,pages=inputs(scored,tmp_path);output=tmp_path/'report';ticks=iter([0,181])
    monkeypatch.setattr(module.time,'monotonic',lambda:next(ticks,181))
    with pytest.raises(TimeoutError):main(args(queue,path,pages,output))
    assert not output.exists()
