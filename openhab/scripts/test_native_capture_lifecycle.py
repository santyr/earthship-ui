"""Owned capture-timer transitions retain inactive epochs and complete recovery."""
from pathlib import Path
from hashlib import sha256
import json,os,signal,subprocess,sys,time
import pytest
import household_native_lifecycle as life


def transition(tmp_path,remove=False):
    root=tmp_path/'units';root.mkdir(mode=0o700)
    old=tmp_path/'old';new=tmp_path/'new'
    old.mkdir(mode=0o700);new.mkdir(mode=0o700)
    from household_native_handoff import FILES
    for family in (old,new):
        for name in FILES.values():
            (family/name).write_bytes(b'original');(family/name).chmod(0o600)
        life.save(family/'family.json',dict(original_forecast_warm_clock='*-*-* *:04/5:45 UTC'))
    capture=old if remove else new
    (capture/'forecast-timer.conf').write_text('[Timer]\nOnCalendar=\nOnCalendar=*-*-* *:04/5:18 UTC\n')
    (capture/'forecast-timer.conf').chmod(0o600)
    a,b=life._targets(root,old),life._targets(root,new)
    for target,pin in b.items():
        p=Path(target);p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        if pin is not None:
            raw=(new/'forecast-timer.conf').read_bytes() if p.name=='zzzz-household-native-forecast-timer.conf' else b'original'
            p.write_bytes(raw);p.chmod(0o600)
    target=str(root/'thermal-provisional-forecast.timer.d/zzzz-household-native-forecast-timer.conf')
    before=dict(ActiveState='inactive',UnitFileState='enabled',FragmentPath=str(root/life.TIMERS[0]),DropInPaths=target if remove else '',
        TimersCalendar=['*-*-* *:04/5:18 UTC' if remove else '*-*-* *:04/5:45 UTC'],**{k:'unchanged' for k in life.TRANSITIONS})
    after=dict(before,DropInPaths='' if remove else target,TimersCalendar=['*-*-* *:04/5:45 UTC' if remove else '*-*-* *:04/5:18 UTC'])
    record=dict(request=dict(root=str(root)),paused={life.TIMERS[0]:before},old_targets=a,new_targets=b,new_family=str(new))
    return record,after,target


@pytest.mark.parametrize('remove',[False,True])
def test_exact_owned_timer_addition_and_removal_preserve_pause(tmp_path,remove):
    record,after,target=transition(tmp_path,remove)
    assert not life.same_pause(record['paused'][life.TIMERS[0]],after)
    assert life._owned_pause(record,life.TIMERS[0],after)
    assert life._matches(record['new_targets'])
    assert not life._matches(record['old_targets'])
    assert record['old_targets'][target] is None if not remove else record['new_targets'][target] is None


@pytest.mark.parametrize('damage',['restart','epoch','foreign_dropin','calendar','foreign_bytes','symlink','unsealed'])
def test_owned_transition_refuses_foreign_state(tmp_path,damage):
    record,after,target=transition(tmp_path)
    if damage=='restart':after['ActiveState']='active'
    elif damage=='epoch':after['InactiveEnterTimestampMonotonic']='different'
    elif damage=='foreign_dropin':after['DropInPaths']+=' /foreign.conf'
    elif damage=='calendar':after['TimersCalendar']=['*-*-* *:*:00 UTC']
    elif damage=='foreign_bytes':Path(target).write_bytes(b'foreign')
    elif damage=='symlink':Path(target).unlink();Path(target).symlink_to(tmp_path/'missing')
    else:record['new_family']=None
    assert not life._owned_pause(record,life.TIMERS[0],after)


def test_absent_owned_timer_is_not_a_dangling_symlink(tmp_path):
    target=tmp_path/'absent';assert life._matches({str(target):None})
    assert life._target_fingerprint(target) is None
    target.symlink_to(tmp_path/'missing')
    assert not life._matches({str(target):None})


@pytest.mark.parametrize('remove',[False,True])
@pytest.mark.parametrize('undo',[False,True])
def test_independent_manager_survives_capture_reload_and_recovers_complete_family(tmp_path,remove,undo):
    from test_native_activation_reservation import manager_fixture,wait_phase
    from household_native_handoff import FILES
    owner=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(60)'],start_new_session=True)
    manager=None
    try:
        root,targets=manager_fixture(tmp_path,owner)
        timer=root/('old/family/forecast-timer.conf' if remove else 'new/family/forecast-timer.conf')
        timer.write_text('[Timer]\nOnCalendar=\nOnCalendar=*-*-* *:04/5:18 UTC\n');timer.chmod(0o600)
        rows=life.read(root/'timers.json')
        target=root/'units/thermal-provisional-forecast.timer.d/zzzz-household-native-forecast-timer.conf'
        if remove:
            target.parent.mkdir(mode=0o700);target.write_bytes(timer.read_bytes());target.chmod(0o600)
        life.save(root/'new/family/family.json',dict(original_forecast_warm_clock='*-*-* *:04/5:45 UTC'))
        rows[life.TIMERS[0]].update(DropInPaths=str(target) if remove else '',TimersCalendar=['*-*-* *:04/5:18 UTC' if remove else '*-*-* *:04/5:45 UTC'])
        life.save(root/'timers.json',rows)
        manager=subprocess.Popen([sys.executable,'-B','-m','test_native_activation_manager_fixture',str(root),'watch'])
        wait_phase(root,'reserved')
        request=life.read(root/'reservation/request.json');request.update(phase='handoff',family=str(root/'new/family'));life.save(root/'reservation/request.json',request)
        wait_phase(root,'quiesced')
        for name,target in zip(FILES.values(),targets):(root/'units'/target).write_bytes((root/'new/family'/name).read_bytes())
        target=root/'units/thermal-provisional-forecast.timer.d/zzzz-household-native-forecast-timer.conf'
        if remove:target.unlink()
        else:
            target.parent.mkdir(mode=0o700);target.write_bytes(timer.read_bytes());target.chmod(0o600)
        rows=life.read(root/'timers.json');rows[life.TIMERS[0]].update(DropInPaths='' if remove else str(target),TimersCalendar=['*-*-* *:04/5:45 UTC' if remove else '*-*-* *:04/5:18 UTC']);life.save(root/'timers.json',rows)
        if undo:
            for name,path in zip(FILES.values(),targets):(root/'units'/path).write_bytes((root/'old/family'/name).read_bytes())
            if remove:target.write_bytes(timer.read_bytes());target.chmod(0o600)
            else:target.unlink()
        time.sleep(.6);assert manager.poll() is None
        os.killpg(owner.pid,signal.SIGKILL);owner.wait(timeout=5);manager.wait(timeout=5)
        result=subprocess.run([sys.executable,'-B','-m','test_native_activation_manager_fixture',str(root),'recover'],capture_output=True,text=True,timeout=10)
        assert result.returncode==0,result.stderr
        status=life.read(root/'reservation/status.json')
        assert status['phase']=='restored' and status['restored_family']==str(root/('old/family' if undo else 'new/family'))
        assert all(v['ActiveState']=='active' for v in life.read(root/'timers.json').values())
    finally:
        for child in (owner,manager):
            if child is not None and child.poll() is None:child.kill();child.wait()


@pytest.mark.parametrize('signum',[signal.SIGTERM,signal.SIGINT])
def test_cancellation_during_installer_undo_cannot_interrupt_restore(tmp_path,signum):
    script="""from pathlib import Path
import os,signal,sys,pytest
from test_household_native_install_composition import fixture
from household_native_lifecycle import cancellation_boundary
root=Path(sys.argv[1]);root.mkdir(mode=0o700);mp=pytest.MonkeyPatch()
module,out,base,family,previous,calls,current=fixture(root,mp)
paths=[base/'thermal-provisional-forecast.service.d/zzzz-household-cycle.conf',base/'thermal-provisional-score.service.d/zzzz-household-score.conf']
original={p:p.read_bytes() for p in paths};undoing=[False];fired=[False]
def fail(*a,**kw):undoing[0]=True;raise ValueError('post-install validation failed')
replace=module.deploy._replace_owned
def wrapped(*a,**kw):
 if undoing[0] and not fired[0]:
  fired[0]=True;os.kill(os.getpid(),int(sys.argv[2]))
 return replace(*a,**kw)
mp.setattr(module,'_verify_effective_family',fail);mp.setattr(module.deploy,'_replace_owned',wrapped)
try:
 with cancellation_boundary():module._reload_handoff(out,guard=lambda:None)
except ValueError as error:assert str(error)=='post-install validation failed'
else:raise AssertionError('expected failed installation')
assert fired[0] and all(p.read_bytes()==raw for p,raw in original.items())
assert all(v=='active' for v in current.values())
"""
    result=subprocess.run([sys.executable,'-B','-c',script,str(tmp_path/'child'),str(signum)],capture_output=True,text=True,timeout=15)
    assert result.returncode==0,result.stderr
