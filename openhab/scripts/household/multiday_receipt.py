"""Frozen same-state multiday candidate receipt; no publication or promotion.

The existing cycle supplies its verified shared state and original load/config.
Retention precedes prospective availability; replay uses the original clocks and
refuses a different source runtime. Historical dispatch must load that runtime.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta
from pathlib import Path
from hashlib import sha256
import sys
from .codec import canonical,loads,identity
from .state_fields import clock as instant
from .multiday_energy import evaluate_multiday_energy

SCHEMA='earthship-multiday-energy-receipt/v1'
SCHEMA_V2='earthship-multiday-energy-receipt/v2'
MAX_BYTES=2*1024**2
MAX_RUNTIME_SOURCE_FILES=176
# Owner-reported inverter load cutoff for forecast comparisons.
INVERTER_LOAD_CUTOFF_SOC_PCT=10.


def runtime_manifest():
    from household_snapshot import _household_source_paths,_read
    import earthship_energy
    root=Path(__file__).resolve().parents[1]
    roots=['household/multiday_receipt.py','household_snapshot.py','household_ac_load_model.py','household_ac_load_extension.py',
           'household_profiled_storage.py','household_pv_model.py','advisory_windows.py',
           'household_observation.py','household_ac_load_store.py','household_native_training.py']
    paths={'openhab/scripts/'+str(p.relative_to(root)):p for p in _household_source_paths(roots,scripts=root,max_sources=MAX_RUNTIME_SOURCE_FILES)}
    companion=Path(earthship_energy.__file__).resolve().parent
    paths.update({'companion/earthship_energy/'+name:companion/name for name in
        ('__init__.py','bms_evidence.py','ac_evidence.py','power_evidence.py','power_intervals.py','trough_assessment.py')})
    if len(paths)>MAX_RUNTIME_SOURCE_FILES:raise ValueError('bounded multiday source closure required')
    result={name:sha256(_read(path,262144)).hexdigest() for name,path in paths.items()}
    result['runtime/python-executable']=sha256(_read(Path(sys.executable).resolve(),64*1024**2)).hexdigest()
    result['runtime/America-Denver-zoneinfo']=sha256(_read(Path('/usr/share/zoneinfo/America/Denver'),262144)).hexdigest()
    result['runtime/python-version']=identity(dict(version=sys.version))
    return result


def _seal(*,state,load_source,evaluated_at,completed_at,manifest,cutoff_soc_pct,candidate,guard,forecast_snapshot=None):
    guard()
    if manifest!=runtime_manifest():raise ValueError('original multiday receipt runtime required')
    completed=instant(completed_at);evaluated=instant(evaluated_at)
    if not evaluated<=completed<=evaluated+timedelta(seconds=85):raise ValueError('bounded multiday computation clocks required')
    if candidate['valid_until'] is not None and completed>=instant(candidate['valid_until']):raise ValueError('multiday computation expired')
    result=dict(schema=SCHEMA,inputs=dict(state=state,load_source=load_source,evaluated_at=evaluated_at,
        completed_at=completed_at,cutoff_soc_pct=cutoff_soc_pct),runtime_manifest=manifest,candidate=candidate,
        issued=False,prospective_available_at=None,promotion_allowed=False,automatic_actuation=False)
    if forecast_snapshot is not None:
        result.update(schema=SCHEMA_V2);result['inputs']['forecast_snapshot']=forecast_snapshot
    result['receipt_id']=identity(result)
    if len(canonical(result))>MAX_BYTES:raise ValueError('bounded multiday receipt required')
    guard()
    if manifest!=runtime_manifest():raise ValueError('multiday receipt runtime changed')
    return loads(canonical(result))


def prepare(*,state,load_source,clock,guard=lambda:None,cutoff_soc_pct=INVERTER_LOAD_CUTOFF_SOC_PCT,forecast_snapshot=None):
    """Compute once; the completion clock is taken after the actual kernel."""
    evaluated=clock().isoformat();manifest=runtime_manifest();guard()
    candidate=evaluate_multiday_energy(state=state,load_source=load_source,now=evaluated,
        runtime_id=identity(manifest),cache={},guard=guard,cutoff_soc_pct=cutoff_soc_pct,forecast_snapshot=forecast_snapshot)
    completed=clock().isoformat()
    receipt=_seal(state=state,load_source=load_source,evaluated_at=evaluated,completed_at=completed,
        manifest=manifest,cutoff_soc_pct=cutoff_soc_pct,candidate=candidate,guard=guard,forecast_snapshot=forecast_snapshot)
    if receipt['candidate']!=candidate:raise ValueError('multiday receipt computation differs')
    return receipt


def replay(receipt,*,guard=lambda:None):
    if (not isinstance(receipt,dict) or len(canonical(receipt))>MAX_BYTES or receipt.get('schema') not in (SCHEMA,SCHEMA_V2)
            or receipt.get('receipt_id')!=identity({k:v for k,v in receipt.items() if k!='receipt_id'})):
        raise ValueError('original identified multiday receipt required')
    guard()
    if receipt['runtime_manifest']!=runtime_manifest():raise ValueError('original multiday receipt runtime required')
    inputs=receipt['inputs']
    expected={'state','load_source','evaluated_at','completed_at','cutoff_soc_pct'}|({'forecast_snapshot'} if receipt['schema']==SCHEMA_V2 else set())
    if set(inputs)!=expected or receipt['schema']==SCHEMA_V2 and inputs['forecast_snapshot'] is None:
        raise ValueError('closed original multiday receipt inputs required')
    candidate=evaluate_multiday_energy(state=inputs['state'],load_source=inputs['load_source'],now=inputs['evaluated_at'],
        runtime_id=identity(receipt['runtime_manifest']),cache={},guard=guard,cutoff_soc_pct=inputs['cutoff_soc_pct'],forecast_snapshot=inputs.get('forecast_snapshot'))
    result=_seal(state=inputs['state'],load_source=inputs['load_source'],evaluated_at=inputs['evaluated_at'],
        completed_at=inputs['completed_at'],manifest=receipt['runtime_manifest'],cutoff_soc_pct=inputs['cutoff_soc_pct'],candidate=candidate,guard=guard,forecast_snapshot=inputs.get('forecast_snapshot'))
    if canonical(result)!=canonical(receipt):raise ValueError('original multiday receipt differs')
    return result


def retain(receipt,*,store,clock,reserve,guard=lambda:None,read_retained_receipt=None):
    """Retain original source/receipt bytes, then timestamp actual availability.

    The caller's existing archive budget owns admission. The marker identifies a
    private prospective candidate, never an operational forecast or model choice.
    """
    from household_native_training import directory
    from household_ac_load_store import _immutable
    from household_observation import _private_file
    from household_snapshot import _read
    import earthship_energy
    replay(receipt,guard=guard)
    root=Path(__file__).resolve().parents[1];companion=Path(earthship_energy.__file__).resolve().parent
    sources={}
    for name,pin in receipt['runtime_manifest'].items():
        if name.startswith('runtime/'):continue
        path=companion/name.split('companion/earthship_energy/',1)[1] if name.startswith('companion/') else root.parent.parent/name
        raw=_read(path,262144)
        if sha256(raw).hexdigest()!=pin:raise ValueError('multiday source custody differs')
        sources[name]=raw.decode('utf-8')
    package=dict(schema='earthship-multiday-runtime-source/v1',runtime_manifest=receipt['runtime_manifest'],sources=sources)
    package_raw=canonical(package);raw=canonical(receipt)
    if len(package_raw)>16*1024**2:raise ValueError('bounded multiday runtime source package required')
    base=Path(store);packages=base/'packages';forecasts=base/'forecasts'
    package_path=packages/(sha256(package_raw).hexdigest()+'.multiday-source-v1.json')
    suffix='.multiday-energy-v2.json' if receipt['schema']==SCHEMA_V2 else '.multiday-energy-v1.json'
    receipt_path=forecasts/(sha256(raw).hexdigest()+suffix)
    marker_path=forecasts/(receipt['receipt_id']+'.multiday-retention-v2.json')
    try:prior_raw=_private_file(marker_path,32768)[0]
    except FileNotFoundError:prior_raw=None
    if prior_raw is not None:
        prior=loads(prior_raw);validate_retention(prior,receipt=receipt,package=package,store=base)
        previous_receipt = (None if read_retained_receipt is None else
                            read_retained_receipt(marker_path, sha256(prior_raw).hexdigest(), guard))
        if previous_receipt is None:
            previous_receipt = _private_file(receipt_path,MAX_BYTES)[0]
        if (previous_receipt!=raw or _private_file(package_path,16*1024**2)[0]!=package_raw):
            raise ValueError('original retained multiday bytes differ')
        guard();return prior
    guard();reserve(len(package_raw)+len(raw)+16384)
    directory(base);directory(packages);directory(forecasts)
    _immutable(package_path,package_raw);_immutable(receipt_path,raw)
    if _private_file(package_path,16*1024**2)[0]!=package_raw or _private_file(receipt_path,MAX_BYTES)[0]!=raw:
        raise ValueError('retained multiday readback differs')
    guard()
    if runtime_manifest()!=receipt['runtime_manifest']:raise ValueError('retained multiday runtime changed')
    available=clock().isoformat()
    until=receipt['candidate']['valid_until']
    fresh=until is not None and instant(available)<instant(until)
    if instant(available)<instant(receipt['inputs']['completed_at']):raise ValueError('multiday retention clock regressed')
    marker=dict(schema='earthship-retained-multiday-candidate/v2',receipt_id=receipt['receipt_id'],candidate_id=receipt['candidate']['candidate_id'],
        receipt_path=str(receipt_path),receipt_bytes_sha256=sha256(raw).hexdigest(),runtime_source_path=str(package_path),runtime_source_bytes_sha256=sha256(package_raw).hexdigest(),
        available_at=available,available_while_fresh=fresh,population='prospective_candidate',operationally_selected=False,automatic_actuation=False)
    marker['retention_id']=identity(marker);marker_raw=canonical(marker)
    guard();reserve(len(marker_raw)+16384)
    path=marker_path;_immutable(path,marker_raw)
    if _private_file(path,32768)[0]!=marker_raw:raise ValueError('multiday retention marker readback differs')
    guard();return loads(marker_raw)



def prepare_from_cycle(*,state,plan,profiled,clock,guard=lambda:None):
    """Use the existing cycle's exact plan/profile, without reacquiring inputs."""
    for value in (plan,profiled):
        if (not isinstance(value,dict) or value.get('receipt_sha256')!=identity({k:v for k,v in value.items() if k!='receipt_sha256'})):
            raise ValueError('original cycle multiday parents required')
    if profiled['inputs']['plan_receipt_sha256']!=plan['receipt_sha256']:raise ValueError('multiday cycle plan differs')
    demand=next((p for p in state['forecast']['products'] if p['target']=='household_demand'),None)
    if demand is None or not {plan['receipt_sha256'],profiled['receipt_sha256']}<=set(demand['parent_ids']):
        raise ValueError('multiday shared cycle parents differ')
    original_id=plan['inputs']['snapshot']['snapshot_id']
    configuration=plan['inputs']['source_contexts'][original_id]['energy_configuration']
    source=profiled['inputs']['load_source']
    load=None if source is None else dict(profile=source['artifact']['profile'],forecast=profiled['output']['load_forecast'],configuration=configuration)
    return prepare(state=state,load_source=load,clock=clock,guard=guard)


_VALIDATED_SOURCES = ContextVar('retained_multiday_source_digests', default=None)
_MAX_VALIDATED_SOURCES = 32


@contextmanager
def retained_source_validations():
    """Share only the source and manifest hashes during a single retention pass."""
    token = _VALIDATED_SOURCES.set(set())
    try:
        yield
    finally:
        _VALIDATED_SOURCES.reset(token)


def _source_digest(package, manifest):
    """Always hash the reopened bytes. Reuse the pure package check on exact matches."""
    limit = 16 * 1024**2
    seen = _VALIDATED_SOURCES.get()
    raw = package if type(package) is bytes else None
    if raw is not None:
        if len(raw) > limit:
            raise ValueError('original multiday source package differs')
        key = (sha256(raw).hexdigest(), identity(manifest))
        if seen is not None and key in seen:
            return key[0]
        package = loads(raw)
    if (not isinstance(package, dict) or set(package) != {'schema', 'runtime_manifest', 'sources'}
            or package['schema'] != 'earthship-multiday-runtime-source/v1'
            or package['runtime_manifest'] != manifest or not isinstance(package['sources'], dict)
            or len(package['sources']) > MAX_RUNTIME_SOURCE_FILES):
        raise ValueError('original multiday source package differs')
    encoded = canonical(package)
    if len(encoded) > limit or (raw is not None and raw != encoded):
        raise ValueError('original multiday source package differs')
    if set(package['sources']) != {k for k in manifest if not k.startswith('runtime/')}:
        raise ValueError('complete retained multiday sources required')
    for name, text in package['sources'].items():
        if (not isinstance(text, str) or len(text.encode()) > 262144
                or sha256(text.encode()).hexdigest() != manifest[name]
                or Path(name).is_absolute() or '..' in Path(name).parts
                or not name.startswith(('openhab/scripts/', 'companion/earthship_energy/'))):
            raise ValueError('literal retained multiday source bytes differ')
    if raw is None:
        return sha256(encoded).hexdigest()
    if seen is not None and len(seen) < _MAX_VALIDATED_SOURCES:
        seen.add(key)
    return key[0]


def validate_retention(marker,*,receipt,package,store):
    """Check custody from a structured package or its exact canonical file bytes."""
    fields=set('schema receipt_id candidate_id receipt_path receipt_bytes_sha256 runtime_source_path runtime_source_bytes_sha256 available_at available_while_fresh population operationally_selected automatic_actuation retention_id'.split())
    if (not isinstance(marker,dict) or set(marker)!=fields or len(canonical(marker))>32768
            or marker['schema'] not in ('earthship-retained-multiday-candidate/v1','earthship-retained-multiday-candidate/v2')
            or marker['retention_id']!=identity({k:v for k,v in marker.items() if k!='retention_id'})
            or marker['population']!='prospective_candidate' or marker['operationally_selected'] is not False or marker['automatic_actuation'] is not False):
        raise ValueError('original identified multiday retention marker required')
    if not isinstance(receipt,dict):
        raise ValueError('original retained multiday receipt required')
    raw = canonical(receipt)
    if (len(raw)>MAX_BYTES or receipt.get('schema') not in (SCHEMA,SCHEMA_V2)
            or receipt.get('receipt_id')!=identity({k:v for k,v in receipt.items() if k!='receipt_id'})
            or receipt.get('issued') is not False or receipt.get('prospective_available_at') is not None
            or receipt.get('promotion_allowed') is not False or receipt.get('automatic_actuation') is not False):
        raise ValueError('original retained multiday receipt required')
    candidate=receipt['candidate']
    if candidate.get('candidate_id')!=identity({k:v for k,v in candidate.items() if k!='candidate_id'}):raise ValueError('original retained candidate differs')
    if receipt['schema']==SCHEMA_V2:
        original=receipt['inputs'].get('forecast_snapshot')
        from .state_fields import restore_shared_snapshot
        restore_shared_snapshot(original)
        if (candidate.get('schema')!='earthship-multiday-energy-candidate/v2' or
                candidate.get('forecast_input_snapshot_id')!=original['snapshot_id'] or
                original['snapshot_id']!=receipt['inputs']['state']['forecast']['input_snapshot_id']):
            raise ValueError('original multiday forecast snapshot differs')
    manifest=receipt['runtime_manifest']
    if (candidate.get('runtime_id')!=identity(manifest) or candidate.get('state_id')!=receipt['inputs']['state']['state_id']
            or candidate.get('bundle_id')!=receipt['inputs']['state']['forecast']['bundle_id']):raise ValueError('retained multiday runtime/state binding differs')
    source_pin = _source_digest(package, manifest)
    receipt_pin = sha256(raw).hexdigest()
    base = Path(store)
    suffix='.multiday-energy-v2.json' if receipt['schema']==SCHEMA_V2 else '.multiday-energy-v1.json'
    expected=dict(receipt_id=receipt['receipt_id'],candidate_id=candidate['candidate_id'],receipt_bytes_sha256=receipt_pin,
        runtime_source_bytes_sha256=source_pin,receipt_path=str(base/'forecasts'/(receipt_pin+suffix)),
        runtime_source_path=str(base/'packages'/(source_pin+'.multiday-source-v1.json')))
    if any(marker[k]!=v for k,v in expected.items()):raise ValueError('retained multiday custody binding differs')
    at=instant(marker['available_at']);completed=instant(receipt['inputs']['completed_at']);until=candidate['valid_until']
    if at<completed or type(marker['available_while_fresh']) is not bool or marker['available_while_fresh']!=(until is not None and at<instant(until)):
        raise ValueError('original multiday availability clock differs')
    return marker
