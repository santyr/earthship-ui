"""Internal native installation helpers behind source-backed readiness admission.

The caller must qualify readiness, hold the existing shared lock and supply an
inactivity/source/deadline guard. Helpers mutate exact reconciled files, quiesce
owned schedules, reload and verify definitions. There is no live CLI or complete
public activation entry point; source-backed admission remains unfinished.
"""
import os,stat,secrets,json
from pathlib import Path
from time import monotonic, sleep
from hashlib import sha256
import household_cycle_deploy as deploy
import household_native_family as family_api
import household_native_handoff as handoff_api


def _create(target,raw,root):
    """Publish complete bytes without replacing a name, anchored to its parent."""
    parent=deploy._path(target.parent)
    if parent!=root:
        parent.mkdir(mode=0o700,exist_ok=True);deploy._directory(parent)
    before=parent.lstat()
    if not stat.S_ISDIR(before.st_mode) or before.st_uid!=os.getuid() or before.st_mode&0o002:
        raise ValueError('owned unit directory required')
    identity=lambda row:(row.st_dev,row.st_ino,row.st_mode,row.st_uid)
    directory_fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    temporary='.native-install-'+secrets.token_hex(16);created=False
    def directory_guard():
        if identity(os.fstat(directory_fd))!=identity(before) or identity(deploy._path(parent).lstat())!=identity(before):
            raise ValueError('unit directory changed')
    try:
        directory_guard()
        fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory_fd);created=True
        with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        directory_guard()
        os.link(temporary,target.name,src_dir_fd=directory_fd,dst_dir_fd=directory_fd,follow_symlinks=False)
        os.unlink(temporary,dir_fd=directory_fd);created=False
        directory_guard();os.fsync(directory_fd)
        if deploy._bytes(target,private=True)!=raw:raise ValueError('new unit file readback differs')
    finally:
        if created:os.unlink(temporary,dir_fd=directory_fd)
        os.close(directory_fd)


def _undo(changes):
    pending=[]
    for role,target,previous,replacement in reversed(changes):
        try:
            if replacement is None:
                if target.exists() or target.is_symlink():pending.append(role);continue
                _create(target,previous,target.parent);continue
            if deploy._bytes(target,private=True)!=replacement:
                pending.append(role);continue
            if previous is None:target.unlink()
            else:deploy._replace_owned(target,replacement,previous)
        except (OSError,ValueError):pending.append(role)
    return pending


def _install_files(output,*,guard,_undo_log=None,_dispatch_final_check=None,_commit_guard=None):
    # A coordinated reload owns the wider scope and checks it again at commit.
    if _dispatch_final_check is not None:
        return _install_files_transaction(output,guard=guard,_undo_log=_undo_log,final_check=_dispatch_final_check,commit_guard=_commit_guard)
    from household_dispatch_validation import installation_dispatch_validation
    with installation_dispatch_validation(guard) as final_check:
        return _install_files_transaction(output,guard=guard,_undo_log=_undo_log,final_check=final_check,commit_guard=_commit_guard)


def _install_files_transaction(output,*,guard,_undo_log,final_check,commit_guard):
    """Apply reconciled family files; admission belongs to the caller."""
    if not callable(guard):raise ValueError('installation epoch guard required')
    if _undo_log is not None and (type(_undo_log) is not list or _undo_log):raise ValueError('empty private undo log required')
    record,history_check=handoff_api.verify_installation(output,guard=guard)
    family=deploy._directory(record['family']);selected=family_api.verify(family,guard=guard)
    stage=deploy._directory(selected['stage'])
    previous_forecast = deploy._directory(record['previous_forecast_stage'])
    previous_score = deploy._directory(record['previous_score_stage'])
    serving = selected['schema'] in ('earthship-native-thermal-service-family/v2',
                                     'earthship-native-thermal-service-family/v3')
    verifiers = {stage: (deploy.verify_stage,
                         {'expected_deployment_sha256': selected['deployment_sha256']} if serving else {})}
    if 'previous_family' in record:
        previous_pin = {'expected_deployment_sha256': record['previous_deployment_sha256']['forecast']}
        baseline = deploy.verify_handoff_baseline(previous_forecast, **previous_pin)
        cycle = json.loads(deploy._bytes(previous_forecast/'cycle.json', private=True))
        settings = json.loads(deploy._bytes(cycle['forecast_config'], private=True, maximum=8192))
        previous_verify = (deploy.verify_stage if settings.get('schema') in deploy.GOOGLE_SCHEMAS
                           else deploy.verify_handoff_baseline)
        verifiers[previous_forecast] = (previous_verify, previous_pin)
    for previous in (previous_forecast, previous_score):
        verifiers.setdefault(previous, (deploy.verify_handoff_baseline, {}))

    # Forecast and score can point to the same predecessor. Verify that root once
    # at each file boundary, with the forecast role's pinned verification mode.
    stage_records = {path: verify(path, **options) for path, (verify, options) in verifiers.items()}
    if 'previous_family' in record and stage_records[previous_forecast] != baseline:
        raise ValueError('installation original stage changed')
    current_record = stage_records[stage]
    previous_record = stage_records[previous_forecast]
    equivalent_writer_sources = None
    if (current_record['code_revision'] == previous_record['code_revision']
            and current_record['source_manifest'] == previous_record['source_manifest']):
        equivalent_writer_sources = current_record['source_manifest']
    root=deploy._path(record['originals']['forecast_service']['path']).parent
    own=deploy._bytes(Path(__file__));changes=[];verified=[]
    def unchanged():
        guard();history_check()
        if record['schema']=='earthship-native-thermal-handoff/v5':
            handoff_api._observation_units_inactive(root)
            if handoff_api._observation_enablement(root)!=record['observation_enablement']:
                raise ValueError('observation enablement changed during installation')
        if selected.get('common_capture') is not None:
            from household_native_source_upgrade import verify_common_writer_revision,verify_independent_score_archives
            verify_common_writer_revision(common_capture=selected['common_capture'],
                code_revision=current_record['code_revision'],
                writer_state=deploy._service_state(Path('household-calibrated-energy.service')),stage=stage,
                equivalent_writer_sources=equivalent_writer_sources)
            verify_independent_score_archives(common_capture=selected['common_capture'],read_unit=deploy._service_state)
        if deploy._bytes(Path(__file__))!=own or family_api.verify(family,guard=guard)!=selected:
            raise ValueError('installation source or family changed')
        if any(verify(path, **options) != stage_records[path]
               for path, (verify, options) in verifiers.items()):
            raise ValueError('installation original stage changed')
        for role,ref in record['originals'].items():
            if role.endswith('override'):continue # These are intentional owned replacements.
            if sha256(deploy._bytes(ref['path'])).hexdigest()!=ref['sha256']:
                raise ValueError('installation base unit or timer changed')
        if commit_guard is not None:
            commit_guard()
    coordinated = commit_guard is not None and _uses_common_writer(selected)
    try:
        unchanged()
        # Let qualification run concurrently with the existing publication.
        # Drain only at the first write boundary, then revalidate the sources.
        if coordinated and _wait_for_common_writer(guard=commit_guard, wait=True):
            unchanged()
        roles=('forecast','score','score_timer','preparer_service','preparer_timer',
            *(['forecast_timer'] if 'forecast_timer' in record['changes'] else []),
            *(family_api.OBSERVATION_FILES if record['schema']=='earthship-native-thermal-handoff/v5' else ()))
        for role in roles:
            row=record['changes'][role];target=deploy._path(row['target'])
            replacement=None if row['desired'] is None else deploy._bytes(row['desired']['path'],private=True)
            if replacement is not None and sha256(replacement).hexdigest()!=row['desired']['sha256']:raise ValueError('desired unit file changed')
            if replacement is None and (role not in {'forecast_timer',*family_api.OBSERVATION_FILES} or row['previous'] is None):raise ValueError('only explicitly owned obsolete schedules may be removed')
            previous=None
            if row['previous'] is not None:
                previous=deploy._bytes(target,private=True)
                if sha256(previous).hexdigest()!=row['previous']['sha256']:raise ValueError('previous owned unit file changed')
            # Replacing an identical timer changes its on-disk identity and
            # makes systemd mark the paused definition stale before the reload.
            if previous != replacement:
                changes.append((role,target,previous,replacement))
                if replacement is None:
                    if deploy._bytes(target,private=True)!=previous:raise ValueError('owned capture timer changed before removal')
                    target.unlink()
                elif previous is None:_create(target,replacement,root)
                else:deploy._replace_owned(target,previous,replacement)
            verified.append((target,replacement))
            unchanged()
            if any((path.exists() or path.is_symlink()) if raw is None else deploy._bytes(path,private=True)!=raw for path,raw in verified):
                raise ValueError('installed unit files changed')
        final_check()
        # A publisher could have started during installation. Refuse inside
        # the undo boundary before the manager loads any changed files.
        if coordinated:
            _wait_for_common_writer(guard=commit_guard, wait=False)
    except BaseException as error:
        pending=_undo(changes)
        if pending:error.add_note('Concurrent changes or changed parents preserved for roles: '+','.join(pending))
        raise
    if _undo_log is not None:_undo_log.extend(changes)
    return dict(status='native_unit_files_installed',handoff_sha256=record['handoff_sha256'],file_count=len(verified),
        unit_manager_reloaded=False,service_restarted=False,automatic_actuation=False)


from contextlib import contextmanager
import re

TIMERS=('thermal-provisional-forecast.timer','thermal-provisional-score.timer')


def _effective_state(unit):
    keys=('LoadState','ActiveState','MainPID','ExecStart','TimeoutStartUSec','TimeoutStopUSec','Restart','FragmentPath','DropInPaths','Paths',
        'TimersCalendar','AccuracyUSec','RandomizedDelayUSec','Persistent','Unit','UnitFileState',
        *handoff_api.STARTUP_ROUTE_FIELDS,*deploy.EFFECTIVE_LIMITS)
    raw=deploy._systemctl('show',unit,*['--property='+key for key in keys])
    result={};calendars=[]
    for row in raw.splitlines():
        if '=' not in row:continue
        key,value=row.split('=',1)
        if key=='TimersCalendar':
            match=re.fullmatch(r'\{ OnCalendar=(.*?) ; next_elapse=.*? \}',value)
            if match is None:raise ValueError('explicit effective calendar required')
            calendars.append(match.group(1))
        else:
            if key in result:raise ValueError('duplicate effective unit property')
            result[key]=value
    result['TimersCalendar']=calendars
    return result


def _timer_state(unit):return _effective_state(unit)


def _verify_effective_observation_schedule(reference,family,root,*,guard):
    """Admitted readback of inactive observation definitions, never enablement."""
    from household_dispatch_validation import readback_dispatch_validation
    from household_native_lifecycle import _observation_manifest
    handoff_api._observation_units_inactive(root);guard()
    if reference is None:
        for name in family_api.OBSERVATION_FILES.values():
            path=root/name
            if path.exists() or path.is_symlink() or _effective_state(name).get('LoadState')!='not-found':
                raise ValueError('unselected observation definitions remain')
        return dict(status='observation_definitions_absent',automatic_actuation=False)
    folder=Path(reference['path']).parent
    with readback_dispatch_validation(guard):
        value=family_api.verify_observation_schedule(folder,guard=guard)
        if value!=_observation_manifest(reference,family):raise ValueError('verified observation schedule differs')
        for name in family_api.OBSERVATION_FILES.values():
            guard();state=_effective_state(name);raw=deploy._bytes(folder/name,private=True)
            if deploy._bytes(root/name,private=True)!=raw:raise ValueError('installed observation bytes differ')
            _verify_observation_definition(state,name,root,raw)
        guard()
        if value!=family_api.verify_observation_schedule(folder,guard=guard):raise ValueError('observation schedule changed during effective verification')
    return dict(status='observation_effective_schedule_verified',triggers_inactive=True,services_inactive=True,automatic_actuation=False)


def _verify_observation_definition(state,name,root,raw):
    """Pure definition checks shared by active capture and inactive readback."""
    if name not in family_api.OBSERVATION_FILES.values():raise ValueError("fixed observation unit required")
    if state.get('LoadState')!='loaded' or state.get('FragmentPath')!=str(root/name) or handoff_api._family_dropins(state, root, name):
        raise ValueError('effective observation fragment differs')
    if name.endswith('.service'):
        expected={**deploy.EFFECTIVE_LIMITS,'TimeoutStartUSec':'1min 45s','TimeoutStopUSec':'15s','Restart':'no'}
        if any(state.get(k)!=v for k,v in expected.items()) or not _observation_entry_matches(state,raw):
            raise ValueError('effective observation service command or limits differ')
    elif name.endswith('.timer'):
        if (state.get('TimersCalendar')!=['*-*-* *:*:00,30 UTC'] or state.get('AccuracyUSec')!='1s' or
                state.get('RandomizedDelayUSec')!='0' or state.get('Persistent')!='no' or
                state.get('Unit')!='household-observation-capture.service'):
            raise ValueError('effective observation capture calendar differs')
    else:
        expected=[line.split('=',1)[1] for line in raw.decode().splitlines() if line.startswith('PathExists=')]
        if (len(expected)!=1 or state.get('Paths')!=expected[0]+' (PathExists)' or
                state.get('Unit')!='household-observation-delivery.service'):
            raise ValueError('effective observation readiness path differs')


def _observation_entry_matches(state,raw):
    """Match systemd's argv form for either the launcher or retained Python."""
    import shlex
    lines=[line[10:] for line in raw.decode().splitlines() if line.startswith('ExecStart=') and line!='ExecStart=']
    if len(lines)!=1:raise ValueError('one observation worker command required')
    command=lines[0];parts=shlex.split(command)
    if not parts:return False
    actual=state.get('ExecStart','')
    if actual==command:return True
    entries=re.findall(r'\{ path=([^ ;]+) ; argv\[\]=(.*?) ;[^{}]*\}',actual)
    return (len(entries)==1 and len(re.findall(r'\bpath=',actual))==1 and actual.count('argv[]=')==1
        and entries[0]==(parts[0],command))


def _services_inactive(root):
    for name in ('thermal-provisional-forecast.service','thermal-provisional-score.service'):
        deploy._inactive_capped(deploy._service_state(root/name))


@contextmanager
def _quiesce_timers(root,*,guard,include_preparer=False):
    """Restore owned schedules on exit unless cleanup leaves definitions unsafe."""
    timers=(*TIMERS,'thermal-native-geometry-prepare.timer') if include_preparer else TIMERS
    def inactive():
        _services_inactive(root)
        if include_preparer:deploy._inactive_capped(deploy._service_state(root/'thermal-native-geometry-prepare.service'))
    guard();inactive()
    original={unit:_timer_state(unit).get('ActiveState') for unit in timers}
    if any(state not in ('active','inactive') for state in original.values()):
        raise ValueError('explicit stable original timer states required')
    stopped=[];restoration={'safe':True}
    try:
        for unit in timers:
            if original[unit]=='active':
                stopped.append(unit);deploy._systemctl('stop',unit)
        guard();inactive()
        if any(_timer_state(unit).get('ActiveState')!='inactive' for unit in timers):
            raise ValueError('owned timer quiescence changed')
        yield restoration
    finally:
        failures=[]
        for unit in stopped if restoration['safe'] else []:
            try:
                state=_timer_state(unit).get('ActiveState')
                if state=='inactive':deploy._systemctl('start',unit)
                elif state!='active':raise ValueError('timer state changed during restoration')
            except Exception:failures.append(unit)
        if failures:raise ValueError('original timer schedule restoration incomplete: '+','.join(failures))


def _verify_shared_pool():
    import os
    from household_job_pool import read_pool
    uid=os.getuid()
    root=Path('/sys/fs/cgroup')/f'user.slice/user-{uid}.slice/user@{uid}.service/earthship.slice/earthship-work.slice'
    read_pool(root)


def _verify_effective_family(family,*,guard):
    """Read-only postconditions after the caller's coordinated manager reload."""
    family=deploy._directory(family);selected=family_api.verify(family,guard=guard)
    stage=deploy._directory(selected['stage'])
    serving=selected['schema'] in ('earthship-native-thermal-service-family/v2','earthship-native-thermal-service-family/v3')
    record=deploy.verify_stage(stage,expected_deployment_sha256=selected['deployment_sha256']) if serving else deploy.verify_stage(stage)
    root=deploy._path(record['service_file']).parent
    if serving and family_api._shared_job_pool(stage):_verify_shared_pool()
    services=(('thermal-provisional-forecast.service','forecast.conf','1min 30s',['zzzz-household-cycle.conf']),
        ('thermal-provisional-score.service','score.conf',
            '2min 10s' if selected['score_service_timeout_seconds']==130 else '1min',['zzzz-household-score.conf']),
        ('thermal-native-geometry-prepare.service','thermal-native-geometry-prepare.service','1min 30s',[]))
    for name,source,timeout,dropins in services:
        guard();state=_effective_state(name);deploy._inactive_capped(state)
        expected_cpu='1s' if source in ('forecast.conf','score.conf') and b'CPUQuota=100%\n' in deploy._bytes(family/source,private=True) else '200ms'
        if state.get('CPUQuotaPerSecUSec')!=expected_cpu:raise ValueError('effective role CPU budget differs')
        expected_paths=[str(root/(name+'.d')/file) for file in dropins]
        if (state.get('LoadState')!='loaded' or state.get('FragmentPath')!=str(root/name) or
            state.get('DropInPaths','').split()!=expected_paths or state.get('TimeoutStartUSec')!=timeout or
            not deploy._entry_matches(state,deploy._bytes(family/source,private=True))):
            raise ValueError('effective native service definition differs')
    score_calendars=['*-*-* *:'+minute+'/5:10 UTC' for minute in ('00','01','02','03')] if serving else ['*-*-* *:01/5:00 UTC','*-*-* *:02/5:00 UTC']
    if serving and selected['score_service_timeout_seconds']==130:
        score_calendars=['*-*-* *:01/5:00 UTC']
        if family_api._independent_battery_slot(stage):score_calendars.append('*-*-* *:08/10:20 UTC')
    timers=(('thermal-provisional-forecast.timer',[selected.get('forecast_capture_clock',selected['original_forecast_warm_clock'])],
        ['zzzz-household-native-forecast-timer.conf'] if selected.get('common_capture') is not None else []),
        ('thermal-provisional-score.timer',score_calendars,['zzzz-household-native-timer.conf']),
        ('thermal-native-geometry-prepare.timer',['*-*-* *:03/5:05 UTC'],[]))
    for name,calendars,dropins in timers:
        guard();state=_effective_state(name)
        expected_paths=[str(root/(name+'.d')/file) for file in dropins]
        if (state.get('LoadState')!='loaded' or state.get('ActiveState')!='inactive' or
            state.get('FragmentPath')!=str(root/name) or handoff_api._family_dropins(state, root, name) != expected_paths or
            sorted(state.get('TimersCalendar',[]))!=sorted(calendars) or state.get('Unit')!=name.removesuffix('.timer')+'.service' or
            state.get('AccuracyUSec')!='1s' or state.get('RandomizedDelayUSec')!='0' or state.get('Persistent')!='no'):
            raise ValueError('effective native timer definition differs')
    guard()
    if family_api.verify(family,guard=guard)!=selected:raise ValueError('native family changed during effective verification')
    return dict(status='native_effective_family_verified',deployment_sha256=selected['deployment_sha256'],
        services_inactive=True,timers_inactive=True,automatic_actuation=False)


def _uses_common_writer(family):
    return family.get('common_capture') is not None


def _wait_for_common_writer(*, guard, wait):
    """Let the previous publisher finish its projection and acknowledgement."""
    # A scheduled publisher can still be finishing its openHAB projection
    # 30 seconds after handoff preparation. The activation and next-issue
    # guards run on both sides of every service lookup, including the last.
    deadline = monotonic() + 35
    waited = False
    while True:
        guard()
        state = deploy._service_state(Path('household-calibrated-energy.service'))
        guard()
        if state.get('ActiveState') == 'inactive' and state.get('MainPID') == '0':
            return waited
        remaining = deadline - monotonic()
        if not wait or remaining <= 0:
            raise TimeoutError('common publisher still active at thermal handoff')
        waited = True
        sleep(min(.25, remaining))


def _reload_handoff(output,*,guard,_activate_preparer=False,_reservation=None):
    from household_dispatch_validation import installation_dispatch_validation
    with installation_dispatch_validation(guard) as final_check:
        return _reload_handoff_transaction(output,guard=guard,_activate_preparer=_activate_preparer,
            _reservation=_reservation,final_check=final_check)


def _reload_handoff_transaction(output,*,guard,_activate_preparer,_reservation,final_check):
    """Compose internal admitted installation with optional preparer activation.

    A source-backed admission caller must already hold the shared lock. Its
    guard must preserve readiness/source/deadline epochs through intentional
    output changes; it must not treat the replaced overrides as old originals.
    This function is not exposed as a live command or an admission substitute.
    """
    record=handoff_api.verify(output,guard=guard)
    if record['schema']=='earthship-native-thermal-handoff/v5':
        if _reservation is None:raise ValueError('observation schedule activation requires external lifecycle coordination')
        _reservation.require_observation_transition(record)
    root=deploy._path(record['originals']['forecast_service']['path']).parent
    family=deploy._directory(record['family']);own=deploy._bytes(Path(__file__))
    changes=[];installed=False;preparer_lease=None
    upgrade='previous_family' in record
    enable_link=root/'timers.target.wants'/'thermal-native-geometry-prepare.timer'
    enabled_identity=_enable_link_identity(enable_link) if upgrade else None
    if upgrade and enabled_identity[-1]!=str(root/'thermal-native-geometry-prepare.timer'):
        raise ValueError('exact previous preparer timer enablement required')
    def checked():
        guard()
        if deploy._bytes(Path(__file__))!=own:raise ValueError('installer source changed')
        if record['schema']=='earthship-native-thermal-handoff/v5':_reservation.require_observation_transition(record)
        if upgrade:
            try:unchanged=_enable_link_identity(enable_link)==enabled_identity
            except (OSError,ValueError):unchanged=False
            if not unchanged:raise PreparerReconciliationRequired('existing preparer enablement changed')
    from contextlib import nullcontext
    if _reservation is not None:_reservation.check()
    timer_context=nullcontext({'safe':True}) if _reservation is not None else _quiesce_timers(root,guard=checked,include_preparer=upgrade)
    family_raw=deploy._bytes(family/'family.json',private=True)
    if sha256(family_raw).hexdigest()!=record['family_sha256']:
        raise ValueError('original installation family changed')
    history=handoff_api._history_settings(json.loads(family_raw))
    from household_native_common_capture import common_history_lease
    with common_history_lease({'history_catalog':history},guard=checked), timer_context as restoration:
        try:
            # The read-only inventory uses the caller's lock and deadline guard.
            # Recheck the effective reservation immediately at the write boundary.
            result = _install_files(output, guard=guard, _undo_log=changes,
                                    _dispatch_final_check=final_check, _commit_guard=checked)
            installed = True
            checked();deploy._systemctl('daemon-reload');checked()
            effective=_verify_effective_family(family,guard=guard)
            if record['schema']=='earthship-native-thermal-handoff/v5':
                effective=dict(effective,observation_schedule=_verify_effective_observation_schedule(
                    record['observation_schedules']['selected'],family,root,guard=guard))
            checked()
            if _activate_preparer and not upgrade:
                preparer_lease=_enable_preparer(root,guard=checked)
                checked()
            # Historical reuse spans effective verification, but a fresh cold
            # pass still gates completion inside the original undo boundary.
            final_check();checked()
        except BaseException as error:
            from household_native_lifecycle import cleanup_boundary
            with cleanup_boundary():
                uncertain=isinstance(error,PreparerReconciliationRequired)
                if preparer_lease is not None:
                    try:_undo_preparer_enable(preparer_lease)
                    except Exception as cleanup_error:
                        uncertain=True
                        error.add_note('Preparer cleanup unproven; installed definitions retained: '+type(cleanup_error).__name__)
                if uncertain:
                    restoration['safe']=False
                    error.add_note('Native definitions retained and original schedules remain quiescent for preparer reconciliation')
                if installed and not uncertain:
                    pending=_undo(changes)
                    if pending:
                        restoration['safe']=False
                        error.add_note('Concurrent unit edits preserved; schedules remain quiescent for roles: '+','.join(pending))
                    try:deploy._systemctl('daemon-reload')
                    except Exception as reload_error:
                        restoration['safe']=False
                        error.add_note('Restored definition reload failed; schedules remain quiescent: '+type(reload_error).__name__)
                raise
    return dict(status='native_family_activated' if _activate_preparer else 'native_definitions_verified',handoff_sha256=result['handoff_sha256'],
        effective_definition_status=effective['status'],unit_manager_reloaded=True,
        new_preparer_timer_enabled=_activate_preparer and not upgrade,existing_preparer_timer_preserved=upgrade,
        service_restarted=False,automatic_actuation=False)


def _activate_handoff(output,*,guard,_reservation=None):
    """Internal activation only; caller must hold shared lock and qualify sources."""
    return _reload_handoff(output,guard=guard,_activate_preparer=True,_reservation=_reservation)


class PreparerReconciliationRequired(ValueError):
    """Preparer ownership/inactivity is unproven; keep its definitions intact."""


PREPARER_TIMER='thermal-native-geometry-prepare.timer'


def _preparer_definition(root,state,*,active,enabled):
    if (state.get('LoadState')!='loaded' or state.get('ActiveState')!=active or
        state.get('FragmentPath')!=str(root/PREPARER_TIMER) or handoff_api._family_dropins(state, root, PREPARER_TIMER) or
        state.get('TimersCalendar')!=['*-*-* *:03/5:05 UTC'] or state.get('AccuracyUSec')!='1s' or
        state.get('RandomizedDelayUSec')!='0' or state.get('Persistent')!='no' or
        state.get('Unit')!='thermal-native-geometry-prepare.service' or state.get('UnitFileState')!=enabled):
        raise ValueError('owned preparer timer definition or state differs')


def _enable_link_identity(path):
    info=path.lstat()
    if not stat.S_ISLNK(info.st_mode) or info.st_uid!=os.getuid():raise ValueError('owned timer enablement link required')
    return (info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_mtime_ns,info.st_ctime_ns,str(path.readlink()))


def _publish_enable_link(root):
    parent=deploy._path(root/'timers.target.wants');parent.mkdir(mode=0o700,exist_ok=True)
    before=parent.lstat()
    if not stat.S_ISDIR(before.st_mode) or before.st_uid!=os.getuid() or before.st_mode&0o002:
        raise ValueError('owned user timer target directory required')
    identity=lambda row:(row.st_dev,row.st_ino,row.st_mode,row.st_uid)
    fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    link=parent/PREPARER_TIMER;created_identity=None
    def fd_identity():
        row=os.stat(PREPARER_TIMER,dir_fd=fd,follow_symlinks=False)
        return (row.st_dev,row.st_ino,row.st_mode,row.st_uid,row.st_mtime_ns,row.st_ctime_ns,
            os.readlink(PREPARER_TIMER,dir_fd=fd))
    try:
        if identity(os.fstat(fd))!=identity(before):raise ValueError('timer target directory changed')
        os.symlink(str(root/PREPARER_TIMER),PREPARER_TIMER,dir_fd=fd)
        created_identity=fd_identity()
        if identity(deploy._path(parent).lstat())!=identity(before):raise ValueError('timer target directory changed')
        os.fsync(fd)
        if _enable_link_identity(link)!=created_identity:raise ValueError('timer enablement link changed')
        return link,created_identity
    except BaseException as error:
        if created_identity is not None:
            try:
                if fd_identity()!=created_identity:raise ValueError('concurrent timer enablement preserved')
                os.unlink(PREPARER_TIMER,dir_fd=fd)
            except Exception as cleanup_error:
                raise PreparerReconciliationRequired('Enablement link publication cleanup requires reconciliation: '+type(cleanup_error).__name__) from error
        raise
    finally:os.close(fd)


def _undo_preparer_enable(lease):
    root=deploy._path(lease['root']);link=root/'timers.target.wants'/PREPARER_TIMER
    if (_enable_link_identity(link)!=lease['link_identity'] or
        sha256(deploy._bytes(root/PREPARER_TIMER,private=True)).hexdigest()!=lease['definition_sha256']):
        raise ValueError('concurrent preparer definition or enablement change preserved')
    state=_timer_state(PREPARER_TIMER)
    if state.get('ActiveState') not in ('active','inactive'):raise ValueError('preparer timer transition requires reconciliation')
    enabled=state.get('UnitFileState')
    if enabled not in ('enabled','disabled'):raise ValueError('preparer enablement state requires reconciliation')
    _preparer_definition(root,state,active=state['ActiveState'],enabled=enabled)
    if state['ActiveState']=='active':deploy._systemctl('stop',PREPARER_TIMER)
    stopped=_timer_state(PREPARER_TIMER)
    if stopped.get('ActiveState')!='inactive':raise ValueError('preparer timer is not inactive after stop')
    _preparer_definition(root,stopped,active='inactive',enabled=enabled)
    if (_enable_link_identity(link)!=lease['link_identity'] or
        sha256(deploy._bytes(root/PREPARER_TIMER,private=True)).hexdigest()!=lease['definition_sha256']):
        raise ValueError('concurrent preparer enablement change preserved after stop')
    link.unlink();deploy._systemctl('daemon-reload')


def _enable_preparer(root,*,guard):
    """Enable/start only the verified new schedule; return an exact private lease."""
    root=deploy._path(root);guard()
    definition=deploy._bytes(root/PREPARER_TIMER,private=True)
    _preparer_definition(root,_timer_state(PREPARER_TIMER),active='inactive',enabled='disabled')
    link=root/'timers.target.wants'/PREPARER_TIMER
    if link.exists() or link.is_symlink():raise ValueError('preparer timer enablement already exists')
    lease=None
    try:
        guard();link,identity=_publish_enable_link(root)
        lease=dict(root=str(root),timer=PREPARER_TIMER,link_identity=identity,definition_sha256=sha256(definition).hexdigest())
        deploy._systemctl('daemon-reload');guard()
        if _enable_link_identity(link)!=identity or deploy._bytes(root/PREPARER_TIMER,private=True)!=definition:
            raise ValueError('preparer enablement changed')
        _preparer_definition(root,_timer_state(PREPARER_TIMER),active='inactive',enabled='enabled')
        deploy._systemctl('start',PREPARER_TIMER);guard()
        _preparer_definition(root,_timer_state(PREPARER_TIMER),active='active',enabled='enabled')
        if _enable_link_identity(link)!=identity or deploy._bytes(root/PREPARER_TIMER,private=True)!=definition:
            raise ValueError('started preparer enablement changed')
        return lease
    except BaseException as error:
        if lease is not None:
            try:_undo_preparer_enable(lease)
            except Exception as cleanup_error:
                raise PreparerReconciliationRequired('Preparer enablement cleanup requires reconciliation: '+type(cleanup_error).__name__) from error
        raise
