"""Prepare the selected native forecast geometry before the issuance window.

This command computes private observational geometry only. It cannot fit a
model, publish telemetry, select a model or issue a household device command.
"""
from contextlib import ExitStack
from datetime import datetime,timedelta,timezone
from pathlib import Path
import time

# The timer runs 130 s before issue. Leave at least 3 of the 10 s before
# the lock cutoff for startup. The original wall-clock checks still apply.
GEOMETRY_ADMISSION_WAIT_SECONDS = 7


def _previous_calendar(day, previous, *, site, native, now):
    from zoneinfo import ZoneInfo
    from site_daylight import read_selected_calendar_window

    # The next issue can cross Denver midnight. Its farthest day lies outside
    # the incumbent reader's ten-date window and must use ordinary preparation.
    today = now.astimezone(ZoneInfo('America/Denver')).date()
    if not today <= datetime.fromisoformat(day).date() < today + timedelta(days=10):
        return None
    try:
        window = read_selected_calendar_window([day], now, expected_site=site, expected_native_runtime=native)
    except FileNotFoundError:
        return None
    if window['source']['selection'] != previous:
        raise ValueError('incumbent calendar selection changed')
    series, = window['series']
    return series.to_dict()


def prepare_calendar_cache(settings, geometry, *, library_paths, producer_sources, guard,
                           clock=lambda:datetime.now(timezone.utc), days=10, legacy_root=None, capture=None, issue=None, previous=None):
    """Existing geometry owner prepares calendar packets; never PV inference.

    Warm/adopted days retain original native clocks. At most one missing day is
    calculated per opportunity; the bounded ten-date window needs no new queue.
    The caller holds the existing native lock and reserves issuance headroom.
    """
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    from hashlib import sha256
    import os,stat,shutil,secrets
    from household.codec import canonical,loads,identity
    from household_observation import _private_file
    from thermal_model.forcing_capture import _private_directory
    from thermal_model.runtime_bundle import _write_private,_sync_directory
    from thermal_model.rollback import _rename_new
    from astro_geometry import build_source
    from astro_geometry_series import build_series_request,split_series_request,build_series,replay_series
    from astro_geometry_worker import capture_batch
    from site_daylight import calendar_points,calendar_name,validate_calendar,CALENDAR_SCHEMA,MAX_BYTES,MAX_FILES
    if type(days) is not int or not 1<=days<=10:raise ValueError('bounded calendar window required')
    root=_private_directory(Path(settings['geometry_directory']));context=geometry.descriptor()
    site=context['site'];zone=context['timezone'];native=context['native_runtime']
    if zone!='America/Denver':raise ValueError('configured household calendar timezone required')
    # The timer can prepare tomorrow's first issue before local midnight.
    # Packet acquisition and verification must still use the actual clock.
    calendar_origin = clock() if issue is None else issue
    if calendar_origin.utcoffset() is None:
        raise ValueError('timezone-aware calendar issue required')
    today = calendar_origin.astimezone(ZoneInfo(zone)).date()
    capture=capture or capture_batch;rows=[];cold=False
    def reserve(size):
        count=used=0
        with os.scandir(root) as entries:
            for entry in entries:
                guard();count+=1;info=entry.stat(follow_symlinks=False)
                if (count>=MAX_FILES or not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or
                    stat.S_IMODE(info.st_mode)!=0o600 or info.st_nlink!=1):raise ValueError('bounded owned calendar archive required')
                used+=info.st_size
                if used+size>2*1024**3:raise ValueError('calendar archive byte budget exhausted')
        if shutil.disk_usage(root).free<size+32*1024**2:raise ValueError('calendar archive disk reserve exhausted')
    for i in range(days):
        guard();day=(today+timedelta(days=i)).isoformat()
        name=calendar_name(day,artifact_sha256=settings['artifact_sha256'],runtime_sha256=settings['runtime_sha256'],producer_sources=producer_sources)
        path=root/name
        try:existing=_private_file(path,MAX_BYTES)
        except FileNotFoundError:existing=None
        if existing is not None:
            value=loads(existing[0]);validate_calendar(value,day=day,artifact_sha256=settings['artifact_sha256'],
                runtime_sha256=settings['runtime_sha256'],producer_sources=producer_sources,now=clock(),expected_native_runtime=native,expected_site=site)
            if _private_file(path,MAX_BYTES)!=existing:raise ValueError('original calendar cache changed')
            rows.append(dict(day=day,status='ready',custody='retained',geometry_sha256=value['geometry_sha256']));continue
        adopted=None;legacy_path=None;packet=None
        if legacy_root is not None:
            legacy=Path(legacy_root)
            if legacy.exists():
                _private_directory(legacy)
                key=identity(dict(day=day,site=dict(latitude=site['latitude'],longitude=site['longitude'],timezone=zone),native_runtime=native))
                legacy_path=legacy/(key+'.geometry.json')
                try:adopted=_private_file(legacy_path,MAX_BYTES)
                except FileNotFoundError:pass
                if adopted is not None:
                    packet=loads(adopted[0])
                    if canonical(packet)!=adopted[0]:raise ValueError('literal original calendar geometry required')
                    request=build_series_request(calendar_points(day),requested_at=packet['request']['requested_at'],
                        latitude=site['latitude'],longitude=site['longitude'],timezone_name=zone)
                    series=replay_series(adopted[0],request=request,expected_series_sha256=packet['series_sha256'],expected_native_runtime=native)
                    if series.descriptor()['site']!=site:raise ValueError('original calendar site differs')
        if packet is None and previous is not None:
            guard()
            packet = _previous_calendar(day, previous, site=site, native=native, now=clock())
        adopted_original = packet is not None
        if packet is None:
            if cold:
                rows.append(dict(day=day,status='pending',custody='not_prepared',geometry_sha256=None));continue
            guard();cold=True;request=build_series_request(calendar_points(day),requested_at=clock(),
                latitude=site['latitude'],longitude=site['longitude'],timezone_name=zone);caches=[]
            for chunk in split_series_request(request):
                guard();source=build_source(chunk,observed_at=clock(),native_runtime=native,source_status='ONLINE',
                    latitude=site['latitude'],longitude=site['longitude'],timezone_name=zone,altitude_m=site['altitude_m'])
                caches.append(capture(chunk,source,library_paths=library_paths,scratch=root,guard=guard,clock=clock))
            packet=build_series(request,caches,expected_native_runtime=native).to_dict()
        body=dict(schema=CALENDAR_SCHEMA,day=day,artifact_sha256=settings['artifact_sha256'],runtime_sha256=settings['runtime_sha256'],
            producer_sources=producer_sources,geometry=packet,geometry_sha256=packet['series_sha256'],
            geometry_bytes_sha256=sha256(canonical(packet)).hexdigest(),prepared_at=clock().isoformat(),
            custody_kind='adopted_original' if adopted_original else 'native_prepared')
        value={**body,'preparation_sha256':identity(body)}
        validate_calendar(value,day=day,artifact_sha256=settings['artifact_sha256'],runtime_sha256=settings['runtime_sha256'],
            producer_sources=producer_sources,now=clock(),expected_native_runtime=native,expected_site=site)
        raw=canonical(value)
        if len(raw)>MAX_BYTES:raise ValueError('bounded native calendar preparation required')
        guard();reserve(len(raw));temporary=root/('.calendar-geometry-'+secrets.token_hex(16));created=False
        try:
            _write_private(temporary,raw);created=True;guard()
            if adopted is not None and _private_file(legacy_path,MAX_BYTES)!=adopted:raise ValueError('adopted original calendar changed')
            _rename_new(temporary,path);created=False;_sync_directory(root)
        finally:
            if created:temporary.unlink()
        guard()
        if _private_file(path,MAX_BYTES)[0]!=raw:raise ValueError('native calendar readback differs')
        rows.append(dict(day=day,status='ready',custody=value['custody_kind'],geometry_sha256=packet['series_sha256']))
    return dict(status='ready' if all(r['status']=='ready' for r in rows) else 'partial',days=rows,
        native_days_calculated=int(cold),automatic_actuation=False)


def _library_paths(raw):
    from astro_geometry_worker import ROLES
    from household.codec import loads
    value=loads(raw)
    if (set(value)!={'schema','library_paths'} or value['schema']!='earthship-native-geometry-libraries/v1' or
        not isinstance(value['library_paths'],dict) or set(value['library_paths'])!=ROLES):
        raise ValueError('closed native library configuration required')
    result={}
    for role,name in value['library_paths'].items():
        if not isinstance(name,str) or not 1<=len(name)<=1024:
            raise ValueError('bounded original native library path required')
        path=Path(name)
        if not path.is_absolute() or path.resolve()!=path:
            raise ValueError('resolved original native library path required')
        result[role]=path
    return result



class _SourceGuard:
    """Reuse path syntax; read original bytes and permissions on every check."""
    def __init__(self,config,libraries,source):
        from household_observation import _private_file
        from thermal_model.origin_capture import _source_bytes
        self.config=config;self.libraries=libraries;self.source=source
        self.original_config=_private_file(config,8192)
        self.original_libraries=_private_file(libraries,8192)
        self.original_source=_source_bytes(source,maximum=262144)
        # Cache syntax only. Shared ancestors need one fresh check on each
        # side of the complete read, rather than six repeated traversals.
        self.components=tuple(dict.fromkeys(component for path in (config,libraries,source)
            for component in reversed(path.parents)))

    def _directories(self):
        import stat
        result={}
        for component in self.components:
            info=component.lstat()
            if not stat.S_ISDIR(info.st_mode):raise ValueError('native preparation source directory changed')
            result[component]=(info.st_dev,info.st_ino)
        return result

    def _read(self,path,parents,*,source=False):
        import os,stat
        from household_observation import _private_file
        before_parent=parents[path.parent]
        parent_fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            row=os.fstat(parent_fd)
            if (row.st_dev,row.st_ino)!=before_parent:raise ValueError('native preparation source parent changed')
            if not source:
                result=_private_file(Path(path.name),8192,directory_fd=parent_fd)
            else:
                info=path.lstat()
                if (not stat.S_ISREG(info.st_mode) or info.st_uid not in (0,os.getuid()) or
                        info.st_mode&0o022 or info.st_size>262144):
                    raise ValueError('bounded non-writable preparation source required')
                fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=parent_fd)
                try:
                    before=os.fstat(fd)
                    if (before.st_dev,before.st_ino)!=(info.st_dev,info.st_ino):raise ValueError('preparation source changed')
                    with os.fdopen(fd,'rb',closefd=False) as stream:raw=stream.read(262145)
                    after=os.fstat(fd)
                finally:os.close(fd)
                if (len(raw)!=info.st_size or len(raw)>262144 or
                    (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns)):
                    raise ValueError('preparation source changed while reading')
                from thermal_model.replay_budget import observe_source_bytes
                observe_source_bytes(path,raw);result=raw
            return result
        finally:os.close(parent_fd)

    def check(self):
        parents=self._directories()
        if (self._read(self.config,parents)!=self.original_config or self._read(self.libraries,parents)!=self.original_libraries or
                self._read(self.source,parents,source=True)!=self.original_source):
            raise ValueError('native preparation source or configuration changed')
        if self._directories()!=parents:
            raise ValueError('native preparation source directories changed during read')


def run(config,libraries,*,stage=None,deployment_sha256=None,previous=None,
        clock=lambda:datetime.now(timezone.utc),monotonic=time.monotonic,sleep=time.sleep):
    from contextlib import nullcontext
    from household_cycle_resources import publication_native_policy
    with publication_native_policy() if deployment_sha256 is not None else nullcontext():
        return _run(config,libraries,stage=stage,deployment_sha256=deployment_sha256,previous=previous,clock=clock,monotonic=monotonic,sleep=sleep)


def _run(config,libraries,*,stage,deployment_sha256,previous,clock,monotonic,sleep):
    from native_thermal_live import load_settings,prepare_geometry,_resource_preflight
    from thermal_model.native_operational_io import _next_issue
    from thermal_model.capture_guard import SharedScoreLock
    from native_inference_pressure import NativeInferenceHeadroom
    from thermal_model.origin_capture import _source_bytes
    from household_observation import _private_file
    _resource_preflight()
    config,libraries=map(lambda path:Path(path).absolute(),(config,libraries))
    source=Path(__file__).resolve();originals=_SourceGuard(config,libraries,source)
    settings=load_settings(config);paths=_library_paths(originals.original_libraries[0])
    from native_thermal_live import SERVING_SCHEMAS
    receipt_profile=settings.get('schema') in SERVING_SCHEMAS
    if receipt_profile and (stage is None or deployment_sha256 is None):
        raise ValueError('external receipt-serving preparation selection required')
    now=clock();issue=_next_issue(now)
    if issue-now<timedelta(seconds=120):
        raise BlockingIOError('original forecast preparation window reserved')
    verifier=None;binding=None
    if stage is not None:
        from household_cycle_deploy import verify_stage
        stage=Path(stage).absolute()
        if receipt_profile:
            from thermal_model.graduation_policy import _sha
            _sha(deployment_sha256)
            def verifier(actual):return verify_stage(actual,expected_deployment_sha256=deployment_sha256)
        else:verifier=verify_stage
        binding=verifier(stage)
        if source!=stage/'sources/openhab/scripts/household_native_geometry_prepare.py':
            raise ValueError('staged native preparer execution required')
    started=monotonic()
    deadline=started+75
    latest_lock_at=issue-timedelta(seconds=120)
    with ExitStack() as stack:
        while True:
            if clock()>latest_lock_at:
                raise BlockingIOError('original forecast preparation window reserved')
            try:
                lock=stack.enter_context(SharedScoreLock(settings['shared_lock']))
            except BlockingIOError:
                # Wait only for acquisition. Never wait with the lock held or
                # retry a failure from inside geometry preparation.
                remaining=min(started+10-monotonic(),(latest_lock_at-clock()).total_seconds())
                if remaining<=0:
                    raise
                sleep(min(.25,remaining))
                if monotonic()>=started+10:
                    raise
                originals.check()
            else:
                break
        pressure=NativeInferenceHeadroom();pressure.preflight()
        def guard():
            lock.verify();pressure.check()
            if monotonic()>=deadline or clock()>=issue-timedelta(seconds=35):
                raise ValueError('native preparation lifetime elapsed')
            originals.check()
        guard()
        if receipt_profile:
            from native_model_serving_receipt import load_serving_selection,read_serving_model
            selected=load_serving_selection(stage,expected_deployment_sha256=deployment_sha256,assessed_at=clock(),guard=guard)
            model=read_serving_model(selected,assessed_at=clock(),guard=guard)
            from household_cycle_resources import publication_geometry_policy
            with publication_geometry_policy():
                result=prepare_geometry(settings,issue=issue,library_paths=paths,guard=guard,serving_model=model)
        else:
            result=prepare_geometry(settings,issue=issue,library_paths=paths,guard=guard)
        if receipt_profile and monotonic()<deadline-20 and clock()<issue-timedelta(seconds=55):
            # The original issue geometry is already complete. This optional
            # cache cannot consume its final verification/issuance headroom.
            optional_deadline=deadline-20
            def calendar_guard():
                guard()
                if monotonic()>=optional_deadline or clock()>=issue-timedelta(seconds=55):
                    raise TimeoutError('optional calendar preparation opportunity elapsed')
            try:
                import site_daylight
                from hashlib import sha256
                from native_thermal_live import read_geometry
                calendar_source=Path(site_daylight.__file__).resolve()
                source_bytes=_source_bytes(calendar_source,maximum=262144)
                def calendar_sources_guard():
                    calendar_guard()
                    if _source_bytes(calendar_source,maximum=262144)!=source_bytes:raise ValueError('calendar contract source changed')
                producer={'openhab/scripts/household_native_geometry_prepare.py':sha256(originals.original_source).hexdigest(),
                    'openhab/scripts/site_daylight.py':sha256(source_bytes).hexdigest()}
                geometry=read_geometry(settings,issue=issue,guard=calendar_sources_guard)
                with publication_geometry_policy():
                    calendar=prepare_calendar_cache(settings,geometry,library_paths=paths,producer_sources=producer,
                        guard=calendar_sources_guard,clock=clock,issue=issue,previous=previous,legacy_root=Path.home()/'.local/state/earthship-weather/daily-pv/geometry')
                result={**result,'calendar_geometry':calendar}
            except (OSError,ValueError,TimeoutError,KeyError,TypeError):
                result={**result,'calendar_geometry':{'status':'unavailable','reason':'optional_calendar_preparation_unavailable','automatic_actuation':False}}
        guard()
        if verifier is not None and verifier(stage)!=binding:
            raise ValueError('staged native preparation runtime changed')
        guard();return result


def main(argv=None):
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path)
    parser.add_argument('--libraries',required=True,type=Path)
    parser.add_argument('--stage',type=Path);parser.add_argument('--deployment-sha256')
    args=parser.parse_args(argv)
    try:
        selection={} if args.deployment_sha256 is None else dict(deployment_sha256=args.deployment_sha256)
        result=run(args.config,args.libraries,stage=args.stage,**selection)
    except BlockingIOError as error:
        from household_forecast_score import serving_failure
        print(json.dumps(dict(status='busy',fit_executed=False,automatic_actuation=False,**serving_failure(error,phase='geometry_preparation'))));return 75
    except Exception as error:
        from household_forecast_score import serving_failure
        print(json.dumps(dict(status='geometry_withheld',fit_executed=False,automatic_actuation=False,**serving_failure(error,phase='geometry_preparation'))));return 1
    print(json.dumps(result));return 0 if result.get('status')=='prepared' else 1


if __name__=='__main__':raise SystemExit(main())
