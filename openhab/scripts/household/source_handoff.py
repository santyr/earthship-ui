"""Private source-only handoff; no forecast inference, acquisition or actuation.

The native cycle retains its acquired originals here. The existing shared-state
writer consumes them, retaining a still-valid old forecast without recentering it.
"""
from pathlib import Path
from datetime import timedelta
from hashlib import sha256
from contextlib import contextmanager
import fcntl, gzip, io, os, secrets, shutil, stat, zlib
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST
from household_observation import _directory, _private_file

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
            if len(result)>=9999:raise ValueError('source handoff entry budget exhausted')
            info=path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o600
                    or info.st_nlink!=1 or not 0<=info.st_size<=MAX_STORED_BYTES):
                raise ValueError('private bounded source inventory required')
            name=str(path.relative_to(root))
            result[name]=(info.st_dev,info.st_ino,info.st_mode,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
            used+=info.st_size
    guard();return result,used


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
        inventory,used=_inventory(root,originals,guard);entries=len(inventory)+1
        target=originals/(v['handoff_id']+('.json' if encoding=='plain' else '.json.gz'))
        try:existing=_private_file(target,MAX_STORED_BYTES)[0]
        except FileNotFoundError:existing=None
        if existing is not None:
            if _decoded(existing,encoding)!=raw:raise ValueError('immutable source handoff differs')
            encoded=existing  # Preserve an existing lossless encoding byte-for-byte.
        if entries+int(existing is None)+1>10000:raise ValueError('source handoff entry budget exhausted')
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
    path=root/'originals'/(p['handoff_id']+('.json' if encoding=='plain' else '.json.gz'));original=_private_file(path,MAX_STORED_BYTES)
    raw=_decoded(original[0],encoding);v=validate(loads(raw))
    if v['handoff_id']!=p['handoff_id'] or canonical(v)!=raw:raise ValueError('original handoff identity differs')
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


def verify_runtime_files(manifest,*,stage,deployment_sha256=None):
    from household_snapshot import _read
    if deployment_sha256 is not None and sha256(_private_file(Path(stage)/'deployment.json',262144)[0]).hexdigest()!=deployment_sha256:
        raise ValueError('original source producer changed during consumption')
    for name,pin in manifest.items():
        if name.startswith('openhab/'):
            path=Path(stage)/'sources'/name
        elif name.startswith('companion/earthship_energy/'):
            path=Path('/home/sat/Solar_PV/analytics/src')/name.removeprefix('companion/')
        else:raise ValueError('unrecognized original runtime namespace')
        if '..' in Path(name).parts or sha256(_read(path,262144)).hexdigest()!=pin:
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
