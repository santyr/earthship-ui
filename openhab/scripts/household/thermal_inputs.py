"""Preissue custody of existing native thermal inputs, without model execution.

This capsule grants no serving/publication authority. The common coordinator
must recheck the genuine original ServingModel before consuming its contents.
"""
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from math import isfinite
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from household_observation import _private_file

from . import frozen_thermal
from .frozen_thermal import (
    SCHEMA, MAX_BYTES, INPUT_FIELDS, FrozenThermalInputs,
    source_paths, replay_geometry,
)


def shared_temperature_points(source, *, guard):
    """Project measured point packets from one complete original shared query.

    Keep raw snapshots and the last carry row, including NULL/invalid barriers.
    The existing codecs own both selections; equality is required, not assumed.
    No model mass initialization or new database query participates here.
    """
    import weather_temperature_source_segments as codec
    from weather_temperature_segmented_binding import _SegmentedGuard,replay_shared_temperature_source
    from weather_temperature_sources import build_temperature_source,replay_temperature_source
    from weather_temperature_evidence import TemperaturePolicy
    # Use the original segmented adapter's bounded cadence: every codec point
    # still checks local expiry, while full source/lock checks keep their
    # original 64-call / 5-ms maximum interval. A None-returning guard remains
    # unbatched. Running the full outer collector guard for every JSON scalar
    # can otherwise exhaust the unchanged physical collection lease.
    checked=_SegmentedGuard(guard)
    grid=replay_shared_temperature_source(source,guard=checked)
    manifest=codec._parse_manifest(source.manifest_bytes)
    context=manifest['context'];target=clock(context['targets'][-1])
    if clock(context['assessed_at'])!=target:
        raise ValueError('current shared query must end at its assessment cutoff')
    start=target-timedelta(seconds=120);rows=[];carry=None
    # The complete replay above validates every segment. For the measured
    # point, only the last segment starting before the 120-second window and
    # its successors can contain the final carry row or an in-window row.
    # Keep that whole segment so NULL/invalid carry barriers remain literal.
    segments=manifest['segments']
    first=max((i for i,d in enumerate(segments) if clock(d['first_stored_at'])<start),default=0)
    for index in range(first,len(segments)):
        descriptor=segments[index]
        checked()
        if source._files:
            stored,_=codec._read_checked(source._files[index+1],codec.MAX_STORED_SEGMENT_BYTES,
                checked,source._fingerprints[index+1])
        else:stored=source._chunks[index]
        for row,_ in codec._decode_segment(stored,descriptor,manifest['context_sha256'],checked):
            at=clock(row[0])
            if at<start:carry=(at,row[1])
            else:rows.append((at,row[1]))
    if carry is not None:rows.insert(0,carry)
    packets={}
    for role,binding in context['contexts'].items():
        checked()
        packet=build_temperature_source(rows=rows,targets=[target],assessed_at=target,
            stream=binding['stream'],policy=TemperaturePolicy(**binding['policy']),
            sensor_epoch=binding['sensor_epoch'])
        if canonical(replay_temperature_source(packet))!=canonical([grid[role][-1]]):
            raise ValueError('measured point differs from original shared history')
        packets[role]=packet
    checked.finish()
    codec._verify_files(source._files,source._fingerprints,checked.local)
    return packets


@dataclass(frozen=True,init=False)
class CollectionLease:
    """One original collection deadline, including its explicit source guard.

    A native backend can recognize that this lease already calls the very same
    guard as its ReadBudget. This avoids running that guard twice in one budget
    checkpoint, without caching a selection, resource value or source result.
    """
    guard:object
    remaining:object
    allowance:float
    started:float
    clock:object

    def __init__(self,remaining,guard):
        import time
        from household_cycle_deadline import MAX_OBSERVATION_SECONDS
        started=time.monotonic();allowance=remaining()
        if (not callable(guard) or type(allowance) not in (int,float) or
                not isfinite(allowance) or not 0<allowance<=MAX_OBSERVATION_SECONDS):
            raise ValueError('original common source collection lease required')
        for key,value in dict(guard=guard,remaining=remaining,allowance=allowance,
                              started=started,clock=time.monotonic).items():
            object.__setattr__(self,key,value)

    def __call__(self):
        from household_cycle_deadline import MAX_OBSERVATION_SECONDS
        self.guard();value=self.remaining()
        if type(value) not in (int,float) or not isfinite(value) or not 0<value<=MAX_OBSERVATION_SECONDS:
            raise ValueError('original common source collection lease unavailable')
        value=min(value,self.allowance-(self.clock()-self.started))
        if not 0<value<=MAX_OBSERVATION_SECONDS:raise ValueError('common source collection deadline elapsed')
        return value


class SharedThermalCollection:
    """One raw native collection, reusable by the common physical collector.

    The original backend retains its request budget and source checks. Its
    deadline is only tightened to the caller's nonrenewable collection lease.
    A started failure is terminal for this instance; a later role cannot retry.
    """
    def __init__(self,backend,*,issue,collect_native=None):
        from openhab_runtime_io import ReadBudget
        from weather_temperature_reader import _utc
        if (not isinstance(getattr(backend,'budget',None),ReadBudget) or
                getattr(backend,'source_profile',None)!='segmented-v1'):
            raise ValueError('original segmented native backend and budget required')
        if collect_native is not None and not callable(collect_native):
            raise ValueError('explicit original collection function required')
        self._collect_native=collect_native
        self.backend=backend;self.issue=_utc(issue);self._started=False
        self._content=None;self._packets=None;self._cutoff=None

    def __call__(self,*,stream,policy,sensor_epoch,targets,assessed_at,remaining_timeout):
        import math
        from dataclasses import asdict
        from thermal_model.temperature_history import STREAMS
        from weather_temperature_reader import _utc
        from weather_temperature_segmented_binding import read_shared_temperature_source
        cutoff=_utc(assessed_at)
        role=next((role for role,identity in STREAMS.items() if identity[0]==stream),None)
        if (role is None or list(map(_utc,targets))!=[cutoff] or
                not timedelta(0)<self.issue-cutoff<=timedelta(seconds=60)):
            raise ValueError('one current point at the actual preissue cutoff required')
        def check():
            value=remaining_timeout()
            if type(value) not in (int,float) or not math.isfinite(value) or not 0<value<=15:
                raise ValueError('original physical collection deadline unavailable')
            return value
        check()
        if not self._started:
            self._started=True;self._cutoff=cutoff
            budget=self.backend.budget
            budget.deadline=min(budget.deadline,budget.clock()+check())
            # Preserve the original source/lock guard as well as the shorter
            # lease, including checks inside shared query replay and SQL reads.
            original_guard=budget.guard
            def held():
                # Only our immutable lease can prove guard coverage. Arbitrary
                # callbacks and leases with another guard retain both checks.
                covered=type(remaining_timeout) is CollectionLease and remaining_timeout.guard is original_guard
                if original_guard is not None and not covered:original_guard()
                check()
            budget.guard=held
            collect=self.backend.collect if self._collect_native is None else self._collect_native
            inputs=collect(issue=self.issue,known_at=cutoff)
            self.backend.verify_unchanged();check()
            paths=inputs.get('native_source_paths',{})
            if set(paths)!=set(STREAMS) or len(set(paths.values()))!=1:
                raise ValueError('one complete shared native source required')
            path=Path(next(iter(paths.values())))
            source=read_shared_temperature_source(path.parent,path,guard=budget.remaining)
            packets=shared_temperature_points(source,guard=budget.remaining)
            if any(clock(packet['assessed_at'])!=cutoff for packet in packets.values()):
                raise ValueError('shared source assessment differs from physical cutoff')
            content=canonical(inputs)
            self.backend.verify_unchanged();check()
            self._packets=packets;self._content=content;self._source=source
        if cutoff!=self._cutoff or self._packets is None:
            raise ValueError('shared native collection failed or cutoff changed')
        packet=self._packets[role]
        if packet['stream']!=stream or packet['policy']!=asdict(policy) or packet['sensor_epoch']!=sensor_epoch:
            raise ValueError('original shared native policy or epoch differs')
        self.backend.verify_unchanged();check()
        return loads(canonical(packet))

    def inputs(self):
        if self._content is None:raise ValueError('shared native collection not complete')
        self.backend.verify_unchanged()
        return loads(self._content)

    def detach(self,*,guard):
        """Finish acquisition; later custody reads never renew its old budget."""
        if self._content is None:raise ValueError('shared native collection not complete')
        self.backend.verify_unchanged();guard()
        bindings=tuple((str(self.backend.settings[name]),digest) for name,digest in sorted(self.backend.hashes.items()))
        value=object.__new__(RetainedThermalCollection)
        for key,item in dict(content=self._content,packets=canonical(self._packets),source=self._source,bindings=bindings).items():
            object.__setattr__(value,key,item)
        value.__post_init__()
        value.verify(guard=guard)
        return value


@dataclass(frozen=True,init=False)
class RetainedThermalCollection:
    """Completed raw acquisition, with fresh source custody under later leases.

    This is not model admission. The earlier backend/SQL deadline stays expired;
    later readers only validate retained originals and return detached packets.
    Original policy/epoch, byte custody, receipt expiry and model gates remain.
    """
    content:bytes
    packets:bytes
    source:object
    bindings:tuple

    def __init__(self,*args,**kwargs):raise TypeError('only a completed original acquisition can detach native inputs')

    def __post_init__(self):
        from weather_temperature_source_segments import SharedTemperatureSource
        if (type(self.content) is not bytes or type(self.packets) is not bytes or
                not isinstance(self.source,SharedTemperatureSource) or not self.source._files or
                type(self.bindings) is not tuple or len(self.bindings)!=5):
            raise ValueError('complete immutable retained native acquisition required')
        values=loads(self.packets)
        if set(values)!={'air','mass','outdoor'} or len({packet['assessed_at'] for packet in values.values()})!=1:
            raise ValueError('one original shared native cutoff required')
        if loads(self.content)['native_source_paths']!={role:str(self.source._files[0]) for role in values}:
            raise ValueError('same complete original native query required')
        for path,digest in self.bindings:
            if not Path(path).is_absolute() or not DIGEST.fullmatch(digest):raise ValueError('original native configuration binding required')

    @property
    def cutoff(self):return clock(loads(self.packets)['air']['assessed_at'])

    def verify(self,*,guard):
        from native_thermal_forecast import _segmented_helpers
        from weather_temperature_source_segments import _verify_files,_read_checked,_fingerprint
        guard();paths=[];fingerprints=[]
        for path,digest in self.bindings:
            guard()
            path=Path(path);raw,fingerprint=_read_checked(path,16384,None)
            if sha256(raw).hexdigest()!=digest:
                raise ValueError('retained native source configuration changed')
            paths.append(path);fingerprints.append(fingerprint)
        guard();_segmented_helpers()
        # No callback after the terminal custody pass.
        _verify_files(self.source._files,self.source._fingerprints,None)
        if any(_fingerprint(path)!=fingerprint for path,fingerprint in zip(paths,fingerprints)):
            raise ValueError('retained native configuration changed after read')

    def inputs(self,*,guard):
        self.verify(guard=guard);return loads(self.content)

    def __call__(self,*,stream,policy,sensor_epoch,targets,assessed_at,remaining_timeout):
        from dataclasses import asdict
        from weather_temperature_reader import _utc
        values=loads(self.packets)
        packet=next((packet for packet in values.values() if packet['stream']==stream),None)
        if (packet is None or list(map(_utc,targets))!=[self.cutoff] or _utc(assessed_at)!=self.cutoff or
                packet['sensor_epoch']!=sensor_epoch or packet['policy']!=asdict(policy)):
            raise ValueError('retained original native request differs')
        def check():
            value=remaining_timeout()
            if type(value) not in (int,float) or not 0<value<=15:
                raise ValueError('later physical source lease unavailable')
        self.verify(guard=check)
        return packet


def freeze_thermal_inputs(*,model,inputs,geometry,issue,inputs_available_by,input_snapshot_id,source_receipt_sha256,
                          source_profile,monitoring_report=None,weather_conditioning=None,clock_now,guard):
    """Capture original data and real model admission only; no numerical kernel."""
    from native_model_serving_receipt import _require_model
    from astro_geometry_series import NativeGeometrySeries
    _require_model(model)
    if type(geometry) is not NativeGeometrySeries:raise ValueError('original prepared native geometry required')
    issue,available=map(clock,(issue.isoformat(),inputs_available_by.isoformat()))
    # Freeze caller values before any callback can mutate them.
    original=loads(canonical(dict(inputs=inputs,geometry=geometry.to_dict(),monitoring_report=monitoring_report,weather_conditioning=weather_conditioning)))
    remaining=None
    def check():
        nonlocal remaining
        remaining=guard();now=clock(clock_now().isoformat())
        if type(remaining) in (int,float) and (not isfinite(remaining) or remaining<=0):
            raise ValueError('original thermal source budget unavailable')
        if not available<=now<=issue:raise ValueError('original thermal capture opportunity elapsed or future')
        return now
    def check_budget():
        now=check()
        if type(remaining) in (int,float):return min(remaining,(issue-now).total_seconds())
    model.verify_bindings(assessed_at=check(),guard=check_budget)
    def check_conditioning():
        if original['weather_conditioning'] is not None:
            from thermal_weather_source import verify_bindings
            verify_bindings(original['weather_conditioning'],guard=check_budget)
    check_conditioning()
    data=original['inputs'];sources={}
    if not isinstance(data,dict) or set(data)!=INPUT_FIELDS:raise ValueError('original thermal input fields required')
    paths=source_paths(dict(inputs=data));buffers=[]
    def observe(files):
        for path in files:
            check();path=str(path)
            if path in sources:continue
            signature=frozen_thermal.source_signature(path);raw=_private_file(Path(path),MAX_BYTES)[0]
            if frozen_thermal.source_signature(path)!=signature:raise ValueError('native thermal query changed during capture')
            sources[path]=dict(bytes_sha256=sha256(raw).hexdigest(),signature=signature)
            buffers.append((path,raw))
    if source_profile=='segmented-v1':
        from weather_temperature_segmented_binding import build_segmented_native_origin_binding
        build_segmented_native_origin_binding(data['origin_temperatures'],source_paths=paths,
            issue_at=issue,check_budget=check_budget,observe_files=observe)
    elif source_profile=='compressed-v2':
        from thermal_model.installed_shade_raw_score_sources import build_compressed_native_origin_binding
        observe(tuple(Path(p) for p in set(paths.values())))
        build_compressed_native_origin_binding(data['origin_temperatures'],source_paths=paths,issue_at=issue,check_budget=check_budget)
    else:raise ValueError('explicit supported original thermal query profile required')
    captured=check()
    value=dict(schema=SCHEMA,issue=issue.isoformat(),inputs_available_by=available.isoformat(),captured_at=captured.isoformat(),
        input_snapshot_id=input_snapshot_id,source_receipt_sha256=source_receipt_sha256,
        selected_model=loads(model._selection._encoded),model_original=loads(model._encoded),
        source_profile=source_profile,native_sources=sources,automatic_actuation=False,**original)
    value['inputs_id']=identity(value);frozen=FrozenThermalInputs(canonical(value),tuple(buffers))
    frozen.verify_dependencies(model,assessed_at=check(),guard=check_budget);check()
    return frozen


LEGACY_LOCAL=('household/thermal_inputs.py','household/codec.py','household/forecast_graph.py',
    'household/source_handoff.py','household/source_handoff_worker.py','household/state_cycle.py',
    'household/forecast_originals.py','household/weather_originals.py','household/state_publication.py',
    'native_model_serving_receipt.py','native_thermal_forecast.py')
LEGACY_COMMON=LEGACY_LOCAL+('household/common_thermal_weather.py','household/phased_weather.py','household/cycle_weather.py')


# Read-only wire compatibility. Exact thermal_inputs.py digests from the
# revisions that emitted the old source set. True supports common weather
# as well as a standalone preparation. An interrupted current source set
# cannot be mistaken for that historical contract. No loader uses this map
# for execution, promotion, reissue or model acceptance.
ARCHIVE_THERMAL_READERS = {
    'f40c8da760c5579676ec8ece180ce17c2ffb90776270a0bbca32b76c8a5839dd': True,  # 54cbae4f
    '41421afd9492e6cc9e36a0e414d2260b40416e1568a21afc10ea1a2700f90add': True,  # 1a473e64
    '414f590fb4c9605577e66300d087434a4692143edfbfaf4871f1dd8ae4b73872': True,  # dfa7e66d
    '3e399645aee50bb13ea0dcb01b2b4d66389425af13076d0034cd176726d81099': True,  # f5d62c7d
    '1ff9f0847daf49f60864fc0f58cacb0d3af2359326476f8cb7e16322bf69bf4c': True,  # f5dd3d13
    'df0a556d31c66bb5e439060a7e224be5d89fb3e30eb7cf5d4151810f8c68df86': True,  # 1b942f07
    'f0b0c64b71344c341ba6772065b6e11d2144c9a5baf444148ea606ac73738cdc': False,  # df652156
    '7097a2c94a5dc66de7a630081d98133232ffa818154d2a0b55194f8115749534': False,  # 4d2d7f88
    '39907f926eacf0fff8621d0251bec8a35abce487a34ab669bb8dbdbff1175270': False,  # 18e6121e
    'b6e08aabcda22766957ec5912efae47e5ef065af3ac12bce61cdd48c1fa108e1': False,  # cfce2a71
    '2a750af8fe618d19ffe04161af1db99dac8137b115b624deb95c8b184654bade': False,  # 4626891f
    'bbddf039333e164dfb79c8c1f3af17aaa7cc6af7b457f60b342dc4b413df42fe': False,  # 3aba3be5
    'f5aa335042ee9fc01180f18a8c0c1665d6fad4150e1979a9300e7fa7d5ea160c': False,  # dd90dd80
    'ca704c140cee02bb361bc4baec601609625675dc785ff1e0ccf0c371678d2266': False,  # 6f1ec35a
}

_SPLIT_SOURCES = (
    'household/frozen_thermal.py', 'household/state_pointer.py', 'household/state_confirmation.py',
    'household/state_confirmation_writer.py', 'household/state_outcome_checkpoint.py',
    'household/state_outcome_store.py',
)
THERMAL_EXECUTION_SOURCES = LEGACY_LOCAL + _SPLIT_SOURCES
COMMON_THERMAL_EXECUTION_SOURCES = LEGACY_COMMON + _SPLIT_SOURCES + (
    'household/frozen_weather.py', 'household/weather_selection.py',
)


def _matches_execution_shape(runtime, common):
    if not isinstance(runtime, dict) or not all(isinstance(pin,str) and DIGEST.fullmatch(pin)
                                                for pin in runtime.values()):
        return False
    emitter = runtime.get('openhab/scripts/household/thermal_inputs.py')
    if emitter in ARCHIVE_THERMAL_READERS:
        if common and not ARCHIVE_THERMAL_READERS[emitter]:
            return False
        names = LEGACY_COMMON if common else LEGACY_LOCAL
    else:
        names = COMMON_THERMAL_EXECUTION_SOURCES if common else THERMAL_EXECUTION_SOURCES
    return set(runtime) == {'openhab/scripts/'+name for name in names}


def _execution_signature(path):
    info=path.lstat()
    return (info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_size,info.st_mtime_ns,info.st_ctime_ns)


def _thermal_execution_bindings(*,common_weather=False):
    from weather_source_files import _read
    root=Path(__file__).resolve().parents[1];runtime={};bindings=[]
    for name in (COMMON_THERMAL_EXECUTION_SOURCES if common_weather else THERMAL_EXECUTION_SOURCES):
        path=root/name;before=_execution_signature(path);raw=_read(path,262144,source=True)
        if _execution_signature(path)!=before:raise ValueError('thermal execution source changed during binding')
        runtime['openhab/scripts/'+name]=sha256(raw).hexdigest();bindings.append((path,before))
    return runtime,tuple(bindings)


def thermal_execution_runtime(*,common_weather=False):return _thermal_execution_bindings(common_weather=common_weather)[0]


THERMAL_PREPARATION_SCHEMA='earthship-independent-thermal-preparation/v1'
THERMAL_PREPARATION_SCHEMA_V2='earthship-independent-thermal-preparation/v2'
THERMAL_PREPARATION_SCHEMA_V3='earthship-independent-thermal-preparation/v3'
THERMAL_PREPARATION_SCHEMA_V4='earthship-independent-thermal-preparation/v4'
THERMAL_PREPARATION_FIELDS=set('schema inputs_id input_snapshot_id source_receipt_sha256 execution_runtime capture computed_at automatic_actuation thermal_id'.split())


def validate_thermal_preparation(value,frozen,*,weather=None):
    """Structural/original binding only; operational restore never infers."""
    try:
        if isinstance(value,dict) and value.get('schema') in (THERMAL_PREPARATION_SCHEMA_V2,THERMAL_PREPARATION_SCHEMA_V4):
            bare=thermal_before_handoff(value)
            validate_thermal_preparation(bare,frozen,weather=weather)
            from .weather_originals import validate_thermal_result_handoff
            validate_thermal_result_handoff(value['handoff'],bare)
            if value['handoff']['input_capsule_sha256']!=sha256(frozen.content).hexdigest():
                raise ValueError('same original thermal input capsule required')
            if value['handoff'].get('weather_input_retention') is not None:
                from .weather_originals import validate_input_retention
                validate_input_retention(value['handoff']['weather_input_retention'],weather)
            return value
        return _validate_thermal_preparation(value,frozen,weather=weather)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('malformed original thermal preparation') from error


def _validate_thermal_preparation(value,frozen,*,weather=None):
    import math
    import native_thermal_forecast as native
    from native_thermal_artifact import fit_profile
    from thermal_model.origin_capture import _temperatures
    from thermal_model.installed_shade_origin import _origin_actions
    if (type(frozen) is not FrozenThermalInputs or not isinstance(value,dict) or
            set(value)!=THERMAL_PREPARATION_FIELDS or value['schema'] not in (THERMAL_PREPARATION_SCHEMA,THERMAL_PREPARATION_SCHEMA_V3) or
            value['automatic_actuation'] is not False or value['thermal_id']!=identity({k:v for k,v in value.items() if k!='thermal_id'})):
        raise ValueError('closed original thermal preparation required')
    data=frozen.to_dict();capture=value['capture'];issue=clock(data['issue'])
    common_weather=value['schema']==THERMAL_PREPARATION_SCHEMA_V3
    if common_weather:
        from .common_thermal_weather import CAPTURE_SCHEMA,validate_parent
        validate_parent(capture['weather_parent'],frozen,weather)
    runtime=value['execution_runtime']
    if (not _matches_execution_shape(runtime, common_weather) or
            runtime['openhab/scripts/native_model_serving_receipt.py']!=data['selected_model']['helper']['sha256'] or
            runtime['openhab/scripts/native_thermal_forecast.py']!=data['model_original']['candidate']['runtime']['native_source_manifest']['openhab/scripts/native_thermal_forecast.py']):
        raise ValueError('original thermal execution closure differs')
    if (value['inputs_id']!=data['inputs_id'] or value['input_snapshot_id']!=data['input_snapshot_id'] or
            value['source_receipt_sha256']!=data['source_receipt_sha256'] or not isinstance(capture,dict) or
            set(capture)!=(native.CAPTURE_FIELDS|{'weather_parent'} if common_weather else native.capture_fields(capture)) or len(canonical(capture))>native.MAX_CAPTURE_BYTES or
            capture['capture_sha256']!=native.digest(capture,'capture_sha256') or
            capture['issued_at']!=data['issue'] or capture['inputs_available_at']!=data['inputs_available_by'] or
            not issue<=clock(capture['published_at'])<=clock(value['computed_at'])<=issue+timedelta(seconds=85)):
        raise ValueError('original thermal capture and completion context differ')
    conditioned=data['weather_conditioning'] is not None;segmented=data['source_profile']=='segmented-v1'
    expected_schema=(native.SEGMENTED_CONDITIONED_CAPTURE_SCHEMA if conditioned else native.SEGMENTED_CAPTURE_SCHEMA) if segmented else (native.CONDITIONED_CAPTURE_SCHEMA if conditioned else native.CAPTURE_SCHEMA)
    if common_weather:expected_schema=CAPTURE_SCHEMA
    if (capture['schema']!=expected_schema or capture['candidate']!=data['model_original']['candidate'] or
            capture['inputs']!=data['inputs'] or capture['geometry']!=data['geometry'] or
            capture['geometry_series_sha256']!=data['geometry']['series_sha256'] or
            capture['monitoring_report']!=data['monitoring_report'] or
            (not common_weather and capture.get('weather_conditioning')!=data['weather_conditioning'])):
        raise ValueError('original thermal numerical inputs differ')
    proof=data['inputs']['origin_temperatures']
    from thermal_model.installed_shade_raw_score_sources import ORIGIN_SCHEMA
    binding=dict(schema=ORIGIN_SCHEMA.removesuffix('/v1')+'/v2',origin_temperatures_sha256=sha256(canonical(proof)).hexdigest(),
        issue_at=issue.isoformat(),assessed_at=clock(proof['assessed_at']).isoformat(),query_sources=data['inputs']['native_source_paths'],release_authority=False)
    if segmented:
        from weather_temperature_segmented_binding import SCHEMA as binding_schema
        path=data['inputs']['native_source_paths']['air'];raw=frozen.original_sources()[path];manifest=loads(raw)
        binding.update(schema=binding_schema,source_manifest_sha256=sha256(raw).hexdigest(),context_sha256=manifest['context_sha256'])
    if capture['native_origin_binding']!=binding:raise ValueError('original thermal query binding differs')
    output=capture['output'];candidate=capture['candidate'];profile=fit_profile(candidate['fit'])
    fields=set('schema status generated_at artifact_sha256 runtime_sha256 model_rule geometry_series_sha256 horizon_hours initial origin_actions trajectory confidence prediction_intervals advice graduated automatic_actuation'.split())
    _,initial=_temperatures(proof,data['inputs']['current'],issued_at=issue,published_at=clock(capture['published_at']),version=2)
    actions=_origin_actions(data['inputs']['action_snapshot'],issue,allow_removed=profile['joint'], weather_only=profile.get('weather_only',False))
    if (not isinstance(output,dict) or set(output)!=fields or output['schema']!=native.NUMERIC_SCHEMA or
            output['status']!='provisional' or output['generated_at']!=data['issue'] or
            output['artifact_sha256']!=candidate['artifact_sha256'] or output['runtime_sha256']!=candidate['runtime_sha256'] or
            output['model_rule']!=profile['rule'] or output['geometry_series_sha256']!=capture['geometry_series_sha256'] or
            output['horizon_hours']!=data['inputs']['forecast']['horizon_hours'] or
            output['initial']!={f'{key}_f':initial[key] for key in ('air','mass','outdoor')} or output['origin_actions']!=actions or
            output['confidence']!='low' or output['prediction_intervals'] is not None or output['advice']!=[] or
            output['graduated'] is not False or output['automatic_actuation'] is not False or
            not isinstance(output['trajectory'],list) or len(output['trajectory'])!=output['horizon_hours']):
        raise ValueError('original provisional thermal output context differs')
    for i,row in enumerate(output['trajectory'],1):
        if (not isinstance(row,dict) or set(row)!={'at','air_f','mass_f'} or
                clock(row['at'])!=issue+timedelta(hours=i) or
                any(type(row[k]) not in (int,float) or not math.isfinite(row[k]) for k in ('air_f','mass_f'))):
            raise ValueError('finite original hourly thermal trajectory required')
    return value


def thermal_before_handoff(value):
    if (set(value)!=THERMAL_PREPARATION_FIELDS|{'handoff'} or value['schema'] not in (THERMAL_PREPARATION_SCHEMA_V2,THERMAL_PREPARATION_SCHEMA_V4) or
            value['thermal_id']!=identity({k:v for k,v in value.items() if k!='thermal_id'})):
        raise ValueError('closed original thermal handoff required')
    bare={k:v for k,v in value.items() if k not in ('handoff','thermal_id')}
    bare['schema']=THERMAL_PREPARATION_SCHEMA_V3 if value['schema']==THERMAL_PREPARATION_SCHEMA_V4 else THERMAL_PREPARATION_SCHEMA;bare['thermal_id']=identity(bare)
    return bare


def serving_model_for_inputs(frozen,*,assessed_at,guard):
    """The existing constructor owns every admission/source/receipt check."""
    from native_model_serving_receipt import load_serving_selection,read_serving_model
    selected=frozen.to_dict()['selected_model']
    selection=load_serving_selection(selected['stage'],expected_deployment_sha256=selected['deployment_sha256'],assessed_at=assessed_at,guard=guard)
    model=read_serving_model(selection,assessed_at=assessed_at,guard=guard)
    frozen.verify_model(model,assessed_at=assessed_at,guard=guard)
    return model


class ThermalForecastOwner:
    """One real admitted model and one common opportunity; no publisher."""
    def __init__(self,model,*,clock_now):
        from native_model_serving_receipt import _require_model
        _require_model(model)
        self.model=model;self.clock=clock_now;self._common=None;self._inputs_id=None
        self._started=False;self._result=None;self._failure=None
        self._runtime,self._execution_bindings=_thermal_execution_bindings()
        self._common_weather=False

    def _verify_execution(self):
        if any(_execution_signature(path)!=signature for path,signature in self._execution_bindings):
            raise ValueError('original thermal execution sources changed')

    def verify(self,frozen,*,guard):
        self._verify_execution()
        frozen.verify_dependencies(self.model,assessed_at=self.clock(),guard=guard)

    def verify_result(self,value,frozen,*,guard,weather=None):
        self.verify(frozen,guard=guard);validate_thermal_preparation(value,frozen,weather=weather)
        if value['schema'] in (THERMAL_PREPARATION_SCHEMA_V3,THERMAL_PREPARATION_SCHEMA_V4) and not self._common_weather:
            self._runtime,self._execution_bindings=_thermal_execution_bindings(common_weather=True);self._common_weather=True
        if value['execution_runtime']!=self._runtime:
            raise ValueError('original completed thermal execution runtime required')

    def prepare(self,frozen,*,qualified,common,weather=None,weather_owner=None):
        from .source_handoff import QualifiedForecastIntake
        from .forecast_graph import ForecastOpportunity,evaluate_forecast_products
        from .weather_originals import read_thermal_inputs
        if not isinstance(qualified,QualifiedForecastIntake) or not isinstance(common,ForecastOpportunity):
            raise ValueError('consumer-qualified common thermal opportunity required')
        qualified.verify();data=frozen.to_dict();parent=qualified.frozen
        if data['inputs']['forecast']['horizon_hours']!=24:raise ValueError('qualified common thermal horizon unavailable')
        parent.validate_thermal(frozen,weather)
        retained=read_thermal_inputs(qualified._store,parent.to_dict()['thermal_retention'],guard=common.verify)
        if retained!=frozen:raise ValueError('same literal retained thermal inputs required')
        if self._common is not None and (self._common is not common or self._inputs_id!=data['inputs_id']):
            raise ValueError('one original common thermal owner opportunity required')
        common.bind(clock(data['issue']));self._common=common;self._inputs_id=data['inputs_id']
        # Preserve the original source and issue deadlines as a numeric budget.
        # The original segmented factory then checks local expiry at every
        # scalar and performs its full source callbacks at its existing bounded
        # cadence. Returning None here forces full runtime/source verification
        # for every scalar of an otherwise valid retained history query.
        source_at=clock(parent.to_dict()['handoff']['sources']['captured_at'])
        deadline=min(clock(data['issue']),source_at)+timedelta(seconds=85)
        def guard():
            common.verify();qualified.verify_source();self._verify_execution()
            remaining=(deadline-clock(self.clock().isoformat())).total_seconds()
            if not isfinite(remaining) or remaining<=0:
                raise ValueError('original common thermal source opportunity expired')
            return remaining
        self.verify(frozen,guard=guard)
        if self._failure is not None:raise self._failure
        parent=None
        if weather_owner is not None:
            from .cycle_weather import make_parent
            parent=make_parent(weather_owner,weather,frozen)
            if not self._common_weather:
                self._runtime,self._execution_bindings=_thermal_execution_bindings(common_weather=True);self._common_weather=True
        def execute(dependencies):
            expected=dict(thermal_inputs_id=data['inputs_id'])
            if parent is not None:expected['weather_parent_id']=parent['parent_id']
            if dependencies!=expected:raise ValueError('same original thermal node required')
            if self._result is not None:return loads(self._result)
            if self._started:raise ValueError('prior thermal execution outcome unknown; recomputation refused')
            self._started=True
            from native_thermal_forecast import build_serving_capture
            try:
                geometry=replay_geometry(data)
                if parent is None:
                    capture=build_serving_capture(self.model,data['inputs'],geometry=geometry,expected_geometry_sha256=geometry.sha256,
                        issue=clock(data['issue']),available=clock(data['inputs_available_by']),published=self.clock(),check_budget=guard,
                        monitoring_report=data['monitoring_report'],weather_conditioning=data['weather_conditioning'],source_profile=data['source_profile'])
                else:
                    from .common_thermal_weather import build_capture
                    capture=build_capture(self.model,frozen,weather,parent,published=self.clock(),guard=guard)
                guard();self.verify(frozen,guard=guard)
                value=dict(schema=THERMAL_PREPARATION_SCHEMA,inputs_id=data['inputs_id'],input_snapshot_id=data['input_snapshot_id'],
                    source_receipt_sha256=data['source_receipt_sha256'],execution_runtime=self._runtime,capture=capture,
                    computed_at=self.clock().isoformat(),automatic_actuation=False)
                if parent is not None:value['schema']=THERMAL_PREPARATION_SCHEMA_V3
                value['thermal_id']=identity(value);validate_thermal_preparation(value,frozen,weather=weather);self._result=canonical(value)
                return loads(self._result)
            except BaseException as error:
                self._failure=error
                raise
        candidate=data['model_original']['candidate']
        dependencies=['thermal_inputs_id'];selected_inputs=dict(thermal_inputs_id=data['inputs_id'])
        if parent is not None:dependencies.append('weather_parent_id');selected_inputs['weather_parent_id']=parent['parent_id']
        models=dict(native_thermal=dict(model_id=candidate['artifact_sha256'],runtime_id=identity(dict(native=candidate['runtime_sha256'],execution=self._runtime)),
            dependencies=dependencies,evaluate=execute))
        result=evaluate_forecast_products(selected_inputs=selected_inputs,initial_state={},configuration={},
            scenarios=[dict(scenario_id='baseline',inputs={})],models=models,cache=common.numerical_cache,guard=guard)['baseline']['native_thermal']
        if result['status']!='available':
            self.verify(frozen,guard=guard)
            if self._failure is not None:raise self._failure
            raise ValueError('original thermal numerical preparation unavailable')
        if self._result is None or canonical(result['value'])!=self._result:raise ValueError('original thermal owned cache differs')
        guard();return result['value']


def replay_thermal_preparation(value,frozen,*,model,weather=None,guard=lambda:None):
    """Explicit independent inference using recorded clocks; never publication."""
    from native_thermal_forecast import build_serving_capture
    validate_thermal_preparation(value,frozen,weather=weather);data=frozen.to_dict();capture=value['capture']
    common_weather=value['schema'] in (THERMAL_PREPARATION_SCHEMA_V3,THERMAL_PREPARATION_SCHEMA_V4)
    if thermal_execution_runtime(common_weather=common_weather)!=value['execution_runtime']:raise ValueError('original thermal replay execution runtime required')
    frozen.verify_model(model,assessed_at=clock(data['issue']),guard=guard);geometry=replay_geometry(data)
    if common_weather:
        from .common_thermal_weather import replay_parent,build_capture
        replay_parent(capture['weather_parent'],frozen,weather,guard=guard)
        actual=build_capture(model,frozen,weather,capture['weather_parent'],published=clock(capture['published_at']),guard=guard)
    else:
        actual=build_serving_capture(model,data['inputs'],geometry=geometry,expected_geometry_sha256=geometry.sha256,
            issue=clock(data['issue']),available=clock(data['inputs_available_by']),published=clock(capture['published_at']),check_budget=guard,
            monitoring_report=data['monitoring_report'],weather_conditioning=data['weather_conditioning'],source_profile=data['source_profile'])
    if canonical(actual)!=canonical(capture):raise ValueError('original thermal numerical replay differs')
    guard();return True
