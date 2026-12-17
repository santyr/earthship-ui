"""Replay already acquired observations independently of a forecast opportunity.

Preparation retains originals in memory; it does not acquire, archive or publish
them, establish source-selection authority, or renew any observation clock.
"""
from dataclasses import dataclass
import re
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST, build_household_snapshot, restore_shared_snapshot

SCHEMA = 'earthship-prepared-observation-update/v1'
MAX_BYTES = 1024 * 1024
FIELDS = set('schema update_id power_receipt energy_configuration producer_revision '
             'expected_previous_state_id prepared_at snapshot automatic_actuation'.split())


def _snapshot(receipt, configuration, *, producer_revision, previous_id, prepared_at):
    from .state_sources import snapshot_from_legacy
    from .energy_configuration import PreparedEnergyConfiguration, project_energy_configuration
    at = clock(prepared_at)
    if not isinstance(producer_revision, str) or not re.fullmatch('[0-9a-f]{40}', producer_revision):
        raise ValueError('explicit observation producer revision required')
    if previous_id is not None and (not isinstance(previous_id, str) or not DIGEST.fullmatch(previous_id)):
        raise ValueError('exact preceding state identity required')
    original = receipt['snapshot']
    if not clock(original['as_of']) <= clock(original['created_at']) <= at:
        raise ValueError('original observation preparation cannot precede acquisition')
    context = PreparedEnergyConfiguration(canonical(configuration))
    if clock(configuration['created_at']) > at:
        raise ValueError('original configuration unavailable at observation preparation')
    base = snapshot_from_legacy(original, known_at=prepared_at, code_revision=producer_revision,
        include_unavailable=True, source_only=True, retain_incomplete_sources=True).to_dict()
    operating = base['operating_context']
    bank = project_energy_configuration(context, as_of=at)['bank']
    if bank['status'] == 'declared' and bank.get('nominal_usable_kwh') is not None:
        operating['bank_configuration'] = dict(status='declared', epoch_id=bank['epoch_id'],
            nominal_bank_kwh=bank['nominal_usable_kwh'], source_ref=configuration['bank_source']['sha256'],
            available_at=configuration['bank_source']['available_at'])
    # Raw/configuration/predecessor custody belongs to the enclosing capsule.
    # Keep the existing closed public operating-context contract unchanged.
    return build_household_snapshot(observations=list(base['fields'].values()), estimates=[],
        entity_registry=base['entity_registry'], operating_context=operating, as_of=prepared_at,
        known_at=prepared_at, temporal_policy=base['temporal_policy'], code_revision=producer_revision,
        config_revision=base['config_revision'])


@dataclass(frozen=True)
class PreparedObservationUpdate:
    content: bytes

    def __post_init__(self):
        if not isinstance(self.content, bytes) or not 1 <= len(self.content) <= MAX_BYTES:
            raise ValueError('bounded immutable observation update required')
        try:
            value = loads(self.content)
            if (set(value) != FIELDS or value['schema'] != SCHEMA
                    or value['automatic_actuation'] is not False or canonical(value) != self.content
                    or value['update_id'] != identity({k:v for k,v in value.items() if k != 'update_id'})):
                raise ValueError('closed identified observation update required')
            from .power_snapshot import replay_power_snapshot
            receipt = value['power_receipt']
            replay_power_snapshot(receipt, runtime_manifest=receipt['runtime_manifest'])
            expected = _snapshot(receipt, value['energy_configuration'],
                producer_revision=value['producer_revision'], previous_id=value['expected_previous_state_id'],
                prepared_at=value['prepared_at'])
            if expected.to_dict() != value['snapshot']:
                raise ValueError('original observation update replay differs')
        except (KeyError, TypeError, AttributeError, IndexError) as error:
            raise ValueError('malformed original observation update') from error

    def to_dict(self):
        return loads(self.content)

    def snapshot(self):
        return restore_shared_snapshot(self.to_dict()['snapshot'])


def prepare_observation_update(*, power_receipt, energy_configuration, runtime_manifest,
                               producer_revision, expected_previous_state_id, prepared_at):
    """Pure preparation using the existing complete source replay contract.

    The caller must separately prove current source/configuration selection,
    retain this capsule before exposure, and publish through the sole owner.
    Neither this class nor a matching digest establishes those permissions.
    """
    from .power_snapshot import replay_power_snapshot
    from .energy_configuration import PreparedEnergyConfiguration
    if not isinstance(energy_configuration, PreparedEnergyConfiguration):
        raise ValueError('original declared energy configuration required')
    receipt = replay_power_snapshot(power_receipt, runtime_manifest=runtime_manifest)
    configuration = energy_configuration.to_dict()
    snapshot = _snapshot(receipt, configuration, producer_revision=producer_revision,
                         previous_id=expected_previous_state_id, prepared_at=prepared_at)
    value = dict(schema=SCHEMA, power_receipt=receipt, energy_configuration=configuration,
        producer_revision=producer_revision, expected_previous_state_id=expected_previous_state_id,
        prepared_at=prepared_at, snapshot=snapshot.to_dict(), automatic_actuation=False)
    value['update_id'] = identity(value)
    return PreparedObservationUpdate(canonical(value))


def replay_observation_update(update, *, runtime_manifest, expected_previous_state_id):
    """Recheck declared runtime/predecessor, without granting publication authority."""
    if not isinstance(update, PreparedObservationUpdate):
        raise ValueError('immutable observation update required')
    checked = PreparedObservationUpdate(update.content)
    value = checked.to_dict()
    if (canonical(value['power_receipt']['runtime_manifest']) != canonical(runtime_manifest)
            or value['expected_previous_state_id'] != expected_previous_state_id):
        raise ValueError('original observation runtime or preceding state differs')
    return checked


def validate_observation_advance(update, *, previous_state, now):
    """Check original predecessor and native ordering, without acquiring a lease."""
    from .state_contracts import validate_household_state
    if not isinstance(update, PreparedObservationUpdate):
        raise ValueError('immutable observation update required')
    value = update.to_dict()
    previous = None if previous_state is None else validate_household_state(previous_state, now=now)
    if value['expected_previous_state_id'] != (None if previous is None else previous['state_id']):
        raise ValueError('observation update preceding state differs')
    if clock(value['prepared_at']) > clock(now):
        raise ValueError('observation preparation unavailable at assembly')
    snapshot = value['snapshot']
    if previous is not None:
        before = previous['snapshot']
        if any(clock(snapshot[key]) < clock(before[key]) for key in ('as_of', 'known_at')):
            raise ValueError('older observation snapshot refused')
        for key in set(before['fields']) & set(snapshot['fields']):
            old, new = before['fields'][key], snapshot['fields'][key]
            same_epoch = all(old[name] == new[name] for name in
                ('source_id', 'source_epoch', 'hardware_epoch', 'mapping_epoch'))
            if (same_epoch and old['observed_at'] is not None and new['observed_at'] is not None
                    and clock(new['observed_at']) < clock(old['observed_at'])):
                raise ValueError('reordered native observation refused')
    return previous


def assemble_observation_state(update, *, previous_state, advisories, history, now,captured_previous_state=None,history_checkpoint=False,outcome_update=None):
    """Prepare a state requiring retained-original custody at publication.

    Caller supplies its separately assessed advice/history and source guards.
    The previous forecast is retained byte-for-byte, including its original TTL.
    """
    from .state_contracts import validate_household_state, seal
    from .state_publication import assemble_household_state
    if not isinstance(update, PreparedObservationUpdate):
        raise ValueError('immutable observation update required')
    update = PreparedObservationUpdate(update.content); value = update.to_dict()
    previous = validate_observation_advance(update, previous_state=previous_state if captured_previous_state is None else captured_previous_state, now=now)
    if captured_previous_state is not None:
        if (previous_state is None or previous_state['snapshot']!=previous['snapshot']
                or previous_state['generation_sequence']<=previous['generation_sequence']
                or clock(previous_state['published_at'])<clock(previous['published_at'])):
            raise ValueError('observation predecessor physical snapshot changed')
        previous=validate_household_state(previous_state,now=now)
    snapshot = value['snapshot']
    state = assemble_household_state(snapshot=snapshot,
        forecast=None if previous is None else previous['forecast'], advisories=advisories,
        history=history, applicability={}, previous_state=previous, now=now,
        producer_revision=value['producer_revision'], history_checkpoint=history_checkpoint,outcome_update=outcome_update)
    state['component_status']['observation_original'] = dict(available=True, reason=None)
    return validate_household_state(seal({k:v for k,v in state.items() if k!='state_id'}, 'state_id'), now=now)
