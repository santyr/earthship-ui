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
