"""Frozen source, geometry and model contract shared by capture and replay.

Numerical replay consumes literal inputs. Live file and admission checks remain
explicit operations at the capture and publication boundaries.
"""
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import gzip
import io
import zlib
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST
from household_observation import _private_file

SCHEMA='earthship-frozen-native-thermal-inputs/v1'
MAX_BYTES=16*1024**2
FIELDS=set('schema inputs_id issue inputs_available_by captured_at input_snapshot_id source_receipt_sha256 selected_model model_original inputs geometry monitoring_report weather_conditioning source_profile native_sources automatic_actuation'.split())
INPUT_FIELDS={'forecast','current','origin_temperatures','action_snapshot','native_source_paths'}


def source_signature(path):
    info=Path(path).lstat()
    return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns]


def source_paths(value):
    paths=value['inputs']['native_source_paths']
    if (not isinstance(paths,dict) or set(paths)!={'air','mass','outdoor'} or
            any(not isinstance(p,str) or not 1<=len(p)<=1024 or not Path(p).is_absolute() for p in paths.values())):
        raise ValueError('complete absolute native query paths required')
    return paths


def _sources(value, buffers):
    from weather_temperature_source_segments import MAX_TOTAL_BYTES,MAX_STORED_SEGMENT_BYTES
    paths=source_paths(value);sources=value['native_sources']
    if (type(buffers) is not tuple or not 1<=len(buffers)<=4 or
            any(type(r) is not tuple or len(r)!=2 or not isinstance(r[0],str) or type(r[1]) is not bytes for r in buffers)):
        raise ValueError('immutable separate original query buffers required')
    originals=dict(buffers)
    if (len(originals)!=len(buffers) or not isinstance(sources,dict) or set(originals)!=set(sources) or
            not set(paths.values())<=set(sources)):
        raise ValueError('complete unique original native query sources required')
    total=0;captured=clock(value['captured_at'])
    captured_ns=int(captured.timestamp())*1_000_000_000+captured.microsecond*1000
    for path,entry in sources.items():
        if (not Path(path).is_absolute() or not isinstance(entry,dict) or set(entry)!={'bytes_sha256','signature'} or
                not isinstance(entry['bytes_sha256'],str) or not DIGEST.fullmatch(entry['bytes_sha256'])):
            raise ValueError('original native query identity required')
        raw=originals[path];signature=entry['signature'];total+=len(raw)
        if (not 1<=len(raw)<=MAX_STORED_SEGMENT_BYTES or total>MAX_TOTAL_BYTES or
                sha256(raw).hexdigest()!=entry['bytes_sha256'] or
                not isinstance(signature,list) or len(signature)!=5 or any(type(n) is not int or n<0 for n in signature) or
                signature[2]!=len(raw) or max(signature[-2:])>captured_ns):
            raise ValueError('original native query identity, bound or preissue birth differs')
    return originals


def _query_replay(value,originals):
    """Existing source codecs select receipts; this adapter binds their context."""
    from thermal_model.temperature_history import STREAMS,POLICY
    proof=value['inputs']['origin_temperatures'];paths=source_paths(value)
    observed=clock(proof['assessed_at']);issue=clock(value['issue'])
    last=observed.replace(minute=observed.minute-observed.minute%5,second=0,microsecond=0)
    targets=[last-timedelta(minutes=5*i) for i in reversed(range(288))]
    if observed!=last:targets.append(observed)
    contexts={role:dict(stream=stream,policy=dict(model=model,sensor_id=sensor,**POLICY),
        sensor_epoch=proof['roles'][role]['identity']['sensor_epoch']) for role,(stream,model,sensor) in STREAMS.items()}
    if observed>issue:raise ValueError('causal original query assessment required')
    if value['source_profile']=='segmented-v1':
        import weather_temperature_source_segments as codec
        if len(set(paths.values()))!=1:raise ValueError('one shared native query manifest required')
        path=Path(paths['air']);raw=originals[str(path)];manifest=codec._parse_manifest(raw)
        children=[str(path.parent/part['name']) for part in manifest['segments']]
        if set(originals)!={str(path),*children} or path.name!=sha256(raw).hexdigest()+codec.MANIFEST_SUFFIX:
            raise ValueError('complete content addressed native segment inventory required')
        expected=dict(contexts=contexts,targets=[t.isoformat() for t in targets],
            assessed_at=observed.isoformat(),history_start=(targets[0]-timedelta(seconds=120)).isoformat())
        if manifest['context']!=expected:raise ValueError('original shared query context differs')
        selected=codec.replay_shared_temperature_source(codec.SharedTemperatureSource(raw,tuple(originals[p] for p in children)))
    else:
        # Only the lossless gzip envelope is unpacked here. Native source replay
        # owns receipt decoding, grid selection, barriers and freshness checks.
        import weather_temperature_sources as codec
        if set(originals)!=set(paths.values()):raise ValueError('exact compressed native query inventory required')
        selected={};raw_total=0
        for role,path in paths.items():
            raw=originals[path]
            if Path(path).name!=sha256(raw).hexdigest()+'.native-temperature-sources-v2.json.gz':
                raise ValueError('original compressed query address differs')
            try:
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:decoded=stream.read(codec.MAX_CONTAINER_BYTES+1)
            except (OSError,EOFError,zlib.error):raise ValueError('bounded original compressed query required') from None
            if len(decoded)>codec.MAX_CONTAINER_BYTES:raise ValueError('original query container exceeds bound')
            container=loads(decoded)
            if (set(container)!=codec.COMPRESSED_FIELDS or container['schema']!=codec.COMPRESSED_SCHEMA or canonical(container)!=decoded):
                raise ValueError('canonical original query container required')
            packet=container['raw_query'];encoded=canonical(packet);raw_total+=len(encoded)
            if (len(encoded)>codec.MAX_BYTES or raw_total>24000000 or
                    sha256(encoded).hexdigest()!=container['raw_query_sha256'] or
                    any(packet[k]!=v for k,v in contexts[role].items()) or
                    list(map(clock,packet['targets']))!=targets or clock(packet['assessed_at'])!=observed):
                raise ValueError('original compressed query context differs')
            selected[role]=codec.replay_temperature_source(packet)
    if any(canonical(selected[role])!=canonical(proof['roles'][role]['grid']) for role in STREAMS):
        raise ValueError('original thermal grid differs from raw source replay')


def replay_geometry(value):
    from astro_geometry_series import replay_series
    data=value['geometry']
    if not isinstance(data,dict):raise ValueError('original native geometry required')
    return replay_series(canonical(data),request=data['request'],expected_series_sha256=data['series_sha256'],
        expected_native_runtime=data['native_runtime'])


def _model(value):
    selected=value['selected_model'];original=value['model_original']
    fields=set('stage deployment_sha256 candidate_path candidate_file_sha256 artifact_sha256 runtime_sha256 runtime receipt helper'.split())
    if (not isinstance(selected,dict) or set(selected)!=fields or not isinstance(original,dict) or
            set(original)!={'candidate','receipt'} or
            any(not isinstance(selected[k],str) or not DIGEST.fullmatch(selected[k]) for k in
                ('deployment_sha256','candidate_file_sha256','artifact_sha256','runtime_sha256'))):
        raise ValueError('original selected native model references required')
    if any(not isinstance(selected[k],str) or not Path(selected[k]).is_absolute() for k in ('stage','candidate_path')):
        raise ValueError('absolute original model selection paths required')
    helper=selected['helper']
    from native_model_serving_receipt import SOURCE
    if (not isinstance(helper,dict) or set(helper)!={'source','sha256'} or helper['source']!=SOURCE or
            not isinstance(helper['sha256'],str) or not DIGEST.fullmatch(helper['sha256'])):
        raise ValueError('original serving helper source identity required')
    reference=selected['receipt']
    if (not isinstance(reference,dict) or set(reference)!={'path','sha256'} or
            not isinstance(reference['path'],str) or not Path(reference['path']).is_absolute() or
            not isinstance(reference['sha256'],str) or not DIGEST.fullmatch(reference['sha256'])):
        raise ValueError('original serving receipt reference required')
    candidate=original['candidate'];receipt=original['receipt']
    from native_thermal_artifact import digest
    if (not isinstance(candidate,dict) or candidate.get('artifact_sha256')!=selected['artifact_sha256'] or
            digest(candidate,'artifact_sha256')!=selected['artifact_sha256'] or candidate.get('runtime')!=selected['runtime'] or
            candidate.get('runtime_sha256')!=selected['runtime_sha256'] or identity(selected['runtime'])!=selected['runtime_sha256'] or
            not isinstance(receipt,dict) or receipt.get('artifact_sha256')!=selected['artifact_sha256'] or
            not isinstance(selected['receipt'],dict) or set(selected['receipt'])!={'path','sha256'} or
            sha256(canonical(receipt)).hexdigest()!=selected['receipt']['sha256']):
        raise ValueError('original native artifact/receipt identity differs')
    return candidate


@dataclass(frozen=True)
class FrozenThermalInputs:
    content:bytes
    source_buffers:tuple

    def __post_init__(self):
        if not isinstance(self.content,bytes) or not 1<=len(self.content)<=MAX_BYTES:raise ValueError('bounded frozen thermal inputs required')
        try:self._validate()
        except (KeyError,TypeError,AttributeError,IndexError) as error:raise ValueError('malformed frozen native thermal inputs') from error

    def to_dict(self):return loads(self.content)

    def _validate(self):
        value=loads(self.content)
        if (set(value)!=FIELDS or value['schema']!=SCHEMA or value['automatic_actuation'] is not False or
                canonical(value)!=self.content or value['inputs_id']!=identity({k:v for k,v in value.items() if k!='inputs_id'})):
            raise ValueError('closed original frozen thermal inputs required')
        issue,available,captured=map(clock,(value['issue'],value['inputs_available_by'],value['captured_at']))
        if (not available<=captured<=issue or issue-available>timedelta(seconds=60) or issue.second not in (0,15) or issue.microsecond or issue.minute%5 or
                any(not isinstance(value[k],str) or not DIGEST.fullmatch(value[k]) for k in ('input_snapshot_id','source_receipt_sha256')) or
                value['source_profile'] not in ('compressed-v2','segmented-v1')):
            raise ValueError('aligned causal preissue thermal input context required')
        inputs=value['inputs']
        if not isinstance(inputs,dict) or set(inputs)!=INPUT_FIELDS:raise ValueError('original thermal inputs, not completed predictions, required')
        if clock(inputs['origin_temperatures']['assessed_at'])>available:raise ValueError('thermal measurement context unavailable at cutoff')
        candidate=_model(value);geometry=replay_geometry(value)
        if clock(geometry.descriptor()['available_at'])>available:raise ValueError('thermal geometry unavailable at cutoff')
        from thermal_model.origin_capture import _temperatures
        from thermal_model.installed_shade_origin import _origin_actions,_forecast_forcing
        from native_thermal_artifact import fit_profile
        phases,_=_temperatures(inputs['origin_temperatures'],inputs['current'],issued_at=issue,published_at=issue,version=2)
        if phases!=candidate['fit']['sensor_epochs']:raise ValueError('original native thermal sensor epochs differ')
        profile=fit_profile(candidate['fit'])
        actions=_origin_actions(inputs['action_snapshot'],issue,allow_removed=profile['joint'], weather_only=profile.get('weather_only',False))
        forcing=_forecast_forcing(inputs['forecast'],issue,available,actions)
        if geometry.to_dict()['request']['instants']!=[row.at.isoformat() for row in forcing]:
            raise ValueError('exact original thermal forcing geometry grid required')
        for row in forcing:geometry.elevation_degrees(row.at)
        from thermal_model.provisional_forecast import _validate_report
        _validate_report(value['monitoring_report'],candidate['artifact_sha256'],available)
        if value['weather_conditioning'] is not None:
            from thermal_weather_source import validate_context
            validate_context(value['weather_conditioning'],issue=issue,available=available,forecast=inputs['forecast'],sensor_epoch=phases['outdoor'])
        _query_replay(value,_sources(value,self.source_buffers))

    def original_sources(self):return _sources(self.to_dict(),self.source_buffers)

    def verify_sources(self,*,guard=lambda:None):
        value=self.to_dict()
        for path,raw in self.original_sources().items():
            guard();expected=value['native_sources'][path]['signature']
            if source_signature(path)!=expected or _private_file(Path(path),MAX_BYTES)[0]!=raw or source_signature(path)!=expected:
                raise ValueError('original native thermal query file changed')
        guard()
        # Callback effects on an earlier file cannot escape the terminal pass.
        for path,entry in value['native_sources'].items():
            if source_signature(path)!=entry['signature']:
                raise ValueError('original native thermal query changed at boundary')
        return True

    def verify_model(self,model,*,assessed_at,guard):
        from native_model_serving_receipt import _require_model
        _require_model(model);model.verify_bindings(assessed_at=assessed_at,guard=guard)
        value=self.to_dict()
        if (loads(model._selection._encoded)!=value['selected_model'] or loads(model._encoded)!=value['model_original']):
            raise ValueError('same genuine original thermal serving model required')
        return True

    def verify_dependencies(self,model,*,assessed_at,guard):
        """Fresh original custody is required even after a fileless replay."""
        self.verify_model(model,assessed_at=assessed_at,guard=guard)
        self.verify_sources(guard=guard)
        context=self.to_dict()['weather_conditioning']
        if context is not None:
            from thermal_weather_source import verify_bindings
            verify_bindings(context,guard=guard)
        guard();return True
