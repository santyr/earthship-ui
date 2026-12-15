"""Scheduled local-outcome worker; Google access stays in the collector."""
import json,time
from copy import copy
from dataclasses import asdict
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
from .cli import _parser,_context
from .contracts import canonical,instant,identity
from .monitoring import monitor_once
from .monitor_wind_budget import MonitorWindBudget
from .shadow_capacity import ShadowCapacityRefusal
from .worker import collector_lock



def marginal_monitor_callback(state,*,observation_policy_sha256,sensor_epoch,read_temperature,read_wind,read_solar,clock):
    """Opt in only with an existing separate index; reuse bounded native readers."""
    from .marginal_queue import DATABASE,monitor_marginals
    if not (state.root/DATABASE).exists():return None
    from .marginal_outcomes import temperature_observation,wind_observation,solar_observation
    from weather_source_files import _read as source_read
    policy=json.loads(source_read(Path(__file__).resolve().parents[3]/'docs/operations/weathernext3-capabilities/marginal-calibration-protocol.json',65536,source=True))
    def monitor(*,now,limit,apply,guard):
        def observation(work,assessed):
            start,end=map(instant,(work['start'],work['end']))
            if work['kind']=='temperature':
                point=read_temperature([end],assessed).get(end)
                return None if point is None else temperature_observation(point,target=end,acquired_at=clock(),sensor_epoch=sensor_epoch,observation_policy_sha256=observation_policy_sha256)
            if work['kind']=='wind':
                point=read_wind(work,assessed)
                return None if point is None else wind_observation(point,acquired_at=clock(),observation_policy_sha256=observation_policy_sha256)
            point=read_solar(start,end,assessed)
            return None if point is None else solar_observation(point,start=start,acquired_at=clock(),observation_policy_sha256=observation_policy_sha256)
        return monitor_marginals(state,now=now,policy=policy,observation_policy_sha256=observation_policy_sha256,read_observation=observation,limit=limit,apply=apply,guard=guard,clock=clock)
    return monitor

def production_monitor_callback(state,*,observation_policy_sha256,sensor_epoch,read_temperature,read_wind,clock,shared_store=None,can_start_target=lambda:True):
    from .production_queue import DATABASE,monitor_production
    if shared_store is None and not (state.root/DATABASE).exists() and not (state.root/'production-emissions').is_dir():return None
    if shared_store is not None:
        configured=getattr(state,'production_issue_blob_store',None)
        if configured is not None and Path(configured)!=Path(shared_store):
            raise ValueError('production monitor shared weather store differs')
        # Keep the reader binding local to this callback. The same ShadowStore
        # is also passed to the independent rain and marginal monitors.
        state=copy(state)
        state.production_issue_blob_store=Path(shared_store)
    from .marginal_outcomes import temperature_observation,wind_observation
    def monitor(*,now,limit,apply,guard):
        if type(limit) is not int or not 0<=limit<=48:raise ValueError('bounded existing outcome allowance required')
        def observation(work,assessed):
            start,end=map(instant,(work['start'],work['end']))
            if work['kind']=='temperature':
                value=read_temperature([end],assessed).get(end)
                return None if value is None else temperature_observation(value,target=end,acquired_at=clock(),sensor_epoch=sensor_epoch,observation_policy_sha256=observation_policy_sha256)
            if work['kind']!='wind':raise ValueError('registered production measured target required')
            value=read_wind(work,assessed)
            return None if value is None else wind_observation(value,acquired_at=clock(),observation_policy_sha256=observation_policy_sha256)
        legacy_limit=limit;shared_queue=None;recovery=None;shared_reserve=0
        if shared_store is not None and apply:
            from household.shared_weather_queue import SharedWeatherQueue,shared_weather_scope
            shared_queue=SharedWeatherQueue(state,shared_store)
            # Leave time for both scoring queues and the outer monitor.
            recovery=shared_queue.recover_shared(guard=guard,seconds=24)
            # At full load either population can consume up to half the slots
            # first. Return unused shared reservations to legacy immediately.
            shared_cap=min(limit,max(8,limit//2))
            due=shared_queue.due_shared(shared_weather_scope(observation_policy_sha256),now,shared_cap)
            shared_reserve=len(due)
            legacy_limit=limit-shared_reserve
        result=monitor_production(state,now=now,observation_policy_sha256=observation_policy_sha256,read_observation=observation,limit=legacy_limit,apply=apply,clock=clock,guard=guard)
        if shared_store is None:return result
        used=result['observations_attempted']
        if type(used) is not int or not 0<=used<=legacy_limit:raise ValueError('bounded existing production observation accounting required')
        if not apply:
            combined={**result,'shared_weather':{'status':'preview_not_applied','observations_attempted':0}}
            combined.pop('report_sha256',None)
            combined['report_sha256']=identity(combined)
            return combined
        from household.shared_weather_queue import SharedWeatherQueue,monitor_shared_weather
        from household.weather_originals import retained_input_reads
        # Multiple declared rows can share one original. Recheck its files on
        # every read while reusing validated identical bytes within this batch.
        with retained_input_reads():
            shared=monitor_shared_weather(shared_queue,now=now,
                observation_policy_sha256=observation_policy_sha256,read_observation=observation,
                limit=limit-used,clock_now=clock,guard=guard,prepared_recovery=recovery,can_start_target=can_start_target)
        shared_used=shared['observations_attempted']
        if type(shared_used) is not int or not 0<=shared_used<=limit-used:raise ValueError('bounded shared observation accounting required')
        combined={**result,'observations_attempted':used+shared_used,'shared_weather':{**shared,'reserved_attempts':shared_reserve}}
        # Seal the complete aggregate, not the legacy-only intermediate report.
        # Keep generated_at/valid_until as originally assessed; completion is a
        # separate clock and must not renew the assessment's freshness.
        combined['completed_at']=clock().isoformat()
        combined.pop('report_sha256',None)
        combined['report_sha256']=identity(combined)
        return combined
    return monitor


def rain_monitor_callback(state,*,observation_policy_sha256,native_policy,cutover,connect,clock,resolution_source=None):
    """Consume the existing owner's remaining budget using raw readonly history."""
    from .rain_queue import DATABASE,monitor_rain
    if not (state.root/DATABASE).exists():return None
    from .rain_history import read_interval
    from .rain_calibration import _resolution
    from weather_source_files import _read as source_read
    policy=json.loads(source_read(Path(__file__).resolve().parents[3]/'docs/operations/weathernext3-capabilities/rain-calibration-protocol.json',65536,source=True))
    def monitor(*,now,limit,apply,guard):
        resolution_pin=None
        if resolution_source is not None:
            try:_resolution(resolution_source,policy=native_policy,received=now);resolution_pin=identity(resolution_source)
            except (ValueError,TypeError,KeyError):pass
        scope=identity(dict(parent_observation_policy_sha256=observation_policy_sha256,native_policy=asdict(native_policy),cutover=cutover.isoformat(),resolution_source_sha256=resolution_pin,experiment_policy_sha256=policy['policy_sha256']))
        def observation(work,assessed):
            return read_interval(connect,start=instant(work['start']),end=instant(work['end']),cutover=cutover,policy=native_policy,resolution_source=resolution_source,experiment_policy=policy,clock=clock,guard=guard)
        return monitor_rain(state,now=now,policy=policy,observation_policy_sha256=scope,read_acquisition=observation,limit=limit,apply=apply,clock=clock,guard=guard)
    return monitor


def observation_policy_identity(*,temperature_policy,policies,cutover,sensor_epoch):
    """Changed measurement qualification must never pool prior score support."""
    return sha256(canonical(dict(schema='earthship-weather-observation-policy/v2',
        temperature_policy=asdict(temperature_policy),policies=policies,
        cutover=cutover.isoformat(),sensor_epoch=sensor_epoch))).hexdigest()


def deadline_connection(factory,*,deadline,clock=time.monotonic):
    """Adapt the existing budgeted factory without losing its deadline."""
    def remaining():
        seconds=min(15.,deadline-clock())
        if seconds<1:raise TimeoutError('weather monitor connection deadline elapsed')
        return seconds
    def connect():
        remaining()
        return factory(remaining=remaining)
    return connect


def main(argv=None):
    from household.packed_archive_rollover import (
        add_publication_selection_arguments, packed_selection_requested, selected_packed_read,
    )
    parser=_parser('Score retained WeatherNext issues against qualified local measurements')
    parser.add_argument('--temperature-db-config',required=True)
    parser.add_argument('--observation-cutover',required=True)
    parser.add_argument('--rain-resolution-source',type=Path)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--receiver-wind',action='store_true')
    parser.add_argument('--shared-weather-store',type=Path)
    parser.add_argument('--native-replay-runtime',type=Path)
    parser.add_argument('--native-replay-runtime-sha256')
    add_publication_selection_arguments(parser)
    args=parser.parse_args(argv)
    if (args.native_replay_runtime is None) != (args.native_replay_runtime_sha256 is None):
        parser.error('native replay runtime and SHA256 are required together')
    replay_runtime=(args.native_replay_runtime,args.native_replay_runtime_sha256) if args.native_replay_runtime is not None else None
    try:
        packed_selection_requested(args.shared_weather_store,args.shared_archive_journal,args.shared_archive_intent_sha256)
        from hourly_temperature_runtime import read_db_config
        from weather_temperature_history import fetch_temperature_grid_v2
        from weather_radiation_history import fetch_radiation_window
        from weather_rain_history import fetch_qualified_rain_day
        from weather_radiation_evidence import RadiationPolicy
        from weather_rain_evidence import RainPolicy
        from household_capture import _connection
        from household_observation import _private_file
        from household.measured_weather_capture import FIXED_POLICY_PATHS
        from .solar_shadow import capture_solar_window
        from .energy_shadow import capture_rain_day
        from .shadow import _read
        archive,state,site,temperature_policy,epoch=_context(args)
        config=read_db_config(args.temperature_db_config)
        cutover=instant(args.observation_cutover)
        policies={name:json.loads(_private_file(path,8192)[0]) for name,path in FIXED_POLICY_PATHS.items()}
        if any(value.get('version')!=1 for value in policies.values()):raise ValueError('known measurement policies required')
        radiation=RadiationPolicy(**{k:v for k,v in policies['radiation'].items() if k!='version'})
        rain=RainPolicy(**{k:v for k,v in policies['rain'].items() if k!='version'})
        policy_sha256=observation_policy_identity(temperature_policy=temperature_policy,policies=policies,cutover=cutover,sensor_epoch=epoch)
        deadline=time.monotonic()+90
        connect=deadline_connection(_connection('/home/sat/.config/hex/energy-power-reader.jdbc','energy_power_reader'),deadline=deadline)
        guard_deadline = deadline
        def guard():
            if time.monotonic() >= guard_deadline:
                raise TimeoutError('weather monitor deadline elapsed')
        def extend_for_assessment():
            # Called only after ordinary work and a successful acquisition.
            # Repeated calls cannot grant another extension.
            nonlocal guard_deadline
            guard()
            guard_deadline = deadline + 10
            return guard_deadline
        def temperatures(targets,assessed_at):
            import psycopg2
            groups={};result={}
            for at in targets:groups.setdefault(at.date(),[]).append(at)
            for group in groups.values():
                guard();result.update(fetch_temperature_grid_v2(lambda:psycopg2.connect(**config,connect_timeout=3),
                    targets=group,assessed_at=assessed_at,stream='outdoor',policy=temperature_policy,sensor_epoch=epoch))
            return result
        def solar(start,end,assessed_at):
            captured=[]
            fetch_radiation_window(connect,start=start,end=end,assessed_at=assessed_at,cutover=cutover,policy=radiation,
                source_capture=lambda **kw:captured.append(capture_solar_window(site_timezone=site.timezone,**kw)))
            return captured[0] if captured else None
        def rainfall(day,assessed_at):
            captured=[]
            fetch_qualified_rain_day(connect,local_date=day,as_of=assessed_at,cutover=cutover,policy=rain,site_timezone=site.timezone,
                source_capture=lambda **kw:captured.append(capture_rain_day(**kw)))
            return captured[0] if captured else None
        from .correction_monitor import monitor_corrections,NativeCorrectionDiscovery,solar_outcome
        from urllib.request import build_opener, ProxyHandler
        from .wind_history import read_wind_hour
        from openhab_runtime_io import _NoRedirect
        wind_budget=MonitorWindBudget(guard=guard)
        wind_http_attempts=0

        def open_wind_history(request, *, timeout):
            nonlocal wind_http_attempts
            opener=build_opener(ProxyHandler({}),_NoRedirect())
            wind_http_attempts+=1
            return opener.open(request,timeout=timeout)

        def wind(work,assessed_at):
            wind_budget.require_ordinary()
            return read_wind_hour(start=instant(work['start']),assessed_at=assessed_at,budget=wind_budget,
                                  opener=open_wind_history)
        def proxy(work,assessed_at):
            value=solar(instant(work['start']),instant(work['end']),assessed_at)
            return None if value is None else solar_outcome(value,start=instant(work['start']))
        def corrections(*,now,limit,apply,guard):
            # Stage discovery is optional: its failure is named inside the
            # diagnostic rather than suppressing retained wind or temperature.
            def discover(cursor,**kwargs):
                from household_native_training import effective_selection
                guard();selection=effective_selection();guard()
                reader=NativeCorrectionDiscovery(state,stage=selection['stage'],
                    deployment_sha256=selection['deployment_sha256'],now=now,deadline=deadline,
                    replay_runtime=replay_runtime)
                result=reader(cursor,**kwargs)
                discover.last_status=reader.last_status
                return result
            return monitor_corrections(state,now=now,observation_policy_sha256=policy_sha256,
                read_wind=wind,read_solar=proxy,limit=limit,apply=apply,guard=guard,discover=discover,
                clock=lambda:datetime.now(timezone.utc))
        capability_reader=None
        from .capability_scoring import DATABASE,monitor_capabilities
        if (state.root/DATABASE).exists():
            def capability_reader(*,now,limit,apply,guard):
                return monitor_capabilities(state,now=now,sensor_epoch=epoch,observation_policy_sha256=policy_sha256,
                    read_temperature=temperatures,limit=limit,apply=apply,guard=guard)
        refresh_reader=None
        from .refresh_queue import DATABASE as REFRESH_DATABASE,monitor_refresh,captured_refresh_outcomes
        if (state.root/REFRESH_DATABASE).exists():
            def refresh_reader(*,now,limit,apply,guard):
                def outcomes(targets,assessed):
                    return captured_refresh_outcomes(state,targets,assessed_at=assessed,sensor_epoch=epoch,
                        observation_policy_sha256=policy_sha256,read_temperature=temperatures,apply=apply,
                        clock=lambda:datetime.now(timezone.utc))
                return monitor_refresh(state,archive=archive,site=site,now=now,sensor_epoch=epoch,
                    observation_policy_sha256=policy_sha256,read_outcomes=outcomes,limit=limit,apply=apply,guard=guard,
                    clock=lambda:datetime.now(timezone.utc))
        marginal_reader=marginal_monitor_callback(state,observation_policy_sha256=policy_sha256,sensor_epoch=epoch,
            read_temperature=temperatures,read_wind=wind,read_solar=solar,clock=lambda:datetime.now(timezone.utc))
        production_reader=production_monitor_callback(state,observation_policy_sha256=policy_sha256,sensor_epoch=epoch,
            read_temperature=temperatures,read_wind=wind,clock=lambda:datetime.now(timezone.utc),shared_store=args.shared_weather_store,
            can_start_target=lambda:time.monotonic()<deadline-15)
        rain_interval_reader=None
        from .rain_queue import DATABASE as RAIN_DATABASE
        if (state.root/RAIN_DATABASE).exists():
            try:
                resolution=None if args.rain_resolution_source is None else json.loads(_private_file(args.rain_resolution_source,65536)[0])
                rain_interval_reader=rain_monitor_callback(state,observation_policy_sha256=policy_sha256,native_policy=rain,cutover=cutover,connect=connect,clock=lambda:datetime.now(timezone.utc),resolution_source=resolution)
            except (TimeoutError,MemoryError):raise
            except Exception:
                def rain_interval_reader(**_kwargs):raise ValueError('optional rain resolution source unavailable')
        extra={}
        if getattr(args,'receiver_wind',False) and args.apply and args.shared_weather_store is not None:
            from household.receiver_wind_schedule import run as run_receiver
            extra['receiver_wind']=lambda *,available:run_receiver(
                state,args.shared_weather_store,available=available,budget=wind_budget.for_receiver(),
                opener=open_wind_history,clock=lambda:datetime.now(timezone.utc),deadline=deadline,guard=guard,
                extend_for_assessment=extend_for_assessment if available >= 2 else None)
        with collector_lock(state.root/'monitor.lock'), selected_packed_read(
            args.shared_weather_store,args.shared_archive_journal,
            intent_sha256=args.shared_archive_intent_sha256,guard=guard,
        ):
            report=monitor_once(archive,state,now=datetime.now(timezone.utc),site=site,sensor_epoch=epoch,code_revision=args.code_revision,
                observation_policy_sha256=policy_sha256,read_temperature=temperatures,read_solar=solar,read_rain=rainfall,apply=args.apply,guard=guard,read_corrections=corrections,read_capabilities=capability_reader,read_refresh=refresh_reader,read_marginals=marginal_reader,read_rain_intervals=rain_interval_reader,read_production=production_reader,
                wind_http_attempts=lambda:wind_http_attempts,**extra)
        print(json.dumps(dict(status='weather_performance_refreshed' if args.apply else 'weather_performance_prepared',
            temperature_pairs=0 if report['temperature']['raw'] is None else report['temperature']['raw']['pairs'],
            solar_pairs=len(report['solar']['pairs']),rain_days=len(report['rain']['pairs']),pending=report['pending'],
            report_sha256=report['report_sha256'],automatic_actuation=False)))
        return 0
    except ShadowCapacityRefusal as error:
        print(json.dumps(dict(status='weather_monitor_unavailable',reason='shadow_archive_capacity_refused',
            shadow_archive_capacity=error.diagnostic,automatic_actuation=False)))
        return 1
    except Exception as error:
        print(json.dumps(dict(status='weather_monitor_unavailable',reason=type(error).__name__,automatic_actuation=False)))
        return 1
