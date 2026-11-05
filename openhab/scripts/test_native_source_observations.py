"""Source-only observation transitions; manager/model boundaries are doubled."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import time
import pytest
import household_native_source_upgrade as upgrade
import household_native_lifecycle as lifecycle
import household_native_training as training
from test_native_observation_training import case,transition


def scope(case,mode):
    body,_=transition(case)
    refs=dict(previous=None if mode=='enable' else body['previous'],
        selected=None if mode=='remove' else body['selected'])
    return dict(observation_schedules=refs),SimpleNamespace(data=dict(manage_observations=True,
        previous_observation_schedule=refs['previous']))


@pytest.mark.parametrize('mode',['enable','preserve','remove'])
def test_source_schedule_options_bind_exact_reserved_previous_and_target(case,mode):
    context,reservation=scope(case,mode)
    quiesce,handoff=upgrade.source_observation_options(context,reservation,previous=case.previous,
        selection=case.selection,guard=lambda:None)
    expected=None if mode=='remove' else case.run/'observation-schedule'
    assert quiesce==dict(observation_schedule=expected)
    assert handoff==dict(observation_schedule=expected,
        previous_observation_schedule=None if mode=='enable' else case.capture)


def test_legacy_source_options_keep_original_kwargs(case):
    assert upgrade.source_observation_options({},SimpleNamespace(data={}),previous=case.previous,
        selection=case.selection,guard=lambda:None)==({},{})


@pytest.mark.parametrize('damage',['missing','unreserved','previous','unknown_role','null_scope','empty',
    'extra_reference','manifest_pin','unit','family','deployment','guard'])
def test_source_schedule_scope_refuses_changed_or_unowned_bindings(case,damage):
    context,reservation=scope(case,'preserve');refs=context['observation_schedules'];guard=lambda:None
    if damage=='missing':context={}
    elif damage=='unreserved':reservation.data={}
    elif damage=='previous':reservation.data['previous_observation_schedule']=refs['selected']
    elif damage=='unknown_role':refs['retry']=True
    elif damage=='null_scope':context['observation_schedules']=None
    elif damage=='empty':context['observation_schedules']=dict(previous=None,selected=None);reservation.data['previous_observation_schedule']=None
    elif damage=='extra_reference':refs['selected']['approved']=True
    elif damage=='manifest_pin':refs['selected']['sha256']='f'*64
    elif damage=='unit':(case.run/'observation-schedule/household-observation-capture.timer').write_bytes(b'changed')
    elif damage=='family':(case.family/'family.json').write_bytes(b'changed')
    elif damage=='deployment':case.selection['deployment_sha256']='f'*64
    else:
        def guard():raise TimeoutError('original guard expired')
    with pytest.raises((ValueError,TimeoutError,OSError)):
        upgrade.source_observation_options(context,reservation,previous=case.previous,selection=case.selection,guard=guard)


@pytest.mark.parametrize('mode',['enable','preserve','remove','legacy','scope_mismatch','changed_context','changed_after_pause','changed_after_handoff'])
def test_actual_source_entry_propagates_schedules_and_refuses_before_install(case,monkeypatch,mode):
    from datetime import datetime,timedelta,timezone
    import subprocess
    import household_cycle_deploy as deploy
    import household_native_family as family
    import household_native_handoff as handoff
    import household_native_install as install
    import native_thermal_live as live
    import household_native_geometry_prepare as geometry
    import thermal_model.native_operational_io as operational
    import thermal_model.capture_guard as locks
    context,prepared=scope(case,'preserve' if mode in ('scope_mismatch','changed_context','legacy') else mode)
    if mode=='legacy':context={};prepared.data={}
    context.update(previous=case.previous,selection=case.selection)
    training.save(case.run/'activation-input.json',context)
    training.save(case.run/'final-config.json',dict(shared_lock=str(case.run/'lock')))
    original=case.run/'geometry.json';training.save(original,{'synthetic':'numerical boundary'})
    reservation=object.__new__(lifecycle.Reservation)
    reservation.data=dict(prepared.data,run=str(case.run),previous=case.previous,expires=time.monotonic()+120)
    if mode=='scope_mismatch':reservation.data['previous_observation_schedule']=None
    reservation.request=case.run/'request.json';reservation.check=lambda:None;calls=[]
    def waited(phase):
        calls.append(('quiesce',phase))
        if mode=='changed_after_pause':training.save(case.run/'activation-input.json',dict(context,extra=True))
    reservation.wait=waited
    monkeypatch.setenv('EARTHSHIP_NATIVE_RESERVATION',str(case.run))
    monkeypatch.setattr(lifecycle,'attach',lambda *a,**kw:reservation)
    monkeypatch.setattr(upgrade,'__file__',str(Path(case.selection['stage'])/'sources/openhab/scripts/household_native_source_upgrade.py'))
    monkeypatch.setattr(training,'RamGuard',lambda **kw:lambda:None)
    issue=datetime.now(timezone.utc)+timedelta(minutes=5)
    monkeypatch.setattr(training,'wait_for_handoff_window',lambda **kw:issue)
    monkeypatch.setattr(training,'selected_family_interpreter',lambda *a,**kw:{'path':'/retained/python'})
    monkeypatch.setattr(training,'effective_selection',lambda:case.previous)
    monkeypatch.setattr(deploy,'verify_stage',lambda *a,**kw:dict(service_file=str(case.root/'thermal-provisional-forecast.service')))
    monkeypatch.setattr(deploy,'_qualify',lambda *a,**kw:None)
    monkeypatch.setattr(deploy,'_inactive_capped',lambda *a,**kw:None)
    monkeypatch.setattr(deploy,'_service_state',lambda *a,**kw:{})
    monkeypatch.setattr(family,'selected_common_capture',lambda *a,**kw:None)
    monkeypatch.setattr(subprocess,'check_output',lambda *a,**kw:'0')
    original_read=training.read
    monkeypatch.setattr(training,'read',lambda path,*a,**kw:dict(forecast_config=str(case.run/'final-config.json')) if Path(path).name=='cycle.json' else original_read(path,*a,**kw))
    monkeypatch.setattr(upgrade,'verify_same_model',lambda *a,**kw:None)
    monkeypatch.setattr(upgrade,'_verify_model_identity',lambda *a,**kw:None)
    monkeypatch.setattr(upgrade,'verify_source_calendar',lambda *a,**kw:None)
    monkeypatch.setattr(upgrade,'refresh_source_history',lambda *a,**kw:None)
    def prepare_geometry(*a,**kw):
        if mode=='changed_context':training.save(case.run/'activation-input.json',dict(context,extra=True))
        return dict(status='prepared',path=str(original))
    monkeypatch.setattr(geometry,'run',prepare_geometry)
    monkeypatch.setattr(live,'geometry_path',lambda *a,**kw:original)
    monkeypatch.setattr(live,'read_geometry',lambda *a,**kw:{})
    monkeypatch.setattr(operational,'_next_issue',lambda *a:issue)
    class Lock:
        def __init__(self,*a):pass
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def verify(self):pass
    monkeypatch.setattr(locks,'SharedScoreLock',Lock)
    def prepare(path,**kw):
        assert path==case.family
        if mode=='legacy':assert 'observation_schedule' not in kw and 'previous_observation_schedule' not in kw
        else:
            assert kw['observation_schedule']==(None if mode=='remove' else case.run/'observation-schedule')
            assert kw['previous_observation_schedule']==(None if mode=='enable' else case.capture)
        kw['guard']();calls.append(('handoff',kw['output']))
        if mode=='changed_after_handoff':(case.run/'observation-schedule/household-observation-capture.timer').write_bytes(b'changed after preparation')
    def activate(path,**kw):
        assert kw['_reservation'] is reservation
        if mode!='legacy':assert reservation.data['observation_schedule']==context['observation_schedules']['selected']
        kw['guard']();calls.append(('install',path));return dict(status='native_family_activated')
    monkeypatch.setattr(handoff,'prepare',prepare)
    monkeypatch.setattr(install,'_activate_handoff',activate)
    if mode in ('scope_mismatch','changed_context','changed_after_pause','changed_after_handoff'):
        with pytest.raises(ValueError):upgrade.activate_source(case.run)
        assert [name for name,_ in calls]==([] if mode in ('scope_mismatch','changed_context') else ['quiesce'] if mode=='changed_after_pause' else ['quiesce','handoff'])
    else:
        assert upgrade.activate_source(case.run)['status']=='native_family_activated'
        assert [name for name,_ in calls]==['quiesce','handoff','install']

@pytest.mark.parametrize('mode',['enable','remove'])
def test_explicit_schedule_presence_toggle_can_preserve_identical_sources(mode):
    from test_native_source_upgrade import original
    reference=dict(path='/retained/observation-schedule.json',sha256='a'*64)
    refs=dict(previous=None if mode=='enable' else reference,selected=reference if mode=='enable' else None)
    model=original()
    assert upgrade.verify_observation_selection(model,model,b'config',b'config',observation_schedules=refs) is None


@pytest.mark.parametrize('damage',['model','runtime','receipt','config','both_present','both_absent','open_scope'])
def test_schedule_toggle_cannot_bypass_model_configuration_or_noop_gates(damage):
    from test_native_source_upgrade import original
    before=original();after=deepcopy(before);reference=dict(path='/retained/observation-schedule.json',sha256='a'*64)
    refs=dict(previous=None,selected=reference)
    if damage=='model':after['artifact_sha256']='f'*64
    elif damage=='runtime':after['runtime_sha256']='f'*64
    elif damage=='receipt':after['model_verification']['receipt']['sha256']='0'*64
    elif damage=='both_present':refs['previous']=reference
    elif damage=='both_absent':refs['selected']=None
    elif damage=='open_scope':refs['retry']=True
    with pytest.raises(ValueError):upgrade.verify_observation_selection(before,after,b'config',
        b'changed' if damage=='config' else b'config',observation_schedules=refs)
