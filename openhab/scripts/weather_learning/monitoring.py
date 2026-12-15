"""Prospective weather outcome monitoring from retained issues; no fit or promotion."""
from datetime import datetime,time,timedelta
from zoneinfo import ZoneInfo
from household_job_budget import AdmissionDeferred
from .monitor_wind_budget import ORDINARY_LIMIT, RECEIVER_PAGES
from .contracts import canonical,identity,instant,digest
from .evidence import utc
from .performance import (score_temperature,summarize_temperature_scores,validate_temperature_score,
    EVALUATION_VERSION,EVALUATION_CONTRACT_SHA256)
from .pending_scores import PendingScores
from .features import local_temperature_outcome
from .shadow import _read
from .solar_shadow import solar_window_forecast,compare_solar_windows,solar_comparison_report,_source as validate_solar
from .energy_shadow import rain_day_forecast,compare_rain_products,rain_comparison_report,_rain_source as validate_rain


WIND_HISTORY_HTTP_LIMIT=ORDINARY_LIMIT


def monitor_once(archive,state,*,now,site,sensor_epoch,code_revision,observation_policy_sha256,
                 read_temperature,read_solar,read_rain,apply=False,guard=lambda:None,read_corrections=None,read_capabilities=None,read_refresh=None,read_marginals=None,read_rain_intervals=None,read_production=None,
                 wind_http_attempts=None,receiver_wind=None):
    import tempfile
    from pathlib import Path
    if type(apply) is not bool:raise ValueError('explicit monitor publication required')
    arguments=dict(now=now,site=site,sensor_epoch=sensor_epoch,code_revision=code_revision,
        observation_policy_sha256=observation_policy_sha256,read_temperature=read_temperature,
        read_solar=read_solar,read_rain=read_rain,apply=apply,guard=guard,read_corrections=read_corrections,read_capabilities=read_capabilities,read_refresh=read_refresh,read_marginals=read_marginals,read_rain_intervals=read_rain_intervals,read_production=read_production,
        wind_http_attempts=wind_http_attempts,receiver_wind=receiver_wind)
    context=dict(sensor_epoch=sensor_epoch,observation_policy_sha256=observation_policy_sha256,
        evaluation_version=EVALUATION_VERSION,evaluation_contract_sha256=EVALUATION_CONTRACT_SHA256)
    if apply:
        return _monitor_once(archive,state,queue=PendingScores(state,**context),**arguments)
    # Preview performs the same bounded discovery/scoring against a disposable
    # index; it never advances the production cursor or completes durable work.
    with tempfile.TemporaryDirectory(prefix='monitor-preview-',dir=state.root) as temporary:
        queue=PendingScores(state,db_path=Path(temporary)/'queue.sqlite3',**context)
        return _monitor_once(archive,state,queue=queue,**arguments)


def _monitor_once(archive,state,*,queue,now,site,sensor_epoch,code_revision,observation_policy_sha256,
                 read_temperature,read_solar,read_rain,apply,guard,read_corrections,read_capabilities,read_refresh,read_marginals,read_rain_intervals,read_production,wind_http_attempts,receiver_wind=None):
    now=utc(now);digest(observation_policy_sha256)
    if type(apply) is not bool:raise ValueError('explicit monitor publication required')
    names=state.training_issue_names(now-timedelta(days=7),now,sensor_epoch=sensor_epoch)
    if len(names)>8:raise ValueError('bounded original daily issues required')
    solar_forecasts=[];rain_forecasts=[];solar_sources=[];rain_sources=[]
    pending=dict(solar=0,rain=0);withheld=[];zone=ZoneInfo(site.timezone)
    source_attempts=0
    if read_corrections is not None and not callable(read_corrections):raise ValueError('callable correction monitor required')
    if read_capabilities is not None and not callable(read_capabilities):raise ValueError('callable capability monitor required')
    if read_marginals is not None and not callable(read_marginals):raise ValueError('callable marginal monitor required')
    if read_rain_intervals is not None and not callable(read_rain_intervals):raise ValueError('callable rain interval monitor required')
    if read_production is not None and not callable(read_production):raise ValueError('callable production monitor required')
    def source(kind,target,read,validate):
        nonlocal source_attempts
        key=identity(dict(kind=kind,target=target,policy_sha256=observation_policy_sha256))
        path=state.root/'weather-outcomes'/(key+'.json')
        try:
            if path.exists():
                value=validate(_read(path,16*1024**2))
                if instant(value['assessed_at'])>now:raise ValueError('future retained outcome refused')
                return value
            source_attempts+=1
            value=read();guard()
            if value is None:return None
            value=validate(value)
            if instant(value['assessed_at'])>now:raise ValueError('future local outcome refused')
            if apply:state._write(path,value,immutable=True)
            return value
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except Exception as error:
            guard();withheld.append(dict(kind=kind,target=target,reason=type(error).__name__));return None
    def optional(kind,operation,**context):
        # Cancellation, owner deadlines and resource admission are global stops;
        # an optional data/derivation fault is scoped to its issue and domain.
        guard()
        try:
            result=operation();guard();return result
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except Exception as error:
            guard();withheld.append(dict(kind=kind,reason=type(error).__name__[:80],**context));return None
    issues=[]
    for name in names:
        guard()
        try:
            original=state.read_issue(name);payload=original['payload']
            snapshot=archive.read(payload['source']['snapshotSha256'])
            if snapshot['site']!=dict(latitude=site.latitude,longitude=site.longitude,timezone=site.timezone):
                raise ValueError('weather monitoring site differs')
        except (OSError,ValueError,KeyError,TypeError) as error:
            withheld.append(dict(kind='original_issue',issue_sha256=name,reason=type(error).__name__));continue
        issues.append((original,snapshot))
    for original,snapshot in issues:
        guard();payload=original['payload'];issued=instant(payload['decisionAt']);completed=instant(payload['generatedAt'])
        next_day=issued.astimezone(zone).date()+timedelta(days=1)
        end=datetime.combine(next_day,time.min,zone).astimezone(now.tzinfo)
        start=completed.replace(minute=0,second=0,microsecond=0)+timedelta(hours=1)
        if start<end:
            forecast=optional('solar_derivation',lambda:solar_window_forecast(snapshot,issued_at=issued,completed_at=completed,start=start,end=end),
                issue_sha256=identity(original))
            if forecast is not None:
                solar_forecasts.append(forecast)
                if end+timedelta(minutes=2)<=now:
                    value=source('solar',dict(start=start.isoformat(),end=end.isoformat()),lambda:read_solar(start,end,now),validate_solar)
                    if value is not None:solar_sources.append(value)
                else:pending['solar']+=1
        forecast=optional('rain_derivation',lambda:rain_day_forecast(snapshot,issued_at=issued,completed_at=completed,local_date=next_day),
            issue_sha256=identity(original))
        if forecast is not None:
            rain_forecasts.append(forecast)
            rain_end=datetime.combine(next_day+timedelta(days=1),time.min,zone).astimezone(now.tzinfo)
            if rain_end+timedelta(minutes=2)<=now:
                value=source('rain',next_day.isoformat(),lambda:read_rain(next_day,now),validate_rain)
                if value is not None:rain_sources.append(value)
            else:pending['rain']+=1
    bootstrap=queue.bootstrap(archive,site=site,now=now,guard=guard)
    production_reserve=min(48,max(0,64-source_attempts)) if read_production is not None else 0
    capability_reserve=min(8,max(0,64-source_attempts-production_reserve)) if read_capabilities is not None else 0
    refresh_reserve=min(8,max(0,64-source_attempts-production_reserve-capability_reserve)) if read_refresh is not None else 0
    marginal_reserve=min(8,max(0,64-source_attempts-production_reserve-capability_reserve-refresh_reserve)) if read_marginals is not None else 0
    rain_reserve=min(8,max(0,64-source_attempts-production_reserve-capability_reserve-refresh_reserve-marginal_reserve)) if read_rain_intervals is not None else 0
    temperature_limit=min(32 if read_corrections is not None else 64,max(0,64-source_attempts-production_reserve-capability_reserve-refresh_reserve-marginal_reserve-rain_reserve))
    due=queue.due(now,limit=temperature_limit) if temperature_limit else [];loaded=[]
    for work in due:
        guard()
        try:original,target,row=queue.load(work,archive,site=site)
        except FileNotFoundError:
            queue.defer(work,reason='missing_original',now=now);continue
        except (ValueError,KeyError,TypeError):
            queue.defer(work,reason='invalid_original',now=now);continue
        loaded.append((work,original,target,row))
    try:
        guard();metadata=read_temperature(sorted({target.target_at for _,_,target,_ in loaded}),now) if loaded else {};guard()
        if not isinstance(metadata,dict):raise ValueError('explicit temperature observation mapping required')
    except (TimeoutError,AdmissionDeferred,MemoryError):raise
    except Exception as error:
        guard();metadata={};withheld.append(dict(kind='temperature',reason=type(error).__name__))
    missing=0
    for work,original,target,row in loaded:
        guard();record=metadata.get(target.target_at)
        if record is None:
            missing+=1;queue.defer(work,reason='observation_missing',now=now);continue
        try:
            outcome=local_temperature_outcome(record,target_at=target.target_at,assessed_at=now,sensor_epoch=sensor_epoch)
            score=score_temperature(original=original,target=target,row=row,outcome=outcome,
                observation_policy_sha256=observation_policy_sha256)
        except (ValueError,KeyError,TypeError):
            missing+=1;queue.defer(work,reason='quality_withheld',now=now);continue
        queue.commit(work,score,validator=validate_temperature_score)
    scores=list(queue.iter_scores(now-timedelta(days=7),now))
    temperature=summarize_temperature_scores(scores,withheld=missing)
    temperature['coverage_window']=queue.window_counts(now-timedelta(days=7),now,now=now)
    temperature['work']=dict(bootstrap=bootstrap,states=queue.counts(),dependencies=queue.source_dependencies(),backlog=queue.backlog(now),
        batch_limit=temperature_limit,observation_arrival_allowance_days=7,report_target_window_days=7)
    corrections=None;production_attempts=0;production_report=None
    if read_production is not None:
        production_attempts=production_reserve
        try:
            guard();production=read_production(now=now,limit=production_reserve,apply=apply,guard=guard);guard()
            used=production['observations_attempted']
            if type(used) is not int or not 0<=used<=production_reserve:raise ValueError('bounded production observation accounting required')
            production_attempts=used
            production_report={k:production[k] for k in ('schema','status','generated_at','completed_at','valid_until','scope_sha256','completed_scores','pending','expired','prepared_not_confirmed','withheld') if k in production}
            production_report['observations_attempted']=used
            if 'shared_weather' in production:production_report['shared_weather']=production['shared_weather']
            if 'report_sha256' in production:production_report['source_report_sha256']=production['report_sha256']
            production_report['report_sha256']=identity(production_report)
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except Exception as error:
            guard();withheld.append(dict(kind='production_models',reason=type(error).__name__))
            production_report=dict(status='unavailable',reason=type(error).__name__,partial_state='unknown')
    capability_attempts=0
    if read_capabilities is not None:
        # An optional fault may follow successful reads, so its full reservation
        # remains consumed on failure. Never lend an unknown partial budget.
        capability_attempts=capability_reserve
        try:
            guard();capabilities=read_capabilities(now=now,limit=capability_reserve,apply=apply,guard=guard);guard()
            used=capabilities['observations_attempted']
            if type(used) is not int or not 0<=used<=capability_reserve:raise ValueError('bounded capability observation accounting required')
            capability_attempts=used
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except Exception as error:
            guard();withheld.append(dict(kind='capabilities',reason=type(error).__name__))
    refresh_attempts=0
    if read_refresh is not None:
        refresh_attempts=refresh_reserve
        try:
            guard();refresh=read_refresh(now=now,limit=refresh_reserve,apply=apply,guard=guard);guard()
            used=refresh['observations_attempted']
            if type(used) is not int or not 0<=used<=refresh_reserve:raise ValueError('bounded refresh observation accounting required')
            refresh_attempts=used
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except Exception as error:
            guard();withheld.append(dict(kind='refresh',reason=type(error).__name__))
    marginal_attempts=0
    if read_marginals is not None:
        marginal_attempts=marginal_reserve
        try:
            guard();marginals=read_marginals(now=now,limit=marginal_reserve,apply=apply,guard=guard);guard()
            used=marginals['observations_attempted']
            if type(used) is not int or not 0<=used<=marginal_reserve:raise ValueError('bounded marginal observation accounting required')
            marginal_attempts=used
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except Exception as error:
            guard();withheld.append(dict(kind='marginals',reason=type(error).__name__))
    rain_attempts=0;rain_interval_report=None
    if read_rain_intervals is not None:
        rain_attempts=rain_reserve
        try:
            guard();intervals=read_rain_intervals(now=now,limit=rain_reserve,apply=apply,guard=guard);guard()
            used=intervals['observations_attempted']
            if type(used) is not int or not 0<=used<=rain_reserve:raise ValueError('bounded rain interval observation accounting required')
            rain_attempts=used
            # Detailed matched scores retain their own bounded report; avoid
            # multiplying the fixed core performance payload with every scope.
            rain_interval_report={k:intervals[k] for k in ('schema','status','generated_at','valid_until','scope_sha256','completed_scores','pending','expired','prepared_not_confirmed','withheld','report_sha256') if k in intervals}
            rain_interval_report['observations_attempted']=used
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except Exception as error:
            guard();withheld.append(dict(kind='rain_intervals',reason=type(error).__name__))
            rain_interval_report=dict(status='unavailable',reason=type(error).__name__,partial_state='unknown')
    if read_corrections is not None:
        # Legacy daily windows and every attempted queue label share one budget.
        # Reserve temperature work, then lend only the remaining quota.
        remaining=min(32,max(0,64-source_attempts-len(loaded)-production_attempts-capability_attempts-refresh_attempts-marginal_attempts-rain_attempts))
        try:
            guard();corrections=read_corrections(now=now,limit=remaining,apply=apply,guard=guard);guard()
        except (TimeoutError,AdmissionDeferred,MemoryError):raise
        except Exception as error:
            guard();corrections=dict(status='unavailable',reason=type(error).__name__,automatic_actuation=False)
    guard()
    solar=optional('solar_aggregation',lambda:compare_solar_windows(solar_forecasts,solar_sources))
    rain=optional('rain_aggregation',lambda:compare_rain_products(rain_forecasts,rain_sources))
    if solar is None:solar=solar_comparison_report(pairs=[],withheld=[],cohorts={},decisions=[])
    if rain is None:rain=rain_comparison_report(pairs=[],withheld=[],cohorts={},decisions=[])
    guard()
    report=dict(schema='earthship-weathernext-weather-performance/v2',provider='weathernext3',generated_at=now.isoformat(),
        valid_until=(now+timedelta(hours=2)).isoformat(),code_revision=code_revision,observation_policy_sha256=observation_policy_sha256,
        scoring_scope='original_daily_issues_and_frozen_local_predictions',issues=len(issues),
        temperature=temperature,corrections=corrections,
        solar=solar,rain=rain,rain_intervals=rain_interval_report,production_models=production_report,
        pending=pending,source_withheld=withheld,calibration_qualified=False,release_authorized=False,automatic_actuation=False)
    report['report_sha256']=identity(report)
    if len(canonical(report))>512*1024:raise ValueError('bounded weather performance report required')
    if apply:
        accounting=dict(
            native_window_queries=source_attempts,temperature_queue_labels_considered=len(due),
            capability_reserved_or_attempted=capability_attempts,refresh_reserved_or_attempted=refresh_attempts,
            marginal_reserved_or_attempted=marginal_attempts,rain_reserved_or_attempted=rain_attempts,
            production_reserved_or_attempted=production_attempts,
            sql_query_count=None,sql_query_count_status='not_observed_at_this_boundary')
        # The extra HTTP allowance is usable only by the final receiver
        # acquisition. Ordinary work must still fit its original bound.
        ordinary = wind_http_attempts() if wind_http_attempts is not None else None
        if wind_http_attempts is not None and (type(ordinary) is not int or not 0 <= ordinary <= WIND_HISTORY_HTTP_LIMIT):
            raise ValueError('bounded ordinary wind history HTTP attempt count required')
        if receiver_wind is not None:
            # This diagnostic borrows only unused observation attempts. An
            # unknown correction count cannot be treated as unused capacity.
            count=(corrections or {}).get('observations_attempted')
            spare=0
            if read_corrections is not None and type(count) is int and 0<=count<=remaining:
                spare=remaining-count
            guard()
            try:
                accounting['receiver_wind']=receiver_wind(available=spare)
            except (TimeoutError,AdmissionDeferred,MemoryError):
                raise
            except Exception as error:
                accounting['receiver_wind']=dict(status='unavailable',reason=type(error).__name__)
            guard()
        if wind_http_attempts is not None:
            count = wind_http_attempts() if receiver_wind is not None else ordinary
            allowed = RECEIVER_PAGES if receiver_wind is not None and spare else 0
            if type(count) is not int or not ordinary <= count <= ordinary + allowed:
                raise ValueError('bounded receiver wind history HTTP attempt count required')
            accounting['openhab_wind_history_http_attempts'] = count
            if receiver_wind is not None:
                accounting['ordinary_wind_http_attempts'] = ordinary
                accounting['receiver_wind_http_attempts'] = count - ordinary
        state._write(state.root/'weather-performance.json',report)
        from .operations import persist_monitor
        persist_monitor(archive,state,report,now=now,sensor_epoch=sensor_epoch,guard=guard,accounting=accounting)
    return report
