"""Original selected driver dispatches only physical collection in source mode."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import pytest
from household.codec import canonical,loads


def setup(tmp_path,monkeypatch):
    import household_cycle as cycle
    import household_cycle_sources as sources
    import household_cycle_deploy as deploy
    import household_cycle_resources as resources
    import household_cycle_pressure as pressure
    import native_thermal_live as native
    import native_thermal_forecast as forecast
    from test_household_cycle_driver import setup as original_setup
    cycle,config,_,calls=original_setup(tmp_path,monkeypatch)
    now=datetime(2026,11,3,2,0,tzinfo=timezone.utc);issue=now+timedelta(seconds=15)
    monkeypatch.setattr(cycle,'__file__',str(tmp_path/'sources/openhab/scripts/household_cycle.py'))
    def verify(stage,*,expected_deployment_sha256):
        assert stage==tmp_path and expected_deployment_sha256=='a'*64
        calls.append('stage_verified');return {'code_revision':'e'*40}
    monkeypatch.setattr(deploy,'verify_stage',verify)
    def forbidden(*a,**kw):pytest.fail('physical-only driver entered forecasting')
    monkeypatch.setattr(cycle,'run_cycle',forbidden)
    monkeypatch.setattr(native,'publish_cycle',forbidden)
    monkeypatch.setattr(forecast,'_numeric',forbidden)
    def collect(**kw):
        assert kw['points_path']==tmp_path/'points.json' and kw['issue']==issue
        assert 0<kw['remaining']()<=10;kw['guard']();calls.append('physical_collected')
        return {'original':'source-only'}
    monkeypatch.setattr(sources,'collect_retained_physical_points',collect)
    args=dict(config_path=config,forecast_config=tmp_path/'forecast.json',code_revision='e'*40,
        stage=tmp_path,deployment_sha256='a'*64,points_path=tmp_path/'points.json',issue=issue,clock=lambda:now)
    return cycle,args,calls


def test_source_driver_keeps_stage_guards_and_never_calls_forecast(tmp_path,monkeypatch):
    cycle,args,calls=setup(tmp_path,monkeypatch)
    result=cycle.collect_source_points(**args)
    assert result['sources']=={'original':'source-only'}
    assert result['retained_history_points_reused'] is True and result['shared_current_point_queries']==0
    assert calls.count('stage_verified')==2 and calls.count('physical_collected')==1
    assert calls.index('resources')<calls.index('stage_verified')<calls.index('physical_collected')
    assert 'published' not in calls and 'withdrawn' not in calls


@pytest.mark.parametrize('damage',['location','config','forecast','revision','issue','naive'])
def test_wrong_original_stage_or_issue_cannot_collect(tmp_path,monkeypatch,damage):
    cycle,args,calls=setup(tmp_path,monkeypatch)
    if damage=='location':args['stage']=tmp_path/'different-stage'
    elif damage=='config':args['config_path']=tmp_path/'different-cycle.json'
    elif damage=='forecast':args['forecast_config']=tmp_path/'different-forecast.json'
    elif damage=='revision':args['code_revision']='f'*40
    elif damage=='issue':args['issue']+=timedelta(minutes=5)
    else:args['issue']=args['issue'].replace(tzinfo=None)
    with pytest.raises(ValueError):cycle.collect_source_points(**args)
    assert 'physical_collected' not in calls


@pytest.mark.parametrize('damage',['cycle','forecast'])
def test_config_changes_after_collection_refuse_original_frame(tmp_path,monkeypatch,damage):
    cycle,args,calls=setup(tmp_path,monkeypatch)
    import household_cycle_sources as sources
    collect=sources.collect_retained_physical_points
    def changed(**kw):
        result=collect(**kw)
        args['config_path' if damage=='cycle' else 'forecast_config'].write_bytes(b'changed original configuration')
        return result
    monkeypatch.setattr(sources,'collect_retained_physical_points',changed)
    with pytest.raises(ValueError):cycle.collect_source_points(**args)


def test_cli_source_mode_does_not_enter_normal_cycle(tmp_path,monkeypatch,capsys):
    import household_cycle as cycle
    calls=[]
    def physical(config,**kw):
        calls.append((config,kw));return {'sources':{'original':'physical'}}
    monkeypatch.setattr(cycle,'collect_source_points',physical)
    monkeypatch.setattr(cycle,'run_cycle',lambda *a,**kw:pytest.fail('source CLI ran forecast cycle'))
    argv=['--config',str(tmp_path/'cycle.json'),'--forecast-config',str(tmp_path/'forecast.json'),
        '--code-revision','e'*40,'--stage',str(tmp_path),'--deployment-sha256','a'*64,
        '--source-points',str(tmp_path/'points.json'),'--source-issue','2026-11-03T02:00:15+00:00']
    assert cycle.main(argv)==0
    assert loads(capsys.readouterr().out)['sources']=={'original':'physical'}
    assert calls[0][1]['issue'].utcoffset()==timedelta(0)
    assert cycle.main(argv[:-2])==1
    assert len(calls)==1


def test_stage_admission_consumes_original_ten_second_allowance(tmp_path,monkeypatch):
    cycle,args,calls=setup(tmp_path,monkeypatch)
    import household_cycle_deploy as deploy
    elapsed=[0.];verify=deploy.verify_stage
    monkeypatch.setattr(cycle.time,'monotonic',lambda:elapsed[0])
    def slow_stage(*a,**kw):
        result=verify(*a,**kw);elapsed[0]=10.01;return result
    monkeypatch.setattr(deploy,'verify_stage',slow_stage)
    with pytest.raises(ValueError,match='deadline'):cycle.collect_source_points(**args)
    assert 'physical_collected' not in calls


def test_oversized_physical_reply_cannot_be_returned(tmp_path,monkeypatch):
    cycle,args,calls=setup(tmp_path,monkeypatch)
    import household_cycle_sources as sources
    monkeypatch.setattr(sources,'collect_retained_physical_points',lambda **kw:{'large':'x'*cycle.MAX_SOURCE_BYTES})
    with pytest.raises(ValueError,match='bounded original physical'):cycle.collect_source_points(**args)
