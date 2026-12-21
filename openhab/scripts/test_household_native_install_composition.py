"""Coordinated file/reload verification in a temporary unit-manager fixture."""
import pytest
from test_household_native_install_files import setup
from test_household_native_install_lifecycle import lifecycle
import household_cycle_deploy as deploy


def fixture(tmp_path,monkeypatch):
    module,out,base,family,previous=setup(tmp_path,monkeypatch)
    calls,current=lifecycle(monkeypatch)
    monkeypatch.setattr(module,'_verify_effective_family',lambda family,guard:guard() or {'status':'native_effective_family_verified'})
    return module,out,base,family,previous,calls,current


def test_history_reuse_spans_reload_with_cold_checks_before_reload_and_commit(tmp_path,monkeypatch):
    from pathlib import Path
    import household_dispatch_validation as history
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    cold=[];verify=module.family_api.verify
    monkeypatch.setattr(history,'_cold',lambda *a:(cold.append(len(calls)) or {'schema':'original'}))
    def verify_history(*args,**kwargs):
        history.historical_stage_record(Path('/historical'),'a'*64)
        return verify(*args,**kwargs)
    monkeypatch.setattr(module.family_api,'verify',verify_history)
    def effective(family,guard):
        assert len(cold)==2 and ('daemon-reload',) in calls
        verify_history(family,guard=guard);verify_history(family,guard=guard)
        assert len(cold)==2
        return {'status':'native_effective_family_verified'}
    monkeypatch.setattr(module,'_verify_effective_family',effective)
    module._reload_handoff(out,guard=lambda:None)
    assert len(cold)==3 and all(value=='active' for value in current.values())
    history.historical_stage_record(Path('/historical'),'a'*64)
    assert len(cold)==4  # No admission survives the invocation.


@pytest.mark.parametrize('enable_preparer',[False,True])
def test_history_change_after_reload_rolls_back_before_schedule_restore(tmp_path,monkeypatch,enable_preparer):
    from pathlib import Path
    import household_dispatch_validation as history
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    target=base/'thermal-provisional-score.service.d'/'zzzz-household-score.conf';old=target.read_bytes()
    changed=[False];verify=module.family_api.verify;undone=[]
    def cold(*args):
        if changed[0]:raise ValueError('historical original changed after reload')
        return {'schema':'original'}
    monkeypatch.setattr(history,'_cold',cold)
    def verify_history(*args,**kwargs):
        history.historical_stage_record(Path('/historical'),'a'*64)
        return verify(*args,**kwargs)
    monkeypatch.setattr(module.family_api,'verify',verify_history)
    def effective(family,guard):
        changed[0]=True
        verify_history(family,guard=guard)  # Warm reads must not replace final custody.
        return {'status':'native_effective_family_verified'}
    monkeypatch.setattr(module,'_verify_effective_family',effective)
    monkeypatch.setattr(module,'_enable_preparer',lambda *a,**kw:{'owned':'lease'})
    monkeypatch.setattr(module,'_undo_preparer_enable',lambda lease:undone.append(lease))
    with pytest.raises(ValueError,match='historical original changed after reload'):
        module._reload_handoff(out,guard=lambda:None,_activate_preparer=enable_preparer)
    assert target.read_bytes()==old and not (base/'thermal-native-geometry-prepare.service').exists()
    assert calls.count(('daemon-reload',))==2 and all(value=='active' for value in current.values())
    assert undone==([{'owned':'lease'}] if enable_preparer else [])
    with pytest.raises(ValueError):history.historical_stage_record(Path('/historical'),'a'*64)


def test_installs_reloads_verifies_and_restores_original_schedules(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    result=module._reload_handoff(out,guard=lambda:None)
    assert result['status']=='native_definitions_verified' and result['new_preparer_timer_enabled'] is False
    assert calls.count(('daemon-reload',))==1
    assert ('restart','thermal-provisional-forecast.service') not in calls
    assert all(value=='active' for value in current.values())
    assert (base/'thermal-native-geometry-prepare.service').read_bytes()==(family/'thermal-native-geometry-prepare.service').read_bytes()


def test_bad_effective_definition_restores_files_reloads_and_restores_schedules(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    target=base/'thermal-provisional-forecast.service.d'/'zzzz-household-cycle.conf';old=target.read_bytes()
    def refuse(*a,**kw):raise ValueError('effective definition differs')
    monkeypatch.setattr(module,'_verify_effective_family',refuse)
    with pytest.raises(ValueError,match='definition differs'):module._reload_handoff(out,guard=lambda:None)
    assert target.read_bytes()==old and not (base/'thermal-native-geometry-prepare.service').exists()
    assert calls.count(('daemon-reload',))==2 and all(value=='active' for value in current.values())


def test_reload_failure_restores_files_and_attempts_old_definition_reload(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    target=base/'thermal-provisional-score.service.d'/'zzzz-household-score.conf';old=target.read_bytes();original=deploy._systemctl;reloads=[]
    def fail(*args):
        if args==('daemon-reload',):
            reloads.append(1)
            if len(reloads)==1:raise ValueError('reload failed')
        return original(*args)
    monkeypatch.setattr(deploy,'_systemctl',fail)
    with pytest.raises(ValueError,match='reload failed'):module._reload_handoff(out,guard=lambda:None)
    assert target.read_bytes()==old and len(reloads)==2 and all(value=='active' for value in current.values())


def test_effective_failure_preserves_concurrent_operator_change(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    target=base/'thermal-provisional-score.service.d'/'zzzz-household-score.conf'
    def change(*a,**kw):target.write_bytes(b'operator override');raise ValueError('concurrent edit')
    monkeypatch.setattr(module,'_verify_effective_family',change)
    with pytest.raises(ValueError):module._reload_handoff(out,guard=lambda:None)
    assert target.read_bytes()==b'operator override' and all(value=='inactive' for value in current.values())


def test_initial_guard_refusal_has_no_manager_or_file_side_effect(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    def refuse():raise ValueError('admission expired')
    with pytest.raises(ValueError):module._reload_handoff(out,guard=refuse)
    assert not any(isinstance(call,tuple) for call in calls)
    assert not (base/'thermal-native-geometry-prepare.service').exists()


def test_failed_restored_reload_keeps_timers_quiescent(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch);original=deploy._systemctl
    def fail(*args):
        if args==('daemon-reload',):raise ValueError('manager unavailable')
        return original(*args)
    monkeypatch.setattr(deploy,'_systemctl',fail)
    with pytest.raises(ValueError,match='manager unavailable'):module._reload_handoff(out,guard=lambda:None)
    assert all(value=='inactive' for value in current.values())


def test_activation_enables_preparer_after_verification_before_schedule_restore(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch);events=[]
    def verify(family,guard):
        guard();events.append('verify');return {'status':'native_effective_family_verified'}
    def enable(root,guard):
        assert all(value=='inactive' for value in current.values())
        assert root==base and events==['verify']
        events.append('enable');guard();return {'lease':'owned'}
    monkeypatch.setattr(module,'_verify_effective_family',verify)
    monkeypatch.setattr(module,'_enable_preparer',enable)
    result=module._activate_handoff(out,guard=lambda:None)
    assert result['status']=='native_family_activated' and result['new_preparer_timer_enabled'] is True
    assert events==['verify','enable'] and all(value=='active' for value in current.values())


def test_clean_activation_failure_restores_original_definitions_and_schedules(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    target=base/'thermal-provisional-score.service.d'/'zzzz-household-score.conf';old=target.read_bytes()
    def refuse(*a,**kw):raise ValueError('activation failed cleanly')
    monkeypatch.setattr(module,'_enable_preparer',refuse)
    with pytest.raises(ValueError,match='activation failed cleanly'):module._activate_handoff(out,guard=lambda:None)
    assert target.read_bytes()==old and not (base/'thermal-native-geometry-prepare.timer').exists()
    assert all(value=='active' for value in current.values())


def test_uncertain_preparer_cleanup_preserves_installed_definitions_and_stopped_schedules(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    def refuse(*a,**kw):raise module.PreparerReconciliationRequired('cleanup unproven')
    monkeypatch.setattr(module,'_enable_preparer',refuse)
    with pytest.raises(ValueError,match='cleanup unproven'):module._activate_handoff(out,guard=lambda:None)
    assert (base/'thermal-native-geometry-prepare.timer').read_bytes()==(family/'thermal-native-geometry-prepare.timer').read_bytes()
    assert all(value=='inactive' for value in current.values())


def test_guard_failure_after_enable_undoes_preparer_before_unit_files(tmp_path,monkeypatch):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch);enabled=False;undone=[]
    def enable(root,guard):
        nonlocal enabled
        enabled=True;return {'lease':'owned'}
    def guard():
        if enabled:raise ValueError('epoch expired after enable')
    def undo(lease):
        assert lease=={'lease':'owned'}
        assert (base/'thermal-native-geometry-prepare.timer').exists()
        undone.append(lease)
    monkeypatch.setattr(module,'_enable_preparer',enable);monkeypatch.setattr(module,'_undo_preparer_enable',undo)
    with pytest.raises(ValueError,match='epoch expired after enable'):module._activate_handoff(out,guard=guard)
    assert len(undone)==1 and not (base/'thermal-native-geometry-prepare.timer').exists()
    assert all(value=='active' for value in current.values())


@pytest.mark.parametrize('finish', [23.971, 25.738, 30.0, 50.75])
def test_common_writer_finishes_before_reload(tmp_path, monkeypatch, finish):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    # Simulated times from handoff creation. Validation took about 16 s.
    # Starting a ten-second drain before that work would abort the upgrade.
    elapsed=[0.]
    monkeypatch.setattr(module,'_uses_common_writer',lambda family:True,raising=False)
    monkeypatch.setattr(module,'monotonic',lambda:elapsed[0],raising=False)
    monkeypatch.setattr(module,'sleep',lambda seconds:elapsed.__setitem__(0,elapsed[0]+seconds),raising=False)
    verify=module.handoff_api.verify_installation
    def validate(*args,**kwargs):
        result=verify(*args,**kwargs)
        elapsed[0]+=16
        return result
    monkeypatch.setattr(module.handoff_api,'verify_installation',validate)
    original=deploy._service_state
    def service(path):
        if path.name!='household-calibrated-energy.service':
            return original(path)
        calls.append(('publisher',elapsed[0]))
        if elapsed[0]<finish:
            return dict(ActiveState='activating',MainPID='31')
        return dict(ActiveState='inactive',MainPID='0')
    monkeypatch.setattr(deploy,'_service_state',service)
    module._reload_handoff(out,guard=lambda:None)
    reads=[item for item in calls if item[0]=='publisher']
    assert finish<=elapsed[0]<finish+.25
    assert reads[-2:]==[('publisher',elapsed[0])]*2
    assert calls.index(('daemon-reload',))>calls.index(reads[-1])
    assert not any('household-calibrated-energy.service' in item for item in calls)


@pytest.mark.parametrize('busy_at', ['before', 'commit'])
def test_busy_publisher_preserves_original_files_without_reload(tmp_path, monkeypatch, busy_at):
    module,out,base,family,previous,calls,current=fixture(tmp_path,monkeypatch)
    before={p:p.read_bytes() for p in base.rglob('*') if p.is_file()}
    elapsed=[0.]
    monkeypatch.setattr(module,'_uses_common_writer',lambda family:True,raising=False)
    monkeypatch.setattr(module,'monotonic',lambda:elapsed[0],raising=False)
    monkeypatch.setattr(module,'sleep',lambda seconds:elapsed.__setitem__(0,elapsed[0]+seconds),raising=False)
    original=deploy._service_state
    def service(path):
        if path.name!='household-calibrated-energy.service':
            return original(path)
        if busy_at=='commit' and not (base/'thermal-native-geometry-prepare.service').exists():
            return dict(ActiveState='inactive',MainPID='0')
        return dict(ActiveState='activating',MainPID='31')
    monkeypatch.setattr(deploy,'_service_state',service)
    with pytest.raises(TimeoutError,match='common publisher'):
        module._reload_handoff(out,guard=lambda:None)
    assert elapsed[0]==(35 if busy_at=='before' else 0)
    assert ('daemon-reload',) not in calls
    assert all(v=='active' for v in current.values())
    assert before=={p:p.read_bytes() for p in base.rglob('*') if p.is_file()}


def test_common_publisher_wait_respects_original_deadline(monkeypatch):
    import household_native_install as module
    assert not module._uses_common_writer({})
    assert not module._uses_common_writer({'common_capture':None})
    assert module._uses_common_writer({'common_capture':{'enabled':True}})
    seen=[]
    def guard():
        if seen:
            raise TimeoutError('original activation deadline')
    def lookup(path):
        seen.append(path.name)
        return dict(ActiveState='inactive',MainPID='0')
    monkeypatch.setattr(deploy,'_service_state',lookup)
    with pytest.raises(TimeoutError,match='original activation deadline'):
        module._wait_for_common_writer(guard=guard,wait=True)
    assert seen==['household-calibrated-energy.service']
