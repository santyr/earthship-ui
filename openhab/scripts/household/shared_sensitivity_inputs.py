"""Acquire original shared inputs for the existing optional sensitivity owner.

No numerical evaluation, acquisition, legacy receipt construction or publication.
The caller's bounded registration callback runs inside the existing reader lease;
numerical work runs after this function returns. Callback execution alone is not
independent qualification of durable registration or global retention coverage.
"""
from datetime import datetime
from contextlib import ExitStack, contextmanager
from pathlib import Path
from time import monotonic, sleep
from .codec import canonical, loads, identity
from .state_contracts import MAX_STATE_BYTES, validate_household_state
from .state_fields import clock
from .state_publication import read_current
from .state_confirmation import read_confirmed_state
from .state_reader_lease import publication_reader
from .weather_originals import retained_input_reads, read_forecast_inputs

MAX_BYTES = 2 * 16 * 1024**2 + MAX_STATE_BYTES + 16384
SCHEMA = 'earthship-shared-sensitivity-inputs/v1'
REFERENCE_SCHEMA = 'earthship-shared-sensitivity-input-reference/v1'
_SEAL = object()
MAX_READER_SECONDS = 2.0


@contextmanager
def sensitivity_reader(store, *, guard=lambda: None, owner_exclusion=None, wait_for_publisher=False):
    """Bound optional reads and let retained work wait briefly for priority writes.

    New acquisition still fails immediately on contention. A retained read can
    retry before obtaining its lease, within the same two-second budget that
    covers the read. No lease is held during the wait or numerical work.
    """
    started = monotonic()

    def remaining():
        guard()
        elapsed = monotonic() - started
        if not 0 <= elapsed < MAX_READER_SECONDS:
            raise TimeoutError('bounded sensitivity publication reader elapsed')
        return MAX_READER_SECONDS - elapsed

    with ExitStack() as leases:
        if owner_exclusion is not None:
            owner_exclusion.require(Path(store) / 'publication.lock')
            verify = leases.enter_context(owner_exclusion.borrow(Path(store) / 'publication.lock'))
        else:
            while True:
                try:
                    verify = leases.enter_context(publication_reader(store, guard=remaining))
                except BlockingIOError:
                    if not wait_for_publisher:
                        raise
                    sleep(min(0.025, remaining()))
                else:
                    break

        def check():
            remaining()
            verify()

        check()
        try:
            yield check
        finally:
            check()


def _original_reader_context():
    """Install one transparent byte-only bridge on the original reader version.

    Older retained producers predate original_read_guard. Keep their actual
    reader function and all validators; only participating shared-store reads
    within this explicit context acquire the short lease. Outside the context
    the bridge delegates directly, including aliases imported lazily.
    """
    from contextvars import ContextVar
    import sys
    from . import weather_originals as originals
    import household_observation as primitive
    name='_earthship_sensitivity_original_read_context'
    state=getattr(originals,name,None)
    if state is not None:return state
    state=ContextVar(name,default=None);original=primitive._private_file
    def read(path,*args,**kwargs):
        current=state.get()
        if current is None or not Path(path).is_relative_to(current[0]):
            return original(path,*args,**kwargs)
        root,guard,verify,exclusion=current
        guard();verify()
        # Resolve the maintained adapter at invocation, so reloading verified
        # adapters in an audit cannot leave aliases tied to an expired context.
        adapter=sys.modules[__name__]
        with adapter.sensitivity_reader(root, guard=guard, owner_exclusion=exclusion, wait_for_publisher=True):
            result=original(path,*args,**kwargs)
            guard();verify()
            return result
    # Retained versions import the primitive directly inside their functions.
    # Rebind the primitive namespace and already-imported exact aliases, including
    # script modules outside the household package. Numerical functions and
    # unrelated readers are unchanged. Gather before mutating any namespace.
    modules=tuple(sys.modules.values())
    if len(modules)>4096:raise ValueError('bounded original reader module closure required')
    aliases=[]
    for module in modules:
        if module is not None:
            for key,value in tuple(vars(module).items()):
                if value is original:aliases.append((module,key))
                if len(aliases)>256:raise ValueError('bounded original reader alias closure required')
    for module,key in aliases:setattr(module,key,read)
    setattr(originals,name,state)
    return state


@contextmanager
def original_read_scope(store, *, guard=lambda: None, owner=None, owner_exclusion=None):
    """Keep domain validation outside per-file leases for a coordinated owner.

    A participating collector must exclude this exact live consumer owner before
    discovering its roots. Owner exclusion protects the acquire/register gap;
    after process exit there is either a durable reference or no issued work.
    No ownership or collection qualification follows from a serialized record.
    """
    from openhab_runtime_io import SharedScoreLock
    root=Path(store)
    if owner_exclusion is not None:
        owner_exclusion.require(root/'publication.lock');verify=owner_exclusion.verify
    elif owner is not None:
        if type(owner) is not SharedScoreLock or owner.path.name!='production-scenario-worker.lock':
            raise ValueError('exact live sensitivity consumer owner required')
        owner.verify();verify=owner.verify
    else:
        with sensitivity_reader(root,guard=guard) as check:yield check
        return
    state=_original_reader_context();previous=state.get()
    if previous is not None and (previous[0]!=root or previous[3] is not owner_exclusion):
        raise ValueError('nested original byte owner differs')
    token=state.set((root,guard,verify,owner_exclusion))
    def check():guard();verify()
    try:
        check();yield check;check()
    finally:
        state.reset(token)
        check()


class SharedSensitivityInputs:
    """Detached, bounded private originals, without control/collection authority."""
    __slots__ = ('_content', '_reference', '_seal')

    def __init__(self, *args, **kwargs):
        raise TypeError('acquire validated original shared sensitivity inputs')

    def __setattr__(self, name, value):
        raise AttributeError('shared sensitivity inputs are immutable')

    def to_dict(self):
        if getattr(self, '_seal', None) is not _SEAL:
            raise ValueError('validated original shared sensitivity inputs required')
        return loads(self._content)

    @property
    def reference(self):
        if getattr(self, '_seal', None) is not _SEAL:
            raise ValueError('validated original shared sensitivity inputs required')
        return loads(self._reference)


def acquire_shared_inputs(store, *, clock_now, register_reference, guard=lambda: None, owner=None):
    """Return current confirmed original inputs, or None for absent/expired data.

    register_reference must perform the caller's bounded durable reference step,
    before the reader lease ends. This helper never asserts that an arbitrary
    callback proves retention. The report owner must qualify that integration.
    No reader lock remains held during later inference or report processing.
    """
    if not all(callable(fn) for fn in (clock_now, register_reference, guard)):
        raise ValueError('explicit acquisition clock, registration and guard required')
    root = Path(store)
    if not root.is_absolute() or root.resolve() != root or len(str(root)) > 4096:
        raise ValueError('bounded resolved original shared store required')
    previous_time = None

    def current_time():
        nonlocal previous_time
        guard()
        value = clock_now()
        if not isinstance(value, datetime) or value.tzinfo is None:
            raise ValueError('aware original acquisition clock required')
        at = clock(value.isoformat())
        if previous_time is not None and at < previous_time:
            raise ValueError('acquisition clock moved backwards')
        previous_time = at
        return at

    with original_read_scope(root,guard=guard,owner=owner) as check, retained_input_reads():
        at = current_time()
        with sensitivity_reader(root,guard=guard) as locked:
            state = read_current(root)
            if state is None:return None
            validate_household_state(state, now=at.isoformat())
            bundle = state['forecast']
            if bundle is None or at >= clock(bundle['valid_until']):return None
            if not clock(bundle['available_at']) <= clock(state['published_at']) <= at:
                raise ValueError('original shared forecast availability differs')
            marker, confirmed = read_confirmed_state(root, state['state_id'], guard=locked)
            if confirmed != state or clock(marker['confirmed_at']) > at:
                raise ValueError('same actual confirmed current root required')
        if bundle['component_status'].get('forecast_original') != dict(available=True, reason=None):
            raise ValueError('retained independent forecast original required')
        # Reuse the complete existing original and domain validators. No current
        # measurements or synthetic legacy energy/plan envelopes are substituted.
        from .forecast_originals import read_original
        prepared = read_original(root, bundle)
        frozen = read_forecast_inputs(root, prepared['input_retention'])
        at = current_time()
        if at >= clock(bundle['valid_until']):
            raise ValueError('original shared forecast expired during acquisition')
        reference = dict(schema=REFERENCE_SCHEMA, store=str(root),
            state_id=state['state_id'], snapshot_id=state['snapshot']['snapshot_id'],
            input_snapshot_id=bundle['input_snapshot_id'], bundle_id=bundle['bundle_id'],
            preparation_blob=bundle['selection_id'], preparation_id=prepared['preparation_id'],
            inputs_id=prepared['inputs_id'], confirmation_id=marker['confirmation_id'],
            origin=bundle['origin'], valid_until=bundle['valid_until'], acquired_at=at.isoformat(),
            automatic_actuation=False)
        reference['reference_id'] = identity(reference)
        encoded_reference = canonical(reference)
        body = dict(schema=SCHEMA, reference=reference, state=state, confirmation=marker,
            preparation=prepared, intake=frozen.to_dict(),
            registration_qualification='caller_owned_separate_verification_required',
            collection_authorized=False, automatic_actuation=False)
        body['inputs_id'] = identity(body)
        encoded = canonical(body)
        if len(encoded) > MAX_BYTES or len(encoded_reference) > 8192:
            raise ValueError('bounded original shared sensitivity inputs required')
        check()
        registration_input = loads(encoded_reference)
        with sensitivity_reader(root,guard=guard) as locked:
            register_reference(registration_input)
            if canonical(registration_input) != encoded_reference:
                raise ValueError('consumer registration input changed')
            if current_time() >= clock(bundle['valid_until']):
                raise ValueError('original shared forecast expired during registration')
            if read_current(root) != state:
                raise ValueError('current shared state changed during registration')
            if read_confirmed_state(root, state['state_id'], guard=locked) != (marker, state):
                raise ValueError('original shared confirmation changed')
        # Retained-input decoding is shared within this scope. All original byte
        # reads/signatures remain checked on this closing access.
        closing = read_original(root, bundle)
        closing_inputs = read_forecast_inputs(root, closing['input_retention'])
        if (canonical(closing) != canonical(prepared) or closing_inputs.content != frozen.content
                or closing['preparation_id'] != prepared['preparation_id']):
            raise ValueError('original shared sensitivity parents changed')
        if current_time() >= clock(bundle['valid_until']):
            raise ValueError('original shared forecast expired before return')
        value = object.__new__(SharedSensitivityInputs)
        object.__setattr__(value, '_content', encoded)
        object.__setattr__(value, '_reference', encoded_reference)
        object.__setattr__(value, '_seal', _SEAL)
    return value


def revalidate_shared_inputs(recorded, *, store, clock_now, guard=lambda: None, owner=None):
    """Resume a durable first acquisition only after actual original readback.

    The current confirmed root must still select the same forecast. Its physical
    snapshot may advance. Original confirmation, preparation and frozen intake
    are reopened under the reader lease; copied hashes alone grant no authority.
    The returned clocks/bytes remain those of the first acquisition.
    """
    from .recorded_sensitivity_inputs import RecordedSensitivityInputs
    from .forecast_originals import read_original
    if type(recorded) is not RecordedSensitivityInputs or not callable(clock_now):
        raise ValueError('validated recorded inputs and explicit revalidation clock required')
    data = recorded.to_dict()
    root = Path(store)
    if not root.is_absolute() or root.resolve() != root or str(root) != data['reference']['store']:
        raise ValueError('same original shared store required')
    previous = None
    def now():
        nonlocal previous
        guard()
        value = clock_now()
        if not isinstance(value, datetime) or value.tzinfo is None:
            raise ValueError('aware original revalidation clock required')
        at = clock(value.isoformat())
        if (at < clock(data['reference']['acquired_at']) or
                at >= clock(data['reference']['valid_until']) or
                previous is not None and at < previous):
            raise ValueError('original revalidation deadline or clock differs')
        previous = at
        return at
    with original_read_scope(root,guard=guard,owner=owner) as check, retained_input_reads():
        at = now()
        with sensitivity_reader(root,guard=guard) as locked:
            current = read_current(root)
            if current is None or current['forecast'] != data['state']['forecast']:
                raise ValueError('current root no longer selects the original forecast')
            validate_household_state(current, now=at.isoformat())
            current_confirmation, confirmed = read_confirmed_state(root, current['state_id'], guard=locked)
            if confirmed != current or clock(current_confirmation['confirmed_at']) > at:
                raise ValueError('same actual current confirmation required')
        for _ in range(2):
            check()
            with sensitivity_reader(root,guard=guard) as locked:
                if read_confirmed_state(root, data['state']['state_id'], guard=locked) != (data['confirmation'], data['state']):
                    raise ValueError('original retained root confirmation differs')
            prepared = read_original(root, data['state']['forecast'])
            frozen = read_forecast_inputs(root, prepared['input_retention'])
            if prepared != data['preparation'] or frozen.content != canonical(data['intake']):
                raise ValueError('original retained preparation or intake differs')
            now()
            with sensitivity_reader(root,guard=guard):
                if read_current(root) != current:
                    raise ValueError('current shared root changed during revalidation')
        with sensitivity_reader(root,guard=guard) as locked:
            if read_confirmed_state(root, current['state_id'], guard=locked) != (current_confirmation, current):
                raise ValueError('current shared confirmation changed during revalidation')
        now()
        value = object.__new__(SharedSensitivityInputs)
        object.__setattr__(value, '_content', canonical(data))
        object.__setattr__(value, '_reference', canonical(data['reference']))
        object.__setattr__(value, '_seal', _SEAL)
    return value


def read_registered_inputs(reference, *, store, guard=lambda: None, owner_exclusion=None, owner=None):
    """Restore actual original bytes for a separately retained acquisition ref.

    This returns replay-only inputs, without current-selection or freshness
    authority. A live retry must still call revalidate_shared_inputs. The caller
    must retain its reference before releasing acquisition's reader lease.
    """
    from .recorded_sensitivity_inputs import REF_FIELDS, restore_recorded_inputs
    from .state_fields import DIGEST
    from .forecast_originals import read_original
    ref = loads(canonical(reference)); root = Path(store)
    if (not root.is_absolute() or root.resolve() != root or not isinstance(ref, dict)
            or set(ref) != REF_FIELDS or ref['schema'] != REFERENCE_SCHEMA
            or ref['reference_id'] != identity({k:v for k,v in ref.items() if k != 'reference_id'})
            or ref['store'] != str(root) or ref['automatic_actuation'] is not False):
        raise ValueError('closed registered original sensitivity reference required')
    for key in ('state_id','snapshot_id','input_snapshot_id','bundle_id','preparation_blob',
                'preparation_id','inputs_id','confirmation_id','reference_id'):
        if not isinstance(ref[key],str) or not DIGEST.fullmatch(ref[key]):
            raise ValueError('original sensitivity reference digest required')
    for key in ('origin','valid_until','acquired_at'): clock(ref[key])
    with original_read_scope(root,guard=guard,owner=owner,owner_exclusion=owner_exclusion) as check, retained_input_reads():
        with sensitivity_reader(root, guard=guard, owner_exclusion=owner_exclusion, wait_for_publisher=owner is not None) as locked:
            marker,state = read_confirmed_state(root,ref['state_id'],guard=locked)
        if state['forecast'] is None: raise ValueError('registered original forecast required')
        prepared = read_original(root,state['forecast'])
        frozen = read_forecast_inputs(root,prepared['input_retention'])
        body = dict(schema=SCHEMA,reference=ref,state=state,confirmation=marker,
            preparation=prepared,intake=frozen.to_dict(),
            registration_qualification='caller_owned_separate_verification_required',
            collection_authorized=False,automatic_actuation=False)
        body['inputs_id'] = identity(body)
        check()
        with sensitivity_reader(root, guard=guard, owner_exclusion=owner_exclusion, wait_for_publisher=owner is not None) as locked:
            if read_confirmed_state(root,ref['state_id'],guard=locked) != (marker,state):
                raise ValueError('registered original sensitivity root changed')
        if (read_original(root,state['forecast']) != prepared
                or read_forecast_inputs(root,prepared['input_retention']).content != frozen.content):
            raise ValueError('registered original sensitivity bytes changed')
    # Domain interpretation and copied-input validation do not hold the shared
    # publication lock. The durable caller reference remains the consumer root.
    return restore_recorded_inputs(body,expected_inputs_id=body['inputs_id'])
