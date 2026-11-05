"""Independent process recovery with a private file-backed manager double."""
from pathlib import Path
from hashlib import sha256
import json,os,signal,subprocess,sys,time
import pytest
import household_native_lifecycle as life
import household_native_family as family
import household_native_install as install
import household_cycle_deploy as deploy
from test_native_activation_reservation import manager_fixture,wait_phase


def make_schedule(root,side):
    folder=root/side/'observations';folder.mkdir(mode=0o700)
    contents={
        'household-observation-capture.service':f'[Service]\nExecStart=/usr/bin/python3 /{side}/worker.py --capture\n',
        'household-observation-delivery.service':f'[Service]\nExecStart=/retained/python /{side}/worker.py --dispatch\n',
        'household-observation-capture.timer':'[Timer]\nOnCalendar=*-*-* *:*:00,30 UTC\n',
        'household-observation-delivery.path':'[Path]\nPathExists=/shared/observation-capture-ready.json\n',
    }
    for name,text in contents.items():(folder/name).write_text(text);(folder/name).chmod(0o600)
    value=dict(schema=family.OBSERVATION_SCHEDULE_SCHEMA,family_path=str(root/side/'family'),
        file_sha256={name:sha256(text.encode()).hexdigest() for name,text in contents.items()})
    life.save(folder/'observation-schedule.json',value)
    return life._observation_reference(folder)


def setup(root,*,existing=True,active=True):
    old=make_schedule(root,'old') if existing else None;new=make_schedule(root,'new')
    if old is not None:
        for name in family.OBSERVATION_FILES.values():
            p=root/'units'/name;p.write_bytes((Path(old['path']).parent/name).read_bytes());p.chmod(0o600)
    rows=life.read(root/'timers.json')
    for unit in (*life.OBSERVATION_TRIGGERS,*life.OBSERVATION_SERVICES):
        rows[unit]=dict(ActiveState='active' if existing and active and unit in life.OBSERVATION_TRIGGERS else 'inactive',
            **{k:'0' for k in life.TRANSITIONS})
        rows[unit]['InvocationID']=''
    life.save(root/'timers.json',rows)
    request=root/'reservation/request.json';data=life.read(request)
    data.update(manage_observations=True,previous_observation_schedule=old,observation_schedule=None)
    life.save(request,data);return old,new


def configure(root):
    from test_native_activation_manager_fixture import configure as native
    native(root);native_timer=life._timer;native_ctl=deploy._systemctl;native_verify=life._verify_family
    def observed(unit):
        row=life.read(root/'timers.json')[unit];path=root/'units'/unit
        state=dict(row,LoadState='loaded' if path.exists() else 'not-found',
            FragmentPath=str(path) if path.exists() else '',DropInPaths='',UnitFileState='disabled' if path.exists() else '')
        if unit.endswith('.service'):
            state.update(deploy.EFFECTIVE_LIMITS,MainPID='0',TimeoutStartUSec='1min 45s',TimeoutStopUSec='15s',Restart='no')
            if path.exists():
                command=next(r[10:] for r in path.read_text().splitlines() if r.startswith('ExecStart='))
                state['ExecStart']='{ path='+command.split()[0]+' ; argv[]='+command+' ; ignore_errors=no ; }'
        elif unit.endswith('.timer'):
            state.update(TimersCalendar=['*-*-* *:*:00,30 UTC'],AccuracyUSec='1s',RandomizedDelayUSec='0',Persistent='no',Unit=life.OBSERVATION_SERVICES[0])
        else:state.update(Paths='/shared/observation-capture-ready.json (PathExists)',Unit=life.OBSERVATION_SERVICES[1])
        state.update(row.get('overrides',{}));return state
    def ctl(action,unit=None):
        if unit not in life.OBSERVATION_TRIGGERS:return native_ctl(action,unit)
        assert action in ('stop','start')
        rows=life.read(root/'timers.json');row=rows[unit]
        row['ActiveState']='inactive' if action=='stop' else 'active'
        row['InactiveEnterTimestampMonotonic']=str(int(row['InactiveEnterTimestampMonotonic'])+1)
        life.save(root/'timers.json',rows);return ''
    def verified(directory,path,effective=False):
        value=native_verify(directory,path,effective=effective);data=life.read(Path(directory)/'request.json')
        if data.get('manage_observations') is True:
            ref=life._observation_for_family(data,path)
            if ref is not None:life._observation_manifest(ref,path)
            if effective:install._verify_effective_observation_schedule(ref,path,root/'units',guard=lambda:None)
        return value
    life._timer=lambda unit:observed(unit) if unit in (*life.OBSERVATION_TRIGGERS,*life.OBSERVATION_SERVICES) else native_timer(unit)
    install._effective_state=observed;deploy._systemctl=ctl;life._verify_family=verified
    # Numerical/family verification is a deliberate fixture seam. The actual
    # lifecycle, request bindings, unit readback and filesystem checks execute.
    family.verify_observation_schedule=lambda path,guard:guard() or life.read(Path(path)/'observation-schedule.json')


@pytest.mark.parametrize('existing,selected',[(True,'old'),(True,'new'),(False,'new'),(True,'mixed')])
def test_independent_manager_recovers_complete_observation_family_after_owner_kill(tmp_path,existing,selected):
    owner=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(60)'],start_new_session=True);manager=None
    try:
        root,targets=manager_fixture(tmp_path,owner);old,new=setup(root,existing=existing)
        manager=subprocess.Popen([sys.executable,'-B','-m',__name__,str(root),'watch'],start_new_session=True)
        wait_phase(root,'reserved')
        assert all(life.read(root/'timers.json')[u]['ActiveState']=='inactive' for u in life.OBSERVATION_TRIGGERS)
        request=root/'reservation/request.json';data=life.read(request)
        data.update(phase='handoff',family=str(root/'new/family'),observation_schedule=new,handoff_deadline=time.monotonic()+15);life.save(request,data)
        wait_phase(root,'quiesced')
        if selected in ('new','mixed'):
            for name,target in zip(__import__('household_native_handoff').FILES.values(),targets):
                (root/'units'/target).write_bytes((root/'new/family'/name).read_bytes())
            for index,name in enumerate(family.OBSERVATION_FILES.values()):
                if selected=='new' or index==0:
                    p=root/'units'/name;p.write_bytes((Path(new['path']).parent/name).read_bytes());p.chmod(0o600)
        os.killpg(owner.pid,signal.SIGKILL);owner.wait(timeout=5);manager.wait(timeout=5)
        result=subprocess.run([sys.executable,'-B','-m',__name__,str(root),'recover'],capture_output=True,text=True,timeout=10)
        status=life.read(root/'reservation/status.json');rows=life.read(root/'timers.json')
        if selected=='mixed':
            assert result.returncode!=0 and status['phase']=='reconciliation_required'
            assert all(rows[u]['ActiveState']=='inactive' for u in life._reservation_triggers(data))
        else:
            assert result.returncode==0,result.stderr
            assert status['phase']=='restored' and status['restored_family']==str(root/selected/'family')
            expected='active' if existing else 'inactive'
            assert all(rows[u]['ActiveState']==expected for u in life.OBSERVATION_TRIGGERS)
    finally:
        for child in (owner,manager):
            if child is not None and child.poll() is None:child.kill();child.wait(timeout=5)


@pytest.mark.parametrize('damage',['aba','link','worker','source','schedule','selected_ref'])
def test_observation_recovery_preserves_foreign_or_busy_state_as_reconciliation(tmp_path,damage):
    owner=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(60)'],start_new_session=True);manager=None
    try:
        root,_=manager_fixture(tmp_path,owner);old,new=setup(root)
        manager=subprocess.Popen([sys.executable,'-B','-m',__name__,str(root),'watch'],start_new_session=True)
        wait_phase(root,'reserved')
        if damage=='selected_ref':
            request=root/'reservation/request.json';data=life.read(request)
            data.update(phase='handoff',family=str(root/'new/family'),observation_schedule=new,handoff_deadline=time.monotonic()+15)
            life.save(request,data);wait_phase(root,'quiesced')
        manager.kill();manager.wait(timeout=5)
        rows=life.read(root/'timers.json')
        if damage=='aba':rows[life.OBSERVATION_TRIGGERS[0]]['InactiveEnterTimestampMonotonic']='999'
        elif damage=='worker':rows[life.OBSERVATION_SERVICES[0]]['overrides']=dict(ActiveState='active',MainPID='41')
        elif damage=='link':(root/'units/timers.target.wants'/life.OBSERVATION_TRIGGERS[0]).symlink_to(root/'units'/life.OBSERVATION_TRIGGERS[0])
        elif damage=='source':(root/'units'/life.OBSERVATION_SERVICES[0]).write_bytes(b'operator change')
        elif damage=='selected_ref':
            data=life.read(request);data['observation_schedule']=old;life.save(request,data)
        else:Path(old['path']).write_bytes(b'changed schedule')
        life.save(root/'timers.json',rows);owner.kill();owner.wait(timeout=5)
        result=subprocess.run([sys.executable,'-B','-m',__name__,str(root),'recover'],capture_output=True,text=True,timeout=10)
        assert result.returncode!=0 and life.read(root/'reservation/status.json')['phase']=='reconciliation_required'
        assert all(life.read(root/'timers.json')[u]['ActiveState']=='inactive' for u in life.OBSERVATION_TRIGGERS)
    finally:
        for child in (owner,manager):
            if child is not None and child.poll() is None:child.kill();child.wait(timeout=5)


@pytest.mark.parametrize('change',['pid','restart','bad_state','timeout'])
def test_observation_drain_has_one_deadline_and_refuses_new_or_unknown_workers(change):
    elapsed=[0.0];reads=[0]
    def read(unit):
        reads[0]+=1;phase=elapsed[0]
        if change=='bad_state':return dict(LoadState='error',ActiveState='inactive',MainPID='0')
        if change=='restart':pid='0' if phase==0 else '9'
        elif change=='pid':pid='8' if phase==0 else '9'
        else:pid='8'
        if change=='restart' and unit==life.OBSERVATION_SERVICES[1]:pid='8'
        return dict(LoadState='loaded',ActiveState='active' if pid!='0' else 'inactive',MainPID=pid)
    with pytest.raises((ValueError,TimeoutError)):
        life.drain_observations(guard=lambda:None,read_state=read,monotonic=lambda:elapsed[0],sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
    assert elapsed[0]<=105 and reads[0]<1000


def test_observation_drain_waits_for_inactive_after_pid_exits():
    elapsed=[0.0]
    def state(unit):return dict(LoadState='loaded',MainPID='0' if elapsed[0]>=1 else '7',ActiveState='inactive' if elapsed[0]>=2 else 'deactivating')
    life.drain_observations(guard=lambda:None,read_state=state,monotonic=lambda:elapsed[0],sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
    assert elapsed[0]==2


def test_current_request_cannot_change_original_observation_schedule(tmp_path):
    baseline=dict(manage_observations=True,previous_observation_schedule={'original':True},observation_schedule=None,
        phase='reserve',family=None,handoff_deadline=None,expires=time.monotonic()+100)
    request=tmp_path/'request.json';current=baseline|dict(phase='handoff',family='/new/family',observation_schedule={'selected':True},handoff_deadline=time.monotonic()+10)
    life.save(request,current);assert life._current_request(request,baseline)==current
    life.save(request,current|dict(previous_observation_schedule=None))
    with pytest.raises(ValueError,match='owner record changed'):life._current_request(request,baseline)


@pytest.mark.parametrize('mode',['omitted','explicit_removal','ordinary'])
def test_quiesce_requires_an_explicit_managed_selection_and_preserves_ordinary_api(tmp_path,mode):
    from types import SimpleNamespace
    data=dict(phase='reserve',family=None,expires=time.monotonic()+30)
    if mode!='ordinary':data.update(manage_observations=True,previous_observation_schedule={'original':True})
    request=tmp_path/'request.json';life.save(request,data);original=request.read_bytes();calls=[]
    reservation=SimpleNamespace(data=data,request=request,check=lambda:None,wait=lambda phase:calls.append(phase))
    if mode=='omitted':
        with pytest.raises(ValueError,match='explicit selected observation schedule'):
            life.Reservation.quiesce(reservation,Path('/new/family'))
        assert request.read_bytes()==original and not calls
    else:
        kwargs={'observation_schedule':None} if mode=='explicit_removal' else {}
        life.Reservation.quiesce(reservation,Path('/new/family'),**kwargs)
        assert calls==['quiesced'] and life.read(request)['family']=='/new/family'
        if mode=='ordinary':assert 'observation_schedule' not in life.read(request)
        else:assert life.read(request)['observation_schedule'] is None


def test_unmanaged_external_owner_refuses_observation_namespace_before_stopping(tmp_path):
    code='''from pathlib import Path
import os,sys
from types import SimpleNamespace
from test_native_activation_reservation import manager_fixture
from test_native_observation_lifecycle import configure
import household_native_lifecycle as life
root,_=manager_fixture(Path(sys.argv[1]),SimpleNamespace(pid=os.getpid()));configure(root)
path=root/'units/household-observation-capture.service';path.write_bytes(b'unpaired observer');path.chmod(0o600)
before=(root/'timers.json').read_bytes()
try:life.watch(root/'reservation')
except ValueError as error:assert 'explicit external ownership' in str(error)
else:raise AssertionError('unmanaged observation namespace accepted')
assert (root/'timers.json').read_bytes()==before and not (root/'reservation/status.json').exists()
'''
    result=subprocess.run([sys.executable,'-B','-c',code,str(tmp_path)],capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr


def proof_fixture(tmp_path,monkeypatch):
    from types import SimpleNamespace
    root,_=manager_fixture(tmp_path,SimpleNamespace(pid=os.getpid()));old,new=setup(root)
    request=root/'reservation/request.json';baseline=life.read(request);baseline['run']=str(root/'new')
    current=baseline|dict(phase='handoff',family=str(root/'new/family'),observation_schedule=new,handoff_deadline=time.monotonic()+15)
    life.save(request,current)
    status=dict(phase='quiesced',manager=life.process_identity(os.getpid()),request=baseline,
        old_family=str(root/'old/family'),old_targets=life._reservation_targets(root/'units',root/'old/family',baseline),
        new_family=str(root/'new/family'),new_targets=life._reservation_targets(root/'units',root/'new/family',current),
        new_observation_schedule=new)
    life.save(root/'reservation/status.json',status)
    reservation=life.Reservation.__new__(life.Reservation);reservation.data=current;reservation.request=request
    reservation.status=root/'reservation/status.json';reservation.guard=lambda:None
    handoff=dict(schema='earthship-native-thermal-handoff/v5',family=current['family'],
        observation_schedules=dict(selected=new,previous=old),originals=dict(forecast_service=dict(path=str(root/'units/thermal-provisional-forecast.service'))),
        changes={str(i):dict(target=target,desired=None if pin is None else dict(sha256=pin))
            for i,(target,pin) in enumerate(status['new_targets'].items())})
    monkeypatch.setattr(install,'_effective_state',lambda unit:dict(LoadState='loaded',ActiveState='inactive',MainPID='0',DropInPaths='',FragmentPath=str(root/'units'/unit)))
    return root,reservation,handoff


def test_v5_requires_the_exact_quiesced_external_reservation(tmp_path,monkeypatch):
    _,reservation,handoff=proof_fixture(tmp_path,monkeypatch)
    reservation.require_observation_transition(handoff)


@pytest.mark.parametrize('damage',['phase','reference','root','target','selected_seal','previous_ref','busy'])
def test_v5_rejects_changed_or_unrelated_external_reservation(tmp_path,monkeypatch,damage):
    root,reservation,handoff=proof_fixture(tmp_path,monkeypatch)
    if damage in ('phase','selected_seal'):
        record=life.read(reservation.status)
        if damage=='phase':record['phase']='reserved'
        else:record['new_observation_schedule']=None
        life.save(reservation.status,record)
    elif damage=='reference':handoff['observation_schedules']['selected']=None
    elif damage=='root':handoff['originals']['forecast_service']['path']=str(root/'other/service')
    elif damage=='target':next(row for row in handoff['changes'].values() if row['desired'] is not None)['desired']['sha256']='0'*64
    elif damage=='previous_ref':
        value=life.read(reservation.request);value['previous_observation_schedule']=None;life.save(reservation.request,value)
    else:monkeypatch.setattr(install,'_effective_state',lambda unit:dict(LoadState='loaded',ActiveState='active',MainPID='17',DropInPaths='',FragmentPath=str(root/'units'/unit)))
    with pytest.raises(ValueError):reservation.require_observation_transition(handoff)


def test_admitted_verification_checks_the_original_observation_manifest(tmp_path,monkeypatch):
    root,reservation,_=proof_fixture(tmp_path,monkeypatch);called=[]
    monkeypatch.setattr(family,'verify',lambda path,guard:guard() or dict(checked=True))
    def verify(path,guard):
        guard();called.append(path);return life.read(path/'observation-schedule.json')
    monkeypatch.setattr(family,'verify_observation_schedule',verify)
    output=root/'reservation/verification-observation.json';data=life.read(reservation.request)
    life._verification_worker(reservation.request,life._request_pin(data),root/'new/family',output)
    assert called==[root/'new/observations'] and life.read(output)['result']['checked'] is True


@pytest.mark.parametrize('damage',['cpu','memory','command','calendar','path','fragment'])
def test_effective_observation_readback_refuses_changed_manager_values(tmp_path,damage):
    code='''from pathlib import Path
import sys
from types import SimpleNamespace
from test_native_activation_reservation import manager_fixture
from test_native_observation_lifecycle import setup,configure
import household_native_lifecycle as life
import household_native_install as install
root,_=manager_fixture(Path(sys.argv[1]),SimpleNamespace(pid=__import__('os').getpid()))
old,new=setup(root,active=False);configure(root)
rows=life.read(root/'timers.json');damage=sys.argv[2]
unit=life.OBSERVATION_SERVICES[1];override={}
if damage=='cpu':override['CPUQuotaPerSecUSec']='1s'
elif damage=='memory':override['MemoryMax']='536870912'
elif damage=='command':override['ExecStart']='/other/python /worker'
elif damage=='calendar':unit=life.OBSERVATION_TRIGGERS[0];override['TimersCalendar']=['wrong']
elif damage=='path':unit=life.OBSERVATION_TRIGGERS[1];override['Paths']='/wrong (PathExists)'
else:override['FragmentPath']='/other/unit'
install._verify_effective_observation_schedule(old,root/'old/family',root/'units',guard=lambda:None)
rows[unit]['overrides']=override;life.save(root/'timers.json',rows)
try:install._verify_effective_observation_schedule(old,root/'old/family',root/'units',guard=lambda:None)
except ValueError:pass
else:raise AssertionError('changed effective observation value accepted')
'''
    result=subprocess.run([sys.executable,'-B','-c',code,str(tmp_path),damage],capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr


@pytest.mark.parametrize('damage',['command','executable','second'])
def test_retained_interpreter_entry_readback_is_exact(damage):
    raw=b'[Service]\nExecStart=/retained/python /worker --dispatch\n'
    command='/retained/python /worker --dispatch';actual='{ path=/retained/python ; argv[]='+command+' ; ignore_errors=no ; }'
    assert install._observation_entry_matches({'ExecStart':actual},raw)
    if damage=='command':actual=actual.replace('--dispatch','--capture')
    elif damage=='executable':actual=actual.replace('path=/retained/python','path=/other/python')
    else:actual+=' '+actual
    assert not install._observation_entry_matches({'ExecStart':actual},raw)


if __name__=='__main__':
    root=Path(sys.argv[1]);configure(root)
    if sys.argv[2]=='watch':life.watch(root/'reservation')
    else:life.recover(root/'reservation')
