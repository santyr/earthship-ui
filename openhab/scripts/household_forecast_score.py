"""Keep independently verified performance visible across a missing outcome.

This outside-fitted coordinator preserves the original scorer and single-job
semantics. It never invents measurements, changes model parameters or acts.
"""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import time
from contextlib import contextmanager

SHARED_THERMAL_SCORE = True
SCORE_LIFETIME_SECONDS = 120
SCORE_MEMORY_MIB = (256, 768)
SCORE_CPU_QUOTA = '100%'
SCORE_CURRENT_PERIOD_MINUTES = 10
SCORE_HISTORY_PERIOD_MINUTES = 10
# Begin after the usual calibrated energy publication. Keep the original
# role minutes and the hard boundary 135 seconds before the next issue.
NATIVE_SCORE_LAUNCH_SECOND = 40
BATTERY_SCORE_PERIOD_MINUTES = 10
BATTERY_SCORE_OFFSET_MINUTE = 8
BATTERY_SCORE_OFFSET_SECOND = 20
PUBLICATION_POLICY_SHA256 = 'e7a330a82886605ef80f418f818bf2da90a2e419aa3264d7d981fa265642545c'
_production_policy = None
PUBLICATION_MONITOR_SHA256 = '43cef34e31bc9b82a9d416f97bf9e15f255ebe95b873409089478e41e40fd9f9'
_production_monitor = None
REPORT_REPLAY_HELPER_SHA256 = '85e39f43d7065a95b715b3c3632aa6849a730cb94c7497f7c6283135df4d76fa'
_production_report_reuse = None

SCORE_CONDITIONING_SOURCES = (
    'thermal_model/installed_shade_origin.py','thermal_weather_source.py',
    'household/thermal_weather_conditioning.py','household/codec.py','household/control_contracts.py',
    'weather_learning/site_calibration.py','weather_learning/irradiance_learning.py',
    'weather_learning/historical_serving.py','weather_learning/contracts.py','weather_learning/weights.py',
    'household_solar_horizon.py','production_thermal_source.py','household/production_weather_conditioning.py',
    'weather_learning/production_emissions.py','weather_learning/production_forecast.py',
    'weather_learning/production_scoring.py','weather_learning/provider.py','weather_source_files.py',
    'household/weather_blob_storage.py','household/state_fields.py','household_observation.py',
)


def compatible_score_sources(current, archived):
    """Share execution only when fitted and conditioning sources both match.

    Stage verification owns these manifests. Missing historical source coverage
    requires its original worker; equal fitted numerics alone cannot validate a
    weather context captured by another provider implementation.
    """
    if (current['runtime_sha256'] != archived['runtime_sha256'] or
            current['model_verification']['helper']['sha256'] != archived['model_verification']['helper']['sha256']):
        return False
    selected=current.get('source_manifest',{});original=archived.get('source_manifest',{})
    return all(isinstance(selected.get('openhab/scripts/'+name),str) and
        selected['openhab/scripts/'+name] == original.get('openhab/scripts/'+name)
        for name in SCORE_CONDITIONING_SOURCES)



class ScorePressureRefused(ValueError):
    """Fixed diagnostic category retained without original exception data."""
    def __init__(self,category):
        super().__init__('score pressure previously refused')
        self.category=category


class SampledScorePressure:
    """Poll inference headroom at most once per second during replay.

    The kernel enforces worker limits continuously. Job boundaries force a
    fresh sample; deadlines, locks and source integrity are checked separately
    on every callback. A refusal is permanent for this invocation.
    """
    def __init__(self, pressure, *, monotonic=time.monotonic):
        self.pressure=pressure;self.monotonic=monotonic
        self.last_sample=None;self.last_call=None;self.refused=False;self.refusal_category=None

    def check(self, *, force=False):
        import math
        if self.refused:raise ScorePressureRefused(self.refusal_category)
        try:
            now=self.monotonic()
            if not math.isfinite(now) or (self.last_call is not None and now<self.last_call):
                raise ValueError('score pressure clock unavailable')
            self.last_call=now
            if force or self.last_sample is None or now-self.last_sample>=1.:
                self.pressure.check()
                self.last_sample=now
        except (OSError, UnicodeError, ValueError, OverflowError) as error:
            self.refused=True
            self.refusal_category=failure_reason(error)
            raise


    def preflight(self):
        self.check(force=True)


def _policy_source_bytes(path):
    """Hash operational policy without extending a numerical replay inventory.

    A pressure callback may run while the caller streams its original evidence
    inventory. Keep this independently pinned read in its own observer scope.
    The original stable-byte reader and per-call policy hash checks still apply.
    """
    from thermal_model.origin_capture import _source_bytes
    from thermal_model.replay_budget import capture_source_reads
    with capture_source_reads():
        return _source_bytes(path,maximum=262144)


class RetainedSourceGuard:
    """Fresh full source reads, with shared canonical parents checked once.

    Each callback still opens and reads every file. Pinning and checking the
    union of parent directories avoids resolving the same long prefixes six
    times. No file-byte read is replaced by metadata or a cached digest.
    """
    @staticmethod
    def identity(info):
        return (info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid,
            info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns)

    def __init__(self,references):
        import os,stat
        if type(references) is not tuple or not 1<=len(references)<=6:
            raise ValueError('bounded retained source references required')
        self.files=[];parents={}
        for path,raw,kind in references:
            path=Path(path)
            if path.resolve()!=path or type(raw) is not bytes or kind not in ('owned','private','source'):
                raise ValueError('retained worker changed during execution')
            info=path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_uid!=os.getuid() or
                    kind=='private' and stat.S_IMODE(info.st_mode)!=0o600 or
                    kind=='source' and info.st_mode&0o022 or info.st_size!=len(raw)):
                raise ValueError('retained worker changed during execution')
            self.files.append((str(path),raw,self.identity(info)))
            for parent in path.parents:
                row=parent.lstat()
                if not stat.S_ISDIR(row.st_mode):raise ValueError('retained worker changed during execution')
                parents[str(parent)]=(row.st_dev,row.st_ino,row.st_mode,row.st_uid,row.st_gid)
        self.parents=tuple(parents.items())
        self()

    def __call__(self):
        import os
        def directories():
            for path,expected in self.parents:
                row=os.stat(path,follow_symlinks=False)
                if (row.st_dev,row.st_ino,row.st_mode,row.st_uid,row.st_gid)!=expected:
                    raise ValueError('retained worker changed during execution')
        try:
            directories()
            for path,expected,identity in self.files:
                if self.identity(os.stat(path,follow_symlinks=False))!=identity:
                    raise ValueError('retained worker changed during execution')
                fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
                try:
                    if self.identity(os.fstat(fd))!=identity:
                        raise ValueError('retained worker changed during execution')
                    raw=os.read(fd,len(expected)+1)
                    if raw!=expected or self.identity(os.fstat(fd))!=identity:
                        raise ValueError('retained worker changed during execution')
                finally:os.close(fd)
                if self.identity(os.stat(path,follow_symlinks=False))!=identity:
                    raise ValueError('retained worker changed during execution')
            for path,_,identity in self.files:
                if self.identity(os.stat(path,follow_symlinks=False))!=identity:
                    raise ValueError('retained worker changed during execution')
            directories()
        except OSError:raise ValueError('retained worker changed during execution') from None


@contextmanager
def private_selection_reads(path, original):
    """Read full private bytes every call, using one owned parent descriptor.

    Recheck every canonical ancestor on each call. This preserves the original
    no-symlink path check without repeatedly constructing/resolving Path objects.
    The descriptor binds each relative open to the original parent directory.
    """
    import os,stat
    from household_observation import _private_file
    path=Path(path)
    if path.resolve()!=path:raise ValueError('score source or configuration changed')
    identity=lambda row:(row.st_dev,row.st_ino,row.st_mode,row.st_uid,row.st_gid)
    parents=[]
    for parent in path.parents:
        row=parent.lstat()
        if not stat.S_ISDIR(row.st_mode):raise ValueError('score source or configuration changed')
        parents.append((str(parent),identity(row)))
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        def read():
            for parent,expected in parents:
                if identity(os.stat(parent,follow_symlinks=False))!=expected:
                    raise ValueError('score source or configuration changed')
            if identity(os.fstat(fd))!=parents[0][1]:
                raise ValueError('score source or configuration changed')
            value=_private_file(Path(path.name),8192,directory_fd=fd)
            if value!=original:raise ValueError('score source or configuration changed')
            return value
        read()
        yield read
    finally:os.close(fd)


def production_pressure_monitor():
    """Use this release's pressure policy with an archived numerical runtime."""
    global _production_monitor
    import importlib.util
    from hashlib import sha256
    path=Path(__file__).resolve().with_name('household_cycle_pressure.py')
    if sha256(_policy_source_bytes(path)).hexdigest()!=PUBLICATION_MONITOR_SHA256:
        raise ValueError('score publication monitor source differs')
    if _production_monitor is None or Path(_production_monitor.__file__).resolve()!=path:
        spec=importlib.util.spec_from_file_location('_earthship_score_publication_monitor',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        _production_monitor=module
    return _production_monitor.PublicationHeadroom(resource_check=production_resource_preflight)


def production_resource_preflight(*,leaf=None):
    """Load the pinned current publication policy from this coordinator's stage."""
    global _production_policy
    import importlib.util
    from hashlib import sha256
    path=Path(__file__).resolve().with_name('household_cycle_resources.py')
    if sha256(_policy_source_bytes(path)).hexdigest()!=PUBLICATION_POLICY_SHA256:
        raise ValueError('score publication policy source differs')
    if _production_policy is None or Path(_production_policy.__file__).resolve()!=path:
        spec=importlib.util.spec_from_file_location('_earthship_score_publication_policy',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        _production_policy=module
    _production_policy.publication_resource_preflight(leaf=leaf)


def production_report_replay(scores):
    """Use this release's bounded report optimization with an archived scorer."""
    global _production_report_reuse
    import importlib.util
    from hashlib import sha256
    path=Path(__file__).resolve().with_name('household_score_report_reuse.py')
    if sha256(_policy_source_bytes(path)).hexdigest()!=REPORT_REPLAY_HELPER_SHA256:
        raise ValueError('score report replay helper source differs')
    if _production_report_reuse is None or Path(_production_report_reuse.__file__).resolve()!=path:
        spec=importlib.util.spec_from_file_location('_earthship_score_report_reuse',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        _production_report_reuse=module
    return _production_report_reuse.wrap_report(scores)


RETAINED_COORDINATOR_SHA256 = '76e0d054ef71ef4f8b2a2b0b33a3a7e8d4eed0adc758c72ce768116f21891676'


def production_retained_runner():
    """Load this release's verified operational runner with archived imports."""
    import importlib.util
    from hashlib import sha256
    path=Path(__file__).resolve().with_name('household_retained_native_score.py')
    if sha256(_policy_source_bytes(path)).hexdigest()!=RETAINED_COORDINATOR_SHA256:
        raise ValueError('retained coordinator source differs')
    spec=importlib.util.spec_from_file_location('_earthship_retained_native_score',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


@contextmanager
def production_score_policy(*,temperature_guard=None):
    """Explicitly use current admission for an archived scoring invocation only."""
    import thermal_model.serial_publication_caps as serial
    import household_cycle_resources as resources
    from contextlib import nullcontext
    if temperature_guard is not None and not callable(temperature_guard):
        raise ValueError('original bounded temperature job guard required')
    production_resource_preflight()
    monitors=[];temperature_helper=None
    def current_headroom():
        pressure=SampledScorePressure(production_pressure_monitor())
        monitors.append(pressure)
        return pressure
    hooks=[(serial,'_resource_preflight',production_resource_preflight),
        (resources,'publication_resource_preflight',production_resource_preflight)]
    # Native archives bind policy at import time. Keep their numerical sources
    # intact; report-local reuse retains their original final inventory check.
    if Path(resources.__file__).with_name('native_thermal_live.py').is_file():
        import native_thermal_live as native
        if hasattr(native,'_resource_preflight'):
            hooks.append((native,'_resource_preflight',production_resource_preflight))
        import native_inference_pressure as inference
        hooks.append((inference,'NativeInferenceHeadroom',current_headroom))
        import native_thermal_score as scores
        if hasattr(scores,'reconcile_serving_source_report'):
            hooks.append((scores,'reconcile_serving_source_report',production_report_replay(scores)))
            temperature_helper=_production_report_reuse
    originals=[(module,name,getattr(module,name)) for module,name,_ in hooks]
    try:
        for module,name,replacement in hooks:setattr(module,name,replacement)
        scope=(temperature_helper.job_temperature_reads(temperature_guard)
            if temperature_guard is not None and temperature_helper is not None else nullcontext())
        with scope:yield
        for pressure in monitors:pressure.check(force=True)
    finally:
        for module,name,original in reversed(originals):setattr(module,name,original)


def score_with_report(settings,*,guard,clock=lambda:datetime.now(timezone.utc),queue=False,serving_model=None,historical_selections=()):
    if not isinstance(settings,dict) or settings.get('schema') not in ('earthship-weathernext-thermal-live-config/v1','earthship-weathernext-thermal-live-config/v2'):
        raise ValueError('Google-only native score configuration required')
    import native_thermal_live as native
    SERVING_SCHEMAS=getattr(native,'SERVING_SCHEMAS',(native.SERVING_SCHEMA,))
    LIVE_SCHEMAS=getattr(native,'LIVE_SCHEMAS',(native.LIVE_SCHEMA,))
    if settings.get('schema') in SERVING_SCHEMAS:
        from native_thermal_live import score_jobs
        if serving_model is None:raise ValueError('owned serving score context required')
        from household_native_score_queries import RecentCycleWindowReader
        from thermal_model.installed_shade_score_inputs import COMPRESSED_SOURCE_SCHEMA
        from thermal_model.native_operational_io import _phase_directory
        from thermal_model.forcing_capture import _private_directory
        guard()
        folder=_phase_directory(_private_directory(Path(settings['evidence_directory'])),'scores',clock())
        config={key:settings[key] for key in ('token_file','native_db_config','native_policy','openhab_base')}
        config.update(schema=COMPRESSED_SOURCE_SCHEMA,output_directory=str(folder))
        reader=RecentCycleWindowReader(config,shared_lock_guard=guard)
        guard();return score_jobs(settings,guard=guard,reader=reader,serving_model=serving_model,historical_selections=historical_selections)
    if serving_model is not None or historical_selections:raise ValueError('receipt context requires explicit serving profile')
    if settings.get('schema') in LIVE_SCHEMAS:
        from native_thermal_live import score_jobs
        guard()
        return score_jobs(settings,guard=guard)
    raise ValueError('Google-only native score configuration required')


def score_shared_thermal(settings,*,shared_store,guard,clock):
    """Current native owner slot; no legacy delivery conversion or model run."""
    from household.shared_thermal_schedule import run as schedule,acquire
    from household.shared_thermal_performance import selected_model_timing
    from household_native_score_queries import RecentCycleWindowReader
    from thermal_model.installed_shade_score_inputs import COMPRESSED_SOURCE_SCHEMA
    from thermal_model.native_operational_io import _phase_directory
    from thermal_model.forcing_capture import _private_directory
    from thermal_model.replay_budget import shared_replay_budget
    from component_household_worker import capacity
    root=_private_directory(Path(settings['evidence_directory']))
    reader=None
    def outcome(**kwargs):
        nonlocal reader
        guard()
        folder=_phase_directory(root,'scores',clock())
        config={key:settings[key] for key in ('token_file','native_db_config','native_policy','openhab_base')}
        config.update(schema=COMPRESSED_SOURCE_SCHEMA,output_directory=str(folder))
        reader=RecentCycleWindowReader(config,shared_lock_guard=guard)
        return acquire(reader=reader,**kwargs)
    with shared_replay_budget(guard):
        result=schedule(owner_store=root,shared_store=shared_store,clock_now=clock,guard=guard,
            view=root/'shared-thermal-outcomes/performance.json',
            model_timing=selected_model_timing(settings, assessed_at=clock()),
            reserve=lambda size:capacity(root/'shared-thermal-outcomes',size,guard=guard),acquire_outcome=outcome)
        if reader is not None:reader.verify_unchanged()
        guard()
    return dict(status='scored' if result['scored'] is not None else 'waiting',scored=int(result['scored'] is not None),
        shared_thermal=result,automatic_actuation=False)


def run(config,*,stage=None,deployment_sha256=None,retained_native=False,shared_state_store=None,
        shared_archive_journal=None,shared_archive_intent_sha256=None,
        clock=lambda:datetime.now(timezone.utc),monotonic=time.monotonic):
    started=monotonic()
    import os
    _resource_preflight=production_resource_preflight
    from thermal_model.native_operational_io import _next_issue
    from thermal_model.capture_guard import SharedScoreLock
    from thermal_model.policy_registration import _read_private
    from household_observation import _private_file
    deadline=started+SCORE_LIFETIME_SECONDS
    _resource_preflight()
    os.environ['EARTHSHIP_QUALIFICATION_FIT']='0';os.environ['EARTHSHIP_REMOTE_QUALIFICATION_FIT']='0'
    config=Path(config).absolute();original=_private_file(config,8192)
    from household.codec import loads
    declared=loads(original[0])
    import native_thermal_live as native
    NATIVE_SCHEMAS=getattr(native,'NATIVE_SCHEMAS',(native.LIVE_SCHEMA,native.SERVING_SCHEMA))
    SERVING_SCHEMAS=getattr(native,'SERVING_SCHEMAS',(native.SERVING_SCHEMA,))
    if not isinstance(declared,dict) or declared.get('schema') not in ('earthship-weathernext-thermal-live-config/v1','earthship-weathernext-thermal-live-config/v2'):
        raise ValueError('Google-only native score configuration required')
    settings=native.load_settings(config)
    # Pin the decoded decision configuration once. Every guard still rereads
    # the complete private file (including its identity/permissions) and the
    # coordinator source. Re-decoding identical bytes twice per guard adds no
    # evidence, while replay can call this boundary over100,000 times.
    from copy import deepcopy
    original_settings=deepcopy(settings)
    if _private_file(config,8192)!=original:
        raise ValueError('score source or configuration changed')
    receipt_profile=settings.get('schema') in SERVING_SCHEMAS
    if shared_state_store is not None and (not receipt_profile or retained_native):
        raise ValueError('shared thermal scoring requires current owned serving profile')
    from household.packed_archive_rollover import packed_selection_requested, selected_packed_read
    packed_selection_requested(shared_state_store,shared_archive_journal,shared_archive_intent_sha256)
    if retained_native and not receipt_profile:raise ValueError('retained native execution requires explicit serving profile')
    if receipt_profile and (stage is None or deployment_sha256 is None):raise ValueError('external serving score stage pin required')
    own=Path(__file__).read_bytes();now=clock();issue=_next_issue(now)
    if issue-now<timedelta(seconds=90):raise BlockingIOError('forecast preparation window reserved')
    role='current' if retained_native else score_role(now)
    if receipt_profile and role=='battery':deadline=min(deadline,started+45)
    def selection_guard():
        _resource_preflight()
        if monotonic()>=deadline or _private_file(config,8192)!=original or Path(__file__).read_bytes()!=own:
            raise ValueError('score source or selection changed before dispatch')
    verifier=None;binding=None
    if stage is not None:
        from household_cycle_deploy import verify_stage
        stage=Path(stage).absolute()
        if receipt_profile:
            def verifier(actual):return verify_stage(actual,expected_deployment_sha256=deployment_sha256)
        else:verifier=verify_stage
        if receipt_profile:selection_guard()
        binding=verifier(stage)
        if receipt_profile:selection_guard()
        if Path(__file__).resolve()!=stage/'sources/openhab/scripts/household_forecast_score.py':
            raise ValueError('staged score coordinator execution required')
    dispatch=None
    if receipt_profile:
        dispatch=read_score_dispatch(stage,deployment_sha256=deployment_sha256,guard=selection_guard)
        selection_guard()
        if role=='battery':
            return run_battery_slot(config,original=original,settings=settings,stage=stage,binding=binding,dispatch=dispatch,
                verifier=verifier,deadline=deadline,issue=issue,clock=clock,monotonic=monotonic)
        if role=='reserved':return dict(status='waiting',scored=0,pending_reason='forecast_slot_reserved',automatic_actuation=False)
        target='current' if retained_native else native_score_selection(dispatch,now)
        if target!='current':
            selection_guard()
            archived=verify_stage(Path(target['stage']),expected_deployment_sha256=target['deployment_sha256'])
            selection_guard()
            compatible=compatible_score_sources(binding,archived)
            if not compatible or target not in dispatch['historical'][-31:]:
                if verifier(stage)!=binding:raise ValueError('staged historical score selection changed before dispatch')
                return execute_retained_native_score(target,deadline=deadline)
            # Compatible owned history is re-read below and scored with its
            # original model association, without restarting the lifetime.

    with SharedScoreLock(settings['shared_lock']) as lock, private_selection_reads(config,original) as selection_read:
        from native_inference_pressure import NativeInferenceHeadroom
        pressure=NativeInferenceHeadroom();pressure.preflight()
        pressure=SampledScorePressure(pressure,monotonic=monotonic)
        def guard():
            lock.verify();pressure.check()
            if monotonic()>=deadline or clock()>=issue-timedelta(seconds=135):raise ValueError('score lifetime elapsed')
            if selection_read()!=original or settings!=original_settings or Path(__file__).read_bytes()!=own:
                raise ValueError('score source or configuration changed')
            return min(deadline-monotonic(),(issue-timedelta(seconds=135)-clock()).total_seconds())
        if shared_state_store is not None and role=='current':
            pressure.check(force=True)
            with selected_packed_read(shared_state_store,shared_archive_journal,
                    intent_sha256=shared_archive_intent_sha256,guard=guard), production_score_policy(temperature_guard=guard):
                result=score_shared_thermal(settings,shared_store=shared_state_store,guard=guard,clock=clock)
        elif receipt_profile:
            from native_model_serving_receipt import load_serving_selection,read_serving_model
            selected=load_serving_selection(stage,expected_deployment_sha256=deployment_sha256,assessed_at=clock(),guard=guard)
            model=read_serving_model(selected,assessed_at=clock(),guard=guard)
            historical=[]
            # Keep the original per-process native inference envelope. Every
            # older explicit stage still gets its own rotating worker slot.
            for ref in ([] if retained_native else dispatch['historical'][-31:]):
                guard()
                archived=verify_stage(Path(ref['stage']),expected_deployment_sha256=ref['deployment_sha256'])
                # Different source revisions execute only in their sealed worker.
                if not compatible_score_sources(binding,archived):continue
                historical.append(load_serving_selection(Path(ref['stage']),expected_deployment_sha256=ref['deployment_sha256'],
                    assessed_at=clock(),guard=guard))
            historical=tuple(historical)
            pressure.check(force=True)
            with production_score_policy(temperature_guard=guard):
                result=score_with_report(settings,guard=guard,clock=clock,queue=True,serving_model=model,historical_selections=historical)
        else:
            if isinstance(pressure,SampledScorePressure):pressure.check(force=True)
            result=score_with_report(settings,guard=guard,clock=clock,queue=True)
        guard()
        if verifier is not None and verifier(stage)!=binding:raise ValueError('staged score runtime changed')
        if isinstance(pressure,SampledScorePressure):pressure.check(force=True)
        guard()
        return result


def run_battery_slot(config,*,original,settings,stage,binding,dispatch,verifier,deadline,issue,clock,monotonic):
    """Read-only work after preparation, independent of thermal replay growth."""
    from thermal_model.capture_guard import SharedScoreLock
    from household_observation import _private_file
    from household_battery_score import run as score_battery
    own=Path(__file__).read_bytes()
    stop=min(deadline,monotonic()+(issue-timedelta(seconds=30)-clock()).total_seconds()-10)
    with SharedScoreLock(settings['shared_lock']) as lock:
        pressure=SampledScorePressure(production_pressure_monitor(),monotonic=monotonic)
        pressure.check(force=True)
        def guard():
            lock.verify();pressure.check()
            if monotonic()>=stop or clock()>=issue-timedelta(seconds=40):raise ValueError('battery opportunity elapsed')
            if _private_file(config,8192)!=original or Path(__file__).read_bytes()!=own:raise ValueError('battery slot source or configuration changed')
        guard()
        work_deadline=min(stop-10,monotonic()+20)
        result=dict(status='deferred',reason='battery_budget_reserved')
        if work_deadline-monotonic()>=10:
            try:
                result=score_battery(stage=stage,historical=dispatch['historical'],guard=guard,
                    clock=clock,monotonic=monotonic,deadline=work_deadline)
            except Exception as error:
                result=dict(status='deferred',reason=failure_reason(error),failure_site=failure_site(error))
        guard()
        solar=None
        if (stage/'sources/openhab/scripts/household_solar_score.py').is_file():
            from household_solar_score import run as score_solar
            solar_deadline=min(stop-10,monotonic()+15)
            solar=dict(status='deferred',reason='solar_budget_reserved')
            if solar_deadline-monotonic()>=5:
                try:
                    solar=score_solar(stage=stage,historical=dispatch['historical'],guard=guard,
                        clock=clock,monotonic=monotonic,deadline=solar_deadline)
                except Exception as error:
                    solar=dict(status='deferred',reason=failure_reason(error),failure_site=failure_site(error))
        profiled=None
        if (stage/'sources/openhab/scripts/household_profiled_score.py').is_file():
            from household_profiled_score import run as score_profiled
            profiled_deadline=min(stop-10,monotonic()+15)
            profiled=dict(status='deferred',reason='profiled_budget_reserved')
            if profiled_deadline-monotonic()>=5:
                try:
                    profiled=score_profiled(stage=stage,historical=dispatch['historical'],guard=guard,
                        clock=clock,monotonic=monotonic,deadline=profiled_deadline)
                except Exception as error:
                    profiled=dict(status='deferred',reason=failure_reason(error),failure_site=failure_site(error))
        captured_pv=None
        if (stage/'sources/openhab/scripts/household_pv_score.py').is_file():
            from household_pv_score import run as score_captured_pv
            pv_deadline=min(stop-10,monotonic()+15)
            captured_pv=dict(status='deferred',reason='captured_PV_budget_reserved')
            if pv_deadline-monotonic()>=5:
                try:
                    captured_pv=score_captured_pv(stage=stage,historical=dispatch['historical'],guard=guard,
                        clock=clock,monotonic=monotonic,deadline=pv_deadline)
                except Exception as error:
                    captured_pv=dict(status='deferred',reason=failure_reason(error),failure_site=failure_site(error))
        guard()
        if verifier(stage)!=binding:raise ValueError('battery slot runtime changed')
        pressure.check(force=True);guard()
        output=dict(status='monitoring_refreshed' if result.get('status')=='battery_performance_refreshed' else 'waiting',
            scored=0,battery_outcomes=result,automatic_actuation=False)
        if solar is not None:output['solar_outcomes']=solar
        if profiled is not None:output['profiled_outcomes']=profiled
        if captured_pv is not None:output['captured_pv_outcomes']=captured_pv
        return output


def failure_reason(error):
    """Only fixed categories reach logs; exception messages may contain secrets."""
    if type(error) is ScorePressureRefused:return error.category
    if isinstance(error,TimeoutError):return 'deadline'
    if isinstance(error,OSError):return 'io_unavailable'
    if not isinstance(error,ValueError):return 'unexpected_failure'
    message=str(error).removeprefix('training host pressure or memory reserve unavailable: ')
    reasons={
        'interval memory pressure exceeded':'memory_pressure',
        'memory pressure exceeded':'memory_pressure',
        'publication memory pressure unavailable':'memory_pressure',
        'host swap-read activity exceeded bounded allowance':'host_swap_read',
        'swap-out activity or OOM counter changed':'swap_out_or_oom',
        'publication host OOM or worker memory-limit counters changed':'oom_or_worker_limit',
        'memory reserve unavailable':'memory_headroom',
        'publication memory headroom unavailable':'memory_headroom',
        'verified publication resources required':'resource_admission',
        'strict serial installed publication resource limits required':'resource_limits',
        'score lifetime elapsed':'deadline',
        'native scoring deadline exceeded':'deadline',
        'capture read deadline exceeded':'deadline',
        'capture request pacing exceeds deadline':'deadline',
        'native query deadline elapsed or too short':'deadline',
        'bounded native connection deadline unavailable':'deadline',
    }
    return reasons.get(message,'validation_refused')


def failure_site(error, *, function=None):
    """Return only the innermost repository source name and line, never locals."""
    import re
    from pathlib import PurePosixPath
    marker='/openhab/scripts/'
    trace=error.__traceback__;selected=None
    while trace is not None:
        code=trace.tb_frame.f_code
        if marker in code.co_filename and (function is None or code.co_name==function):
            selected=trace
        trace=trace.tb_next
    if selected is None:return None
    trace=selected;filename=trace.tb_frame.f_code.co_filename
    relative=filename.rsplit(marker,1)[1]
    path=PurePosixPath(relative)
    if (len(relative)>200 or re.fullmatch(r'[A-Za-z0-9_./-]+\.py',relative) is None or
            path.is_absolute() or '..' in path.parts or str(path)!=relative or
            not 1<=trace.tb_lineno<=100000):return None
    return dict(source=relative,line=trace.tb_lineno)


def _pressure_measurement(cause):
    """Extract only the three validated PSI fields at the original refusal."""
    import sys
    trace=cause.__traceback__
    if trace is None or trace.tb_next is not None:return None
    # WeatherNext pins the guard bytes. A resample after unwinding would
    # describe a different instant. Require the exact loaded guard code,
    # including the scorer's separately loaded policy, before inspecting it.
    frame=trace.tb_frame
    modules=(sys.modules.get('household_cycle_resources'),_production_policy)
    if not any(frame.f_code is getattr(getattr(m,'publication_resource_preflight',None),
                                       '__code__',None) for m in modules):
        return None
    fields=frame.f_locals
    cells=fields.get('cells')
    if type(cells) is not list or not cells or type(cells[0]) is not str:return None
    kind=cells[0]
    average,limit=fields.get('average'),fields.get('threshold')
    if (kind not in ('some','full') or type(average) is not float or type(limit) is not float
            or limit not in (0.5,1.0,5.0) or not limit<average<=100):
        return None
    return dict(category=kind,avg10_pct=average,limit_pct=limit)


def _publication_resource_detail(error):
    # The guard keeps its original failure as suppressed context to preserve
    # the public refusal contract. Project only fixed categories and an owned
    # call site from that context. Never serialize the exception or its data.
    cause=error.__context__
    if cause is None:return {}
    site=failure_site(cause,function='publication_resource_preflight')
    if site is None or site['source']!='household_cycle_resources.py':return {}
    checks={
        'unified publication cgroup required':'worker_cgroup',
        'normalized publication cgroup required':'worker_cgroup',
        'contained publication cgroup required':'worker_cgroup',
        'publication cgroup path is no longer a real directory':'worker_cgroup',
        'owned shared worker ancestry required':'worker_ancestry',
        'verified shared parent budget required':'work_slice_limits',
        'publication caps exceed approved limits':'worker_limits',
        'known publication IO-priority ABI required':'io_priority',
        'publication kernel IO priority unavailable':'io_priority',
        'verified idle publication IO required':'io_priority',
        'bounded publication IO weight required':'io_weight',
        'lowered publication scheduling priority required':'nice_priority',
        'publication memory metadata unavailable':'memory_metadata',
        'publication memory headroom unavailable':'memory_headroom',
        'publication PSI metadata unavailable':'pressure_metadata',
        'complete publication PSI metadata required':'pressure_metadata',
        'publication memory pressure unavailable':'memory_pressure',
        'one numerical thread required':'thread_limits',
    }
    category='resource_metadata'
    if type(cause) is ValueError:
        category=checks.get(str(cause),category)
    result=dict(resource_check=category,resource_check_site=site)
    if category=='memory_pressure':
        sample=_pressure_measurement(cause)
        if sample is not None:result['memory_psi']=sample
    return result


def serving_failure(error,*,phase):
    """Fixed serving diagnostics; never emit exception text or dynamic names."""
    if phase not in ('publication','withdrawal','cycle_admission','geometry_preparation','observation'):
        raise ValueError('fixed serving diagnostic phase required')
    from household_cycle_deadline import ObservationDeadline

    reason=failure_reason(error)
    if isinstance(error,ObservationDeadline):reason='deadline'
    elif isinstance(error,BlockingIOError):reason='window_or_lock_busy'
    elif isinstance(error,TimeoutError):reason='acquisition_timeout'
    elif isinstance(error,ValueError):
        reason={
            'original native sources arrived after issue':'late_data',
            'native delivery not actually persisted':'delivery_refused',
            'original native delivery readback differs':'delivery_refused',
            'native withdrawal delivery unverified':'delivery_refused',
            'native publication deadline exceeded':'deadline',
            'native geometry preparation deadline elapsed':'deadline',
            'original common capture completed after issue':'deadline',
            'original segmented deadline exceeded':'deadline',
            'native preparation lifetime elapsed':'deadline',
        }.get(str(error),reason)
    classes=(ObservationDeadline,BlockingIOError,TimeoutError,FileNotFoundError,PermissionError,
             OSError,ValueError,TypeError,KeyError,RuntimeError)
    name=next((kind.__name__ for kind in classes if isinstance(error,kind)),'Exception')
    result=dict(reason=reason,exception_class=name,failure_phase=phase)
    site=failure_site(error)
    if site is not None:result['failure_site']=site
    if reason=='resource_admission' and site and site['source']=='household_cycle_resources.py':
        result.update(_publication_resource_detail(error))
    if phase=='cycle_admission' and reason=='deadline':
        # The innermost site often points to a shared clock guard. Its caller
        # identifies which preissue acquisition or retention was in progress.
        trace=error.__traceback__
        while trace is not None:
            code=trace.tb_frame.f_code
            if (code.co_name=='capture_common_opportunity' and
                    code.co_filename.endswith('/openhab/scripts/household/source_handoff_worker.py')
                    and 1<=trace.tb_lineno<=100000):
                result['capture_site']=dict(source='household/source_handoff_worker.py',line=trace.tb_lineno)
            trace=trace.tb_next
    return result


def run_retained_worker(script,config,*,stage,deployment_sha256,retained_native,
        deadline=None,clock=lambda:datetime.now(timezone.utc),monotonic=time.monotonic,reader_factory=None):
    """Keep archived numerics; use current operational policy and native clocks."""
    if retained_native is not True:raise ValueError('Google-only native retained scoring required')
    if reader_factory is not None and not callable(reader_factory):raise ValueError('explicit reader factory must be callable')
    import math
    started=monotonic()
    if not math.isfinite(started):raise ValueError('score lifetime elapsed')
    stop=started+SCORE_LIFETIME_SECONDS if deadline is None else min(deadline,started+SCORE_LIFETIME_SECONDS)
    if not math.isfinite(stop) or started>=stop:raise ValueError('score lifetime elapsed')
    from hashlib import sha256
    import household_cycle_deploy as deploy
    stage=deploy._path(stage);script=deploy._path(script)
    source='openhab/scripts/household_forecast_score.py'
    if script!=stage/'sources'/source:raise ValueError('owned retained score path required')
    def read_manifest():
        # The v1 archive predates the helper's maximum keyword.
        raw=deploy._bytes(stage/'deployment.json',private=True)
        if len(raw)>131072:raise ValueError('bounded retained manifest required')
        return raw
    manifest=read_manifest()
    if sha256(manifest).hexdigest()!=deployment_sha256:raise ValueError('retained worker deployment changed')
    if Path(deploy.__file__).resolve()!=stage/'sources/openhab/scripts/household_cycle_deploy.py':
        raise ValueError('retained worker dependency context differs')
    record=deploy.verify_stage(stage,**({'expected_deployment_sha256':deployment_sha256} if retained_native else {}))
    original=deploy._bytes(script)
    if sha256(original).hexdigest()!=record['source_manifest'].get(source):
        raise ValueError('retained worker source changed')
    if record.get('schema')!='earthship-household-cycle-deployment/v3':
        raise ValueError('Google-only receipt-serving retained stage required')
    from household.codec import loads
    config=deploy._path(config);cycle_path=stage/'cycle.json'
    cycle_raw=deploy._bytes(cycle_path,private=True);config_raw=deploy._bytes(config,private=True)
    if (len(cycle_raw)>8192 or len(config_raw)>8192 or loads(cycle_raw).get('forecast_config')!=str(config) or
            loads(config_raw).get('schema')!='earthship-weathernext-thermal-live-config/v2'):
        raise ValueError('Google-only retained model configuration required')
    if retained_native:
        runner=production_retained_runner()
        own_path=Path(__file__).resolve();own=own_path.read_bytes()
        helper=own_path.with_name('household_retained_native_score.py')
        helper_raw=_policy_source_bytes(helper)
        if sha256(helper_raw).hexdigest()!=RETAINED_COORDINATOR_SHA256:
            raise ValueError('retained worker changed during execution')
        source_guard=RetainedSourceGuard(((own_path,own,'owned'),(script,original,'owned'),
            (stage/'deployment.json',manifest,'private'),(cycle_path,cycle_raw,'private'),
            (config,config_raw,'private'),(helper,helper_raw,'source')))
        def verify_archive():
            if deploy.verify_stage(stage,expected_deployment_sha256=deployment_sha256)!=record:
                raise ValueError('retained worker dependency context changed')
            source_guard()
        def temperature_guard():
            source_guard()
            remaining=stop-monotonic()
            if remaining<=0:raise ValueError('score lifetime elapsed')
            return remaining
        with production_score_policy(temperature_guard=temperature_guard):
            reader_options={} if reader_factory is None else dict(reader_factory=reader_factory)
            result=runner.run(config,stage=stage,deployment_sha256=deployment_sha256,deadline=stop,
                resource_preflight=production_resource_preflight,
                pressure_factory=lambda:SampledScorePressure(production_pressure_monitor(),monotonic=monotonic),
                source_guard=source_guard,verify_archive=verify_archive,clock=clock,monotonic=monotonic,**reader_options)
        source_guard();return result


def _launch_native_score(command, *, clock=time.time, sleep=time.sleep):
    """Wait outside the pool, then replace this process with the pinned launcher."""
    import os
    here = Path(__file__)
    prefix = ['/usr/bin/python3', str(here.with_name('household_job_run.py')), '--production']
    if command[:3] != prefix or command.count('--') != 1:
        raise ValueError('expected paired production launcher')
    worker = command[command.index('--')+1:]
    if len(worker) < 3 or worker[1:3] != [str(here), '--config']:
        raise ValueError('expected paired score worker')
    now = clock()
    minute = int(now // 60)
    target = minute * 60 + NATIVE_SCORE_LAUNCH_SECOND
    if minute % 5 == 1 and now < target:
        sleep(target - now)
        if not target <= clock() < (minute + 1) * 60:
            raise ValueError('native score slot changed while waiting')
    os.execv(command[0], command)


def main(argv=None):
    import argparse,json,sys
    if argv is None:
        argv = sys.argv[1:]
    if argv[:1] == ['--defer-admission']:
        return _launch_native_score(argv[1:])
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path);parser.add_argument('--stage',type=Path);parser.add_argument('--deployment-sha256');parser.add_argument('--retained-native',action='store_true')
    parser.add_argument('--worker-script',type=Path);parser.add_argument('--worker-deployment-sha256')
    parser.add_argument('--worker-deadline-monotonic',type=float)
    parser.add_argument('--shared-state-store',type=Path)
    # Retained workers run with their archived import path, which may predate
    # packed custody. Parse their arguments without importing current storage.
    parser.add_argument('--shared-archive-journal',type=Path)
    parser.add_argument('--shared-archive-intent-sha256')
    args=parser.parse_args(argv)
    try:
        archive_selected=any(value is not None for value in (
            args.shared_state_store,args.shared_archive_journal,args.shared_archive_intent_sha256))
        if args.worker_script is not None:
            if archive_selected:raise ValueError('shared thermal selection cannot enter retained worker')
            result=run_retained_worker(args.worker_script,args.config,stage=args.stage,
                deployment_sha256=args.worker_deployment_sha256,retained_native=args.retained_native,deadline=args.worker_deadline_monotonic)
        else:
            selected={} if args.deployment_sha256 is None else dict(deployment_sha256=args.deployment_sha256)
            if args.retained_native:selected['retained_native']=True
            if archive_selected:
                selected.update(shared_state_store=args.shared_state_store,
                                shared_archive_journal=args.shared_archive_journal,
                                shared_archive_intent_sha256=args.shared_archive_intent_sha256)
            result=run(args.config,stage=args.stage,**selected)
    except BlockingIOError:print(json.dumps(dict(status='busy',fit_executed=False,automatic_actuation=False)));return 75
    except Exception as error:
        result=dict(status='score_withheld',reason=failure_reason(error),fit_executed=False,automatic_actuation=False)
        site=failure_site(error)
        if site is not None:result['site']=site
        print(json.dumps(result));return 1
    print(json.dumps(result));return 0 if result.get('status') in ('scored','waiting','monitoring_refreshed') else 1




def score_role(at):
    from astro_geometry import _instant
    at=_instant(at)
    if at.minute%10==BATTERY_SCORE_OFFSET_MINUTE:return 'battery'
    if at.minute%10==1:return 'current'
    if at.minute%10==6:return 'historical'
    return 'reserved'


def read_score_dispatch(stage,*,deployment_sha256,guard):
    import household_cycle_deploy as deploy
    from household_dispatch_validation import MAX_HISTORICAL_SCORE_SELECTIONS, historical_stage_record
    from hashlib import sha256
    from household.codec import loads
    from thermal_model.graduation_policy import _sha
    stage=deploy._path(stage);pin=_sha(deployment_sha256);guard()
    record=deploy.verify_stage(stage,expected_deployment_sha256=pin)
    if record['schema']!='earthship-household-cycle-deployment/v3':raise ValueError('receipt-serving score dispatch required')
    ref=record['score_dispatch'];path=deploy._path(ref['path'])
    raw=deploy._bytes(path,private=True,maximum=131072)
    if sha256(raw).hexdigest()!=_sha(ref['sha256']):raise ValueError('owned score dispatch bytes differ')
    value=loads(raw)
    if (not isinstance(value,dict) or set(value)!={'schema','current','historical'} or
        value['schema']!='earthship-native-score-dispatch/v2' or value['current']!='current'):
        raise ValueError('closed explicit score dispatch required')
    def pinned_stage(selected,identity):
        manifest=deploy._bytes(selected/'deployment.json',private=True,maximum=131072)
        if sha256(manifest).hexdigest()!=_sha(identity):raise ValueError('retained score deployment changed')
        result=historical_stage_record(selected,identity)
        if deploy._bytes(selected/'deployment.json',private=True,maximum=131072)!=manifest:
            raise ValueError('retained score deployment changed during readback')
        return result
    historical_originals=[]
    historical=value['historical']
    if not isinstance(historical,list) or len(historical)>MAX_HISTORICAL_SCORE_SELECTIONS:
        raise ValueError('bounded explicit historical score selections required')
    seen={str(stage)}
    for selection in historical:
        guard()
        if not isinstance(selection,dict) or set(selection)!={'stage','deployment_sha256'}:raise ValueError('closed historical serving stage pin required')
        selected=deploy._path(selection['stage'])
        if str(selected) in seen:raise ValueError('unique historical serving stages required')
        seen.add(str(selected))
        if pinned_stage(selected,selection['deployment_sha256'])['schema']!='earthship-household-cycle-deployment/v3':
            raise ValueError('retained historical serving profile required')
        cycle_path=selected/'cycle.json';cycle_raw=deploy._bytes(cycle_path,private=True,maximum=8192)
        config=deploy._path(loads(cycle_raw)['forecast_config'])
        config_raw=deploy._bytes(config,private=True,maximum=8192)
        if loads(config_raw).get('schema')!='earthship-weathernext-thermal-live-config/v2':
            raise ValueError('Google-only historical score configuration required')
        historical_originals.extend(((cycle_path,cycle_raw),(config,config_raw)))
    guard()
    if (deploy._bytes(path,private=True,maximum=131072)!=raw or
        any(deploy._bytes(path,private=True,maximum=8192)!=raw for path,raw in historical_originals) or
        deploy.verify_stage(stage,expected_deployment_sha256=pin)!=record):
        raise ValueError('owned score selection changed during dispatch read')
    return value




def native_score_selection(dispatch,at):
    from astro_geometry import _instant
    at=_instant(at)
    role=score_role(at)
    if role not in ('current','historical'):raise ValueError('explicit native scoring opportunity required')
    historical=dispatch['historical']
    if role=='current' or not historical:return 'current'
    # Current feedback retains its ten-minute cadence. Former legacy slots
    # now rotate native history without adding jobs or widening inference.
    slot=int(at.timestamp())//(60*SCORE_HISTORY_PERIOD_MINUTES)
    return historical[slot%len(historical)]



def execute_retained_native_score(selection,*,deadline=None):
    import os
    from hashlib import sha256
    from household.codec import loads
    import household_cycle_deploy as deploy
    stage=deploy._path(selection['stage']);pin=selection['deployment_sha256']
    manifest=deploy._bytes(stage/'deployment.json',private=True,maximum=131072)
    if sha256(manifest).hexdigest()!=pin:raise ValueError('retained native stage changed before execution')
    record=deploy.verify_stage(stage,expected_deployment_sha256=pin)
    if record['schema']!='earthship-household-cycle-deployment/v3':raise ValueError('explicit retained receipt-serving profile required')
    cycle_raw=deploy._bytes(stage/'cycle.json',private=True,maximum=8192)
    config=deploy._path(loads(cycle_raw)['forecast_config']);source='openhab/scripts/household_forecast_score.py'
    script=stage/'sources'/source
    if (source not in record['source_manifest'] or sha256(deploy._bytes(script)).hexdigest()!=record['source_manifest'][source] or
        deploy._bytes(stage/'deployment.json',private=True,maximum=131072)!=manifest or
        deploy._bytes(stage/'cycle.json',private=True,maximum=8192)!=cycle_raw):
        raise ValueError('retained native executing source changed')
    from calibrated_score_runtime import producer_interpreter
    from household_native_family import selected_interpreter
    family_interpreter=selected_interpreter(stage,deployment_sha256=pin,guard=lambda:None,retained=True)
    interpreter=producer_interpreter(stage/'sources') if family_interpreter is None else family_interpreter['path']
    command=[interpreter,'-P',str(Path(__file__).resolve()),'--worker-script',str(script),
        '--worker-deployment-sha256',pin,'--config',str(config),'--stage',str(stage),'--retained-native']
    if deadline is not None:command.extend(['--worker-deadline-monotonic',repr(deadline)])
    environment=dict(os.environ,PYTHONPATH=str(stage/'sources/openhab/scripts')+':/home/sat/Solar_PV/analytics/src')
    os.execve(command[0],command,environment)

if __name__=='__main__':raise SystemExit(main())
