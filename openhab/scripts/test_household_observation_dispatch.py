"""Real operational pointers; admission outcomes are explicit injected boundaries."""
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
import os,sys
import pytest
from household.codec import canonical,identity
from household.observation_request import retain_request,read_request
from household.observation_ready import READY,REQUEST,mark_ready,read_pointer,claim,acknowledge,pointer_for
from household.observation_dispatch import dispatch,FLAG
from household.state_archive_catalog import capture
from household.weather_originals import archive_inventory
from test_household_observation_request import request_case,files


def ready(case):
    kwargs,update=case;pin,request=retain_request(**kwargs)
    result=mark_ready(store=kwargs['store'],request_sha256=pin,clock_now=kwargs['clock_now'],guard=lambda:None,
        maximum_store_bytes=kwargs['maximum_store_bytes'])
    assert result['status']=='ready'
    argv=[FLAG,'--publish','--shared-observations','--shared-state-store',str(kwargs['store'])]
    return kwargs,pin,request,argv


def newer(kwargs):
    at=kwargs['clock_now']()+timedelta(seconds=1)
    changed={**kwargs,'clock_now':lambda:at}
    pin,request=retain_request(**changed)
    return pin,request,changed


def test_ready_claim_ack_preserve_all_originals_and_forecast_metadata(request_case):
    kwargs,pin,request,_=ready(request_case);root=kwargs['store']
    original={p:p.read_bytes() for p in (root/'weather-blobs').iterdir()}
    forecast=root/'forecast-capture-ready.json';forecast.write_bytes(b'original unrelated forecast signal');forecast.chmod(0o600)
    assert mark_ready(store=root,request_sha256=pin,clock_now=kwargs['clock_now'],guard=lambda:None,
        maximum_store_bytes=kwargs['maximum_store_bytes'])['status']=='already_ready'
    assert claim(store=root,guard=lambda:None)['request_sha256']==pin
    assert read_pointer(root,READY) is None and read_pointer(root,REQUEST)==pointer_for(pin,request)
    assert mark_ready(store=root,request_sha256=pin,clock_now=kwargs['clock_now'],guard=lambda:None,
        maximum_store_bytes=kwargs['maximum_store_bytes'])['status']=='already_claimed'
    assert acknowledge(store=root,request_sha256=pin,guard=lambda:None)['status']=='acknowledged'
    assert claim(store=root,guard=lambda:None) is None
    assert all(p.read_bytes()==raw for p,raw in original.items()) and forecast.read_bytes()==b'original unrelated forecast signal'


@pytest.mark.parametrize('status',[0,1,75,130,-9])
def test_claim_precedes_one_admission_attempt_and_never_automatically_retries(request_case,status):
    kwargs,pin,_,argv=ready(request_case);root=kwargs['store'];calls=[]
    def launch(command):
        calls.append(command)
        assert read_pointer(root,READY) is None and read_pointer(root,REQUEST)['request_sha256']==pin
        assert command[:11]==['--production','--minimum-mib','256','--preferred-mib','768','--tasks','24','--seconds','90','--',sys.executable]
        assert command[-2:]==['--shared-observation-request',pin] and FLAG not in command
        return status
    result=dispatch(argv,launch=launch,clock_now=kwargs['clock_now'])
    assert result['exit_code']==status and result['production_states_written'] is result['models_executed'] is None
    assert len(calls)==1
    assert dispatch(argv,launch=launch,clock_now=kwargs['clock_now'])['status']=='awaiting_observation_dispatch'
    assert len(calls)==1 and read_request(root,pin,guard=lambda:None)[0]['request_id']


def test_interrupted_supervisor_retains_exact_claim_without_relaunch(request_case):
    kwargs,pin,_,argv=ready(request_case)
    def interrupted(command):raise KeyboardInterrupt('supervisor interrupted after claim')
    with pytest.raises(KeyboardInterrupt):dispatch(argv,launch=interrupted,clock_now=kwargs['clock_now'])
    assert read_pointer(kwargs['store'],REQUEST)['request_sha256']==pin
    def forbidden(command):pytest.fail('unknown outcome was automatically retried')
    assert dispatch(argv,launch=forbidden,clock_now=kwargs['clock_now'])['status']=='awaiting_observation_dispatch'


def test_expired_signal_is_claimed_without_admission_or_deadline_renewal(request_case):
    from household.state_fields import clock
    kwargs,pin,request,argv=ready(request_case)
    def forbidden(command):pytest.fail('expired request entered resource admission')
    result=dispatch(argv,launch=forbidden,clock_now=lambda:clock(request['expires_at']))
    assert result['status']=='observation_dispatch_expired'
    assert read_pointer(kwargs['store'],READY) is None
    assert read_pointer(kwargs['store'],REQUEST)['expires_at']==request['expires_at']


def test_claim_is_metadata_only(request_case,monkeypatch):
    kwargs,pin,_,_=ready(request_case)
    import household.observation_request as original
    def forbidden(*a,**kw):pytest.fail('pre-admission claim decoded originals')
    monkeypatch.setattr(original,'read_request',forbidden)
    assert claim(store=kwargs['store'],guard=lambda:None)['request_sha256']==pin


def test_old_ack_preserves_newer_signal(request_case):
    kwargs,pin,_,_=ready(request_case);root=kwargs['store'];claim(store=root,guard=lambda:None)
    next_pin,_,next_kwargs=newer(kwargs)
    mark_ready(store=root,request_sha256=next_pin,clock_now=next_kwargs['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    acknowledge(store=root,request_sha256=pin,guard=lambda:None)
    assert read_pointer(root,READY)['request_sha256']==next_pin and read_pointer(root,REQUEST) is None


def test_guard_mutation_cannot_ack_newer_pointer(request_case):
    kwargs,pin,_,_=ready(request_case);root=kwargs['store'];next_pin,request,_=newer(kwargs);calls=[]
    def guard():
        calls.append(True)
        if len(calls)==2:(root/READY).write_bytes(canonical(pointer_for(next_pin,request)))
    with pytest.raises(ValueError,match='acknowledgement pointer changed'):acknowledge(store=root,request_sha256=pin,guard=guard)
    assert read_pointer(root,READY)['request_sha256']==next_pin


@pytest.mark.parametrize('failure',['quota','objects','disk','expired'])
def test_readiness_uses_original_archive_and_deadline_bounds(request_case,monkeypatch,failure):
    import household.observation_ready as ready_module
    import household.weather_originals as originals
    kwargs,_=request_case;pin,request=retain_request(**kwargs);root=kwargs['store'];before=files(root)
    maximum=16*1024**2;clock_now=kwargs['clock_now']
    if failure=='quota':maximum=sum(size for _,size in archive_inventory(root))
    elif failure=='objects':monkeypatch.setattr(originals,'MAX_OBJECTS',len(archive_inventory(root)))
    elif failure=='disk':monkeypatch.setattr(ready_module.shutil,'disk_usage',lambda p:SimpleNamespace(free=0))
    else:
        from household.state_fields import clock
        clock_now=lambda:clock(request['expires_at'])
    with pytest.raises(ValueError):mark_ready(store=root,request_sha256=pin,clock_now=clock_now,guard=lambda:None,maximum_store_bytes=maximum)
    assert files(root)==before


@pytest.mark.parametrize('malformed',[False,True])
def test_refused_signal_is_retained_off_watched_path(request_case,malformed):
    kwargs,pin,request,_=ready(request_case);root=kwargs['store']
    if malformed:(root/READY).write_bytes(b'{}')
    else:
        next_pin,new_request,_=newer(kwargs)
        (root/REQUEST).write_bytes(canonical(pointer_for(next_pin,new_request)));(root/REQUEST).chmod(0o600)
    before=(root/READY).read_bytes()
    with pytest.raises(ValueError):claim(store=root,guard=lambda:None)
    assert not (root/READY).exists()
    retained=list(root.glob('.interrupted-*'));assert len(retained)==1 and retained[0].read_bytes()==before
    assert read_request(root,pin,guard=lambda:None)[0]==request


def test_catalog_registers_active_signal_and_request_chain(request_case,tmp_path):
    from household.state_archive_catalog_pages import write_catalog
    kwargs,pin,_,_=ready(request_case);root=kwargs['store'];flat=capture(root)
    row=next(row for row in flat['objects'] if row['path']==READY)
    assert row['required_paths']==['weather-blobs/'+pin+'.json'] and row['retain_until'] is None
    pages=write_catalog(flat,directory=tmp_path/'pages',page_rows=2)
    assert list(pages['objects'])==flat['objects']
    claim(store=root,guard=lambda:None)
    claimed=capture(root);assert any(row['path']==REQUEST for row in claimed['objects'])


def test_catalog_refuses_mixed_valid_pointer_metadata(request_case):
    kwargs,pin,request,_=ready(request_case);root=kwargs['store'];pointer=pointer_for(pin,request)
    from household.state_fields import clock
    pointer['expires_at']=(clock(request['expires_at'])-timedelta(seconds=1)).isoformat()
    pointer['pointer_id']=identity({k:v for k,v in pointer.items() if k!='pointer_id'})
    (root/READY).write_bytes(canonical(pointer))
    with pytest.raises(ValueError,match='differs from original request'):capture(root)


@pytest.mark.parametrize('observation_named',[False,True])
def test_control_filename_and_payload_type_cannot_cross(request_case,observation_named):
    kwargs,_,_,_=ready(request_case);root=kwargs['store']
    if observation_named:
        from household.forecast_opportunity import POINTER
        value=dict(schema=POINTER,checkpoint_sha256='a'*64);value['pointer_id']=identity(value)
        (root/READY).write_bytes(canonical(value))
    else:(root/READY).rename(root/'forecast-capture-ready.json')
    with pytest.raises(ValueError,match='filename'):capture(root)


def test_segmented_catalog_preserves_active_control_dependency(request_case,tmp_path):
    from hashlib import sha256
    from household.state_archive_scan import begin_capture,capture_segment
    from household.state_archive_catalog_pages import finish_capture
    kwargs,_,_,_=ready(request_case);root=kwargs['store'];flat=capture(root);index=begin_capture(root)
    parts=[capture_segment(index,start=i,stop=min(i+2,len(index['files']))) for i in range(0,len(index['files']),2)]
    raw={part['start']:canonical(part) for part in parts}
    refs=[dict(start=part['start'],stop=part['stop'],bytes_sha256=sha256(raw[part['start']]).hexdigest()) for part in parts]
    pages=finish_capture(index,segments=refs,segment_reader=lambda ref:raw[ref['start']],directory=tmp_path/'segments',page_rows=2)
    assert pages['catalog_id']==flat['catalog_id'] and list(pages['objects'])==flat['objects']


@pytest.mark.parametrize('claiming',[False,True])
def test_real_exit_after_durable_ready_or_claim_keeps_exact_original(request_case,claiming):
    import household.observation_ready as lifecycle
    kwargs,_=request_case;pin,request=retain_request(**kwargs);root=kwargs['store']
    if claiming:mark_ready(store=root,request_sha256=pin,clock_now=kwargs['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    originals={p:p.read_bytes() for p in (root/'weather-blobs').iterdir()}
    child=os.fork()
    if child==0:
        try:
            real=lifecycle._sync
            def sync(path):real(path);os._exit(74 if claiming else 73)
            lifecycle._sync=sync
            if claiming:claim(store=root,guard=lambda:None)
            else:mark_ready(store=root,request_sha256=pin,clock_now=kwargs['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
            os._exit(1)
        except BaseException:os._exit(2)
    _,status=os.waitpid(child,0)
    assert os.waitstatus_to_exitcode(status)==(74 if claiming else 73)
    assert read_pointer(root,REQUEST if claiming else READY)==pointer_for(pin,request)
    if claiming:assert claim(store=root,guard=lambda:None) is None
    else:assert claim(store=root,guard=lambda:None)['request_sha256']==pin
    assert all(p.read_bytes()==raw for p,raw in originals.items())


def test_claim_waits_for_real_metadata_lock_only(request_case):
    import fcntl
    kwargs,pin,_,_=ready(request_case);root=kwargs['store']
    signal_read,signal_write=os.pipe();release_read,release_write=os.pipe();child=os.fork()
    if child==0:
        try:
            os.close(signal_read);os.close(release_write)
            fd=os.open(root/'publication.lock',os.O_RDWR);fcntl.flock(fd,fcntl.LOCK_EX)
            os.write(signal_write,b'1');os.read(release_read,1);os.close(fd);os._exit(0)
        except BaseException:os._exit(2)
    os.close(signal_write);os.close(release_read);released=[];seen=[]
    try:
        assert os.read(signal_read,1)==b'1'
        def guard():
            seen.append(True)
            if len(seen)==2:os.write(release_write,b'1');released.append(True)
        assert claim(store=root,guard=guard)['request_sha256']==pin and released
    finally:
        if not released:
            try:os.write(release_write,b'1')
            except BrokenPipeError:pass
        os.close(signal_read);os.close(release_write);_,status=os.waitpid(child,0)
    assert os.waitstatus_to_exitcode(status)==0


@pytest.mark.parametrize('extra',[['--shared-observation-capture'],['--shared-observation-request='+'a'*64],['--shared-common-prepare']])
def test_dispatch_refuses_mixed_modes_before_claim(request_case,extra):
    kwargs,_,_,argv=ready(request_case)
    with pytest.raises(ValueError):dispatch(argv+extra,launch=lambda command:pytest.fail('invalid dispatch admitted'))
    assert read_pointer(kwargs['store'],READY) is not None


def test_cold_script_dispatch_does_not_import_numerical_workers(tmp_path):
    import subprocess,json
    guard=tmp_path/'guard';guard.mkdir();store=tmp_path/'store';store.mkdir(mode=0o700)
    (guard/'sitecustomize.py').write_text('''
import sys,importlib.abc
class NoNumericalWorkers(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  roots=('numpy','scipy','weather_learning','household.pipeline','household.energy_model',
   'household.thermal_model','household.forecast_graph','household_native_training')
  if any(fullname==root or fullname.startswith(root+'.') for root in roots):
   raise RuntimeError('numerical worker import before admission: '+fullname)
sys.meta_path.insert(0,NoNumericalWorkers())
''')
    from household import observation_dispatch
    scripts=Path(observation_dispatch.__file__).resolve().parents[1]
    process=subprocess.run([sys.executable,'-B',str(scripts/'component_household_worker.py'),FLAG,
        '--publish','--shared-observations','--shared-state-store',str(store)],capture_output=True,timeout=20,
        env={**os.environ,'PYTHONPATH':str(guard)+':'+str(scripts),'PYTHONDONTWRITEBYTECODE':'1'})
    assert process.returncode==0,process.stderr.decode()
    assert json.loads(process.stdout)['status']=='awaiting_observation_dispatch'
