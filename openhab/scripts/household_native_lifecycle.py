"""One nonrenewable score-timer pause with manager-owned external cleanup.

The installed template runs outside the learner's work scope. Unknown or mixed
files remain quiescent and require reconciliation; this is not an undo journal.
A redundant no-op operator stop cannot be distinguished from the owned pause.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json
import os
import signal
import stat
import subprocess
import time
from uuid import uuid4

TIMERS=('thermal-provisional-forecast.timer','thermal-provisional-score.timer','thermal-native-geometry-prepare.timer')
SCORE=TIMERS[1]
TRANSITIONS=('ActiveEnterTimestampMonotonic','ActiveExitTimestampMonotonic','InactiveEnterTimestampMonotonic','InactiveExitTimestampMonotonic','InvocationID')
VERIFICATION_SLICE = 'earthship-work-nativeverification.slice'
OWNER_MEMORY = 256 * 1024**2
VERIFICATION_MEMORY = 256 * 1024**2
VERIFICATION_TASKS = 24


OBSERVATION_TRIGGERS=('household-observation-capture.timer','household-observation-delivery.path')
OBSERVATION_SERVICES=('household-observation-capture.service','household-observation-delivery.service')
_OBSERVATION_UNSET=object()
# Calibrated on the complete 619-source/62-history package. These are bounded
# read-only/control waits, not renewed model freshness or reservation authority.
VERIFY_WORKER_SECONDS={False:20,True:28}
VERIFY_SCOPE_SECONDS={False:24,True:32}
RESERVATION_ACK_SECONDS=35
HANDOFF_ACK_SECONDS=35
CLEANUP_ACK_SECONDS=45


def _observation_reference(path):
    from household_cycle_deploy import _directory,_bytes
    path=_directory(path)/'observation-schedule.json'
    return dict(path=str(path),sha256=sha256(_bytes(path,private=True,maximum=65536)).hexdigest())


def _observation_manifest(reference,family):
    """Small pinned read only; complete verification stays in the admitted leaf."""
    from household_cycle_deploy import _path,_bytes
    if not isinstance(reference,dict) or set(reference)!={'path','sha256'}:
        raise ValueError('pinned observation schedule reference required')
    path=_path(reference['path']);raw=_bytes(path,private=True,maximum=65536)
    if path.name!='observation-schedule.json' or sha256(raw).hexdigest()!=reference['sha256']:
        raise ValueError('original observation schedule changed')
    value=json.loads(raw)
    from household_native_family import CATALOG_OBSERVATION_SCHEDULE_SCHEMA,OBSERVATION_SCHEDULE_SCHEMA,OBSERVATION_FILES
    if (value.get('schema') not in (OBSERVATION_SCHEDULE_SCHEMA,CATALOG_OBSERVATION_SCHEDULE_SCHEMA) or value.get('family_path')!=str(family) or
            set(value.get('file_sha256',{}))!=set(OBSERVATION_FILES.values())):
        raise ValueError('observation schedule must bind exact family and units')
    for name,pin in value['file_sha256'].items():
        if sha256(_bytes(path.parent/name,private=True)).hexdigest()!=pin:
            raise ValueError('observation schedule source changed')
    return value


def _observation_for_family(data,family):
    if data.get('manage_observations') is not True:return None
    old=Path(data['previous']['stage']).parent/'family'
    if Path(family)==old:return data.get('previous_observation_schedule')
    if str(family)==data.get('family'):return data.get('observation_schedule')
    raise ValueError('observation verification requires original or selected family')


def _reservation_triggers(data):
    return TIMERS+OBSERVATION_TRIGGERS if data.get('manage_observations') is True else TIMERS


def _reservation_dependencies(root,data):
    result=_dependencies(root)
    if data.get('manage_observations') is True:
        from household_native_handoff import _observation_enablement
        result.update(_observation_enablement(root))
    return result


def _reservation_targets(root,family,data):
    result=_targets(root,family)
    if data.get('manage_observations') is True:
        from household_native_family import OBSERVATION_FILES
        reference=_observation_for_family(data,family)
        value=None if reference is None else _observation_manifest(reference,family)
        result.update({str(root/name):None if value is None else value['file_sha256'][name]
            for name in OBSERVATION_FILES.values()})
    return result


def _unmanaged_observations(root,data):
    if data.get('manage_observations') is True:return
    from household_native_family import OBSERVATION_FILES
    paths=[root/name for name in OBSERVATION_FILES.values()]
    paths.extend(root/directory/name for directory,name in (
        ('timers.target.wants',OBSERVATION_TRIGGERS[0]),('default.target.wants',OBSERVATION_TRIGGERS[1])))
    if any(p.exists() or p.is_symlink() for p in paths):
        raise ValueError('observation scheduling requires explicit external ownership')
    # Cached/transient actors may have no source file or enable link. They
    # still require explicit ownership before any reservation pause or recovery.
    from household_native_install import _effective_state
    for name in OBSERVATION_FILES.values():
        state=_effective_state(name)
        if (state.get('LoadState')!='not-found' or state.get('ActiveState')!='inactive'
                or state.get('FragmentPath','') or state.get('DropInPaths','')):
            raise ValueError('observation scheduling requires explicit external ownership')


def _verify_observation_bindings(record,current):
    data=record['request']
    if data.get('manage_observations') is not True:return
    root=Path(data['root']);old=Path(record['old_family'])
    if _reservation_targets(root,old,data)!=record['old_targets']:
        raise ValueError('original observation reservation targets changed')
    if record.get('new_family') is not None:
        if (current.get('observation_schedule')!=record.get('new_observation_schedule') or
                current.get('family')!=record['new_family'] or
                _reservation_targets(root,Path(record['new_family']),current)!=record['new_targets']):
            raise ValueError('selected observation reservation targets changed')


def _initial_observations(root,data):
    """Prove original effective definitions before reservation status or pauses."""
    if data.get('manage_observations') is not True:
        return _unmanaged_observations(root,data)
    reference=data.get('previous_observation_schedule')
    if reference is None:
        # First enablement grants no ownership of an already loaded actor.
        return _unmanaged_observations(root,{})
    from household_cycle_deploy import _bytes
    from household_native_install import _effective_state,_verify_observation_definition
    original_family=Path(data['previous']['stage']).parent/'family'
    value=_observation_manifest(reference,original_family);originals={}
    for name,pin in value['file_sha256'].items():
        path=root/name;before=fingerprint(path);raw=_bytes(path,private=True)
        if sha256(raw).hexdigest()!=pin:
            raise ValueError('original observation definition differs before reservation')
        originals[name]=(before,raw)
        _verify_observation_definition(_effective_state(name),name,root,raw)
    if (_observation_manifest(reference,original_family)!=value or
            any(fingerprint(root/name)!=before or _bytes(root/name,private=True)!=raw
                for name,(before,raw) in originals.items())):
        raise ValueError('original observation definitions changed before reservation')


def drain_observations(*,guard,read_state,monotonic=time.monotonic,sleep=time.sleep):
    """Allow the existing 105-second parent bound, never kill or renew it."""
    end=monotonic()+105;identities={};settled=set()
    while True:
        guard();finished=True
        for unit in OBSERVATION_SERVICES:
            state=read_state(unit);pid=state.get('MainPID')
            if (state.get('LoadState') not in ('loaded','not-found') or not isinstance(pid,str) or
                    not pid.isdecimal() or state.get('ActiveState') not in ('active','activating','deactivating','inactive')):
                raise ValueError('explicit stable observation worker state required')
            if pid!='0':
                if unit in settled:raise ValueError('observation worker restarted during drain')
                if unit in identities and identities[unit]!=pid:raise ValueError('observation worker changed during drain')
                identities[unit]=pid
            if state['ActiveState']!='inactive' or pid!='0':finished=False
            else:settled.add(unit)
        if finished:return
        if monotonic()>=end:raise TimeoutError('original observation workers did not drain within105 seconds')
        sleep(.25)


@contextmanager
def cancellation_boundary():
    previous={s:signal.getsignal(s) for s in (signal.SIGINT,signal.SIGTERM)}
    def cancel(signum,frame):
        # Subsequent cancellation must not interrupt coherent rollback.
        for sig in previous:signal.signal(sig,signal.SIG_IGN)
        raise KeyboardInterrupt('native activation cancelled')
    try:
        for sig in previous:signal.signal(sig,cancel)
        yield
    finally:
        for sig,handler in previous.items():signal.signal(sig,handler)


@contextmanager
def cleanup_boundary():
    """Do not let another cancellation orphan a child during bounded reap."""
    previous={sig:signal.getsignal(sig) for sig in (signal.SIGINT,signal.SIGTERM)}
    try:
        for sig in previous:signal.signal(sig,signal.SIG_IGN)
        yield
    finally:
        for sig,handler in previous.items():signal.signal(sig,handler)


def drain_score(*,guard,read_pid,monotonic=time.monotonic,sleep=time.sleep):
    end=monotonic()+130
    original=None
    while True:
        guard();pid=read_pid()
        if not isinstance(pid,str) or not pid.isdecimal():raise ValueError('explicit scorer identity required')
        if pid=='0':return
        if original is None:original=pid
        if original!=pid:raise ValueError('scorer identity changed during owned drain')
        if monotonic()>=end:raise TimeoutError('original scorer did not drain within130 seconds')
        sleep(1)


def process_identity(pid):
    try:
        raw=Path('/proc')/str(pid)/'stat';tail=raw.read_text().rsplit(')',1)[1].split()
        if tail[0]=='Z':return None
        return [int(pid),tail[19],Path('/proc/sys/kernel/random/boot_id').read_text().strip()]
    except (FileNotFoundError,ProcessLookupError):return None


def same_pause(before,after):
    keys=('ActiveState','UnitFileState','FragmentPath','DropInPaths',*TRANSITIONS)
    return all(before.get(k)==after.get(k) for k in keys) and after.get('ActiveState')=='inactive'


def save(path,value):
    from household_native_training import save as write
    write(path,value)
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def read(path):
    from household_native_training import read as load
    return load(path,2097152)


def _read_owner_status(path, *, deadline, guard=lambda: None):
    """Retry a verified replacement of the owner's mutable status file."""
    try:
        before = path.lstat()
    except FileNotFoundError:
        return read(path)
    for attempt in range(3):
        try:
            return read(path)
        except ValueError as error:
            if (str(error) not in ('runtime source changed', 'runtime source changed while reading')
                    or attempt == 2 or time.monotonic() >= deadline):
                raise
            current = path.lstat()
            if (current.st_dev, current.st_ino) == (before.st_dev, before.st_ino):
                raise
            guard()
            if time.monotonic() >= deadline:
                raise
            before = current


def _timer(unit):
    from household_native_install import _effective_state
    from household_cycle_deploy import _systemctl
    result=_effective_state(unit)
    extra=_systemctl('show',unit,*['--property='+key for key in TRANSITIONS])
    result.update(dict(row.split('=',1) for row in extra.splitlines() if '=' in row))
    if any(key not in result for key in TRANSITIONS):raise ValueError('explicit timer transition identities required')
    # next_elapse is deliberately omitted by _effective_state; it is not an ownership identity.
    return result


def fingerprint(path,*,link=False):
    path=Path(path);info=path.lstat()
    if info.st_uid!=os.getuid() or info.st_mode&0o022 and not stat.S_ISLNK(info.st_mode):raise ValueError('owned lifecycle path required')
    result=[info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_mtime_ns,info.st_ctime_ns]
    if link:
        if not stat.S_ISLNK(info.st_mode):raise ValueError('exact timer enablement link required')
        return result+[str(path.readlink())]
    from household_cycle_deploy import _bytes,_path,MAX_BYTES
    if path.name!='thermal-native-activation-owner@.service':
        return result+[sha256(_bytes(path)).hexdigest()]
    # Only this installed manager template needs '@'. Deployment/source readers
    # retain their closed path contract; the parent still uses that contract.
    if not path.is_absolute() or _path(path.parent)!=path.parent or path.resolve()!=path:
        raise ValueError('canonical activation template required')
    metadata=lambda row:(row.st_dev,row.st_ino,row.st_mode,row.st_uid,row.st_nlink,row.st_size,row.st_mtime_ns,row.st_ctime_ns)
    try:fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except OSError:raise ValueError('owned activation template unavailable') from None
    try:
        opened=os.fstat(fd)
        if (not stat.S_ISREG(opened.st_mode) or opened.st_uid!=os.getuid() or opened.st_mode&0o022 or
            opened.st_nlink!=1 or opened.st_size>MAX_BYTES or metadata(info)!=metadata(opened)):
            raise ValueError('bounded owned activation template required')
        raw=os.read(fd,MAX_BYTES+1)
        if (len(raw)!=opened.st_size or len(raw)>MAX_BYTES or metadata(opened)!=metadata(os.fstat(fd)) or
            metadata(opened)!=metadata(path.lstat()) or path.resolve()!=path):
            raise ValueError('activation template changed while reading')
        return result+[sha256(raw).hexdigest()]
    finally:os.close(fd)


def source_snapshot(repo):
    names=subprocess.check_output(['git','-C',str(repo),'ls-files','-z','openhab/scripts',
        'scripts/run-household-job.py','scripts/run-native-cleanup-learner.py'],timeout=10).decode().split('\0')
    paths=[repo/name for name in names if name.endswith('.py') and not Path(name).name.startswith('test_')]
    if not 1<=len(paths)<=1024:raise ValueError('bounded committed owner source closure required')
    return {str(path):fingerprint(path) for path in paths}


def verify_sources(data,*,full=True):
    sources=data['sources']
    if not isinstance(sources,dict) or not 1<=len(sources)<=1024:raise ValueError('bounded owner source closure required')
    for path,expected in sources.items():
        if full:actual=fingerprint(path)
        else:
            info=Path(path).lstat();actual=[info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_mtime_ns,info.st_ctime_ns]
            if Path(path).resolve()!=Path(path):raise ValueError('owner source closure path changed')
            expected=expected[:-1]
        if actual!=expected:raise ValueError('owner source closure changed')


def _dependencies(root):
    """Fixed base definitions, enable links, and target-parent identities."""
    paths={}
    for timer in TIMERS:
        link=root/'timers.target.wants'/timer
        paths[str(link)]=fingerprint(link,link=True) if link.exists() or link.is_symlink() else None
    for name in ('thermal-provisional-forecast.service','thermal-provisional-score.service',*TIMERS[:2]):
        paths[str(root/name)]=fingerprint(root/name)
    for parent in (root,root/'timers.target.wants',root/'thermal-provisional-forecast.service.d',root/'thermal-provisional-score.service.d',root/'thermal-provisional-score.timer.d'):
        info=parent.lstat()
        if parent.resolve()!=parent or not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o022:raise ValueError('owned unit parent required')
        paths[str(parent)]=[info.st_dev,info.st_ino,info.st_mode,info.st_uid]
    return paths


def _target_sources(root,family):
    from household_native_handoff import FILES
    targets={
        'forecast':root/'thermal-provisional-forecast.service.d/zzzz-household-cycle.conf',
        'score':root/'thermal-provisional-score.service.d/zzzz-household-score.conf',
        'score_timer':root/'thermal-provisional-score.timer.d/zzzz-household-native-timer.conf',
        'preparer_service':root/'thermal-native-geometry-prepare.service',
        'preparer_timer':root/'thermal-native-geometry-prepare.timer'}
    result={str(path):Path(family)/FILES[role] for role,path in targets.items()}
    capture=Path(family)/'forecast-timer.conf'
    result[str(root/'thermal-provisional-forecast.timer.d/zzzz-household-native-forecast-timer.conf')]=capture if capture.exists() else None
    return result


def _targets(root,family):
    from household_cycle_deploy import _bytes
    return {path:None if source is None else sha256(_bytes(source,private=True)).hexdigest()
            for path,source in _target_sources(root,family).items()}


def _matches(targets):
    from household_cycle_deploy import _bytes
    try:return all((not Path(path).exists() and not Path(path).is_symlink()) if pin is None else sha256(_bytes(path,private=True)).hexdigest()==pin for path,pin in targets.items())
    except (OSError,ValueError):return False


def _target_fingerprint(path):
    path=Path(path)
    return None if not path.exists() and not path.is_symlink() else fingerprint(path)


def _owned_pause(record,unit,after):
    """Accept only the sealed forecast override transition, never a timer restart."""
    from household_native_handoff import STARTUP_DROPIN, _family_dropins
    before=record['paused'][unit]
    after_dropins = after.get('DropInPaths', '').split()
    before_advertises_gate = any(Path(path).name == STARTUP_DROPIN for path in before.get('DropInPaths', '').split())
    after_advertises_gate = any(Path(path).name == STARTUP_DROPIN for path in after_dropins)
    if before_advertises_gate or after_advertises_gate:
        historical_absence = False
        if before_advertises_gate != after_advertises_gate:
            if unit not in OBSERVATION_TRIGGERS or record['request'].get('manage_observations') is not True:
                return False
            target = str(Path(record['request']['root']) / unit)
            old, new = record.get('old_targets', {}), record.get('new_targets', {})
            if before_advertises_gate:
                if after.get('LoadState') != 'not-found' or old.get(target) is None or target not in new or new[target] is not None:
                    return False
            else:
                if (before.get('LoadState') != 'not-found' or old.get(target) is not None
                        or new.get(target) is None or not _matches({target: new[target]})):
                    return False
                historical_absence = True
        try:
            root = Path(record['request']['root'])
            _family_dropins(before, root, unit, historical_absence=historical_absence)
            after_dropins = _family_dropins(after, root, unit)
        except (OSError, ValueError):
            return False
    if same_pause(before,after):return True
    if unit in OBSERVATION_TRIGGERS and record['request'].get('manage_observations') is True:
        if not record.get('new_targets') or after.get('ActiveState')!='inactive' or after_dropins:return False
        root=Path(record['request']['root']);target=str(root/unit)
        old,new=record['old_targets'],record['new_targets']
        if not (_matches({target:old.get(target)}) or _matches({target:new.get(target)})):return False
        # systemd can still cache an inactive fragment after its owned unlink,
        # or collect that one unit before the remaining removals finish.
        original = record['original'][unit]
        if (record['phase'] == 'quiesced' and original.get('ActiveState') == 'inactive'
                and original.get('UnitFileState') in ('disabled', 'static')
                and before.get('LoadState') == 'loaded'
                and record['request'].get('previous_observation_schedule') is not None
                and 'new_observation_schedule' in record and record['new_observation_schedule'] is None
                and old.get(target) is not None and target in new and new[target] is None
                and _matches({target: None})
                and after.get('MainPID', '0') in ('', '0')
                and all(_matches({path: old.get(path)}) or _matches({path: new.get(path)})
                        for path in old.keys() | new.keys())):
            if after.get('LoadState') == 'loaded':
                return (after.get('FragmentPath') == target
                        and after.get('UnitFileState') in ('', before.get('UnitFileState'))
                        and all(after[key] == before[key] for key in TRANSITIONS))
            if after.get('LoadState') == 'not-found':
                return (after.get('FragmentPath', '') == '' and after.get('UnitFileState', '') == ''
                        and all(after[key] == before[key] or not after[key].strip('0') for key in TRANSITIONS))
        if after.get('LoadState')=='not-found':
            # No observer is restarted when a fully removed, unenabled schedule
            # is selected. Collection of its inactive unit may clear timestamps.
            return new.get(target) is None and _matches(new) and after.get('FragmentPath','')==''
        if (after.get('LoadState')!='loaded' or after.get('FragmentPath')!=target or
                after.get('UnitFileState') not in ('disabled','static',before.get('UnitFileState')) or
                any(after.get(k)!=before.get(k) for k in TRANSITIONS)):
            return False
        return Path(target).is_file()
    if unit!=TIMERS[0] or record.get('new_family') is None or not record.get('new_targets'):return False
    # A reload changes definitions while preserving the original inactive epoch.
    # During interrupted installation/undo each file may be old or new; recovery
    # still requires a complete family before it can resume any schedule.
    keys=('ActiveState','UnitFileState','FragmentPath',*TRANSITIONS)
    if after.get('ActiveState')!='inactive' or any(before.get(k)!=after.get(k) for k in keys):return False
    old,new=record['old_targets'],record['new_targets']
    for path in set(old)|set(new):
        if not (_matches({path:old.get(path)}) or _matches({path:new.get(path)})):return False
    target=str(Path(record['request']['root'])/'thermal-provisional-forecast.timer.d/zzzz-household-native-forecast-timer.conf')
    expected_dropins = [target] if new.get(target) is not None else []
    if after_dropins != expected_dropins:return False
    from household_cycle_deploy import _bytes
    family=Path(record['new_family'])
    if new.get(target) is None:
        calendar=read(family/'family.json')['original_forecast_warm_clock']
    else:
        raw=_bytes(family/'forecast-timer.conf',private=True)
        if sha256(raw).hexdigest()!=new[target]:return False
        rows=[r.split('=',1)[1] for r in raw.decode().splitlines() if r.startswith('OnCalendar=') and r!='OnCalendar=']
        if len(rows)!=1:return False
        calendar=rows[0]
    return after.get('TimersCalendar')==[calendar]


def _work_group():
    from household_job_pool import POOL_NAME
    return f'/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/earthship.slice/{POOL_NAME}'


def _verification_pool():
    from household_job_pool import _counter
    path = Path('/sys/fs/cgroup') / _work_group().lstrip('/') / VERIFICATION_SLICE
    if (path.resolve() != path or _counter(path/'memory.max') != VERIFICATION_MEMORY
            or _counter(path/'memory.swap.max') != 0
            or _counter(path/'pids.max') != VERIFICATION_TASKS):
        raise ValueError('capped native verification reservation required')
    return path


def _admit_owner_memory(*, available_bytes, pool_limit_bytes, pool_used_bytes,
                        jobs, minimum_bytes, preferred_bytes, reserve_bytes):
    """Tag a refusal from the original snapshot without changing admission."""
    from household_job_budget import AdmissionDeferred, admit_memory
    try:
        return admit_memory(available_bytes=available_bytes, pool_limit_bytes=pool_limit_bytes,
                            pool_used_bytes=pool_used_bytes, jobs=jobs, minimum_bytes=minimum_bytes,
                            preferred_bytes=preferred_bytes, reserve_bytes=reserve_bytes)
    except AdmissionDeferred as error:
        # This owner always requests one fixed whole-MiB allocation with no child.
        # Only the original admission function decides whether the owner can start.
        if minimum_bytes == preferred_bytes == OWNER_MEMORY + VERIFICATION_MEMORY:
            reserved = sum(job['limit_bytes'] for job in jobs.values())
            used = sum(job['used_bytes'] for job in jobs.values())
            error.host_limited = available_bytes < reserve_bytes + reserved + minimum_bytes
            error.pool_limited = pool_limit_bytes < reserved + max(0, pool_used_bytes - used) + minimum_bytes
        raise


def start_owner(unit,*,before_start=lambda:None,check_pending=None):
    """Recheck a brief pool shortage before dispatch, never after an attempted start."""
    from household_job_launch import admission_gate
    from household_job_budget import AdmissionDeferred
    from household_job_pool import POOL_NAME,HOST_RESERVE,available_memory,read_pool,_counter,check_host_pressure
    from household_cycle_deploy import _systemctl
    path=Path('/run/user')/str(os.getuid())/'earthship-job-admission.lock'
    commitment=OWNER_MEMORY+VERIFICATION_MEMORY
    deadline=None
    for attempt in range(10):
        if deadline is not None:
            check_pending()
        relative=_systemctl('show',POOL_NAME,'--value','-p','ControlGroup')
        if relative!=_work_group():raise ValueError('original shared work pool required')
        pool=Path('/sys/fs/cgroup')/relative.lstrip('/')
        options={}
        if deadline is not None:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise refusal
            options['seconds']=remaining
        with admission_gate(path,**options) as verify:
            check_host_pressure()
            snapshot=read_pool(pool)
            if VERIFICATION_SLICE in snapshot['jobs']:
                raise AdmissionDeferred('native verification reservation still in use')
            available=available_memory()
            try:
                _admit_owner_memory(available_bytes=available,**snapshot,
                    minimum_bytes=commitment,preferred_bytes=commitment,reserve_bytes=HOST_RESERVE)
            except AdmissionDeferred as error:
                # Wait only for pool space. Host pressure, insufficient host RAM,
                # lock contention and an existing reservation must yield immediately.
                reserved=sum(job['limit_bytes'] for job in snapshot['jobs'].values())
                if (type(error) is not AdmissionDeferred or check_pending is None or
                        available<HOST_RESERVE+reserved+commitment or attempt==9):
                    raise
                refusal=error
            else:
                verify()
                if deadline is not None and time.monotonic()>=deadline:raise refusal
                before_start()
                _systemctl('start',unit)
                if _counter(pool/unit/'memory.max')!=OWNER_MEMORY or _counter(pool/unit/'memory.swap.max')!=0:
                    raise ValueError('external recovery service commitment differs')
                _verification_pool()
                verify()
                return
        # No admission lock or worker reservation is held during the wait.
        if deadline is None:deadline=time.monotonic()+10
        if deadline-time.monotonic()<1:raise refusal
        time.sleep(1)
        if time.monotonic()>=deadline:raise refusal


def _request_pin(data):
    return sha256(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


MANAGED_STARTUP_HOLD = 'managed-source-handoff.hold'


def managed_startup_hold(state):
    from thermal_model.forcing_capture import _private_directory

    return _private_directory(state) / MANAGED_STARTUP_HOLD


def _managed_hold_record(intent, binding):
    import re

    intent = Path(intent)
    if (not intent.is_absolute() or intent.resolve(strict=True) != intent
            or intent.name != 'intent.json' or not re.fullmatch('[0-9a-f]{64}', binding)):
        raise ValueError('Exact managed pause intent required')
    original = read(intent)
    if original.get('binding') != binding:
        raise ValueError('Managed pause intent binding differs')
    return dict(schema='earthship-managed-native-startup-hold/v1', binding=binding,
                intent=str(intent), intent_sha256=_request_pin(original),
                boot=process_identity(os.getpid())[2])


def arm_managed_startup_hold(state, intent, binding):
    """Durably block startup before the outer coordinator pauses any triggers."""
    from household.state_storage import _write_new
    from thermal_model.runtime_bundle import _sync_directory

    hold = managed_startup_hold(state)
    record = _managed_hold_record(intent, binding)
    _write_new(hold, json.dumps(record, sort_keys=True, separators=(',', ':')).encode())
    _sync_directory(hold.parent)
    if read(hold) != record:
        raise ValueError('Managed startup hold readback differs')


def release_managed_startup_hold(state, intent, binding, *, verify_restored):
    """Clear only a same-boot hold with a verified terminal manager receipt."""
    import re
    from thermal_model.runtime_bundle import _sync_directory

    hold = managed_startup_hold(state)
    expected = _managed_hold_record(intent, binding)
    finished = Path(intent).with_name('finished.json')
    terminal = read(finished)
    if (read(hold) != expected or terminal.get('binding') != binding
            or terminal.get('side') not in ('before', 'after')
            or not re.fullmatch('[0-9a-f]{64}', terminal.get('deployment', ''))
            or not isinstance(terminal.get('restored'), list) or not terminal['restored']
            or terminal.get('automatic_actuation') is not False):
        raise ValueError('Verified same-boot managed restoration required')
    verify_restored()
    if read(hold) != expected or read(finished) != terminal or _managed_hold_record(intent, binding) != expected:
        raise ValueError('Managed restoration evidence changed before startup release')
    hold.unlink()
    _sync_directory(hold.parent)


def _finished_attempt(path):
    """Only durable completed recovery or proven never-dispatched starts clear."""
    status=path/'status.json'
    if not status.exists():return False
    record=read(status)
    if record.get('phase')=='restored':return True
    if (set(record)!={'schema','phase','nonce','request_sha256'} or
        record['schema']!='earthship-native-activation-never-armed/v1' or
        record['phase']!='never_armed' or record['nonce']!=path.name):return False
    request=read(path/'request.json')
    return (request.get('nonce')==path.name and request.get('phase')=='never_armed' and
        request.get('start_attempted') is False and _request_pin(request)==record['request_sha256'])


class Reservation:
    def __init__(self,state,run,previous,*,guard,before_launch=lambda:None,manage_observations=False,previous_observation_schedule=None):
        from household_native_training import directory
        from household_cycle_deploy import verify_stage,_systemctl
        repo=Path(__file__).resolve().parents[2]
        if subprocess.check_output(['git','-C',str(repo),'status','--porcelain'],timeout=10).strip():raise ValueError('clean Git-backed repaired release required')
        from household_native_training import effective_selection
        if effective_selection()!={k:previous[k] for k in ('stage','deployment_sha256')}:raise ValueError('selected model changed before reservation')
        from thermal_model.forcing_capture import _private_directory
        root=_private_directory(Path(state))/'activation-reservations'
        if root.exists() or root.is_symlink():
            _private_directory(root)
            for path in root.iterdir():
                _private_directory(path)
                if not _finished_attempt(path):raise ValueError('previous reservation requires reconciliation')
        guard()
        self.guard=guard;self.nonce=uuid4().hex;self.directory=root/self.nonce
        self.request=self.directory/'request.json';self.status=self.directory/'status.json'
        self.unit='thermal-native-activation-owner@'+self.nonce+'.service'
        stage=Path(previous['stage']);record=verify_stage(stage,expected_deployment_sha256=previous['deployment_sha256'])
        settings=read(read(stage/'cycle.json')['forecast_config'])
        self.data=dict(nonce=self.nonce,owner=process_identity(os.getpid()),run=str(run),previous=previous,
            root=str(Path(record['service_file']).parent),shared_lock=settings['shared_lock'],
            expires=time.monotonic()+min(600,max(0,getattr(guard,'deadline',time.monotonic()+600)-time.monotonic())),
            phase='reserve',family=None,handoff_deadline=None,start_attempted=False,sources=source_snapshot(repo),source_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        if type(manage_observations) is not bool or previous_observation_schedule is not None and not manage_observations:
            raise ValueError('explicit observation lifecycle selection required')
        if manage_observations:
            reference=None if previous_observation_schedule is None else _observation_reference(previous_observation_schedule)
            if reference is not None:
                from household_native_family import verify_observation_schedule
                value=verify_observation_schedule(Path(reference['path']).parent,guard=guard)
                if value['family_path']!=str(stage.parent/'family'):raise ValueError('previous observation family differs')
            self.data.update(manage_observations=True,previous_observation_schedule=reference,observation_schedule=None)
        _initial_observations(Path(self.data['root']),self.data)
        # All source/selection/settings/prior-attempt preflight precedes publication.
        guard();directory(root);directory(self.directory)
        dispatched=False
        def pending_owned():
            return (not dispatched and not (self.status.exists() or self.status.is_symlink()) and
                    self.request.exists() and _request_pin(read(self.request))==_request_pin(self.data))
        def require_pending():
            guard()
            if time.monotonic()>=self.data['expires']:
                raise TimeoutError('owner admission exceeds original reservation')
            if not pending_owned():raise ValueError('pending reservation changed')
        def check_pending():
            require_pending()
            if effective_selection()!={k:previous[k] for k in ('stage','deployment_sha256')}:
                raise ValueError('selected model changed during admission')
            verify_sources(self.data,full=False)
            guard()
        def before_start():
            nonlocal dispatched
            # Another writer may have changed the request while waiting for admission.
            require_pending()
            # Spend a retained retry only once admission can begin.
            before_launch()
            # Mark ambiguous BEFORE sending the manager command, never afterward.
            dispatched=True;self.data['start_attempted']=True;save(self.request,self.data)
        try:
            save(self.request,self.data)
            start_owner(self.unit,before_start=before_start,check_pending=check_pending)
            self.wait('reserved')
            drain_score(guard=self.check,read_pid=lambda:_systemctl('show','thermal-provisional-score.service','-p','MainPID','--value'))
            if manage_observations:drain_observations(guard=self.check,read_state=_timer)
        except BaseException as error:
            if not dispatched:
                # A changed request or foreign status needs reconciliation.
                if not pending_owned():raise
                self.data['phase']='never_armed';save(self.request,self.data)
                save(self.status,dict(schema='earthship-native-activation-never-armed/v1',phase='never_armed',
                    nonce=self.nonce,request_sha256=_request_pin(self.data)))
                raise
            self.data['phase']='release';save(self.request,self.data)
            if self.status.exists():
                try:self.close()
                except BaseException as cleanup:error.add_note('external pause reconciliation required: '+type(cleanup).__name__)
            raise
    def wait(self,phase):
        end=min(self.data['expires'],time.monotonic()+(RESERVATION_ACK_SECONDS if self.data.get('manage_observations') is True else 15))
        if phase=='quiesced':end=min(end,self.data['handoff_deadline'])
        while time.monotonic()<end:
            self.guard()
            if self.status.exists():
                value = _read_owner_status(self.status, deadline=end, guard=self.guard)
                if value.get('phase')==phase:return value
                if value.get('phase')=='reconciliation_required':raise ValueError('activation reservation requires reconciliation: '+value.get('reason',''))
            time.sleep(.1)
        raise TimeoutError('external activation owner acknowledgment missing')
    def check(self):
        self.guard()
        if time.monotonic()>=self.data['expires']:raise TimeoutError('activation reservation expired')
        value = _read_owner_status(self.status, deadline=self.data['expires'], guard=self.guard)
        if value['phase'] not in ('reserved','stopping','quiesced') or process_identity(value['manager'][0])!=value['manager']:raise ValueError('external activation owner lost')
    def quiesce(self,family,*,observation_schedule=_OBSERVATION_UNSET):
        self.check()
        if self.data.get('manage_observations') is True:
            if observation_schedule is _OBSERVATION_UNSET:
                raise ValueError('explicit selected observation schedule required')
            reference=None if observation_schedule is None else _observation_reference(observation_schedule)
            if reference is None and self.data.get('previous_observation_schedule') is None:
                raise ValueError('explicit observation schedule transition required')
            if reference is not None:_observation_manifest(reference,Path(family))
            self.data['observation_schedule']=reference
        elif observation_schedule is not _OBSERVATION_UNSET and observation_schedule is not None:raise ValueError('observation transition was not reserved')
        self.data.update(phase='handoff',family=str(family),handoff_deadline=min(self.data['expires'],time.monotonic()+(HANDOFF_ACK_SECONDS if self.data.get('manage_observations') is True else 15)));save(self.request,self.data);self.wait('quiesced')
    def require_observation_transition(self,handoff):
        self.check()
        status = _read_owner_status(self.status, deadline=self.data['expires'], guard=self.guard)
        expected=dict(selected=self.data.get('observation_schedule'),previous=self.data.get('previous_observation_schedule'))
        if (self.data.get('manage_observations') is not True or status['phase']!='quiesced' or
                handoff.get('schema')!='earthship-native-thermal-handoff/v5' or
                handoff.get('observation_schedules')!=expected or handoff.get('family')!=self.data.get('family') or
                status.get('new_family')!=handoff.get('family')):
            raise ValueError('exact externally quiesced observation transition required')
        current=_current_request(self.request,status['request'])
        if current!=self.data:raise ValueError('observation reservation changed')
        _verify_observation_bindings(status,current)
        root=Path(self.data['root'])
        if (Path(handoff['originals']['forecast_service']['path']).parent!=root or
                status.get('new_targets')!=_reservation_targets(root,Path(handoff['family']),self.data) or
                any(status['new_targets'].get(row['target'])!=(None if row['desired'] is None else row['desired']['sha256'])
                    for row in handoff['changes'].values())):
            raise ValueError('observation reservation target bindings differ')
        from household_native_handoff import _observation_units_inactive
        _observation_units_inactive(root)
    def close(self):
        # The attached child may have recorded a handoff after this owner was
        # constructed. Recovery needs the durable family and schedule fields.
        current = _bound_request(self.request, self.data)
        self.data = dict(current, phase='release')
        save(self.request, self.data)
        end=time.monotonic()+(CLEANUP_ACK_SECONDS if self.data.get('manage_observations') is True else 30)
        while time.monotonic()<end:
            value = _read_owner_status(self.status, deadline=end)
            if value['phase']=='restored':return
            if value['phase']=='reconciliation_required':raise ValueError('external cleanup requires reconciliation: '+value.get('reason',''))
            time.sleep(.1)
        raise TimeoutError('external cleanup acknowledgment missing')


def attach(directory,*,guard):
    """Same nonce in staged child; external owner remains sole schedule authority."""
    result=Reservation.__new__(Reservation);result.directory=Path(directory);result.request=result.directory/'request.json';result.status=result.directory/'status.json';result.data=read(result.request);result.guard=guard
    result.nonce=result.data['nonce'];result.unit='thermal-native-activation-owner@'+result.nonce+'.service';result.check();return result


def verify_manager_domain(data):
    """Refuse an attachment inside the worker's kill domain or wrong manager epoch."""
    from household_cycle_deploy import _systemctl
    unit='thermal-native-activation-owner@'+data['nonce']+'.service'
    own=Path('/proc/self/cgroup').read_text().strip()
    parent=Path('/proc')/str(data['owner'][0])/'cgroup'
    if parent.exists():
        owner=parent.read_text().strip()
        if own==owner or own.startswith(owner+'/'):raise ValueError('external recovery shares worker kill domain')
    expected='0::'+_work_group()+'/'+unit
    if own!=expected:raise ValueError('manager-owned activation recovery service required')
    keys=('InvocationID','ControlGroup','ExecStart','ExecStopPost','FragmentPath','DropInPaths','MemoryMax','MemorySwapMax','TasksMax','KillMode','CPUQuotaPerSecUSec','Requires','After')
    state=dict(row.split('=',1) for row in _systemctl('show',unit,*['--property='+k for k in keys]).splitlines() if '=' in row)
    if (state.get('InvocationID')!=os.environ.get('INVOCATION_ID') or not state.get('InvocationID') or
        state.get('MemoryMax')!='268435456' or state.get('MemorySwapMax')!='0' or state.get('TasksMax')!='24' or
        state.get('CPUQuotaPerSecUSec')!='300ms' or state.get('KillMode')!='control-group' or
        'household_native_lifecycle' not in state.get('ExecStart','') or '--recover' not in state.get('ExecStopPost','') or
        VERIFICATION_SLICE not in state.get('Requires','').split() or
        VERIFICATION_SLICE not in state.get('After','').split() or
        state.get('DropInPaths') or own!='0::'+state.get('ControlGroup','')):
        raise ValueError('pinned capped external recovery topology required')
    _verification_pool()
    slice_keys=('FragmentPath','DropInPaths','StopWhenUnneeded','ControlGroup')
    slice_state=dict(row.split('=',1) for row in _systemctl('show',VERIFICATION_SLICE,
        *['--property='+k for k in slice_keys]).splitlines() if '=' in row)
    definition=Path(state['FragmentPath']).with_name(VERIFICATION_SLICE)
    if (slice_state.get('FragmentPath')!=str(definition) or slice_state.get('DropInPaths')
            or slice_state.get('StopWhenUnneeded')!='yes'
            or slice_state.get('ControlGroup')!=_work_group()+'/'+VERIFICATION_SLICE):
        raise ValueError('pinned native verification slice definition required')
    return dict(invocation=state['InvocationID'],fragment=state['FragmentPath'],
        definition=fingerprint(state['FragmentPath']),verification_slice=fingerprint(definition))


def _verification_worker(request,pin,family,output,*,effective=False):
    """Read-only admitted leaf: run the existing complete validators unchanged."""
    data=read(request)
    if (_request_pin(data)!=pin or request.resolve()!=request or output.parent!=request.parent or
        output.exists() or output.is_symlink() or not output.name.startswith('verification-') or
        data['source_sha256']!=sha256(Path(__file__).read_bytes()).hexdigest()):
        raise ValueError('pinned private family verification required')
    if family not in (Path(data['previous']['stage']).parent/'family',Path(data['run'])/'family'):
        raise ValueError('original or candidate family required')
    verify_sources(data)
    managed=data.get('manage_observations') is True
    seconds=VERIFY_WORKER_SECONDS[bool(effective)] if managed else (20 if effective else 10)
    end=time.monotonic()+seconds
    def guard():
        if time.monotonic()>=end:raise TimeoutError('bounded family verification expired')
    if managed:
        from household_dispatch_validation import installation_dispatch_validation
        with installation_dispatch_validation(guard) as final_check:
            if effective:
                from household_native_install import _verify_effective_family
                result=_verify_effective_family(family,guard=guard)
            else:
                from household_native_family import verify
                result=verify(family,guard=guard)
            if data.get('manage_observations') is True:
                reference=_observation_for_family(data,family)
                if reference is not None:
                    from household_native_family import verify_observation_schedule
                    value=verify_observation_schedule(Path(reference['path']).parent,guard=guard)
                    if value!=_observation_manifest(reference,family):raise ValueError('admitted observation family differs')
                if effective:
                    from household_native_install import _verify_effective_observation_schedule
                    result=dict(result,observation_schedule=_verify_effective_observation_schedule(reference,family,Path(data['root']),guard=guard))
            final_check()
    else:
        if effective:
            from household_native_install import _verify_effective_family
            result=_verify_effective_family(family,guard=guard)
        else:
            from household_native_family import verify
            result=verify(family,guard=guard)
    guard();verify_sources(data)
    if _request_pin(read(request))!=pin:raise ValueError('verification request changed')
    save(output,dict(schema='earthship-native-family-check/v1',request_sha256=pin,
        family=str(family),effective=effective,result=result))


def _run_reserved_verification(command, *, seconds, guard):
    """Run one read-only leaf in the slice charged before the pause."""
    from household_job_launch import confirm_scope, start_scope, stop_scope

    pool = _verification_pool()
    guard()
    if any(child.is_dir() for child in pool.iterdir()):
        raise ValueError('native verification reservation already has a child')
    unit = 'earthship-job-'+uuid4().hex+'.scope'
    process = start_scope(command, unit=unit, memory_bytes=VERIFICATION_MEMORY,
        production=True, tasks=VERIFICATION_TASKS, seconds=seconds, slice_name=VERIFICATION_SLICE)
    try:
        status = confirm_scope(process, pool/unit, memory_bytes=VERIFICATION_MEMORY,
            verify=guard, check=guard)
        if status is not None:
            return status
        while process.poll() is None:
            guard()
            # Wake on exit while retaining the regular pressure/source checks.
            try:
                return process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                continue
        return process.wait()
    except BaseException:
        with cleanup_boundary():
            process.cancel()
            try:
                stop_scope(unit)
            finally:
                process.wait()
        raise


def _verify_family(directory,family,*,effective=False):
    """Verify on reserved RAM outside the CPU-capped pause owner."""
    import sys
    from household_job_pool import check_host_pressure
    directory=Path(directory);family=Path(family);request=directory/'request.json'
    data=read(request);pin=_request_pin(data)
    output=directory/('verification-'+uuid4().hex+'.json')
    seconds=VERIFY_SCOPE_SECONDS[bool(effective)] if data.get('manage_observations') is True else (24 if effective else 10)
    end=time.monotonic()+seconds
    def checked():
        check_host_pressure()
        if time.monotonic()>=end:raise TimeoutError('bounded family verification expired')
        verify_sources(data,full=False)
    command=[sys.executable,'-B',str(Path(__file__)),
        '--verify-family',str(family),'--verification-request',str(request),
        '--verification-pin',pin,'--verification-output',str(output)]
    if effective:command+=['--verify-effective']
    result=_run_reserved_verification(command,seconds=seconds,guard=checked)
    checked();verify_sources(data)
    if result:raise ValueError('external family verification failed')
    value=read(output)
    if (set(value)!={'schema','request_sha256','family','effective','result'} or
        value['schema']!='earthship-native-family-check/v1' or value['request_sha256']!=pin or
        value['family']!=str(family) or value['effective'] is not effective or _request_pin(read(request))!=pin):
        raise ValueError('family verification result binding changed')
    return value['result']


def _bound_request(request,data):
    """Verify durable request identity without interpreting a boot's clock."""
    current=read(request)
    mutable={'phase','family','handoff_deadline'}
    if data.get('manage_observations') is True:mutable.add('observation_schedule')
    if {k:v for k,v in current.items() if k not in mutable}!={k:v for k,v in data.items() if k not in mutable}:
        raise ValueError('reservation owner record changed')
    return current


def _current_request(request,data):
    current=_bound_request(request,data)
    handoff_wait=HANDOFF_ACK_SECONDS if data.get('manage_observations') is True else 15
    if current['phase']=='handoff' and (type(current.get('handoff_deadline')) not in (float,int) or
        not 0<current['handoff_deadline']<=min(data['expires'],time.monotonic()+handoff_wait)):raise ValueError('bounded handoff acknowledgement deadline required')
    return current


def watch(directory):
    from household_cycle_deploy import _systemctl
    directory=Path(directory);request=directory/'request.json';status=directory/'status.json';data=read(request)
    if data.get('start_attempted') is not True or data.get('phase')!='reserve':raise ValueError('dispatched original reservation required')
    if data['nonce']!=directory.name or data['source_sha256']!=sha256(Path(__file__).read_bytes()).hexdigest():raise ValueError('pinned external owner required')
    verify_sources(data)
    manager_binding=verify_manager_domain(data)
    old=Path(data['previous']['stage']).parent/'family'
    root=Path(data['root']);_initial_observations(root,data)
    baseline=_reservation_dependencies(root,data);timers={unit:_timer(unit) for unit in _reservation_triggers(data)}
    if any(v.get('ActiveState') not in ('active','inactive') for v in timers.values()):raise ValueError('stable original timer activity required')
    info=Path(data['shared_lock']).lstat();lock_identity=[info.st_dev,info.st_ino]
    record=dict(phase='preparing',manager=process_identity(os.getpid()),manager_binding=manager_binding,original=timers,paused={},dependencies=baseline,
        lock_identity=lock_identity,old_family=str(old),old_targets=_reservation_targets(root,old,data),new_family=None,new_targets=None,request=data)
    if not _matches(record['old_targets']):raise ValueError('original family files changed')
    record['original_target_identities']={path:_target_fingerprint(path) for path in record['old_targets']}
    save(status,record)
    # Persist the unchanged baseline before the admitted read-only leaf. A RAM
    # defer, cancellation or dead parent must not leave an uncloseable attempt.
    if (_current_request(request,data)['phase']!='reserve' or process_identity(data['owner'][0])!=data['owner'] or
        time.monotonic()>=data['expires']):return
    selected=_verify_family(directory,old)
    if selected['deployment_sha256']!=data['previous']['deployment_sha256']:raise ValueError('previous family pin differs')
    verify_sources(data)
    latest=_current_request(request,data)
    if latest['phase']!='reserve' or process_identity(data['owner'][0])!=data['owner'] or time.monotonic()>=data['expires']:return
    _initial_observations(root,data)
    if (verify_manager_domain(data)!=manager_binding or _reservation_dependencies(root,data)!=baseline or
        any(_timer(unit)!=timers[unit] for unit in _reservation_triggers(data)) or
        any(_target_fingerprint(path)!=saved for path,saved in record['original_target_identities'].items())):
        raise ValueError('pre-arm ownership changed during verification')
    record['phase']='armed';save(status,record)
    def pause(unit, expected_family=None):
        if data.get('manage_observations') is True and unit in OBSERVATION_TRIGGERS:
            current=_current_request(request,data)
            if (current['phase']!='reserve' or process_identity(data['owner'][0])!=data['owner'] or time.monotonic()>=data['expires']):
                raise ValueError('observation pause authorization elapsed')
        if unit!=SCORE and not (data.get('manage_observations') is True and unit in OBSERVATION_TRIGGERS):
            current=_current_request(request,data)
            if (current['phase']!='handoff' or current['family']!=expected_family or
                process_identity(data['owner'][0])!=data['owner'] or time.monotonic()>=current['handoff_deadline']):
                raise ValueError('handoff authorization elapsed before pause')
        # Persist intention BEFORE a possible stop. A kill before its readback is ambiguous.
        record['phase']='stopping';record['stopping']=unit;save(status,record)
        if _timer(unit)!=timers[unit]:raise ValueError('timer changed before owned stop')
        if timers[unit]['ActiveState']=='active':_systemctl('stop',unit)
        stopped=_timer(unit)
        if stopped['ActiveState']!='inactive':raise ValueError('timer did not stop')
        record['paused'][unit]=stopped;record.pop('stopping',None);save(status,record)
    pause(SCORE)
    if data.get('manage_observations') is True:
        for unit in OBSERVATION_TRIGGERS:pause(unit)
    record['phase']='reserved';save(status,record)
    while True:
        current=_current_request(request,data)
        _unmanaged_observations(root,data)
        _verify_observation_bindings(record,current)
        verify_sources(data,full=False)
        if verify_manager_domain(data)!=manager_binding:raise ValueError('external manager binding changed')
        if data['source_sha256']!=sha256(Path(__file__).read_bytes()).hexdigest():raise ValueError('owner source changed')
        if _reservation_dependencies(root,data)!=baseline:raise ValueError('reservation definitions or enablement changed')
        if any(not _owned_pause(record,u,_timer(u)) for u in record['paused']):raise ValueError('observable timer ownership changed')
        if record['new_family'] is None and any(_target_fingerprint(path)!=saved for path,saved in record['original_target_identities'].items()):
            raise ValueError('original unit file identity changed before handoff')
        if current['phase']=='release':return
        if process_identity(data['owner'][0])!=data['owner'] or time.monotonic()>=data['expires']:return
        if current['phase']=='handoff' and record['phase']=='reserved':
            family=Path(current['family']);_verify_family(directory,family)
            # A late verifier must never pause on a cancelled, expired or changed
            # request. Recheck every ownership input after the admitted work.
            latest=_current_request(request,data)
            if latest['phase']=='release' or process_identity(data['owner'][0])!=data['owner']:return
            if latest!=current:raise ValueError('handoff request changed during verification')
            if time.monotonic()>=min(data['expires'],latest['handoff_deadline']):return
            verify_sources(data)
            if verify_manager_domain(data)!=manager_binding or _reservation_dependencies(root,data)!=baseline:
                raise ValueError('handoff ownership changed during verification')
            if any((_timer(u)!=timers[u] if u not in record['paused'] else not same_pause(record['paused'][u],_timer(u))) for u in _reservation_triggers(data)):
                raise ValueError('timer ownership changed during verification')
            if any(_target_fingerprint(path)!=saved for path,saved in record['original_target_identities'].items()):
                raise ValueError('original files changed during verification')
            if data.get('manage_observations') is True:
                from household_native_handoff import _observation_units_inactive,_observation_enablement
                _observation_units_inactive(root)
                if current.get('observation_schedule') is None and any(v is not None for v in _observation_enablement(root).values()):
                    raise ValueError('observation removal requires enablement reconciliation')
            candidate_targets=_reservation_targets(root,family,current)
            for unit in _reservation_triggers(data):
                if unit not in record['paused']:pause(unit, str(family))
            # The worker can install only after this acknowledgement is visible.
            if data.get('manage_observations') is True:
                record['new_observation_schedule']=current.get('observation_schedule')
            record.update(phase='quiesced', new_family=str(family), new_targets=candidate_targets)
            save(status,record)
        time.sleep(.25)


def recover(directory):
    """ExecStopPost; outside learner kill domain, conservative on any unknown."""
    from household_cycle_deploy import _systemctl
    from thermal_model.capture_guard import SharedScoreLock
    directory=Path(directory);path=directory/'status.json'
    if not path.exists():return
    record=read(path)
    if record['phase']=='restored':return
    data=record['request'];root=Path(data['root'])
    try:
        current=_current_request(directory/'request.json',data)
        _unmanaged_observations(root,data)
        _verify_observation_bindings(record,current)
        if record.get('new_family') is None:
            _initial_observations(root,data)
        verify_sources(data)
        if verify_manager_domain(data)!=record['manager_binding']:raise ValueError('external manager identity changed')
        if data['source_sha256']!=sha256(Path(__file__).read_bytes()).hexdigest():raise ValueError('recovery source changed')
        if record['phase']=='preparing':
            # No stop intent or mutation is legal in this phase. Ordinary
            # services may run; close only after the exact baseline is re-read.
            if (record['paused'] or record.get('stopping') or record['new_family'] is not None or record['new_targets'] is not None or
                _reservation_dependencies(root,data)!=record['dependencies'] or
                any(_target_fingerprint(path)!=saved for path,saved in record['original_target_identities'].items()) or
                any(_timer(unit)!=original for unit,original in record['original'].items())):
                raise ValueError('pre-arm original state changed')
            info=Path(data['shared_lock']).lstat()
            if [info.st_dev,info.st_ino]!=record['lock_identity']:raise ValueError('original serving lock replaced')
            record.update(phase='restored',restored_family=record['old_family'],prearm_unchanged=True)
            save(path,record);return
        if current['phase']!='release' and process_identity(data['owner'][0])==data['owner']:raise ValueError('live mutation owner requires reconciliation')
        if record['new_family'] is None and any(_target_fingerprint(path)!=saved for path,saved in record['original_target_identities'].items()):
            raise ValueError('original unit file identity changed before handoff')
        if record.get('stopping') or _reservation_dependencies(root,data)!=record['dependencies']:raise ValueError('uncertain stop or changed unit dependencies')
        if any(not _owned_pause(record,u,_timer(u)) for u in record['paused']):raise ValueError('timer ownership changed')
        info=Path(data['shared_lock']).lstat()
        if [info.st_dev,info.st_ino]!=record['lock_identity']:raise ValueError('original serving lock replaced')
        with SharedScoreLock(data['shared_lock']) as lock:
            if data.get('manage_observations') is True:
                from household_native_handoff import _observation_units_inactive
                _observation_units_inactive(root)
            family=record['old_family'] if _matches(record['old_targets']) else record['new_family'] if record['new_targets'] and _matches(record['new_targets']) else None
            if family is None:raise ValueError('mixed or absent family files require reconciliation')
            if record['new_family'] is not None:
                _systemctl('daemon-reload');_verify_family(directory,Path(family),effective=True)
                lock.verify();verify_sources(data)
                latest=_current_request(directory/'request.json',data)
                if latest!=current or verify_manager_domain(data)!=record['manager_binding'] or _reservation_dependencies(root,data)!=record['dependencies']:
                    raise ValueError('recovery ownership changed during verification')
                targets=record['old_targets'] if family==record['old_family'] else record['new_targets']
                if not _matches(targets):raise ValueError('family files changed during recovery verification')
            elif family!=record['old_family']:raise ValueError('unknown pre-handoff family')
            if any(not _owned_pause(record,unit,_timer(unit)) for unit in record['paused']):
                raise ValueError('timer ownership changed during recovery verification')
            if record['new_family'] is None:
                # The old family has no admitted post-install verification.
                # Recheck its original definitions after acquiring the lock.
                _initial_observations(root,data)
            for unit,paused in record['paused'].items():
                if not _owned_pause(record,unit,_timer(unit)):raise ValueError('timer ownership changed during recovery')
                if (record['original'][unit]['ActiveState']=='active' and
                        (unit not in OBSERVATION_TRIGGERS or _observation_for_family(current,Path(family)) is not None)):
                    _systemctl('start',unit)
            record['phase']='restored';record['restored_family']=family;save(path,record)
    except BaseException as error:
        record.update(phase='reconciliation_required',reason=str(error));save(path,record);raise


def main():
    import argparse,sys
    if '--verify-family' in sys.argv[1:]:
        parser=argparse.ArgumentParser()
        parser.add_argument('--verify-family',type=Path,required=True)
        parser.add_argument('--verification-request',type=Path,required=True)
        parser.add_argument('--verification-pin',required=True)
        parser.add_argument('--verification-output',type=Path,required=True)
        parser.add_argument('--verify-effective',action='store_true');args=parser.parse_args()
        try:_verification_worker(args.verification_request,args.verification_pin,args.verify_family,args.verification_output,effective=args.verify_effective)
        except Exception:raise SystemExit(1) from None
        return
    parser=argparse.ArgumentParser();parser.add_argument('--config',type=Path,required=True);parser.add_argument('--nonce',required=True);parser.add_argument('--recover',action='store_true');args=parser.parse_args()
    if len(args.nonce)!=32 or any(c not in '0123456789abcdef' for c in args.nonce):raise ValueError('owned reservation nonce required')
    directory=Path(read(args.config)['state_directory'])/'activation-reservations'/args.nonce
    if args.recover:recover(directory)
    else:
        with cancellation_boundary():watch(directory)




@contextmanager
def activation_lock(run):
    """Trusted installed config selects exclusion; run path cannot select a lock."""
    from household_native_training import daily_lock
    import fcntl
    config=Path('/home/sat/.local/state/earthship-weather/audit-rollout-8f3747-20261020-native/native-config.json')
    state=Path(read(config)['state_directory']);run=Path(run)
    if run.resolve()!=run or run.parent!=state:raise ValueError('activation run outside trusted learner state')
    path=state/'daily.lock';descriptor=os.environ.get('EARTHSHIP_NATIVE_DAILY_LOCK_FD')
    if descriptor is None:
        with daily_lock(path) as lock:yield lock
    else:
        from openhab_runtime_io import SharedScoreLock
        lock=SharedScoreLock(path);lock.fd=int(descriptor)
        info=os.fstat(lock.fd);lock.identity=(info.st_dev,info.st_ino);lock.verify()
        # Same inherited open-file-description owns the parent's exclusion.
        # An unlocked or unrelated descriptor never bypasses this kernel check.
        fcntl.flock(lock.fd,fcntl.LOCK_EX|fcntl.LOCK_NB);lock.verify()
        yield lock


def run_activation_child(command,*,environment,lock,guard,seconds=600):
    """Graceful cancellation first, reap before external schedule restoration."""
    if not 0<seconds<=600:raise ValueError('original activation child bound required')
    child=subprocess.Popen(command,env=environment,pass_fds=(lock.fd,))
    deadline=time.monotonic()+seconds
    try:
        while child.poll() is None:
            lock.verify();guard()
            if time.monotonic()>=deadline:raise TimeoutError('activation child deadline exceeded')
            time.sleep(.1)
        if child.returncode:raise subprocess.CalledProcessError(child.returncode,command)
    except BaseException:
        with cleanup_boundary():
            if child.poll() is None:child.terminate()
            try:child.wait(timeout=min(15,max(.01,deadline-time.monotonic())))
            except subprocess.TimeoutExpired:child.kill();child.wait(timeout=5)
        raise

if __name__=='__main__':main()
