"""Bounded, read-only retirement proof shared by packaging and final handoff.

Unknown frozen consumer policies retain their stage. No archived record is
removed. A proof never grants permission to discard an unobserved dependency.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import time
from household.codec import canonical, loads, identity
from household.control_contracts import instant
from household.evidence import digest
from household_dispatch_validation import MAX_HISTORICAL_SCORE_SELECTIONS

SCHEMA='earthship-native-history-retirement/v1'
CACHE_READ_MIN_BYTES=64*1024
HISTORY_INVENTORY_SECONDS = 45
# Assess the current serving stage together with the full historical dispatch.
MAX_HISTORY_PARTITION=MAX_HISTORICAL_SCORE_SELECTIONS+1
POLICIES=tuple('openhab/scripts/'+p for p in (
    'thermal_model/native_operational_io.py','native_thermal_live.py',
    'household_forecast_score.py','household_retained_native_score.py',
    'household_battery_score.py','household_solar_score.py','household_profiled_score.py',
    'household_pv_score.py','household_profiled_state.py','household_energy_state.py',
    'household_observation.py'))
# The exact eleven-source snapshots below preserve the original retention
# windows and consumers. Packed reads do not change native archive-selection
# suffixes, UTC folders, or original auxiliary-index dependencies.
PACKED_RETENTION_POLICY='40f7ddbf77386bbbfef5767256eb61926334133400b15d6f4c788d125c116ada'
REVIEWED_PACKED_PREDECESSORS=frozenset({
    'e5a799510f17240b3a4a64f7630af1562144525d83cebb28743489c5f4fa3c93',
    # Frozen November 1 and November 3 policies. The retained reader pin
    # differs; the retained archive walk and original dependency windows match.
    '148c4543a5ef8af12d7474132d39d5d6d5b23f76e221a5a9353b9d314bc77c92',
    '66e460621c4ad6f9cd1ba4214db7937ff1af8e177bb3817b96f445c644d0015e',
    '42eaf32a34c1073d5c46ab845cd45f8a581ffcd60a559c34e3ae41f0bad870aa',
    'c1a14c88ac940d7a45e7e700ba6bb63ab7ed399ec77945e329083f831cc30f03',
    '01a1435ed10a4ac59193aee10203c296c22ebfdd980dfdd4ad0219ac82223ba3',
})
CURRENT_RETENTION_POLICY='346e5626747e0e84534eaf7376188a3dfd6f1b07f49a52c93bec6cea74861b6a'
REVIEWED_CURRENT_PREDECESSORS=frozenset({
    '148c4543a5ef8af12d7474132d39d5d6d5b23f76e221a5a9353b9d314bc77c92',
    '66e460621c4ad6f9cd1ba4214db7937ff1af8e177bb3817b96f445c644d0015e',
    'e5a799510f17240b3a4a64f7630af1562144525d83cebb28743489c5f4fa3c93',
    PACKED_RETENTION_POLICY,
    # The December 5 comparison replayed these exact archived assessors and
    # the current inventory at the same cutoffs. Both retained the same
    # original input bytes and identified the same eligible cohort members.
    '265bc4f76b11597a90485d8042aee7a77d8ca88f237a09af516b487e77269663',
    '770776b0f24a442f75db5df9bba4fbda32016039ce7b2455008fb5661dca3919',
    'abddf2436dae9f14fc1e52926a5087012f35facd0e03699d2d55f00649676fce',
    'c31a0d922b3943e189b5f65b1cbeacbb62ed324bb141435f3b82fb12d5940728',
    'd09393ef41f0e7fa8bfa3ef62490f55c53c4a753ded3b9588f89f58934ca5ae6',
})
REVIEWED_POLICY_TRANSITIONS={
    PACKED_RETENTION_POLICY:REVIEWED_PACKED_PREDECESSORS,
    CURRENT_RETENTION_POLICY:REVIEWED_CURRENT_PREDECESSORS,
}
STORES={
    'battery-outcomes':('earthship-household-battery-sample-index/v1','plan','.household-model-plan-v6.json',False),
    'energy-outcomes':('earthship-household-solar-storage-samples/v1','forecast','.household-energy-forecast-v1.json',False),
    'profiled-energy-outcomes':('earthship-household-profiled-energy-samples/v1','forecast','.household-profiled-energy-v1.json',True),
    'captured-pv-outcomes':('earthship-household-captured-pv-samples/v1','forecast','.household-energy-forecast-v1.json',True)}


def index_dependencies(index,*,store,now):
    schema,kind,suffix,compact=STORES[store.name]
    if (not isinstance(index,dict) or set(index)!={'schema','samples'} or index['schema']!=schema or
            not isinstance(index['samples'],dict) or len(index['samples'])>192):
        raise ValueError('bounded original auxiliary sample index required')
    needed=set()
    fields={kind+'_path',kind+'_sha256',kind+'_receipt_sha256','issued_at','cohort_id','retry_after'}
    fields|={'sample_sha256','score_file_sha256'} if compact else {'score_path'}
    for hour,ref in index['samples'].items():
        at=instant(hour)
        if at!=at.replace(minute=0,second=0,microsecond=0) or at>now:raise ValueError('original UTC sample hour required')
        # The PV consumer checks solar row shape even before its age skip.
        if store.name=='energy-outcomes' and (not isinstance(ref,dict) or set(ref)!=fields):raise ValueError('closed solar reference required')
        if at<now-timedelta(days=7):continue
        if not isinstance(ref,dict) or set(ref)!=fields:raise ValueError('closed auxiliary reference required')
        for key in (kind+'_sha256',kind+'_receipt_sha256','cohort_id'):digest(ref[key])
        issue=instant(ref['issued_at'])
        path=Path(ref[kind+'_path'])
        if (not path.is_absolute() or path.resolve()!=path or path.parent.name!='evidence' or
                path.name!=ref[kind+'_sha256']+suffix or issue>now or
                issue.replace(minute=0,second=0,microsecond=0)!=at):raise ValueError('original auxiliary binding differs')
        if ref['retry_after'] is not None and not issue<=instant(ref['retry_after'])<=now+timedelta(minutes=30):raise ValueError('bounded original retry required')
        if compact:
            if (ref['sample_sha256'] is None)!=(ref['score_file_sha256'] is None):raise ValueError('complete original score pair required')
            if ref['sample_sha256'] is not None:
                digest(ref['sample_sha256']);digest(ref['score_file_sha256'])
        elif ref['score_path'] is not None and Path(ref['score_path']).parent!=store:raise ValueError('owned original score required')
        needed.add(str(path.parent.parent))
    return needed



def _release_read_cache(path,original):
    """Hint away completed large immutable audit reads; preserve all custody.

    This affects clean kernel cache only, never file contents. Hot indexes and
    small metadata keep their normal cache. Unsupported advisory I/O falls back
    to the same guarded reader and unchanged hard memory ceiling.
    """
    import re
    advise=getattr(os,'posix_fadvise',None);drop=getattr(os,'POSIX_FADV_DONTNEED',None)
    if (original.st_size<CACHE_READ_MIN_BYTES or re.fullmatch(r'[0-9a-f]{64}\..+',path.name) is None
            or advise is None or drop is None):return
    identity=lambda info:(info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_nlink,
        info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    expected=identity(original)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    try:
        if identity(os.fstat(fd))!=expected or identity(path.lstat())!=expected:
            raise ValueError('history original changed before cache advice')
        try:advise(fd,0,0,drop)
        except OSError:pass  # Cache advice never substitutes for source validation.
        if identity(os.fstat(fd))!=expected or identity(path.lstat())!=expected:
            raise ValueError('history original changed during cache advice')
    finally:os.close(fd)

class Inventory:
    def __init__(self, guard):
        self.guard = guard
        self.files = {}
        self.directories = {}
        self.absent = []
        self.memberships = {}
        self.validated_json = set()
        self.deadline = time.monotonic() + HISTORY_INVENTORY_SECONDS

    def check(self):
        self.guard()
        if time.monotonic() >= self.deadline:
            raise TimeoutError('history proof inventory deadline exceeded')
        if len(self.files) > 100000:
            raise ValueError('bounded history proof inventory exceeded')
    def directory(self,path,*,optional=False):
        self.check();path=Path(path)
        if not path.exists() and not path.is_symlink():
            if optional:self.absent.append(str(path));return None
            raise ValueError('missing original history directory')
        info=path.lstat()
        if not path.is_absolute() or path.resolve()!=path or not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o022:
            raise ValueError('owned history directory required')
        self.directories[str(path)]=[info.st_dev,info.st_ino,info.st_mode,info.st_uid]
        return path
    def read(self,path,maximum=262144,*,optional=False,decode=True,validate_only=False):
        from thermal_model.runtime_bundle import _owned_bytes
        path = Path(path)
        self.directory(path.parent)
        if not path.exists() and not path.is_symlink() and optional:self.absent.append(str(path));return None
        raw=_owned_bytes(path,maximum);info=path.lstat()
        self.files[str(path)]=dict(sha256=sha256(raw).hexdigest(),identity=[info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns])
        _release_read_cache(path,info)
        if not decode:
            if validate_only:raise ValueError('JSON validation requires decoding')
            return raw
        pin=self.files[str(path)]['sha256']
        # Every call still rereads stable owned bytes and records their identity.
        # Only repeated JSON parsing is omitted, within this bounded invocation.
        if validate_only and pin in self.validated_json:return None
        value=loads(raw);self.validated_json.add(pin)
        return None if validate_only else value
    def entries(self,path,maximum):
        directory=self.directory(path)
        result=[]
        with os.scandir(directory) as entries:
            for count,entry in enumerate(entries):
                self.check()
                if count>=maximum:raise ValueError('bounded original history directory inventory required')
                result.append(Path(entry.path))
        self.memberships[str(path)]=[p.name for p in sorted(result)]
        return sorted(result)


def _installed_policy_sources():
    root=Path(__file__).resolve().parents[2]
    return {name:sha256((root/name).read_bytes()).hexdigest() for name in POLICIES}


def _policy(record):
    actual=_installed_policy_sources()
    snapshot={name:record['source_manifest'].get(name) for name in POLICIES}
    return snapshot==actual or identity(snapshot) in REVIEWED_POLICY_TRANSITIONS.get(identity(actual), ())


def assess(references,*,now,guard,state_root=None):
    import household_cycle_deploy as deploy
    now=instant(now.isoformat());refs=list(references)
    if len(refs)>MAX_HISTORY_PARTITION or len({r['stage'] for r in refs})!=len(refs):raise ValueError('bounded unique history selections required')
    inv=Inventory(guard);needed=set();roots=set();policies={};settings_by_stage={}
    for ref in refs:
        stage=Path(ref['stage']);digest(ref['deployment_sha256'])
        manifest=inv.read(stage/'deployment.json',131072)
        if inv.files[str(stage/'deployment.json')]['sha256']!=ref['deployment_sha256']:raise ValueError('original history deployment pin differs')
        record=deploy.verify_stage(stage,expected_deployment_sha256=ref['deployment_sha256'])
        policies[str(stage)]={name:record['source_manifest'].get(name) for name in POLICIES}
        if not _policy(record):
            needed.add(str(stage));continue
        cycle=inv.read(stage/'cycle.json',8192);settings=inv.read(cycle['forecast_config'],8192)
        roots.add(settings['evidence_directory'])
        # Keep all eligible metadata hints, not only the three hourly winners.
        # Decode originals as well: mtime alone can never establish expiry.
        for path in inv.entries(stage/'evidence',20000):
            suffix=next((s for s in ('.household-model-plan-v6.json','.household-energy-forecast-v1.json','.household-profiled-energy-v1.json') if path.name.endswith(s)),None)
            if suffix is None:continue
            value=inv.read(path,2097152)
            if path.name!=inv.files[str(path)]['sha256']+suffix:raise ValueError('original auxiliary filename differs')
            if suffix=='.household-model-plan-v6.json':issue=instant(value['inputs']['snapshot']['as_of'])
            elif suffix=='.household-energy-forecast-v1.json':issue=instant(value['output']['array_pv']['origin'])
            else:
                pin=digest(value['inputs']['original_energy_document_sha256']);energy=inv.read(path.parent/(pin+'.household-energy-forecast-v1.json'))
                if energy['receipt_sha256']!=value['inputs']['original_energy_receipt_sha256']:raise ValueError('profile original energy differs')
                issue=instant(energy['output']['array_pv']['origin'])
            stamp=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc)
            # This is a retirement proof, not forecast admission. A preissued
            # candidate or a concurrent write after the assessment clock cannot
            # establish expiry; retain its stage without moving that clock.
            # Continue checking every original dependency below.
            if suffix!='.household-model-plan-v6.json':
                energy=value if suffix=='.household-energy-forecast-v1.json' else energy
                pin=digest(energy['inputs']['plan_document_sha256']);plan_path=path.parent/(pin+'.household-model-plan-v6.json');inv.read(plan_path,2097152,validate_only=True)
                if inv.files[str(plan_path)]['sha256']!=pin:raise ValueError('original auxiliary plan differs')
            if max(issue,stamp)>=now-timedelta(days=7):needed.add(str(stage))
    if not roots:
        return dict(schema=SCHEMA,assessed_at=now.isoformat(),references=refs,retained=refs,retired=[],policies=policies,files=inv.files,directories=inv.directories,absent=[],state_root=str(state_root or Path.home()/'.local/state/household-intel'),archives_modified=False,automatic_actuation=False)
    binding_fields={'schema','capture_sha256','artifact_sha256','runtime_sha256','issued_at','stage','deployment_sha256','model_receipt_path','model_receipt_sha256','automatic_actuation','binding_sha256'}
    for root in sorted(roots):
        inv.directory(root)
        for offset in range(3):
            folder=Path(root)/('origins-'+(now-timedelta(days=offset)).strftime('%Y%m%d'))
            if inv.directory(folder,optional=True) is None:continue
            entries=inv.entries(folder,20000);bindings={};deliveries=[]
            for path in entries:
                if path.name.endswith('.native-serving-model-binding-v1.json'):
                    value=inv.read(path,8192)
                    if (set(value)!=binding_fields or value['schema']!='earthship-native-serving-model-binding/v1' or value['automatic_actuation'] is not False or
                        identity({k:v for k,v in value.items() if k!='binding_sha256'})!=value['binding_sha256'] or
                        path.name!=digest(value['capture_sha256'])+'.native-serving-model-binding-v1.json'):raise ValueError('original native binding differs')
                    at=instant(value['issued_at'])
                    if at>now or folder.name!='origins-'+at.strftime('%Y%m%d'):raise ValueError('original native binding date differs')
                    key=dict(stage=value['stage'],deployment_sha256=digest(value['deployment_sha256']))
                    if key not in refs:raise ValueError('native binding requires unowned selection')
                    if value['stage'] not in settings_by_stage:
                        cycle=inv.read(Path(value['stage'])/'cycle.json',8192)
                        settings_by_stage[value['stage']]=inv.read(cycle['forecast_config'],8192)
                    settings=settings_by_stage[value['stage']]
                    if any(value[k]!=settings[k] for k in ('artifact_sha256','runtime_sha256','model_receipt_path','model_receipt_sha256')):
                        raise ValueError('original native model binding differs')
                    bindings[value['capture_sha256']]=value;needed.add(value['stage'])
                elif path.name.endswith('.native-provisional-delivery-v2.json'):
                    value=inv.read(path,65536);deliveries.append(value)
                    fields={'schema','issued_at','capture_path','capture_sha256','artifact_sha256','runtime_sha256','geometry_series_sha256','receipts','delivery_sha256'}
                    if set(value)!=fields or value['schema']!='earthship-provisional-thermal-delivery/v2':raise ValueError('closed original native delivery required')
                    if identity({k:v for k,v in value.items() if k!='delivery_sha256'})!=value['delivery_sha256'] or path.name!=value['delivery_sha256']+'.native-provisional-delivery-v2.json':raise ValueError('original native delivery differs')
            if len(bindings)>4096 or len(deliveries)>1024:raise ValueError('bounded native history required')
            for value in deliveries:
                binding=bindings.get(value['capture_sha256'])
                if binding is None or any(binding[k]!=value[k] for k in ('issued_at','artifact_sha256','runtime_sha256')):raise ValueError('missing or changed original delivery binding')
                path=Path(value['capture_path'])
                if path.parent!=folder:raise ValueError('original capture outside delivery archive')
                capture=inv.read(path,32000000)
                if capture['capture_sha256']!=value['capture_sha256'] or identity({k:v for k,v in capture.items() if k!='capture_sha256'})!=capture['capture_sha256']:
                    raise ValueError('original native capture binding differs')
    state=Path(state_root) if state_root is not None else Path.home()/'.local/state/household-intel'
    inv.directory(state)
    for name in STORES:
        store=state/name
        if inv.directory(store,optional=True) is None:continue
        index=inv.read(store/'samples.json',optional=True)
        if index is None:continue
        required=index_dependencies(index,store=store,now=now)
        if not required<={r['stage'] for r in refs}:raise ValueError('auxiliary index requires unowned selection')
        needed|=required
        for hour,ref in index['samples'].items():
            if instant(hour)<now-timedelta(days=7):continue
            kind=STORES[name][1];path=Path(ref[kind+'_path']);value=inv.read(path,2097152)
            if inv.files[str(path)]['sha256']!=ref[kind+'_sha256'] or value['receipt_sha256']!=ref[kind+'_receipt_sha256']:raise ValueError('auxiliary indexed original differs')
            energy=value
            if name=='profiled-energy-outcomes':
                pin=digest(value['inputs']['original_energy_document_sha256'])
                energy_path=path.parent/(pin+'.household-energy-forecast-v1.json');energy=inv.read(energy_path)
                if inv.files[str(energy_path)]['sha256']!=pin or energy['receipt_sha256']!=value['inputs']['original_energy_receipt_sha256']:raise ValueError('indexed profiled energy dependency differs')
            if name!='battery-outcomes':
                pin=digest(energy['inputs']['plan_document_sha256']);plan_path=path.parent/(pin+'.household-model-plan-v6.json');inv.read(plan_path,2097152,validate_only=True)
                if inv.files[str(plan_path)]['sha256']!=pin:raise ValueError('indexed original plan dependency differs')
            if 'score_path' in ref and ref['score_path'] is not None:inv.read(ref['score_path'],2097152)
            if ref.get('sample_sha256') is not None:
                suffix='.profiled-energy-sample-v1.json' if name=='profiled-energy-outcomes' else '.captured-pv-verified-v1.json'
                sample=store/(ref['sample_sha256']+suffix);sample_value=inv.read(sample,32768)
                raw_suffix='.profiled-energy-outcome-v1.json.gz' if name=='profiled-energy-outcomes' else '.captured-pv-outcome-v1.json.gz'
                raw=store/(ref['score_file_sha256']+raw_suffix);inv.read(raw,32000000,decode=False)
                if inv.files[str(raw)]['sha256']!=ref['score_file_sha256']:raise ValueError('indexed compact score dependency differs')
                if name=='profiled-energy-outcomes':
                    from household_profiled_samples import validate_sample
                    sample_value=validate_sample(sample_value)
                    if (inv.files[str(sample)]['sha256']!=ref['sample_sha256'] or
                        sample_value['profiled_receipt_sha256']!=ref['forecast_receipt_sha256'] or
                        sample_value['output']['cohort_id']!=ref['cohort_id'] or
                        sample_value['output']['origin']['issued_at']!=ref['issued_at']):
                        raise ValueError('indexed compact profile sample binding differs')
                else:
                    from household_pv_samples import validate_sample
                    sample_value=validate_sample(sample_value)
                    if (sample_value['sample_sha256']!=ref['sample_sha256'] or
                        sample_value['inputs']['energy_document_sha256']!=ref['forecast_sha256'] or
                        sample_value['inputs']['energy_receipt_sha256']!=ref['forecast_receipt_sha256'] or
                        sample_value['output']['cohort_id']!=ref['cohort_id'] or
                        sample_value['output']['prediction_context']['issued_at']!=ref['issued_at']):
                        raise ValueError('indexed compact PV sample binding differs')
    retained=[r for r in refs if r['stage'] in needed]
    return dict(schema=SCHEMA,assessed_at=now.isoformat(),references=refs,retained=retained,
        retired=[r for r in refs if r not in retained],policies=policies,files=inv.files,directories=inv.directories,
        absent=sorted(set(inv.absent)),memberships=inv.memberships,state_root=str(state),archives_modified=False,automatic_actuation=False)


def validate_partition(proof):
    fields={'schema','assessed_at','references','retained','retired','policies','files','directories',
        'absent','state_root','archives_modified','automatic_actuation'}
    if (not isinstance(proof,dict) or set(proof) not in (fields,fields|{'memberships'},fields|{'retained_files'},fields|{'memberships','retained_files'}) or proof['schema']!=SCHEMA or
        proof['archives_modified'] is not False or proof['automatic_actuation'] is not False or
        any(not isinstance(proof[key],dict) for key in ('policies','files','directories')) or
        not isinstance(proof['absent'],list) or not isinstance(proof.get('memberships',{}),dict) or
        not isinstance(proof.get('retained_files',{}),dict) or
        not isinstance(proof['state_root'],str) or not Path(proof['state_root']).is_absolute()):
        raise ValueError('closed history retirement proof required')
    indexes={str(Path(proof['state_root'])/name/'samples.json') for name in STORES}
    if set(proof.get('retained_files',{}))&(set(proof['files'])|indexes):
        raise ValueError('separate immutable retained history files required')
    def keys(rows):
        if not isinstance(rows,list) or len(rows)>MAX_HISTORY_PARTITION:raise ValueError('bounded history partition required')
        result=set();stages=set()
        for row in rows:
            if not isinstance(row,dict) or set(row)!={'stage','deployment_sha256'} or not isinstance(row['stage'],str):
                raise ValueError('closed history partition reference required')
            path=Path(row['stage'])
            if not path.is_absolute() or path.resolve()!=path:raise ValueError('owned history partition path required')
            key=(row['stage'],digest(row['deployment_sha256']))
            if row['stage'] in stages:raise ValueError('unique history partition references required')
            result.add(key);stages.add(row['stage'])
        return result
    references=keys(proof['references']);retained=keys(proof['retained']);retired=keys(proof['retired'])
    if retained&retired or retained|retired!=references:
        raise ValueError('disjoint exhaustive history partition required')


def _retain_immutable(files,current,inventory):
    """Carry superseded originals through the same bounded current inventory."""
    inventory.files.update(current['files']);retained={}
    for path,expected in files.items():
        actual=current['files'].get(path)
        if actual is None:
            if Path(path).lstat().st_size!=expected['identity'][5]:
                raise ValueError('original history dependency changed or missing')
            inventory.read(path,min(32000000,expected['identity'][5]),decode=False)
            actual=inventory.files[path];retained[path]=actual
        if actual!=expected:raise ValueError('original history dependency changed or missing')
    if retained:current['retained_files']=retained
    current['directories'].update(inventory.directories)
    inventory.check()


def revalidate(proof,*,now,guard):
    validate_partition(proof)
    if proof.get('schema')!=SCHEMA or instant(proof['assessed_at']).date()!=now.date() or instant(proof['assessed_at'])>now:raise ValueError('history proof clock changed')
    original=Inventory(guard)
    current=assess(proof['references'],now=now,guard=original.check,state_root=proof['state_root'])
    if current['policies']!=proof['policies']:raise ValueError('original history policy changed')
    if any(current['files'].get(path)!=value for path,value in proof['files'].items()):raise ValueError('original history dependency changed or missing')
    # These files can legitimately be absent from current index dependencies,
    # but their original bytes and identities remain mandatory until installed.
    _retain_immutable(proof.get('retained_files',{}),current,original)
    if any(current['directories'].get(path)!=value for path,value in proof['directories'].items()):raise ValueError('original history dependency changed or missing')
    for path,names in proof.get('memberships',{}).items():
        if not set(names)<=set(current.get('memberships',{}).get(path,[])):raise ValueError('original history inventory entry removed')
    if any(r not in proof['retained'] for r in current['retained']):raise ValueError('new history dependency requires retired selection')
    original.check();return current


def refresh(proof,*,now,guard):
    """Qualify a new retry proof; never amend or authorize the old package.

    Scoring replaces the four indexes. Their complete current rows and all
    dependencies must pass assess again, while every previously observed
    immutable dependency and the original retention boundary still hold.
    The returned proof is subject to ordinary strict final revalidation.
    """
    validate_partition(proof)
    if instant(proof['assessed_at']).date()!=now.date() or instant(proof['assessed_at'])>now:
        raise ValueError('history proof clock changed')
    original=Inventory(guard)
    current=assess(proof['references'],now=now,guard=original.check,state_root=proof['state_root'])
    if current['policies']!=proof['policies']:raise ValueError('original history policy changed')
    indexes={str(Path(proof['state_root'])/name/'samples.json') for name in STORES}
    if any(path not in current['files'] for path in indexes&set(proof['files'])):
        raise ValueError('original history index missing')
    immutable={path:value for path,value in proof['files'].items() if path not in indexes}
    immutable.update(proof.get('retained_files',{}))
    _retain_immutable(immutable,current,original)
    if any(current['directories'].get(path)!=value for path,value in proof['directories'].items()):
        raise ValueError('original history directory changed or missing')
    for path,names in proof.get('memberships',{}).items():
        if not set(names)<=set(current.get('memberships',{}).get(path,[])):
            raise ValueError('original history inventory entry removed')
    if any(row not in proof['retained'] for row in current['retained']):
        raise ValueError('new history dependency requires retired selection')
    original.check();return current


def _auxiliary_parent(proof, files):
    """Identify the container whose children are looked up only by name.

    assess() never enumerates the household root. Four exact store paths,
    including absent ones, are its only dependencies there. Sibling report
    writers atomically replace their own files under the same parent.
    """
    parent=proof.get('state_root')
    directories=proof['directories']
    if not parent or parent not in directories or parent in proof.get('memberships',{}):
        return None
    root=Path(parent)
    absent=set(proof['absent'])
    if any(os.path.dirname(path)==parent for path in files):
        return None
    children={str(root/name) for name in STORES}
    if any((p in directories)==(p in absent) for p in children):
        return None
    for paths in (directories,absent):
        if any(os.path.dirname(p)==parent and p not in children for p in paths):
            return None
    return parent


def snapshot_guard(proof):
    """Keep final independently scanned inputs fixed through file replacement.

    Preserve the identities of every directory, including the household root.
    Also preserve directory timestamps wherever membership or stored input
    matters. A changed input or a newly present store refuses this attempt.
    """
    directories={path:(Path(path).stat().st_mtime_ns,Path(path).stat().st_ctime_ns) for path in proof['directories']}
    files={**proof['files'],**proof.get('retained_files',{})}
    parent=_auxiliary_parent(proof,files)
    for path, names in proof.get('memberships', {}).items():
        # A publication between the inventory and the timestamp snapshot must
        # not associate the old members with the newer directory identity.
        expected = set(names)
        with os.scandir(path) as members:
            count = 0
            for member in members:
                if member.name not in expected:
                    raise ValueError('final history directory membership changed')
                count += 1
            if count != len(expected):
                raise ValueError('final history directory membership changed')

    def check():
        for path,expected in files.items():
            path=Path(path);info=path.lstat()
            actual=[info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns]
            if path.resolve()!=path or actual!=expected['identity']:raise ValueError('final history dependency changed')
        for path,expected in proof['directories'].items():
            info=Path(path).lstat()
            if ([info.st_dev,info.st_ino,info.st_mode,info.st_uid]!=expected or
                    (path!=parent and (info.st_mtime_ns,info.st_ctime_ns)!=directories[path])):
                raise ValueError('final history directory changed')
        for path in proof['absent']:
            if Path(path).exists() or Path(path).is_symlink():raise ValueError('final absent history dependency changed')
    check();return check
