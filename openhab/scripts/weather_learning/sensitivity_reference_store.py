"""Lossless sensitivity custody using registered common original references.

This transport never evaluates a model or reads today's selected inputs. The
literal original reference and byte digests reconstruct the original payload.
Consumer exclusion is mandatory throughout reconstruction; individual shared
file reads use the existing short reader lease. No collection authority follows.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import base64
from .contracts import canonical, identity, digest

PREPARATION_SCHEMA = 'earthship-shared-sensitivity-worker-preparation/v3'
REPORT_SCHEMA = 'earthship-compact-scenario-original/v3'
MAX_BYTES = 16 * 1024**2


@contextmanager
def reading_owner(root, *, owner=None, owner_exclusion=None, guard=lambda: None):
    """Borrow exact live ownership or acquire the existing consumer lock."""
    from openhab_runtime_io import SharedScoreLock
    root = Path(root)
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError('literal original sensitivity owner required')
    path = root / 'production-scenario-worker.lock'
    guard()
    if owner_exclusion is not None:
        # Older retained producers need no collector module for ordinary worker
        # ownership. Import this optional capability only when it is supplied.
        from household.state_archive_exclusion import OwnerExclusion
        if owner is not None or type(owner_exclusion) is not OwnerExclusion:
            raise ValueError('one live sensitivity ownership capability required')
        with owner_exclusion.borrow(path):
            yield None
        guard()
    elif owner is not None:
        if type(owner) is not SharedScoreLock or owner.path != path:
            raise ValueError('exact live sensitivity consumer owner required')
        owner.verify()
        try:
            yield owner
        finally:
            owner.verify(); guard()
    else:
        # Never create a lock as a side effect of reading retained originals.
        with SharedScoreLock(path) as held:
            yield held
        guard()


def _runtime(root, reference, *, binding, guard):
    from .scenario_retention import _read, _unzip
    from household.codec import loads
    if (not isinstance(reference, dict) or set(reference) != {'sha256', 'bytes'}
            or type(reference['bytes']) is not int or not 0 < reference['bytes'] <= MAX_BYTES):
        raise ValueError('closed retained sensitivity runtime reference required')
    pin = digest(reference['sha256']); guard()
    source = _read(Path(root)/'scenario-reports'/('source-'+pin+'.json'))
    if (set(source) != {'schema', 'value_sha256', 'bytes', 'gzip_base64'}
            or source['schema'] != 'earthship-scenario-source-chunk/v1'
            or source['value_sha256'] != pin or source['bytes'] != reference['bytes']):
        raise ValueError('original sensitivity runtime source differs')
    raw = _unzip(source['gzip_base64'], MAX_BYTES)
    if len(raw) != reference['bytes'] or sha256(raw).hexdigest() != pin:
        raise ValueError('original sensitivity runtime bytes differ')
    value = loads(raw)
    if (not isinstance(value, dict) or canonical(value) != raw
            or set(value) != {'schema', 'base', 'adapter_manifest', 'adapter_source_package', 'runtime_id'}
            or value['schema'] != 'earthship-shared-sensitivity-runtime/v1'
            or value['runtime_id'] != binding['runtime_id']
            or value['runtime_id'] != identity({k: v for k, v in value.items() if k != 'runtime_id'})):
        raise ValueError('original sensitivity runtime identity differs')
    guard(); return value


def validate_preparation(value, binding):
    from household.recorded_sensitivity_inputs import REF_FIELDS
    fields = set('schema binding reference prepared_at thermal_context runtime_reference original_bytes original_sha256 preparation_sha256'.split())
    if (not isinstance(value, dict) or set(value) != fields or value['schema'] != PREPARATION_SCHEMA
            or value['binding'] != binding or type(value['original_bytes']) is not int
            or not 0 < value['original_bytes'] <= MAX_BYTES
            or value['preparation_sha256'] != identity({k: v for k, v in value.items() if k != 'preparation_sha256'})):
        raise ValueError('closed original reference preparation required')
    digest(value['original_sha256'])
    bound_fields = set('schema store bundle_id preparation_id inputs_id origin valid_until producer policy_sha256 runtime_id'.split())
    reference = value['reference']
    if (not isinstance(binding, dict) or set(binding) != bound_fields
            or binding['schema'] != 'earthship-shared-sensitivity-opportunity/v1'
            or not isinstance(reference, dict) or set(reference) != REF_FIELDS
            or not isinstance(reference.get('store'), str)):
        raise ValueError('closed original sensitivity reference binding required')
    context = value['thermal_context']
    if context is not None and (not isinstance(context, dict) or set(context) != {'schema', 'context_sha256'}
            or context['schema'] != 'earthship-original-common-thermal-scenario-context/v1'):
        raise ValueError('closed original thermal context reference required')
    if context is not None: digest(context['context_sha256'])
    return value


def restore_preparation(root, value, binding, *, guard=lambda: None, owner=None, owner_exclusion=None):
    from household.shared_sensitivity_inputs import read_registered_inputs, original_read_scope
    from household.weather_originals import read_weather_inputs, read_thermal_inputs, retained_input_reads
    from household.state_fields import clock
    value = validate_preparation(value, binding)
    with reading_owner(root, owner=owner, owner_exclusion=owner_exclusion, guard=guard) as held:
        reference = value['reference']; shared = Path(reference['store'])
        data = read_registered_inputs(reference, store=shared, guard=guard,
            owner=held, owner_exclusion=owner_exclusion).to_dict()
        # Bind every opportunity field, including the literal original producer.
        expected = dict(schema='earthship-shared-sensitivity-opportunity/v1',
            **{k: reference[k] for k in ('store', 'bundle_id', 'preparation_id', 'inputs_id', 'origin', 'valid_until')},
            producer=data['intake']['handoff']['producer'],
            policy_sha256=binding['policy_sha256'], runtime_id=binding['runtime_id'])
        if binding != expected or not clock(reference['acquired_at']) <= clock(value['prepared_at']) < clock(reference['valid_until']):
            raise ValueError('original reference preparation binding or clock differs')
        intake = data['intake']; context = value['thermal_context']
        if (context is None) != (data['preparation'].get('thermal') is None):
            raise ValueError('original thermal context availability differs')
        with original_read_scope(shared, guard=guard, owner=held, owner_exclusion=owner_exclusion), retained_input_reads():
            weather = None if intake['weather_retention'] is None else read_weather_inputs(shared, intake['weather_retention'])
            thermal = None if context is None else read_thermal_inputs(shared, intake['thermal_retention'], guard=guard)
        payload = dict(shared=data, weather_inputs=None if weather is None else weather.to_dict(),
            thermal_context=None if thermal is None else dict(context, thermal_inputs=thermal.to_dict(),
                source_buffers=[[path, base64.b64encode(raw).decode('ascii')] for path, raw in thermal.source_buffers]),
            prepared_at=value['prepared_at'])
        raw = canonical(payload)
        if len(raw) != value['original_bytes'] or sha256(raw).hexdigest() != value['original_sha256']:
            raise ValueError('original reference preparation bytes differ')
        # Pending preparations retain their exact original execution runtime too.
        _runtime(root, value['runtime_reference'], binding=binding, guard=guard)
        guard(); return payload


def prepare(root, binding, payload, runtime, *, guard=lambda: None, owner=None):
    from .scenario_retention import _write, _zip
    from .shadow import ShadowStore, _directory
    raw = canonical(payload); runtime_raw = canonical(runtime)
    if not 0 < len(raw) <= MAX_BYTES or not 0 < len(runtime_raw) <= MAX_BYTES:
        raise ValueError('bounded original sensitivity reference payload required')
    with reading_owner(root, owner=owner, guard=guard) as held:
        state = ShadowStore(Path(root)); directory = state.root/'scenario-reports'; _directory(directory)
        pin = sha256(runtime_raw).hexdigest()
        _write(state, directory/('source-'+pin+'.json'), dict(schema='earthship-scenario-source-chunk/v1',
            value_sha256=pin, bytes=len(runtime_raw), gzip_base64=_zip(runtime_raw)), guard)
        context = payload['thermal_context']
        value = dict(schema=PREPARATION_SCHEMA, binding=binding, reference=payload['shared']['reference'],
            prepared_at=payload['prepared_at'], thermal_context=None if context is None else
            {k: context[k] for k in ('schema', 'context_sha256')}, runtime_reference=dict(sha256=pin, bytes=len(runtime_raw)),
            original_bytes=len(raw), original_sha256=sha256(raw).hexdigest())
        value['preparation_sha256'] = identity(value)
        if canonical(restore_preparation(root, value, binding, guard=guard, owner=held)) != raw:
            raise ValueError('exact original preparation reconstruction differs')
        return value


def _prepared(root, reference, *, guard, owner, owner_exclusion):
    from .scenario_retention import _read
    if not isinstance(reference, dict) or set(reference) != {'opportunity_id', 'preparation_sha256'}:
        raise ValueError('closed compact preparation reference required')
    pin = digest(reference['opportunity_id']); digest(reference['preparation_sha256'])
    value = _read(Path(root)/'scenario-reports'/('shared-preparation-'+pin+'.json'))
    binding = value['binding']
    if identity(binding) != pin or value['preparation_sha256'] != reference['preparation_sha256']:
        raise ValueError('original compact preparation reference differs')
    payload = restore_preparation(root, value, binding, guard=guard, owner=owner, owner_exclusion=owner_exclusion)
    return payload, _runtime(root, value['runtime_reference'], binding=binding, guard=guard)


def archive_report(root, report, preparation_reference, *, guard=lambda: None, owner=None):
    from .scenario_retention import _write, _zip
    from .shadow import ShadowStore, _directory
    value = report.to_dict(); raw = report.content
    with reading_owner(root, owner=owner, guard=guard) as held:
        payload, runtime = _prepared(root, preparation_reference, guard=guard, owner=held, owner_exclusion=None)
        if value['runtime'] != runtime or any(value['inputs'][key] != payload[key] for key in payload):
            raise ValueError('original report and reference preparation differ')
        for key in ('shared', 'weather_inputs', 'thermal_context'): value['inputs'][key] = None
        value['runtime'] = None
        capsule = dict(schema=REPORT_SCHEMA, original_report_sha256=value['report_sha256'],
            original_bytes=len(raw), original_bytes_sha256=sha256(raw).hexdigest(), references=[],
            preparation_reference=preparation_reference, gzip_base64=_zip(canonical(value)))
        capsule['capsule_sha256'] = identity(capsule)
        state = ShadowStore(Path(root)); directory = state.root/'scenario-reports'; _directory(directory)
        _write(state, directory/('original-'+value['report_sha256']+'.json'), capsule, guard)
        if restore_report(root, capsule, value['report_sha256'], guard=guard, owner=held).content != raw:
            raise ValueError('exact original report reconstruction differs')
        return capsule


def restore_report(root, capsule, pin, *, guard=lambda: None, owner=None, owner_exclusion=None):
    from .scenario_retention import _unzip, _read
    from .shared_scenario_reporting import SharedScenarioReport
    from household.codec import loads
    fields = set('schema original_report_sha256 original_bytes original_bytes_sha256 references preparation_reference gzip_base64 capsule_sha256'.split())
    if (not isinstance(capsule, dict) or set(capsule) != fields or capsule['schema'] != REPORT_SCHEMA
            or capsule['original_report_sha256'] != digest(pin) or capsule['references'] != []
            or type(capsule['original_bytes']) is not int or not 0 < capsule['original_bytes'] <= MAX_BYTES
            or capsule['capsule_sha256'] != identity({k: v for k, v in capsule.items() if k != 'capsule_sha256'})):
        raise ValueError('closed original reference report required')
    with reading_owner(root, owner=owner, owner_exclusion=owner_exclusion, guard=guard) as held:
        if _read(Path(root)/'scenario-reports'/('original-'+pin+'.json')) != capsule:
            raise ValueError('original reference report changed before ownership')
        payload, runtime = _prepared(root, capsule['preparation_reference'], guard=guard,
            owner=held, owner_exclusion=owner_exclusion)
        value = loads(_unzip(capsule['gzip_base64'], MAX_BYTES))
        if (not isinstance(value, dict) or value.get('runtime') is not None
                or not isinstance(value.get('inputs'), dict)
                or any(key not in value['inputs'] or value['inputs'][key] is not None
                    for key in ('shared', 'weather_inputs', 'thermal_context'))):
            raise ValueError('empty registered compact report locations required')
        for key in ('shared', 'weather_inputs', 'thermal_context'): value['inputs'][key] = payload[key]
        if value['inputs'].get('prepared_at') != payload['prepared_at']:
            raise ValueError('original report preparation clock differs')
        value['runtime'] = runtime; raw = canonical(value)
        if len(raw) != capsule['original_bytes'] or sha256(raw).hexdigest() != capsule['original_bytes_sha256']:
            raise ValueError('original reference report bytes differ')
        report = SharedScenarioReport(raw)
        if report.to_dict()['report_sha256'] != pin:
            raise ValueError('original shared report identity differs')
        guard(); return report
