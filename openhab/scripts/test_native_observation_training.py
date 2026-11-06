"""Training inheritance with real unit reconstruction and synthetic ownership.

No real manager, model execution, installation or equipment command is used.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import json
import pytest

import household_native_family as family
import household_native_install as install
import household_native_observation_training as subject
import household_native_training as training
from household.codec import canonical
from test_native_observation_schedule import fixture as schedule_fixture


@pytest.fixture
def case(tmp_path,monkeypatch):
    root,out,original,common,_=schedule_fixture(tmp_path,monkeypatch)
    native=dict(original,schema='earthship-native-thermal-service-family/v3')
    (root/'family.json').write_bytes(canonical(native))
    units=tmp_path/'units';units.mkdir(mode=0o700)
    families={str(root):native}
    monkeypatch.setattr(family,'verify',lambda path,**kw:deepcopy(families[str(path)]))
    monkeypatch.setattr(family,'_stage_record',lambda stage,pin:dict(code_revision='d'*40,
        service_file=str(units/'thermal-provisional-forecast.service')))
    family.prepare_observation_schedule(root,out,guard=lambda:None,baseline_advice=True,
        openhab_projection=True,history_store=tmp_path/'history')
    states={}
    for name in family.OBSERVATION_FILES.values():
        path=units/name;path.write_bytes((out/name).read_bytes());path.chmod(0o600)
        row=dict(LoadState='loaded',ActiveState='active' if not name.endswith('.service') else 'inactive',
            FragmentPath=str(path),DropInPaths='')
        if name.endswith('.service'):
            command=next(line[10:] for line in path.read_text().splitlines() if line.startswith('ExecStart='))
            row.update(install.deploy.EFFECTIVE_LIMITS,ExecStart=command,MainPID='0',
                TimeoutStartUSec='1min 45s',TimeoutStopUSec='15s',Restart='no')
        elif name.endswith('.timer'):
            row.update(TimersCalendar=['*-*-* *:*:00,30 UTC'],AccuracyUSec='1s',RandomizedDelayUSec='0',
                Persistent='no',Unit='household-observation-capture.service')
        else:row.update(Paths=common['shared_state_store']+'/observation-capture-ready.json (PathExists)',
            Unit='household-observation-delivery.service')
        states[name]=row
    monkeypatch.setattr(install,'_effective_state',lambda name:deepcopy(states[name]))
    previous={k:native[k] for k in ('stage','deployment_sha256')}
    run=tmp_path/'next';run.mkdir(mode=0o700);stage=run/'final';scripts=stage/'sources/openhab/scripts';scripts.mkdir(parents=True)
    (scripts/'component_household_worker.py').write_bytes(b'--shared-observations --shared-observation-capture --shared-dispatch-observations')
    newfamily=run/'family';newfamily.mkdir(mode=0o700)
    selected=dict(native,stage=str(stage),deployment_sha256='e'*64)
    (newfamily/'family.json').write_bytes(canonical(selected));(newfamily/'family.json').chmod(0o600)
    families[str(newfamily)]=selected
    return SimpleNamespace(previous=previous,original=out,root=units,states=states,run=run,
        selection={k:selected[k] for k in ('stage','deployment_sha256')},family=newfamily,
        capture=run/'previous-observation-schedule',families=families)


def capture(case,**kw):return subject.capture_installed_schedule(case.previous,case.capture,guard=kw.get('guard',lambda:None))


def transition(case):
    prior=capture(case)
    ref=subject.prepare_successor(prior,case.family,previous=case.previous,selection=case.selection,guard=lambda:None)
    return subject.read_transition(case.run,previous=case.previous,selection=case.selection,guard=lambda:None),ref


def test_installed_active_schedule_is_retained_literally_without_stopping_or_enabling(case):
    before={p.name:p.read_bytes() for p in case.root.iterdir()};states=deepcopy(case.states)
    saved=capture(case)
    assert (saved/'observation-schedule.json').read_bytes()==(case.original/'observation-schedule.json').read_bytes()
    assert {p.name:p.read_bytes() for p in case.root.iterdir()}==before and case.states==states
    assert family.verify_observation_schedule(saved,guard=lambda:None)['options']==dict(
        baseline_advice=True,openhab_projection=True,history_store=str(case.run.parent/'history'))


def test_empty_namespace_preserves_ordinary_native_api_and_creates_no_schedule(case):
    for name,row in case.states.items():
        (case.root/name).unlink();row.update(LoadState='not-found',ActiveState='inactive',FragmentPath='')
    assert capture(case) is None and not case.capture.exists()


@pytest.mark.parametrize('name',list(family.OBSERVATION_FILES.values()))
@pytest.mark.parametrize('change',[
    {'LoadState':'loaded'}, {'ActiveState':'active'},
    {'FragmentPath':'/transient/observation.service'}, {'DropInPaths':'/operator.conf'},
])
def test_empty_namespace_rechecks_late_manager_changes_before_return(case,monkeypatch,name,change):
    # Files and enable links remain absent: a newly loaded/transient actor must
    # not be mistaken for an ordinary native-only reservation.
    for unit,row in case.states.items():
        (case.root/unit).unlink();row.update(LoadState='not-found',ActiveState='inactive',FragmentPath='')
    reads=[]
    def state(unit):
        reads.append(unit)
        return deepcopy(case.states[unit])
    monkeypatch.setattr(install,'_effective_state',state)
    def guard():
        if len(reads)==4:case.states[name].update(change)
    with pytest.raises(ValueError,match='observation namespace changed during capture'):
        capture(case,guard=guard)
    assert not case.capture.exists() and list(case.root.iterdir())==[]


@pytest.mark.parametrize('damage',['partial','dangling','orphan_link','cached_unit','dropin','fragment','cpu','command','calendar','path','failed','mixed_flags'])
def test_foreign_partial_or_mismatched_namespace_refuses_without_stopping(case,damage):
    service='household-observation-delivery.service';timer='household-observation-capture.timer'
    if damage=='partial':(case.root/timer).unlink()
    elif damage=='dangling':
        path=case.root/timer;path.unlink();path.symlink_to(case.root/'missing')
    elif damage in ('orphan_link','cached_unit'):
        for name,row in case.states.items():
            (case.root/name).unlink();row.update(LoadState='not-found',ActiveState='inactive',FragmentPath='')
        if damage=='orphan_link':
            folder=case.root/'timers.target.wants';folder.mkdir(mode=0o700)
            (folder/timer).symlink_to(case.root/timer)
        else:case.states[timer].update(LoadState='loaded',FragmentPath=str(case.root/timer))
    elif damage=='dropin':case.states[service]['DropInPaths']='/operator.conf'
    elif damage=='fragment':case.states[service]['FragmentPath']='/foreign.service'
    elif damage=='cpu':case.states[service]['CPUQuotaPerSecUSec']='100ms'
    elif damage=='command':case.states[service]['ExecStart']+=' --unexpected'
    elif damage=='calendar':case.states[timer]['TimersCalendar']=['hourly']
    elif damage=='path':case.states['household-observation-delivery.path']['Paths']='/foreign (PathExists)'
    elif damage=='failed':case.states[service]['ActiveState']='failed'
    elif damage=='mixed_flags':
        path=case.root/service;path.write_bytes(path.read_bytes().replace(b' --shared-baseline-advice',b''))
    before=deepcopy(case.states)
    with pytest.raises((ValueError,OSError)):capture(case)
    assert case.states==before and not case.capture.exists()


def test_guard_refusal_cannot_be_downgraded_to_no_observations(case):
    def guard():raise TimeoutError('original resource refusal')
    with pytest.raises(TimeoutError,match='resource refusal'):capture(case,guard=guard)
    assert not case.capture.exists()


def test_definition_change_during_capture_refuses(case,monkeypatch):
    original=install._effective_state;calls=[]
    def state(name):
        calls.append(name)
        if len(calls)==5:
            path=case.root/'household-observation-capture.service';path.write_bytes(path.read_bytes()+b'\n')
        return original(name)
    monkeypatch.setattr(install,'_effective_state',state)
    with pytest.raises(ValueError):capture(case)


def test_successor_preserves_flags_history_and_links_exact_reservation_to_v5(case):
    body,ref=transition(case)
    old=family.verify_observation_schedule(case.capture,guard=lambda:None)
    new=family.verify_observation_schedule(Path(ref['path']).parent,guard=lambda:None)
    assert new['options']==old['options'] and new['family_path']==str(case.family)
    reservation=SimpleNamespace(data=dict(manage_observations=True,previous_observation_schedule=body['previous']))
    quiesce,handoff=subject.activation_options(case.run,reservation,previous=case.previous,selection=case.selection,guard=lambda:None)
    assert quiesce==dict(observation_schedule=case.run/'observation-schedule')
    assert handoff==dict(observation_schedule=case.run/'observation-schedule',previous_observation_schedule=case.capture)
    command=(case.run/'observation-schedule/household-observation-delivery.service').read_text()
    assert str(case.selection['stage']) in command and '--shared-baseline-advice' in command and '--shared-openhab-projection' in command


@pytest.mark.parametrize('damage',['scope','previous_ref','missing_transition','ref_bytes','selection','options','extra','actuation'])
def test_changed_transition_or_reservation_cannot_drop_or_replace_original_schedule(case,damage):
    body,_=transition(case)
    reservation=SimpleNamespace(data=dict(manage_observations=True,previous_observation_schedule=body['previous']))
    path=case.run/subject.TRANSITION
    if damage=='scope':reservation.data['manage_observations']=False
    elif damage=='previous_ref':reservation.data['previous_observation_schedule']=body['selected']
    elif damage=='missing_transition':path.unlink()
    elif damage=='ref_bytes':Path(body['previous']['path']).write_bytes(b'changed')
    else:
        if damage=='selection':body['selected_selection']['deployment_sha256']='f'*64
        elif damage=='options':
            source=Path(body['selected']['path']);value=json.loads(source.read_bytes());value['options']['baseline_advice']=False
            source.write_bytes(canonical(value));body['selected']['sha256']=sha256(source.read_bytes()).hexdigest()
        elif damage=='extra':body['retry_automatically']=True
        else:body['automatic_actuation']=True
        training.save(path,body)
    with pytest.raises((ValueError,OSError)):
        subject.activation_options(case.run,reservation,previous=case.previous,selection=case.selection,guard=lambda:None)


def test_ordinary_activation_keeps_legacy_quiesce_and_handoff_kwargs_empty(case):
    assert subject.activation_options(case.run,SimpleNamespace(data={}),previous=case.previous,
        selection=case.selection,guard=lambda:None)==({},{})


def test_actual_successor_family_entry_passes_the_original_options_and_seals_transition(case,monkeypatch):
    capture(case)
    # Only numerical/native family construction is doubled; actual observation
    # unit reconstruction, references and transition readback execute.
    monkeypatch.setattr(family,'prepare',lambda *a,**kw:dict(status='native_family_staged',live_units_changed=False))
    monkeypatch.setattr(training,'selected_family_interpreter',lambda *a,**kw:{'path':'/retained/python','sha256':'c'*64})
    previous=case.families[str(Path(case.previous['stage']).parent/'family')]
    monkeypatch.setattr(family,'selected_shared_state_store',lambda *a,**kw:previous['shared_state_store'])
    monkeypatch.setattr(family,'selected_common_capture',lambda *a,**kw:previous['common_capture'])
    result=training.prepare_successor_family(Path(case.selection['stage']),case.run/'libraries.json',case.family,
        previous=case.previous,deployment_sha256=case.selection['deployment_sha256'],guard=lambda:None,
        previous_observation_schedule=case.capture)
    body=subject.read_transition(case.run,previous=case.previous,selection=case.selection,guard=lambda:None)
    assert result['observation_schedule']==body['selected'] and result['live_units_changed'] is False


@pytest.mark.parametrize('retained',['first','matching','missing','different'])
def test_real_training_package_reserves_captured_schedule_before_model_work(case,monkeypatch,retained):
    class Reserved(Exception):pass
    calls=[]
    def reserve(*args,**kwargs):calls.append((args,kwargs));raise Reserved()
    monkeypatch.setattr('household_native_lifecycle.Reservation',reserve)
    backend=object.__new__(training.NativeTraining);backend.state=case.run.parent;backend.guard=lambda:None
    previous_pin=sha256((case.original/'observation-schedule.json').read_bytes()).hexdigest()
    original=None if retained=='first' else dict(observation_transition=None if retained=='missing' else dict(previous=dict(
        sha256=previous_pin if retained=='matching' else 'f'*64)))
    expected=Reserved if retained in ('first','matching') else ValueError
    with pytest.raises(expected):
        backend.package(case.run,{},None,case.previous,{},'d'*40,retained=original)
    if calls:
        assert calls[0][1]['manage_observations'] is True
        assert calls[0][1]['previous_observation_schedule']==case.capture
    else:assert retained in ('missing','different')


@pytest.mark.parametrize('fault',['none','missing','different_reservation'])
def test_actual_activation_entry_carries_both_schedules_through_quiesce_and_handoff(case,monkeypatch,fault):
    from datetime import datetime,timedelta,timezone
    import time
    import household_native_lifecycle as lifecycle
    import household_native_handoff as handoff
    import household_cycle_deploy as deploy
    import native_thermal_live as live
    import household_native_geometry_prepare as geometry
    import native_model_serving_receipt as serving
    import thermal_model.capture_guard as locks
    import thermal_model.native_operational_io as operational
    body,_=transition(case);calls=[]
    previous=dict(case.previous,trained_through='2026-10-01T00:00:00+00:00')
    training.save(case.run/'activation-input.json',dict(selection=case.selection,previous=previous))
    training.save(case.run/'final-config.json',dict(shared_lock=str(case.run/'lock')))
    original_geometry=case.run/'geometry.json';training.save(original_geometry,{'synthetic':'original numerical boundary'})
    reservation=object.__new__(lifecycle.Reservation)
    reservation.data=dict(run=str(case.run),previous=previous,manage_observations=True,
        previous_observation_schedule=body['previous'],expires=time.monotonic()+60)
    reservation.request=case.run/'request.json';reservation.check=lambda:None
    reservation.wait=lambda phase:calls.append(('quiesce',phase))
    if fault=='missing':(case.run/subject.TRANSITION).unlink()
    if fault=='different_reservation':reservation.data['previous_observation_schedule']=body['selected']
    monkeypatch.setenv('EARTHSHIP_NATIVE_RESERVATION',str(case.run))
    monkeypatch.setattr(lifecycle,'attach',lambda *a,**kw:reservation)
    monkeypatch.setattr(training,'RamGuard',lambda **kw:lambda:None)
    issue=datetime.now(timezone.utc)+timedelta(minutes=5)
    monkeypatch.setattr(training,'wait_for_handoff_window',lambda **kw:issue)
    monkeypatch.setattr(training,'selected_family_interpreter',lambda *a,**kw:{'path':'/retained/python'})
    monkeypatch.setattr(training,'effective_selection',lambda:{k:previous[k] for k in ('stage','deployment_sha256')})
    monkeypatch.setattr(handoff,'__file__',str(Path(case.selection['stage'])/'sources/openhab/scripts/household_native_handoff.py'))
    monkeypatch.setattr(deploy,'verify_stage',lambda *a,**kw:dict(service_file=str(case.root/'thermal-provisional-forecast.service')))
    monkeypatch.setattr(deploy,'_qualify',lambda *a,**kw:None)
    monkeypatch.setattr(geometry,'run',lambda *a,**kw:dict(status='prepared',path=str(original_geometry)))
    monkeypatch.setattr(live,'geometry_path',lambda *a:original_geometry)
    monkeypatch.setattr(live,'read_geometry',lambda *a,**kw:kw['guard']())
    monkeypatch.setattr(operational,'_next_issue',lambda *a:issue)
    class Lock:
        def __init__(self,*a):pass
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def verify(self):pass
    monkeypatch.setattr(locks,'SharedScoreLock',Lock)
    monkeypatch.setattr(install,'_services_inactive',lambda *a:None)
    monkeypatch.setattr(deploy,'_inactive_capped',lambda *a:None)
    monkeypatch.setattr(deploy,'_service_state',lambda *a:{'synthetic':'inactive numerical actor'})
    monkeypatch.setattr(serving,'load_serving_selection',lambda *a,**kw:None)
    monkeypatch.setattr(serving,'read_serving_model',lambda *a,**kw:SimpleNamespace(candidate={'fit':{'training_end':'2026-10-02T00:00:00+00:00'}}))
    def prepare(path,**kw):
        assert path==case.family and kw['observation_schedule']==case.run/'observation-schedule'
        assert kw['previous_observation_schedule']==case.capture
        kw['guard']();calls.append(('handoff',kw['output']))
    def activate(path,**kw):
        assert kw['_reservation'] is reservation
        assert reservation.data['observation_schedule']==body['selected']
        kw['guard']();calls.append(('install',path));return dict(status='native_family_activated')
    monkeypatch.setattr(handoff,'prepare',prepare)
    monkeypatch.setattr(install,'_activate_handoff',activate)
    if fault=='none':
        assert training.activate(case.run)['status']=='native_family_activated'
        assert [name for name,_ in calls]==['quiesce','handoff','install']
    else:
        with pytest.raises(ValueError):training.activate(case.run)
        assert calls==[]


def test_retry_rechecks_original_observation_scope_after_derived_assembly(tmp_path,monkeypatch):
    from test_household_native_daily import retained_retry_case
    c=retained_retry_case(tmp_path,monkeypatch)
    def assemble(output,*a,**kw):
        # A concurrent new file evades the old six-file hash list; the final
        # original transition read must still refuse the unexpected scope.
        training.save(c.run/subject.TRANSITION,{})
        c.backend.reservation=SimpleNamespace(check=lambda:None)
        return dict(c.selection,stage=str(output/'final'))
    monkeypatch.setattr(c.backend,'package',assemble)
    with pytest.raises(ValueError,match='training observation transition'):
        c.backend.retry_selection(c.cutoff,c.previous)
