"""Private source-only handoff; no forecast inference, acquisition or actuation.

The native cycle retains its acquired originals here. The existing shared-state
writer consumes them, retaining a still-valid old forecast without recentering it.
"""
from pathlib import Path
from datetime import timedelta
from hashlib import sha256
from contextlib import contextmanager
from contextvars import ContextVar
import fcntl, gzip, io, os, secrets, shutil, stat, zlib
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST
from household_observation import _directory, _private_file

from dataclasses import dataclass

FORECAST_INTAKE_SCHEMA='earthship-frozen-forecast-intake/v1'
FORECAST_INTAKE_SCHEMA_V2='earthship-frozen-forecast-intake/v2'
FORECAST_INTAKE_SCHEMA_V3='earthship-frozen-forecast-intake/v3'
FORECAST_INTAKE_MAX_BYTES=16*1024**2
SOURCE_HANDOFF_MAX_ENTRIES=16384
_GEOMETRY_READS=ContextVar('household_original_geometry_reads',default=None)


@contextmanager
def retained_geometry_reads():
    """Reuse pure validation of identical literal inputs inside one intake.

    Calendar decoding below reads only the immutable capsule bytes. Actual
    retained-file reads, runtime/selection checks and clocks stay with their
    existing callers. Returned positions are separate objects on every access.
    Four projections share at most the existing 16-MiB input bound; outside
    this scope there is no cache or authority to reuse a previous validation.
    """
    if _GEOMETRY_READS.get() is not None:
        yield
        return
    token=_GEOMETRY_READS.set({})
    try:yield
    finally:_GEOMETRY_READS.reset(token)
FORECAST_INTAKE_FIELDS=set('schema inputs_id native_forecast captured_at handoff input_snapshot weather_retention component_selection geometry automatic_actuation'.split())


class QualifiedForecastIntake:
    """Consumer-created source qualification, never a caller-supplied boolean."""
    __slots__=('_frozen','_reference','_source_check','_full_check','_evidence','_store','_input_bindings')
    def __init__(self,*a,**kw):raise TypeError('only the source consumer can qualify forecast intake')
    def __setattr__(self,*a):raise AttributeError('immutable source qualification')

    @property
    def frozen(self):return self._frozen

    @property
    def reference(self):
        return loads(self._reference)

    def evidence(self):
        return loads(self._evidence)

    def verify_source(self):
        from .weather_originals import _input_blob_signature
        self._source_check()
        for path,signature in self._input_bindings:
            if tuple(_input_blob_signature(path))!=signature:
                raise ValueError('qualified pre-issue inputs changed')
        return True

    def verify(self):
        self._full_check();return self.verify_source()


@dataclass(frozen=True)
class FrozenForecastIntake:
    """Pre-issue originals, not permission to skip original decoder admission.

    Weather source bytes stay in their already-retained blob. This capsule
    retains the original cycle, exact selected PV bytes and optional geometry
    originals without a thermal descendant or any numerical inference.
    """
    content:bytes

    def __post_init__(self):
        if not isinstance(self.content,bytes) or not 1<=len(self.content)<=FORECAST_INTAKE_MAX_BYTES:
            raise ValueError('bounded original forecast intake required')
        try:self._validate()
        except (KeyError,TypeError,AttributeError,IndexError) as error:
            raise ValueError('malformed frozen forecast intake') from error

    def _validate(self):
        value=loads(self.content)
        fields=FORECAST_INTAKE_FIELDS|({'thermal_retention'} if value.get('schema') in (FORECAST_INTAKE_SCHEMA_V2,FORECAST_INTAKE_SCHEMA_V3) else set())
        if value.get('schema')==FORECAST_INTAKE_SCHEMA_V3:fields|={'extended_geometry'}
        if (set(value)!=fields or value['schema'] not in (FORECAST_INTAKE_SCHEMA,FORECAST_INTAKE_SCHEMA_V2,FORECAST_INTAKE_SCHEMA_V3) or
                value['automatic_actuation'] is not False or canonical(value)!=self.content or
                value['inputs_id']!=identity({k:v for k,v in value.items() if k!='inputs_id'})):
            raise ValueError('closed original forecast intake required')
        handoff=validate(value['handoff']);native=value['native_forecast'];captured=clock(value['captured_at'])
        load=handoff['sources']['ac_load_source']
        if load is not None and clock(load['available_at'])>clock(handoff['sources']['captured_at']):
            raise ValueError('original demand model unavailable at source capture')
        if (not isinstance(native,dict) or
                not DIGEST.fullmatch(native['forecast_sha256']) or native['origin']!=handoff['sources']['issue'] or
                not clock(handoff['published_at'])<=captured<=clock(native['origin'])):
            raise ValueError('original pre-issue forecast intake clocks required')
        from .state_sources import snapshot_from_legacy
        snapshot=value['input_snapshot']
        expected=snapshot_from_legacy(handoff['sources']['power_receipt']['snapshot'],known_at=snapshot['known_at'],
            code_revision=snapshot['code_revision'],include_unavailable=True,source_only=True).to_dict()
        if expected!=snapshot or not clock(snapshot['as_of'])<=clock(snapshot['known_at'])<=captured:
            raise ValueError('original common forecast snapshot differs')
        ref=value['weather_retention']
        if ref is None:
            from weather_learning.native_forecast import validate_native_forecast
            validate_native_forecast(native)
        elif (set(native)!={'origin','forecast_sha256'} or not isinstance(ref,dict) or ref.get('schema')!='earthship-retained-weather-inputs/v1' or
                  ref.get('receipt_id')!=identity({k:v for k,v in ref.items() if k!='receipt_id'}) or clock(ref['retained_at'])>captured):
            raise ValueError('pre-existing weather input retention required')
        thermal=value.get('thermal_retention')
        if thermal is not None:
            from .weather_originals import _thermal_input_receipt
            _thermal_input_receipt(thermal)
            if clock(thermal['retained_at'])>captured:
                raise ValueError('pre-existing thermal input retention required')
        selection=value['component_selection']
        if selection is not None:
            if set(selection)!=set('profile_path profile_raw model_raw sources runtime_manifest'.split()):raise ValueError('closed selected component originals required')
            profile=loads(selection['profile_raw']);model=loads(selection['model_raw'])
            if (not Path(selection['profile_path']).is_absolute() or
                    sha256(selection['model_raw'].encode()).hexdigest()!=profile['model_file_sha256'] or
                    model['calibration_sha256']!=profile['calibration_sha256']):
                raise ValueError('exact selected component artifact required')
            runtime=selection['runtime_manifest']
            if (not isinstance(runtime,dict) or not 1<=len(runtime)<=4096 or identity(runtime)!=profile['runtime_sha256'] or
                    any(not isinstance(k,str) or not 1<=len(k)<=1024 or not isinstance(v,str) or not DIGEST.fullmatch(v) for k,v in runtime.items())):
                raise ValueError('original selected component runtime required')
            if set(selection['sources'])!={'system_path','horizon_path','power_policy_path'}:raise ValueError('complete component physical originals required')
            for field,pin in (('system_path','system_sha256'),('horizon_path','horizon_sha256'),('power_policy_path','power_policy_sha256')):
                original=selection['sources'][field]
                if (set(original)!={'path','raw'} or original['path']!=profile[field] or
                        sha256(original['raw'].encode()).hexdigest()!=model['context'][pin]):
                    raise ValueError('original component physical context differs')
        for extended,geometry,maximum in ((False,value['geometry'],3),(True,value.get('extended_geometry'),10)):
          if geometry is not None:
            if set(geometry)!={'source','originals'}:raise ValueError('closed retained native geometry required')
            source=geometry['source'];refs=source['packets'];originals=geometry['originals']
            if extended and value['geometry'] is not None and any(source[k]!=value['geometry']['source'][k]
                    for k in ('selection','artifact_sha256','runtime_sha256','producer_sources')):
                raise ValueError('same original near and extended geometry authority required')
            if extended and value['geometry'] is not None:
                near=value['geometry'];overlap={r['day']:r for r in near['source']['packets']}
                for ref in refs:
                    prior=overlap.get(ref['day'])
                    if prior is not None and (ref['original_file_sha256']!=prior['original_file_sha256'] or
                            originals[ref['path']]!=near['originals'][prior['path']]):
                        raise ValueError('literal near and extended calendar overlap differs')
            if (source.get('source_id')!=identity({k:v for k,v in source.items() if k!='source_id'}) or
                    source.get('schema')!='earthship-selected-native-calendar-input/v1' or source.get('automatic_actuation') is not False or
                    source['selection']!=handoff['producer'] or not isinstance(refs,list) or not 1<=len(refs)<=maximum or
                    set(originals)!={r['path'] for r in refs} or clock(source['requested_at'])>captured):
                raise ValueError('same original native geometry owner required')
            for ref in refs:
                if sha256(originals[ref['path']].encode()).hexdigest()!=ref['original_file_sha256']:
                    raise ValueError('literal original calendar bytes differ')
            if value['weather_retention'] is None:self.positions(extended=extended)

    def to_dict(self):return loads(self.content)

    def validate_weather(self,weather):
        from .frozen_weather import FrozenWeatherInputs
        if self.to_dict()['weather_retention'] is None:
            if weather is not None:raise ValueError('weather selection absent from original intake')
            if self.to_dict()['geometry'] is not None:self.positions()
            return True
        if not isinstance(weather,FrozenWeatherInputs):raise ValueError('original frozen weather parent required')
        value=self.to_dict();w=weather.to_dict();receipt=value['handoff']['sources']['power_receipt']
        if (w['inputs_id']!=value['weather_retention']['inputs_id'] or w['native_forecast']['forecast_sha256']!=value['native_forecast']['forecast_sha256'] or
                w['input_snapshot_id']!=value['input_snapshot']['snapshot_id'] or w['source_receipt_sha256']!=receipt['receipt_sha256'] or
                clock(value['captured_at'])<clock(w['captured_at'])):
            raise ValueError('original independent weather/energy intake parents differ')
        if value['geometry'] is not None:self.positions(weather)
        if value.get('extended_geometry') is not None:self.positions(weather,extended=True)
        return True

    def validate_thermal(self,thermal,weather=None):
        value=self.to_dict();reference=value.get('thermal_retention')
        if reference is None:
            if thermal is not None:raise ValueError('thermal inputs absent from original common intake')
            return True
        from .thermal_inputs import FrozenThermalInputs
        from .weather_originals import validate_thermal_retention
        if type(thermal) is not FrozenThermalInputs:raise ValueError('original frozen thermal parent required')
        validate_thermal_retention(reference,thermal);self.validate_weather(weather)
        native=value['native_forecast'] if weather is None else weather.to_dict()['native_forecast']
        original=thermal.to_dict();receipt=value['handoff']['sources']['power_receipt']
        selected=original['selected_model'];producer=value['handoff']['producer']
        if (selected['stage']!=producer['stage'] or selected['deployment_sha256']!=producer['deployment_sha256'] or
                original['issue']!=native['origin'] or
                original['input_snapshot_id']!=value['input_snapshot']['snapshot_id'] or
                original['source_receipt_sha256']!=receipt['receipt_sha256'] or
                clock(original['captured_at'])>clock(value['captured_at']) or
                canonical(original['inputs']['forecast'])!=canonical(native)):
            raise ValueError('same original common thermal snapshot, source receipt and native forcing required')
        return True

    def bind_thermal(self,thermal,reference,*,captured_at,weather=None):
        """Version the same source intake; no acquisition, inference or grant."""
        value=self.to_dict()
        if value['schema']!=FORECAST_INTAKE_SCHEMA:raise ValueError('one original common thermal input binding required')
        if clock(captured_at)<clock(value['captured_at']):raise ValueError('common capture clock cannot regress')
        value.update(schema=FORECAST_INTAKE_SCHEMA_V2,
            thermal_retention=None if reference is None else loads(canonical(reference)),captured_at=captured_at)
        value.pop('inputs_id');value['inputs_id']=identity(value)
        frozen=FrozenForecastIntake(canonical(value));frozen.validate_weather(weather);frozen.validate_thermal(thermal,weather)
        return frozen

    def bind_extended_geometry(self,geometry,*,captured_at,weather=None):
        """Retain a separate extended calendar without relabeling the near input."""
        value=self.to_dict()
        if value['schema'] not in (FORECAST_INTAKE_SCHEMA,FORECAST_INTAKE_SCHEMA_V2):
            raise ValueError('one original extended geometry binding required')
        if clock(captured_at)<clock(value['captured_at']):raise ValueError('extended capture clock cannot regress')
        value.update(schema=FORECAST_INTAKE_SCHEMA_V3,thermal_retention=value.get('thermal_retention'),
            extended_geometry=None if geometry is None else loads(canonical(geometry)),captured_at=captured_at)
        value.pop('inputs_id');value['inputs_id']=identity(value)
        frozen=FrozenForecastIntake(canonical(value));frozen.validate_weather(weather)
        return frozen

    def positions(self,weather=None,*,extended=False):
        if type(extended) is not bool:raise ValueError('explicit geometry horizon required')
        value=self.to_dict();geometry=value.get('extended_geometry') if extended else value['geometry']
        if geometry is None:return None
        if value['weather_retention'] is not None:
            from .frozen_weather import FrozenWeatherInputs
            if (not isinstance(weather,FrozenWeatherInputs) or weather.to_dict()['inputs_id']!=value['weather_retention']['inputs_id'] or
                    weather.to_dict()['native_forecast']['forecast_sha256']!=value['native_forecast']['forecast_sha256']):
                raise ValueError('original frozen weather parent required for geometry')
        from .extended_pv import _calendar_positions
        originals=geometry['originals']
        def read_original(path,maximum):
            raw=originals[str(path)].encode()
            if len(raw)>maximum:raise ValueError('bounded original calendar bytes required')
            return raw
        native=value['native_forecast'] if value['weather_retention'] is None else weather.to_dict()['native_forecast']
        if extended:
            from zoneinfo import ZoneInfo
            from datetime import timedelta
            day=clock(native['origin']).astimezone(ZoneInfo(native['site']['timezone'])).date()
            if [r['day'] for r in geometry['source']['packets']]!=[(day+timedelta(days=i)).isoformat() for i in range(10)]:
                raise ValueError('ten original consecutive local calendar dates required')
        cache=_GEOMETRY_READS.get()
        key=(sha256(self.content).digest(),None if weather is None else sha256(weather.content).digest(),extended)
        if cache is not None and key in cache:return loads(cache[key])['positions']
        positions=_calendar_positions(geometry['source'],forecast=native,read_original=read_original)
        if cache is not None:
            encoded=canonical(dict(positions=positions))
            if len(cache)<4 and sum(map(len,cache.values()))+len(encoded)<=FORECAST_INTAKE_MAX_BYTES:
                cache[key]=encoded
        return positions

SCHEMA = 'earthship-household-source-handoff/v1'
MAX_BYTES = 1048576 + 16384
MAX_STORE_BYTES = 16 * 1024**2
MAX_STORED_BYTES = MAX_BYTES + 1024
SOURCE_KEYS = set('schema issue captured_at power_receipt energy_configuration measured_weather daily_energy_source owner_source policy_source energy_persistence_source load_topology_source pv_system_source solar_horizon_source ac_load_source owner_bindings automatic_actuation'.split())
KEYS = {'schema','handoff_id','producer','code_revision','published_at','sources','automatic_actuation'}


def _store(value):
    root=Path(value)
    if not root.is_absolute() or root.resolve()!=root:
        raise ValueError('resolved absolute source handoff store required')
    return root


def validate(document):
    v=loads(canonical(document))
    if (not isinstance(v,dict) or set(v)!=KEYS or v['schema']!=SCHEMA or v['automatic_actuation'] is not False
            or identity({k:x for k,x in v.items() if k!='handoff_id'})!=v['handoff_id']):
        raise ValueError('closed identified source handoff required')
    p=v['producer'];s=v['sources']
    if (not isinstance(p,dict) or set(p)!={'stage','deployment_sha256'}
            or not isinstance(p['stage'],str) or not Path(p['stage']).is_absolute()
            or '..' in Path(p['stage']).parts or not DIGEST.fullmatch(p['deployment_sha256'])):
        raise ValueError('explicit original source producer required')
    if (not isinstance(v['code_revision'],str) or len(v['code_revision'])!=40
            or any(c not in '0123456789abcdef' for c in v['code_revision'])):
        raise ValueError('original source revision required')
    if (not isinstance(s,dict) or set(s)!=SOURCE_KEYS or s['schema']!='earthship-household-cycle-sources/v8'
            or s['automatic_actuation'] is not False or len(canonical(s))>1048576):
        raise ValueError('bounded original cycle sources required')
    original=s['power_receipt']['snapshot']
    if (original['code_revision']!=v['code_revision'] or not
            clock(original['as_of'])<=clock(original['created_at'])<=clock(s['captured_at'])<clock(s['issue'])
            or not clock(s['captured_at'])<=clock(v['published_at'])<=clock(s['captured_at'])+timedelta(seconds=85)):
        raise ValueError('source clocks or producer revision differ')
    if len(canonical(v))>MAX_BYTES:raise ValueError('bounded source handoff required')
    return v


def seal(sources,*,producer,code_revision,published_at):
    body=dict(schema=SCHEMA,producer=producer,code_revision=code_revision,
        published_at=published_at,sources=sources,automatic_actuation=False)
    return validate({**body,'handoff_id':identity(body)})


def storage_policy(value=None):
    if value is None:return dict(encoding='plain',maximum_store_bytes=MAX_STORE_BYTES)
    if (not isinstance(value,dict) or set(value)!={'encoding','maximum_store_bytes'}
            or value['encoding'] not in ('plain','gzip') or type(value['maximum_store_bytes']) is not int
            or not 1<=value['maximum_store_bytes']<=2*1024**3):
        raise ValueError('closed bounded source storage policy required')
    return dict(value)


def _decoded(raw,encoding):
    if encoding=='plain':return raw
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:decoded=stream.read(MAX_BYTES+1)
    except (OSError,EOFError,ValueError,zlib.error) as error:
        raise ValueError('bounded original source gzip required') from error
    if len(decoded)>MAX_BYTES:raise ValueError('bounded expanded source original required')
    return decoded


def _inventory(root,originals,guard):
    """Size/accounting metadata only; original integrity is checked on use.

    The scoped intake lock excludes other cooperating writers. Keep unknown
    entries, charge all of them, and compare this inventory again before commit.
    Do not turn every publication into a full archive payload reread.
    """
    result={};used=0
    for directory in (root,originals):
        for path in directory.iterdir():
            if path==originals:continue
            if len(result)%64==0:guard()
            if len(result)>=SOURCE_HANDOFF_MAX_ENTRIES-1:raise ValueError('source handoff entry budget exhausted')
            info=path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o600
                    or info.st_nlink!=1 or not 0<=info.st_size<=MAX_STORED_BYTES):
                raise ValueError('private bounded source inventory required')
            name=str(path.relative_to(root))
            result[name]=(info.st_dev,info.st_ino,info.st_mode,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
            used+=info.st_size
    guard();return result,used


# The live quota covers the interchange directory. Historical custody uses a
# sibling on the same filesystem, indexed directly by immutable content ID.
HOT_ORIGINALS = 512
ROLLOVER_BATCH = 4
CAPTURE_MEMORY_MIB = (640, 768)


def _archive_paths(root, identifier):
    archive = root.with_name(root.name + '.archive')
    return archive, archive / identifier[:3]


def _verified_original(path, identifier, encoding):
    original = _private_file(path, MAX_STORED_BYTES)
    raw = _decoded(original[0], encoding)
    document = validate(loads(raw))
    if document['handoff_id'] != identifier or canonical(document) != raw:
        raise ValueError('original handoff identity differs')
    return document, original


def historical_original(store, identifier, encoding='gzip'):
    """Read an exact retained document across a concurrent hot-to-cold move."""
    if not isinstance(identifier, str) or not DIGEST.fullmatch(identifier) or encoding not in ('plain', 'gzip'):
        raise ValueError('identified source original required')
    root = _store(store)
    _directory(root)
    _directory(root / 'originals')
    name = identifier + ('.json.gz' if encoding == 'gzip' else '.json')
    try:
        return _verified_original(root / 'originals' / name, identifier, encoding)[0]
    except FileNotFoundError:
        archive, shard = _archive_paths(root, identifier)
        _directory(archive)
        _directory(shard)
        return _verified_original(shard / name, identifier, encoding)[0]


def _sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _archive_move(path, target):
    # Linux RENAME_NOREPLACE avoids both overwrite and a crash window with
    # two links (which would violate private-file admission on restart).
    import ctypes
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    if rename(-100, os.fsencode(path), -100, os.fsencode(target), 1):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))
    _sync_directory(target.parent)
    _sync_directory(path.parent)


def _rollover(root, inventory, used, protected, guard):
    """Drain faster than intake. Never move the pointer target or pending retry."""
    if len(inventory) <= HOT_ORIGINALS:
        return used
    candidates = []
    for name, meta in inventory.items():
        if not name.startswith('originals/'):
            continue
        filename = name[len('originals/'):]
        identifier = filename[:64]
        if DIGEST.fullmatch(identifier) and filename[64:] in ('.json.gz', '.json'):
            candidates.append((meta[5], name))
    remaining = min(ROLLOVER_BATCH, len(candidates) - HOT_ORIGINALS)
    for _, name in sorted(candidates)[:2 * ROLLOVER_BATCH]:
        if remaining <= 0:
            break
        path = root / name
        if path in protected:
            continue
        guard()
        identifier = path.name[:64]
        encoding = 'gzip' if name.endswith('.gz') else 'plain'
        try:
            _, original = _verified_original(path, identifier, encoding)
        except (ValueError, KeyError, TypeError, AttributeError):
            # An unreadable historical packet stays charged and in place. It
            # must never take the live feed down or be certified for replay.
            import logging
            logging.getLogger(__name__).warning('Unverified source original retained in place: %s', identifier)
            continue
        meta = inventory[name]
        if original[1] != meta[:3] + meta[4:] or path.stat().st_nlink != 1:
            raise ValueError('source inventory changed before archive move')
        archive, shard = _archive_paths(root, identifier)
        for directory in (archive, shard):
            if not directory.exists():
                directory.mkdir(mode=0o700)
                _sync_directory(directory.parent)
            _directory(directory)
        target = shard / path.name
        _archive_move(path, target)
        stored, signature = _private_file(target, MAX_STORED_BYTES)
        if stored != original[0] or signature[:-1] != original[1][:-1]:
            raise ValueError('source archive readback differs')
        used -= inventory.pop(name)[4]
        remaining -= 1
    return used


def retain_collection(collection,*,producer,code_revision,runtime_manifest,store,guard,clock_now,storage=None):
    policy=storage_policy(storage)
    if collection.get('status')!='collected':raise ValueError('original source collection unavailable')
    guard();now=clock_now().isoformat()
    document=seal(collection['originals'],producer=producer,code_revision=code_revision,published_at=now)
    # Acquisition owns original receipt validation, not the consumer's typed
    # renderer. Keep original producer packages independent of newer adapters.
    from .power_snapshot import replay_power_snapshot
    from .energy_configuration import PreparedEnergyConfiguration
    replay_power_snapshot(document['sources']['power_receipt'],runtime_manifest=runtime_manifest)
    config=PreparedEnergyConfiguration(canonical(document['sources']['energy_configuration']))
    if clock(config.to_dict()['created_at'])>clock(document['sources']['captured_at']):
        raise ValueError('future source configuration refused')
    guard();identifier=retain(document,store=store,guard=guard,encoding=policy['encoding'],maximum_store_bytes=policy['maximum_store_bytes'])
    return dict(status='retained',handoff_id=identifier,forecast_issued=False,automatic_actuation=False)


def retain(document,*,store,guard,maximum_store_bytes=MAX_STORE_BYTES,encoding='plain'):
    """Original first, then atomic disposable pointer; never prune originals."""
    v=validate(document);raw=canonical(v)
    storage_policy(dict(encoding=encoding,maximum_store_bytes=maximum_store_bytes))
    encoded=raw if encoding=='plain' else gzip.compress(raw,mtime=0)
    if len(encoded)>MAX_STORED_BYTES:raise ValueError('bounded encoded source original required')
    root=_store(store);root.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(root)
    originals=root/'originals';originals.mkdir(mode=0o700,exist_ok=True);_directory(originals)
    from household_ac_load_store import _immutable
    from household_cycle_deploy import _write
    fd=os.open(root/'handoff.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    temp=root/('.pointer-'+secrets.token_hex(16))
    try:
        info=os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid()
                or stat.S_IMODE(info.st_mode)!=0o600 or info.st_nlink!=1):
            raise ValueError('private source handoff lock required')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);guard()
        old=read(store)
        if old is not None:
            if old['document']['handoff_id']==v['handoff_id']:return v['handoff_id']
            if (clock(old['document']['sources']['power_receipt']['snapshot']['as_of'])>=clock(v['sources']['power_receipt']['snapshot']['as_of'])
                    or clock(old['document']['published_at'])>clock(v['published_at'])):
                raise ValueError('older source handoff refused')
        inventory,used=_inventory(root,originals,guard)
        target=originals/(v['handoff_id']+('.json' if encoding=='plain' else '.json.gz'))
        protected = {target} if old is None else {target, old['path']}
        used = _rollover(root, inventory, used, protected, guard)
        entries = len(inventory) + 1
        try:existing=_private_file(target,MAX_STORED_BYTES)[0]
        except FileNotFoundError:existing=None
        if existing is not None:
            if _decoded(existing,encoding)!=raw:raise ValueError('immutable source handoff differs')
            encoded=existing  # Preserve an existing lossless encoding byte-for-byte.
        if entries+int(existing is None)+1>SOURCE_HANDOFF_MAX_ENTRIES:raise ValueError('source handoff entry budget exhausted')
        pointer=canonical(dict(schema='earthship-source-handoff-pointer/v1',handoff_id=v['handoff_id']))
        if encoding=='gzip':pointer=canonical(dict(schema='earthship-source-handoff-pointer/v2',handoff_id=v['handoff_id'],encoding='gzip'))
        if used+(len(encoded) if existing is None else 0)+2*len(pointer)+4096>maximum_store_bytes:
            raise ValueError('source handoff quota exhausted; originals retained')
        if shutil.disk_usage(root).free<len(encoded)+2*len(pointer)+32*1024**2:
            raise ValueError('source handoff disk reserve exhausted')
        guard();_immutable(target,encoded)
        if _private_file(target,MAX_STORED_BYTES)[0]!=encoded:raise ValueError('source handoff readback differs')
        _write(temp,pointer);guard()
        after,_=_inventory(root,originals,guard)
        additions={str(temp.relative_to(root))}|({str(target.relative_to(root))} if existing is None else set())
        if {k:v for k,v in after.items() if k not in additions}!=inventory or set(after)-set(inventory)!=additions:
            raise ValueError('source inventory changed before pointer commit')
        os.replace(temp,root/'current.json')
        directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
        if read(root)['document']!=v:raise ValueError('source handoff pointer readback differs')
    finally:temp.unlink(missing_ok=True);os.close(fd)
    return v['handoff_id']


def read(store):
    root=_store(store)
    try:pointer=_private_file(root/'current.json',4096)
    except FileNotFoundError:return None
    p=loads(pointer[0])
    if not isinstance(p,dict):raise ValueError('identified source handoff pointer required')
    encoding='gzip' if p.get('schema')=='earthship-source-handoff-pointer/v2' else 'plain'
    keys={'schema','handoff_id'}|({'encoding'} if encoding=='gzip' else set())
    if (set(p)!=keys or p['schema'] not in ('earthship-source-handoff-pointer/v1','earthship-source-handoff-pointer/v2')
            or encoding=='gzip' and p.get('encoding')!='gzip'
            or not isinstance(p['handoff_id'],str) or not DIGEST.fullmatch(p['handoff_id'])):
        raise ValueError('identified source handoff pointer required')
    path=root/'originals'/(p['handoff_id']+('.json' if encoding=='plain' else '.json.gz'))
    v,original=_verified_original(path,p['handoff_id'],encoding)
    result=dict(document=v,pointer_path=root/'current.json',pointer_original=pointer,path=path,original=original)
    unchanged(result);return result


def unchanged(value):
    if (_private_file(value['pointer_path'],4096)!=value['pointer_original']
            or _private_file(value['path'],MAX_STORED_BYTES)!=value['original']):
        raise ValueError('source handoff changed during consumption')


@contextmanager
def lease(value):
    """Cooperate with this intake's publisher through the state commit only."""
    fd=os.open(value['pointer_path'].parent/'handoff.lock',os.O_RDWR|os.O_NOFOLLOW)
    try:
        info=os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid()
                or stat.S_IMODE(info.st_mode)!=0o600 or info.st_nlink!=1):
            raise ValueError('private source handoff lock required')
        fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
        unchanged(value)
        yield
    finally:os.close(fd)


class ExecutionRuntimeMismatch(ValueError):
    """Original source pins are valid, but this process is not that decoder."""


def producer_runtime(document,*,stage):
    """Verify source custody only; this does not authorize current execution."""
    deployment_raw=_private_file(Path(stage)/'deployment.json',262144)[0]
    deployment=loads(deployment_raw)
    if (sha256(deployment_raw).hexdigest()!=document['producer']['deployment_sha256']
            or deployment['code_revision']!=document['code_revision'] or deployment['stage']!=str(stage)):
        raise ValueError('original source producer differs')
    manifest=document['sources']['power_receipt']['runtime_manifest']
    if not isinstance(manifest,dict) or not 1<=len(manifest)<=128:
        raise ValueError('bounded original physical decoder manifest required')
    verify_runtime_files(manifest,stage=stage,deployment_sha256=document['producer']['deployment_sha256'])
    return manifest


def verified_runtime(document,*,stage):
    """Current execution requires byte-equal original physical decoder sources."""
    from household_pipeline import pipeline_runtime_manifest
    manifest=producer_runtime(document,stage=stage)
    if manifest!=pipeline_runtime_manifest(expanded=True,configured=True,measured=True):
        raise ExecutionRuntimeMismatch('source-only execution runtime differs from original')
    return manifest


def runtime_source_path(name,stage):
    """Bind both byte checks and ongoing file checks to the replay package."""
    if '..' in Path(name).parts:raise ValueError('original source-only runtime changed')
    if name.startswith('openhab/'):return Path(stage)/'sources'/name
    if name.startswith('companion/earthship_energy/'):
        import earthship_energy
        relative=name.removeprefix('companion/earthship_energy/')
        if relative and Path(relative).name==relative:
            return Path(earthship_energy.__file__).resolve().parent/relative
    raise ValueError('unrecognized original runtime namespace')


def verify_runtime_files(manifest,*,stage,deployment_sha256=None):
    from household_snapshot import _read
    if deployment_sha256 is not None and sha256(_private_file(Path(stage)/'deployment.json',262144)[0]).hexdigest()!=deployment_sha256:
        raise ValueError('original source producer changed during consumption')
    for name,pin in manifest.items():
        path=runtime_source_path(name,stage)
        if sha256(_read(path,262144)).hexdigest()!=pin:
            raise ValueError('original source-only runtime changed')


def source_snapshot(document,*,runtime_manifest,code_revision,now,original_replay=None):
    """Replay acquired facts and expiry only. No weather/thermal model required."""
    from .power_snapshot import replay_power_snapshot
    from .energy_configuration import PreparedEnergyConfiguration,project_energy_configuration
    from .state_sources import snapshot_from_legacy
    from .state_fields import build_household_snapshot
    v=validate(document);s=v['sources'];at=clock(now)
    if not clock(v['published_at'])<=at<clock(s['captured_at'])+timedelta(seconds=85):
        raise ValueError('source handoff opportunity expired or future')
    if original_replay is None:
        receipt=replay_power_snapshot(s['power_receipt'],runtime_manifest=runtime_manifest)
    else:
        from .source_handoff_replay import OriginalPowerReplay
        if not isinstance(original_replay,OriginalPowerReplay):raise ValueError('sealed original power replay required')
        receipt=original_replay.receipt_for(v)
        if receipt['runtime_manifest']!=runtime_manifest:raise ValueError('original replay runtime differs')
    base=snapshot_from_legacy(receipt['snapshot'],known_at=v['published_at'],code_revision=code_revision,
        include_unavailable=True,source_only=True).to_dict()
    config=PreparedEnergyConfiguration(canonical(s['energy_configuration']))
    if clock(config.to_dict()['created_at'])>clock(s['captured_at']):raise ValueError('future source configuration refused')
    projection=project_energy_configuration(config,as_of=at);bank=projection['bank']
    context=base['operating_context']
    if bank['status']=='declared' and bank.get('nominal_usable_kwh') is not None:
        original=config.to_dict()['bank_source']
        context['bank_configuration']=dict(status='declared',epoch_id=bank['epoch_id'],
            nominal_bank_kwh=bank['nominal_usable_kwh'],source_ref=original['sha256'],available_at=original['available_at'])
    return build_household_snapshot(observations=list(base['fields'].values()),estimates=[],
        entity_registry=base['entity_registry'],operating_context=context,as_of=now,known_at=now,
        temporal_policy=base['temporal_policy'],code_revision=code_revision,config_revision=base['config_revision'])
