"""Exercise a future domain using the real v7 snapshot and no configured sources."""
from datetime import datetime, timedelta, timezone

import pytest
from household.codec import identity
from household.state_fields import build_household_snapshot, normalize_observation, restore_shared_snapshot

NOW = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
SKEW = 30
# Synthetic mappings only. Pump runtime is the percent running over an explicit minute.
INVENTORY = {
    'energy/bank/soc/gauge': ('percent', 'point', 79., 100),
    'thermal/hall/air/room': ('degF', 'point', 71., 150),
    'water/roof/harvest/estimated': ('litre', 'interval_total', 29., 1000),
    'water/cistern/level/tank': ('percent', 'point', 58., 100),
    'water/line/pressure_at_least_200kpa/delivery': ('boolean', 'enum_state', True, None),
    'water/pump/runtime/motor': ('percent', 'interval_mean', 0., 100),
    'water/valve/open/inlet': ('boolean', 'enum_state', False, None),
    'water/well/input/inlet': ('litre', 'interval_total', 2., 1000),
}
ENERGY, AIR, RAIN, LEVEL, PRESSURE, PUMP, VALVE, WELL = INVENTORY
# Each decision has its own evidence. No surrogate source may fill a gap.
GROUPS = {'energy': [ENERGY], 'comfort': [AIR], 'check_level': [LEVEL],
          'review_delivery': [PRESSURE, PUMP, VALVE], 'review_well': [WELL], 'review_rain': [RAIN]}


def field(key, *, age=0, delay=0, receipt=None):
    unit, kind, value, maximum = INVENTORY[key]
    source = 'fixture/' + key
    spec = dict(key=key, unit=unit, value_type='boolean' if maximum is None else 'number',
                source_id=source, source_epoch='fixture-v1', hardware_epoch='fixture-h1',
                mapping_epoch='fixture-m1', transform_version='identity/v1', temporal_kind=kind,
                kind='derived_estimate' if key == RAIN else 'measurement', max_age_seconds=90)
    if maximum is not None:
        spec.update(minimum=0, maximum=maximum)
    observed = NOW - timedelta(seconds=age)
    received = observed + timedelta(seconds=delay)
    item = dict(observed_at=observed.isoformat(), received_at=received.isoformat(),
                valid_until=(observed + timedelta(seconds=90)).isoformat(), source_id=source,
                value=value, evidence_class='estimate' if key == RAIN else 'native_observation')
    if kind in ('interval_total', 'interval_mean'):
        item.update(interval_start=(observed-timedelta(seconds=60)).isoformat(), interval_end=observed.isoformat())
    if key == RAIN:
        item['dependencies'] = [identity('fixture-precipitation'), identity('fixture-catchment')]
    item.update(receipt or {})
    item['source_ref'] = identity(item)
    return normalize_observation(item, field_spec=spec, available_at=received.isoformat())


def issue(keys, **changes):
    fields = [field(k, **changes.get(k, {})) for k in keys]
    entry = build_household_snapshot(observations=[x for x in fields if x['kind'] == 'measurement'],
        estimates=[x for x in fields if x['kind'] == 'derived_estimate'], entity_registry={'epoch': 'fixture-m1'},
        operating_context={'synthetic': True}, as_of=NOW.isoformat(), known_at=NOW.isoformat(),
        temporal_policy={'groups': {k: dict(required_fields=v, max_skew_seconds=SKEW) for k, v in GROUPS.items()}},
        code_revision='a'*40, config_revision=identity(INVENTORY))
    assert restore_shared_snapshot(entry.to_dict()) == entry
    return entry.to_dict()


def test_missing_water_keeps_the_entire_heat_and_power_input_and_no_surrogates():
    full = issue(INVENTORY)
    minimal = issue([ENERGY, AIR])
    partial = issue([RAIN, ENERGY, AIR, PUMP, VALVE])
    assert full['planner_authority'] == partial['planner_authority'] == minimal['planner_authority'] == 'none'
    for key in (AIR, ENERGY):
        assert full['fields'][key] == partial['fields'][key] == minimal['fields'][key]
    for group in ('energy', 'comfort'):
        assert all(x['completeness'][group]['available'] for x in (full, partial, minimal))
    assert partial['fields'][RAIN]['kind'] == 'derived_estimate'
    assert partial['fields'][PUMP]['value'] == 0
    assert partial['fields'][VALVE]['value'] is False
    assert not partial['completeness']['check_level']['available']
    assert not partial['completeness']['review_well']['available']
    assert not partial['completeness']['review_delivery']['available']
    assert set(partial['fields']) == {ENERGY, AIR, RAIN, PUMP, VALVE}
    assert all(x['available'] for x in full['completeness'].values())
    assert full['fields'][WELL]['value'] > 0
    assert all('consumption' not in k and 'volume' not in k for k in full['fields'])


def test_skew_replay_echo_and_late_receipt_cannot_establish_freshness():
    case = issue(INVENTORY, **{PRESSURE: {'age': SKEW+1}, LEVEL: {'age': 90}, WELL: {'delay': 1}})
    assert case['fields'][PRESSURE]['status'] == 'available'
    assert case['fields'][LEVEL]['reason'] == 'expired_source'
    assert case['fields'][WELL]['reason'] == 'future_source'
    assert not case['completeness']['review_delivery']['available']
    echoed = issue(INVENTORY, **{VALVE: {'receipt': {'evidence_class': 'command_echo'}}})
    assert echoed['fields'][VALVE]['value'] is None
    assert not echoed['completeness']['review_delivery']['available']
    assert echoed['completeness']['comfort']['available']


def test_mismatched_source_units_epoch_interval_and_duplicated_key_are_rejected():
    for key, edit in ((PRESSURE, {'unit': 'percent'}), (LEVEL, {'source_id': 'fixture/' + RAIN}),
                      (PUMP, {'value': 101.}), (WELL, {'mapping_epoch': 'previous'}),
                      (RAIN, {'dependencies': []})):
        with pytest.raises(ValueError):
            field(key, receipt=edit)
    with pytest.raises(ValueError):
        issue([*INVENTORY, PUMP])
