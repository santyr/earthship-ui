#!/usr/bin/env python3
"""Read-only terrain daylight estimate from retained native five-minute geometry.

No acquisition, astronomy approximation, measured-light qualification or control
transport is provided. Each endpoint describes its preceding five-minute bin.
"""
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import json
import os
import stat
import sys
import subprocess
import time as timing

from astro_geometry_series import replay_series, SERIES_FIELDS
from household.codec import canonical, identity, loads
from household_solar_horizon import prepare_horizon_source, horizon_configuration, horizon_height

ROOT = Path(__file__).resolve().parents[2]
ZONE = 'America/Denver'
MAX_BYTES = 524288
MAX_FILES = 8192
RESOLUTION = 300
CALENDAR_SCHEMA = 'earthship-native-calendar-geometry/v1'
CALENDAR_SOURCES = ('openhab/scripts/household_native_geometry_prepare.py',
                    'openhab/scripts/site_daylight.py')
CALENDAR_FIELDS = {'schema','day','artifact_sha256','runtime_sha256','producer_sources',
    'geometry','geometry_sha256','geometry_bytes_sha256','prepared_at','custody_kind','preparation_sha256'}


def calendar_name(day, *, artifact_sha256, runtime_sha256, producer_sources):
    """One deterministic owner namespace, independent of PV model inference."""
    import re
    from datetime import date
    if date.fromisoformat(day).isoformat()!=day:
        raise ValueError('canonical local calendar date required')
    if (not isinstance(producer_sources,dict) or set(producer_sources)!=set(CALENDAR_SOURCES) or
        any(not isinstance(v,str) or not re.fullmatch('[0-9a-f]{64}',v)
            for v in (artifact_sha256,runtime_sha256,*producer_sources.values()))):
        raise ValueError('original model and calendar producer pins required')
    pin=identity(dict(artifact_sha256=artifact_sha256,runtime_sha256=runtime_sha256,
        producer_sources=producer_sources))
    return day+'-'+pin+'.native-calendar-geometry-v1.json'


def calendar_points(day, *, timezone_name=ZONE):
    """Exact preceding-bin endpoints, including 23- and 25-hour local days."""
    from datetime import date
    zone=ZoneInfo(timezone_name);date_=date.fromisoformat(day)
    a=datetime.combine(date_,time(),zone).astimezone(timezone.utc)
    z=datetime.combine(date_+timedelta(days=1),time(),zone).astimezone(timezone.utc)
    return [a+timedelta(seconds=RESOLUTION*i) for i in range(1,int((z-a).total_seconds())//RESOLUTION+1)]


def validate_calendar(value, *, day, artifact_sha256, runtime_sha256, producer_sources, now,
                      expected_native_runtime=None, expected_site=None):
    """Pure original replay; this must never invoke a native calculator."""
    from hashlib import sha256
    calendar_name(day,artifact_sha256=artifact_sha256,runtime_sha256=runtime_sha256,producer_sources=producer_sources)
    if (not isinstance(value,dict) or set(value)!=CALENDAR_FIELDS or value['schema']!=CALENDAR_SCHEMA or
        value['day']!=day or value['artifact_sha256']!=artifact_sha256 or value['runtime_sha256']!=runtime_sha256 or
        value['producer_sources']!=producer_sources or value['custody_kind'] not in ('adopted_original','native_prepared') or
        value['preparation_sha256']!=identity({k:v for k,v in value.items() if k!='preparation_sha256'})):
        raise ValueError('original native calendar preparation binding differs')
    packet=value['geometry'];raw=canonical(packet)
    if len(canonical(value))>MAX_BYTES or value['geometry_bytes_sha256']!=sha256(raw).hexdigest():
        raise ValueError('original bounded native calendar bytes required')
    series=replay_series(raw,request=packet['request'],expected_series_sha256=value['geometry_sha256'],
        expected_native_runtime=packet['native_runtime'] if expected_native_runtime is None else expected_native_runtime)
    descriptor=series.descriptor()
    if (descriptor['timezone']!=ZONE or packet['request']['instants']!=[v.isoformat() for v in calendar_points(day)] or
        expected_site is not None and descriptor['site']!=expected_site or
        not datetime.fromisoformat(descriptor['available_at'])<=datetime.fromisoformat(value['prepared_at'])<=_utc(now)):
        raise ValueError('complete original available native calendar required')
    return series


def _read_selected_calendar(days, now, *, selection_reader=None, expected_site=None, expected_native_runtime=None, project=None):
    """Resolve actual selected configuration without model verification/inference.

    Only fixed service selection and its pinned deployment/cycle/configuration
    bytes determine the native cache directory. No cache fallback or acquisition.
    """
    import subprocess,re
    from hashlib import sha256
    now=_utc(now);deadline=timing.monotonic()+8
    today=now.astimezone(ZoneInfo(ZONE)).date()
    supported={(today+timedelta(days=i)).isoformat() for i in range(10)}
    if (not isinstance(days,list) or not 1<=len(days)<=10 or any(not isinstance(day,str) or day not in supported for day in days) or days!=sorted(set(days))):
        raise ValueError('bounded ordered current native calendar dates required')
    def guard():
        if timing.monotonic()>=deadline:raise TimeoutError('selected daylight replay deadline exceeded')
    def actual_selection():
        raw=subprocess.check_output(['/usr/bin/systemctl','--user','show',
            'thermal-provisional-forecast.service','-p','ExecStart','--value'],text=True,timeout=2)
        matches=re.findall(r'--stage ([^\s;]+) --deployment-sha256 ([0-9a-f]{64})(?=\s|;)',raw)
        if len(matches)!=1:raise ValueError('one selected native geometry owner required')
        return matches[0]
    selection_reader=selection_reader or actual_selection
    selected=selection_reader();stage,pin=selected
    if not isinstance(pin,str) or not re.fullmatch('[0-9a-f]{64}',pin):raise ValueError('original deployment pin required')
    opened=[];originals=[]
    def read(path,maximum,private=True):
        path=Path(path);fd=_directory(path.parent,private=private);opened.append((path.parent,fd,_signature(os.fstat(fd))))
        raw,signature=_read(fd,path.name,private=private,maximum=maximum,guard=guard)
        originals.append((fd,path.name,signature));return raw
    try:
        deployment_raw=read(Path(stage)/'deployment.json',262144)
        if sha256(deployment_raw).hexdigest()!=pin:raise ValueError('selected geometry deployment differs')
        deployment=loads(deployment_raw)
        if (deployment.get('schema')!='earthship-household-cycle-deployment/v3' or
            deployment.get('stage')!=str(Path(stage)) or deployment.get('automatic_actuation') is not False):
            raise ValueError('selected observational native stage required')
        cycle_raw=read(Path(stage)/'cycle.json',262144)
        if sha256(cycle_raw).hexdigest()!=deployment['cycle_sha256']:raise ValueError('selected geometry cycle differs')
        cycle=loads(cycle_raw)
        if cycle.get('schema') not in ('earthship-household-cycle-config/v1','earthship-household-cycle-config/v2','earthship-household-cycle-config/v3'):raise ValueError('selected native cycle required')
        config_raw=read(cycle['forecast_config'],8192)
        if sha256(config_raw).hexdigest()!=deployment['original_bindings'].get(cycle['forecast_config']):raise ValueError('selected geometry configuration differs')
        config=loads(config_raw)
        if any(config[k]!=deployment[k] for k in ('artifact_sha256','runtime_sha256')):
            raise ValueError('selected calendar model differs')
        producer={name:deployment['source_manifest'][name] for name in CALENDAR_SOURCES}
        series=[];references=[]
        for day in days:
            name=calendar_name(day,artifact_sha256=config['artifact_sha256'],runtime_sha256=config['runtime_sha256'],producer_sources=producer)
            path=Path(config['geometry_directory'])/name;raw=read(path,MAX_BYTES);value=loads(raw)
            item=validate_calendar(value,day=day,artifact_sha256=config['artifact_sha256'],runtime_sha256=config['runtime_sha256'],
                producer_sources=producer,now=now,expected_site=expected_site,expected_native_runtime=expected_native_runtime)
            series.append(item)
            references.append(dict(day=day,path=str(path),original_file_sha256=sha256(raw).hexdigest(),
                preparation_sha256=value['preparation_sha256'],geometry_sha256=value['geometry_sha256'],
                geometry_bytes_sha256=value['geometry_bytes_sha256'],requested_at=value['geometry']['request']['requested_at'],
                available_at=item.descriptor()['available_at'],prepared_at=value['prepared_at']))
        body=dict(schema='earthship-selected-native-calendar-input/v1',requested_at=now.isoformat(),
            selection=dict(stage=str(stage),deployment_sha256=pin),cycle_sha256=deployment['cycle_sha256'],
            config_path=cycle['forecast_config'],config_sha256=sha256(config_raw).hexdigest(),
            artifact_sha256=config['artifact_sha256'],runtime_sha256=config['runtime_sha256'],
            producer_sources=producer,packets=references,automatic_actuation=False)
        window=dict(series=tuple(series),source={**body,'source_id':identity(body)})
        report=window if project is None else project(window,read)
        guard()
        for fd,name,signature in originals:_unchanged(fd,name,signature)
        for parent,fd,signature in opened:
            if _signature(os.stat(parent,follow_symlinks=False))!=signature or _signature(os.fstat(fd))!=signature:
                raise ValueError('selected calendar input directory changed')
        if selection_reader()!=selected:raise ValueError('selected native geometry owner changed')
        guard();return report
    finally:
        for _,fd,_ in opened:os.close(fd)


def read_selected_calendar_window(days, now, *, selection_reader=None, expected_site=None, expected_native_runtime=None):
    """Freeze up to ten original calendar packets; no acquisition or fallback.

    requested_at is the selection cutoff, not renewed packet availability.
    The consuming acquisition owner records actual receipt time independently.
    """
    return _read_selected_calendar(days,now,selection_reader=selection_reader,
        expected_site=expected_site,expected_native_runtime=expected_native_runtime)


def read_selected_day(horizon_path, now, *, selection_reader=None):
    """Project one day while rechecking the same selection and all input bytes."""
    day=_utc(now).astimezone(ZoneInfo(ZONE)).date().isoformat()
    def project(window,read):
        return project_day(canonical(window['series'][0].to_dict()),read(horizon_path,16384,False),now)
    return _read_selected_calendar([day],now,selection_reader=selection_reader,project=project)


def _utc(now):
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError('aware current clock required')
    return now.astimezone(timezone.utc)


def project_day(raw: bytes, horizon_raw: bytes, now: datetime) -> dict:
    """Replay original pins and project only a complete current Denver day."""
    now = _utc(now)
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('bounded original geometry required')
    value = loads(raw)
    if set(value) != SERIES_FIELDS:
        raise ValueError('closed original geometry series required')
    series = replay_series(raw, request=value['request'],
        expected_series_sha256=value['series_sha256'], expected_native_runtime=value['native_runtime'])
    descriptor = series.descriptor()
    if descriptor['timezone'] != ZONE or datetime.fromisoformat(descriptor['available_at']) > now:
        raise ValueError('available local native geometry required')
    if not isinstance(horizon_raw, bytes) or not 0 < len(horizon_raw) <= 16384:
        raise ValueError('original horizon bytes required')
    body = loads(horizon_raw)
    if not isinstance(body.get('recorded_at'), str):
        raise ValueError('original horizon availability required')
    horizon_source = prepare_horizon_source(horizon_raw,
        available_at=datetime.fromisoformat(body['recorded_at']))
    horizon, reason = horizon_configuration(horizon_source, origin=now,
        site=descriptor['site'], timezone_name=ZONE)
    if reason is not None or horizon is None:
        raise ValueError('matching original terrain horizon required')
    day = now.astimezone(ZoneInfo(ZONE)).date()
    start = datetime.combine(day, time(), ZoneInfo(ZONE)).astimezone(timezone.utc)
    end = datetime.combine(day + timedelta(days=1), time(), ZoneInfo(ZONE)).astimezone(timezone.utc)
    seconds = int((end-start).total_seconds())
    expected = [(start+timedelta(seconds=i)).isoformat() for i in range(RESOLUTION, seconds+1, RESOLUTION)]
    rows = [row for cache in series.to_dict()['caches'] for row in cache['positions']
            if start < datetime.fromisoformat(row['at']) <= end]
    if [row['at'] for row in rows] != expected:
        raise ValueError('complete exact local-day endpoint coverage required')
    visible = [row for row in rows if row['elevation_degrees'] > max(0,
        horizon_height(horizon['profile'], row['azimuth_degrees']))]
    result = dict(schema='earthship-terrain-daylight/v1',
        method='native-five-minute-terrain-endpoint-mask/v1', day=day.isoformat(), timezone=ZONE,
        calculatedAt=now.isoformat(), dayStartAt=start.isoformat(), validUntil=end.isoformat(),
        geometryAvailableAt=descriptor['available_at'], geometrySha256=series.sha256,
        horizonSha256=horizon_source['sha256'], sourceRuntimeSha256=identity(descriptor['native_runtime']),
        daySeconds=seconds, terrainSunlightSeconds=RESOLUTION*len(visible),
        unobstructedSunlightSeconds=RESOLUTION*sum(row['elevation_degrees'] > 0 for row in rows),
        firstSunAt=(datetime.fromisoformat(visible[0]['at'])-timedelta(seconds=RESOLUTION)).isoformat() if visible else None,
        lastSunAt=visible[-1]['at'] if visible else None, resolutionSeconds=RESOLUTION,
        confidence='unvalidated_map_estimate', physical_calibration_qualified=False, automatic_actuation=False)
    if len(canonical(result)) > 16384:
        raise ValueError('bounded public daylight required')
    return result


def _signature(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
        info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _directory(path, *, private):
    """Open every absolute path component without following symbolic links."""
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('absolute original input path required')
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in path.parts[1:]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        info = os.fstat(fd)
        if private and (info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700):
            raise ValueError('owned private geometry directory required')
        return fd
    except BaseException:
        os.close(fd)
        raise


def _unchanged(parent, name, signature):
    if _signature(os.stat(name, dir_fd=parent, follow_symlinks=False)) != signature:
        raise ValueError('original input changed')


def _read(parent, name, *, private, maximum, guard):
    guard()
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
    try:
        before = os.fstat(fd)
        owners = (os.getuid(),) if private else (0, os.getuid())
        modes = (0o600,) if private else (0o600, 0o644)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid not in owners or
                before.st_nlink != 1 or stat.S_IMODE(before.st_mode) not in modes or
                not 0 < before.st_size <= maximum):
            raise ValueError('bounded owned original input required')
        parts = bytearray()
        while True:
            guard()
            part = os.read(fd, min(65536, maximum+1-len(parts)))
            if not part:
                break
            parts.extend(part)
            if len(parts) > maximum:
                raise ValueError('original input exceeds bound')
        signature = _signature(before)
        if _signature(os.fstat(fd)) != signature:
            raise ValueError('original input changed while reading')
        _unchanged(parent, name, signature)
        return bytes(parts), signature
    finally:
        os.close(fd)


def read_day(geometry_root, horizon_path, now):
    """Choose the newest qualified cached series within fixed scan/time bounds."""
    now = _utc(now)
    deadline = timing.monotonic()+8
    def guard():
        if timing.monotonic() >= deadline:
            raise TimeoutError('daylight replay deadline exceeded')
    day = now.astimezone(ZoneInfo(ZONE)).date()
    start = datetime.combine(day, time(), ZoneInfo(ZONE)).astimezone(timezone.utc)
    end = datetime.combine(day+timedelta(days=1), time(), ZoneInfo(ZONE)).astimezone(timezone.utc)
    first_endpoint = (start+timedelta(seconds=RESOLUTION)).isoformat()
    last_endpoint = end.isoformat()
    root = Path(geometry_root)
    horizon_path = Path(horizon_path)
    root_fd = _directory(root, private=True)
    horizon_fd = None
    try:
        root_info = os.fstat(root_fd)
        horizon_fd = _directory(horizon_path.parent, private=False)
        horizon_raw, horizon_signature = _read(horizon_fd, horizon_path.name,
            private=False, maximum=16384, guard=guard)
        names = []
        with os.scandir(root_fd) as entries:
            for index, entry in enumerate(entries):
                guard()
                if index >= MAX_FILES:
                    raise ValueError('bounded geometry directory required')
                if entry.name.endswith('.geometry.json'):
                    names.append(entry.name)
                    if len(names) > MAX_FILES:
                        raise ValueError('bounded geometry cache required')
        selected = None
        for name in sorted(names):
            try:
                # Trust is established per selected original. An unrelated
                # unsafe entry is refused, never read through or admitted; it
                # cannot invalidate an independently verified current series.
                raw, signature = _read(root_fd, name, private=True, maximum=MAX_BYTES, guard=guard)
                original = loads(raw)
                request = original.get('request')
                if not isinstance(request, dict):
                    continue
                instants = request.get('instants')
                # This is rejection-only filtering, never geometry validation.
                # Any candidate still replays every original request/cache/hash.
                if (request.get('timezone') != ZONE or not isinstance(instants, list) or
                        first_endpoint not in instants or last_endpoint not in instants):
                    continue
                report = project_day(raw, horizon_raw, now)
            except TimeoutError:
                raise
            except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError, UnicodeError):
                continue
            guard()
            key = (original['request']['requested_at'], report['geometryAvailableAt'], report['geometrySha256'])
            if selected is None or key > selected[0]:
                selected = (key, report, name, signature)
        if selected is None:
            raise ValueError('qualified current-day cached geometry unavailable')
        guard()
        _unchanged(root_fd, selected[2], selected[3])
        _unchanged(horizon_fd, horizon_path.name, horizon_signature)
        current_root = os.stat(root, follow_symlinks=False)
        if (_signature(current_root) != _signature(root_info) or
                _signature(os.fstat(root_fd)) != _signature(root_info)):
            raise ValueError('geometry directory changed')
        return selected[1]
    finally:
        os.close(root_fd)
        if horizon_fd is not None:
            os.close(horizon_fd)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # Argument diagnostics must not reflect private paths or coordinates.
        raise ValueError('invalid daylight worker arguments')


def main(argv=None, *, clock=lambda: datetime.now(timezone.utc)):
    parser = _Parser(description='Read retained terrain daylight estimate')
    parser.add_argument('--geometry-root', type=Path)
    parser.add_argument('--native-owner',action='store_true')
    parser.add_argument('--horizon', type=Path, default=ROOT/'openhab/household-solar-horizon.json')
    try:
        args = parser.parse_args(argv)
        if args.native_owner and args.geometry_root is not None:raise ValueError('one geometry owner required')
        report = read_selected_day(args.horizon,clock()) if args.native_owner else read_day(
            args.geometry_root or Path.home()/'.local/state/earthship-weather/daily-pv/geometry', args.horizon, clock())
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError, subprocess.SubprocessError):
        print('{"status":"unavailable"}')
        print('Terrain daylight unavailable.', file=sys.stderr)
        return 1
    print(canonical(report).decode())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
