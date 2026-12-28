"""Battery freshness must not depend on growing thermal report replay cost."""
from datetime import timedelta
import pytest
from test_native_serving_score_driver import fixture


@pytest.mark.parametrize('fails',[False,True])
def test_battery_slot_refreshes_without_reading_or_scoring_thermal_model(tmp_path,monkeypatch,fails):
    c,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,8)
    import household_battery_score as battery
    monkeypatch.setattr(c,'score_with_report',lambda *a,**kw:pytest.fail('independent battery slot ran thermal work'))
    class Pressure:
        def check(self):pass
    monkeypatch.setattr(c,'production_pressure_monitor',lambda:Pressure())
    def work(**kwargs):
        assert kwargs['stage']==stage and kwargs['historical']==[] and kwargs['deadline']==120
        kwargs['guard']();calls.append('battery')
        if fails:raise ValueError('private connection detail')
        return {'status':'battery_performance_refreshed','count':12,'automatic_actuation':False}
    monkeypatch.setattr(battery,'run',work)
    result=c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100.)
    assert result['status']==('waiting' if fails else 'monitoring_refreshed')
    assert calls.count('battery')==1 and 'read_model' not in calls and 'selected' not in calls and calls[-1]=='unlocked'
    assert result['battery_outcomes']['status']==('deferred' if fails else 'battery_performance_refreshed')
    assert 'private connection detail' not in str(result)


def test_new_timer_role_preserves_thermal_slots_and_uses_only_its_extra_opportunity():
    import household_forecast_score as c
    from datetime import datetime,timezone
    roles={m:c.score_role(datetime(2026,10,15,12,m,20,tzinfo=timezone.utc)) for m in range(20)}
    assert [m for m,r in roles.items() if r=='current']==[1,11]
    assert [m for m,r in roles.items() if r=='historical']==[6,16]
    assert [m for m,r in roles.items() if r=='legacy']==[]
    assert [m for m,r in roles.items() if r=='battery']==[8,18]


def test_independent_slot_detects_changed_configuration_before_return(tmp_path,monkeypatch):
    c,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,8)
    import household_battery_score as battery
    class Pressure:
        def check(self):pass
    monkeypatch.setattr(c,'production_pressure_monitor',lambda:Pressure())
    def changed(**kw):config.write_text('{}');return {'status':'battery_performance_refreshed','count':1}
    monkeypatch.setattr(battery,'run',changed)
    with pytest.raises(ValueError):c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100.)


def test_effective_family_requires_independent_calendar_when_current_stage_declares_it(tmp_path,monkeypatch):
    import household_native_family as family
    from test_native_serving_effective import fixture as effective
    monkeypatch.setattr(family,'_extended_score_window',lambda stage:True)
    monkeypatch.setattr(family,'_independent_battery_slot',lambda stage:True,raising=False)
    install,output,pin,states=effective(tmp_path,monkeypatch)
    states['thermal-provisional-score.service']['TimeoutStartUSec']='2min 10s'
    states['thermal-provisional-score.timer']['TimersCalendar']=['*-*-* *:01/5:00 UTC','*-*-* *:08/10:20 UTC']
    assert install._verify_effective_family(output,guard=lambda:None)['deployment_sha256']==pin
    states['thermal-provisional-score.timer']['TimersCalendar']=['*-*-* *:01/5:00 UTC']
    with pytest.raises(ValueError):install._verify_effective_family(output,guard=lambda:None)


def test_only_explicit_new_stages_add_the_battery_alarm_and_preserve_forecast_definitions(tmp_path):
    import household_native_family as family
    stage=tmp_path/'stage';scripts=stage/'sources/openhab/scripts';scripts.mkdir(parents=True)
    source=scripts/'household_forecast_score.py';source.write_text('SCORE_LIFETIME_SECONDS = 120\nSCORE_CURRENT_PERIOD_MINUTES = 10\n')
    (scripts/'household_cycle.py').write_text('# original driver\n')
    template=stage/'service.conf';template.write_text('[Service]\nExecStart=/usr/bin/python3 driver.py --stage '+str(stage)+'\n');template.chmod(0o600)
    old=family._render(stage,stage/'config.json',stage/'libraries.json',deployment_sha256='a'*64)
    assert old['score-timer.conf']==b'[Timer]\nOnCalendar=\nOnCalendar=*-*-* *:01/5:00 UTC\n'
    source.write_text(source.read_text()+'BATTERY_SCORE_PERIOD_MINUTES = 10\nBATTERY_SCORE_OFFSET_MINUTE = 8\nBATTERY_SCORE_OFFSET_SECOND = 20\n')
    with pytest.raises(ValueError):family._render(stage,stage/'config.json',stage/'libraries.json',deployment_sha256='a'*64)
    (scripts/'household_battery_score.py').write_text('# sealed producer\n')
    new=family._render(stage,stage/'config.json',stage/'libraries.json',deployment_sha256='a'*64)
    assert new['score-timer.conf']==b'[Timer]\nOnCalendar=\nOnCalendar=*-*-* *:01/5:00 UTC\nOnCalendar=*-*-* *:08/10:20 UTC\n'
    assert {k:v for k,v in new.items() if k!='score-timer.conf'}=={k:v for k,v in old.items() if k!='score-timer.conf'}


@pytest.mark.parametrize('damage',['elapsed','forecast_warm'])
def test_independent_work_cannot_escape_its_final_deadline_or_forecast_margin(tmp_path,monkeypatch,damage):
    c,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,8)
    import household_battery_score as battery
    ticks=[100.];wall=[now]
    class Pressure:
        def check(self):pass
    monkeypatch.setattr(c,'production_pressure_monitor',lambda:Pressure())
    def overrun(**kw):
        if damage=='elapsed':ticks[0]=146.
        else:wall[0]=now+timedelta(seconds=76)
        return {'status':'battery_performance_refreshed','count':1}
    monkeypatch.setattr(battery,'run',overrun)
    with pytest.raises(ValueError,match='battery opportunity elapsed'):
        c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:wall[0],monotonic=lambda:ticks[0])


@pytest.mark.parametrize('setup',['stage','dispatch'])
@pytest.mark.parametrize('elapsed',[20.,46.])
def test_setup_uses_original_battery_deadline_without_renewing_it(tmp_path,monkeypatch,setup,elapsed):
    c,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,8)
    import household_battery_score as battery
    import household_cycle_deploy as deploy
    ticks=[100.]
    class Pressure:
        def check(self):pass
    monkeypatch.setattr(c,'production_pressure_monitor',lambda:Pressure())
    if setup=='stage':
        original=deploy.verify_stage
        def slow(*a,**kw):
            result=original(*a,**kw)
            if calls.count('stage_verified')==1:ticks[0]+=elapsed
            return result
        monkeypatch.setattr(deploy,'verify_stage',slow)
    else:
        original=c.read_score_dispatch
        def slow(*a,**kw):
            result=original(*a,**kw);ticks[0]+=elapsed;kw['guard']();return result
        monkeypatch.setattr(c,'read_score_dispatch',slow)
    def work(**kw):
        assert kw['deadline']==135.,'battery budget restarted after setup'
        calls.append('battery');kw['guard']()
        return {'status':'battery_performance_refreshed','count':1}
    monkeypatch.setattr(battery,'run',work)
    if elapsed>45:
        with pytest.raises(ValueError):
            c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:ticks[0])
        assert 'battery' not in calls and 'locked' not in calls
    else:
        assert c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:ticks[0])['status']=='monitoring_refreshed'
        assert calls.count('battery')==1


@pytest.mark.parametrize('fails',[False,True])
def test_optional_captured_PV_failure_preserves_existing_battery_result(tmp_path,monkeypatch,fails):
    c,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,8)
    import household_battery_score as battery
    import household_pv_score as pv
    (stage/'sources/openhab/scripts/household_pv_score.py').write_text('# optional captured-PV producer\n')
    class Pressure:
        def check(self):pass
    monkeypatch.setattr(c,'production_pressure_monitor',lambda:Pressure())
    monkeypatch.setattr(battery,'run',lambda **kw:{'status':'battery_performance_refreshed','count':2,'automatic_actuation':False})
    def work(**kw):
        assert kw['stage']==stage and kw['deadline']<=135
        kw['guard']()
        if fails:raise ValueError('private meter connection details')
        return dict(status='captured_pv_performance_refreshed',count=1,automatic_actuation=False)
    monkeypatch.setattr(pv,'run',work)
    result=c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100.)
    assert result['battery_outcomes']['count']==2 and result['status']=='monitoring_refreshed'
    assert result['captured_pv_outcomes']['status']==('deferred' if fails else 'captured_pv_performance_refreshed')
    assert 'private meter connection details' not in str(result) and result['automatic_actuation'] is False


def test_staggered_native_score_preserves_legacy_and_battery_calendars(tmp_path):
    import household_native_family as family
    stage = tmp_path / 'stage'
    scripts = stage / 'sources/openhab/scripts'
    scripts.mkdir(parents=True)
    scorer = scripts / 'household_forecast_score.py'
    legacy = ('SCORE_LIFETIME_SECONDS = 120\nSCORE_CURRENT_PERIOD_MINUTES = 10\n'
              'BATTERY_SCORE_PERIOD_MINUTES = 10\nBATTERY_SCORE_OFFSET_MINUTE = 8\n'
              'BATTERY_SCORE_OFFSET_SECOND = 20\n')
    (scripts / 'household_battery_score.py').write_text('# pinned producer\n')
    (scripts / 'household_cycle.py').write_text('# driver\n')
    template = stage / 'service.conf'
    template.write_text(f'[Service]\nExecStart=/usr/bin/python3 driver.py --stage {stage}\n')
    template.chmod(0o600)

    def render(text):
        scorer.write_text(text)
        return family._render(stage, stage / 'config.json', stage / 'libraries.json',
                              deployment_sha256='a'*64)

    original = render(legacy)
    marker = 'NATIVE_SCORE_OFFSET_SECOND = 40\n'
    changed = render(legacy + marker)
    assert changed.pop('score-timer.conf') == (
        b'[Timer]\nOnCalendar=\nOnCalendar=*-*-* *:01/5:40 UTC\nOnCalendar=*-*-* *:08/10:20 UTC\n')
    assert {**changed, 'score-timer.conf': original['score-timer.conf']} == original
    for invalid in (marker * 2, marker.replace('40', '59')):
        with pytest.raises(ValueError, match='scoring offset'):
            render(legacy + invalid)
    assert render(legacy) == original


def test_delayed_start_keeps_score_rotation_and_issue_boundary(tmp_path):
    from datetime import datetime, timedelta, timezone
    import household_forecast_score as score
    import household_native_family as family
    from thermal_model.native_operational_io import _next_issue
    from pathlib import Path
    scripts = tmp_path / 'sources/openhab/scripts'
    scripts.mkdir(parents=True)
    for name in ('household_forecast_score.py', 'household_battery_score.py'):
        (scripts / name).write_bytes(Path(score.__file__).with_name(name).read_bytes())
    _add_shared_launcher(scripts)
    assert family._score_calendars(tmp_path) == [
        '*-*-* *:01/5:00 UTC', '*-*-* *:08/10:20 UTC']
    dispatch = dict(historical=list(range(39)))
    start = datetime(2026, 11, 1, 7, 1, tzinfo=timezone.utc)
    for slot in range(96):
        old = start + timedelta(minutes=5*slot)
        new = old + timedelta(seconds=score.NATIVE_SCORE_LAUNCH_SECOND)
        assert score.score_role(old) == score.score_role(new)
        assert score.native_score_selection(dispatch, old) == score.native_score_selection(dispatch, new)
        assert _next_issue(old) == _next_issue(new)
        assert _next_issue(new) - timedelta(seconds=135) - new == timedelta(seconds=80)


def test_effective_timer_rejects_previous_offset_on_new_family(tmp_path, monkeypatch):
    import household_native_family as family
    from test_native_serving_effective import fixture as effective
    monkeypatch.setattr(family, '_extended_score_window', lambda stage: True)
    desired = ['*-*-* *:01/5:40 UTC', '*-*-* *:08/10:20 UTC']
    monkeypatch.setattr(family, '_score_calendars', lambda stage: desired)
    install, output, pin, states = effective(tmp_path, monkeypatch)
    states['thermal-provisional-score.service']['TimeoutStartUSec'] = '2min 10s'
    target = states['thermal-provisional-score.timer']
    target['TimersCalendar'] = desired.copy()
    assert install._verify_effective_family(output, guard=lambda: None)['deployment_sha256'] == pin
    target['TimersCalendar'][0] = '*-*-* *:01/5:00 UTC'
    with pytest.raises(ValueError):
        install._verify_effective_family(output, guard=lambda: None)


def _add_shared_launcher(scripts):
    from pathlib import Path
    for name in ('cycle_resources', 'job_run', 'job_launch', 'job_pool', 'job_budget', 'job_start'):
        source = Path(__file__).with_name('household_' + name + '.py')
        (scripts / source.name).write_bytes(source.read_bytes())


def test_new_score_release_keeps_archive_trigger_bytes(tmp_path):
    from pathlib import Path
    import household_native_family as family
    scripts = tmp_path / 'sources/openhab/scripts'
    scripts.mkdir(parents=True)
    _add_shared_launcher(scripts)
    for name in ('household_battery_score.py', 'household_cycle.py'):
        (scripts / name).write_bytes(Path(__file__).with_name(name).read_bytes())
    template = tmp_path / 'service.conf'
    template.write_text(f'[Service]\nExecStart=/usr/bin/python3 driver.py --stage {tmp_path}\n')
    template.chmod(0o600)
    scorer = scripts / 'household_forecast_score.py'
    def render(marker):
        scorer.write_text('SCORE_LIFETIME_SECONDS = 120\nSCORE_CURRENT_PERIOD_MINUTES = 10\n'
                          'BATTERY_SCORE_PERIOD_MINUTES = 10\nBATTERY_SCORE_OFFSET_MINUTE = 8\n'
                          'BATTERY_SCORE_OFFSET_SECOND = 20\n' + marker)
        return family._render(tmp_path, tmp_path/'config.json', tmp_path/'libs.json', deployment_sha256='a'*64)
    before = render('')
    marker = 'NATIVE_SCORE_LAUNCH_SECOND = 40\ndef _launch_native_score(command): pass\n'
    after = render(marker)
    option = f'/usr/bin/python3 {scorer} --defer-admission '.encode()
    assert after['score.conf'].count(option) == 1
    after['score.conf'] = after['score.conf'].replace(option, b'')
    assert before == after
    for invalid in (marker*2, marker.replace('40', '41'), marker+'NATIVE_SCORE_OFFSET_SECOND = 40\n'):
        with pytest.raises(ValueError):
            render(invalid)
    with pytest.raises(ValueError, match='launcher'):
        render(marker.splitlines()[0] + '\n')


@pytest.mark.parametrize('start,delay', [(60,40), (375.5,24.5), (100,0), (110,0), (500,0), (0,0)])
def test_wait_targets_only_thermal_minutes(start, delay, monkeypatch):
    import os
    import household_forecast_score as score
    calls, waits = [], []
    monkeypatch.setattr(os, 'execv', lambda path, args: calls.append((path,args)))
    command = _score_command()
    score._launch_native_score(command, clock=lambda: start+sum(waits), sleep=waits.append)
    assert waits == ([delay] if delay else [])
    assert calls == [('/usr/bin/python3', _score_command())]


def _score_command():
    from pathlib import Path
    return ['/usr/bin/python3',str(Path(__file__).with_name('household_job_run.py')),
            '--production','--minimum-mib','256','--preferred-mib','768','--tasks','24',
            '--seconds','120','--','/opt/python',str(Path(__file__).with_name('household_forecast_score.py')),
            '--config','/config','--stage','/stage']


def test_wait_rejects_wrong_job_and_clock_jumps(monkeypatch):
    import os
    import household_forecast_score as score
    monkeypatch.setattr(os,'execv',lambda *a: pytest.fail('unexpected launch'))
    for index in (0,1,2,11,13,14):
        command = _score_command()
        command[index] = 'other'
        with pytest.raises(ValueError):
            score._launch_native_score(command,clock=lambda:100)
    for end in (50,120):
        clock = iter([60,end])
        with pytest.raises(ValueError, match='slot changed'):
            score._launch_native_score(_score_command(), clock=lambda: next(clock), sleep=lambda delay: None)


def test_entrypoint_passes_full_launcher_command(monkeypatch):
    import household_forecast_score as score
    seen = []
    monkeypatch.setattr(score, '_launch_native_score', seen.append)
    score.main(['--defer-admission', *_score_command()])
    assert seen == [_score_command()]
