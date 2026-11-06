"""Synthetic S02 integration cases; existing acquisition only, no device I/O."""
from datetime import timedelta

import pytest

from household.codec import identity
from household.state_fields import normalize_observation, build_household_snapshot
from household.state_sources import snapshot_from_legacy
from test_household_state_contracts import spec, receipt, snapshot, NOW


def test_restore_does_not_confirm_device():
    binding = {**spec(), 'key': 'shades/front/position/physical_feedback',
               'unit': 'percent', 'minimum': 0, 'maximum': 100}
    restored = normalize_observation({**receipt(0), 'evidence_class': 'restore'},
                                    field_spec=binding, available_at=NOW)
    view = snapshot([restored]).to_dict()['fields'][binding['key']]
    assert view['value'] is None and view['status'] == 'unavailable'
    assert view['reason'] == 'not_physical_observation'
    assert view['observed_at'] == NOW
    assert view['valid_until'] == receipt()['valid_until']


@pytest.mark.parametrize('evidence_class', ['autoupdate', 'command', 'prediction'])
def test_autoupdate_not_motor_feedback(evidence_class):
    binding = {**spec(), 'key': 'shades/front/position/physical_feedback', 'unit': 'percent'}
    field = normalize_observation({**receipt(100), 'evidence_class': evidence_class},
                                  field_spec=binding, available_at=NOW)
    assert snapshot([field]).to_dict()['fields'][binding['key']]['value'] is None
    assert field['reason'] == 'not_physical_observation'


def test_unchanged_poll_is_fresh(tmp_path):
    from household.action_history import record_snapshot_facts
    from household.state_history import HistoryStore
    from household.state_fields import clock

    store = HistoryStore(tmp_path / 'history')
    initial = normalize_observation(receipt(), field_spec=spec(), available_at=NOW)
    first = snapshot([initial])
    native_at = (clock(NOW) + timedelta(seconds=30)).isoformat()
    raw = {**receipt(), 'observed_at': native_at, 'received_at': native_at,
           'last_changed_at': '2026-10-30T00:00:00+00:00', 'source_ref': 'c' * 64}
    later = normalize_observation(raw, field_spec=spec(), available_at=native_at)
    second = build_household_snapshot(observations=[later], estimates=[],
        entity_registry={'epoch': 'e1'}, operating_context={}, as_of=native_at,
        known_at=native_at, temporal_policy={'groups': {}}, code_revision='a' * 40,
        config_revision='b' * 64)
    record_snapshot_facts(first.to_dict(), store=store, available_at=NOW, guard=lambda: None)
    record_snapshot_facts(second.to_dict(), store=store, available_at=native_at, guard=lambda: None)
    rows = store.read_as_known(keys=[later['key']], as_of=native_at, known_at=native_at)
    assert len(rows) == 2 and {r['value'] for r in rows} == {70}
    assert {r['event_at'] for r in rows} == {NOW, native_at}
    assert second.to_dict()['fields'][later['key']]['status'] == 'available'
    assert later['last_changed_at'] == raw['last_changed_at']
    assert later['valid_until'] == initial['valid_until']
    # Rereading the same observation is distinct from a new unchanged native poll.
    record_snapshot_facts(second.to_dict(), store=store, available_at=native_at, guard=lambda: None)
    assert store.count() == 2


def test_idle_inverter_not_active_mppt():
    from household.power_capture import collect_charger_source
    from household.power_snapshot import CHARGER_ITEMS, charger_context_row
    from local_measurement_test_support import NOW as acquired
    from test_household_charger_context import source

    values = {'ChargerStatus': 'Bulk', 'MPPT60_Native_ChargerStatusCode': '769',
              'Schneider_ChargerStatus_LastUpdate': acquired.isoformat()}
    calls = []
    def reader(item, remaining):
        calls.append(item)
        # The unrelated inverter's synthetic idle context must never be selected.
        return values.get(item, 'Idle')
    original = collect_charger_source(reader=reader, clock=lambda: acquired, remaining=lambda: 6.)
    row = charger_context_row(original, as_of=acquired)
    assert calls == list(CHARGER_ITEMS)
    assert row['value'] == 'bulk'
    assert row['evidence']['source_identity'] == 'ChargerStatus:validated_native_code_context'
    assert row['basis'] == 'derived_stage_context_not_device_measurement'
    # An inconsistent merged label cannot authorize an invented MPPT stage.
    inconsistent = charger_context_row(source(code='769', label='Idle'), as_of=acquired)
    assert inconsistent['value'] is None
    assert inconsistent['reason'] == 'charger_stage_mapping_mismatch'


def test_unknown_vent_does_not_erase_pv():
    from test_household_power_snapshot import build

    original = build()['snapshot']
    typed = snapshot_from_legacy(original, known_at=original['as_of'], source_only=True).to_dict()
    at = original['as_of']
    binding = {**spec(), 'key': 'thermal/front_vent/position/physical_feedback', 'unit': 'percent'}
    vent = normalize_observation({'value': None, 'reason': 'uncommissioned', 'source_id': 'hall',
        'source_ref': None, 'observed_at': None, 'received_at': None, 'valid_until': None},
        field_spec=binding, available_at=None)
    combined = build_household_snapshot(observations=[*typed['fields'].values(), vent], estimates=[],
        entity_registry=typed['entity_registry'], operating_context=typed['operating_context'],
        as_of=at, known_at=at, temporal_policy=typed['temporal_policy'],
        code_revision=typed['code_revision'], config_revision=typed['config_revision']).to_dict()
    pv = 'energy/charge_controller/dc_output_power/output_terminal'
    assert combined['fields'][pv] == typed['fields'][pv]
    assert combined['fields'][pv]['value'] == 1900
    assert combined['fields'][binding['key']]['value'] is None
    assert combined['fields'][binding['key']]['reason'] == 'uncommissioned'
    assert combined['operating_context']['original_snapshot_id'] == original['snapshot_id']


def test_projection_and_history_reuse_receipts_without_reacquisition(tmp_path, monkeypatch):
    from household import capture, power_capture
    from household.action_history import record_snapshot_facts
    from household.state_history import HistoryStore
    from test_household_power_snapshot import build

    original = build()['snapshot']
    def forbidden(*args, **kwargs):
        pytest.fail('a snapshot consumer attempted another acquisition')
    monkeypatch.setattr(capture, 'collect_inputs', forbidden)
    monkeypatch.setattr(power_capture, 'collect_inputs', forbidden)
    monkeypatch.setattr(power_capture, 'collect_power_inputs', forbidden)
    monkeypatch.setattr(power_capture, 'collect_charger_source', forbidden)
    store = HistoryStore(tmp_path / 'history')
    first = snapshot_from_legacy(original, known_at=original['as_of'], source_only=True)
    second = snapshot_from_legacy(original, known_at=original['as_of'], source_only=True)
    assert first.content == second.content
    a = record_snapshot_facts(first.to_dict(), store=store,
        available_at=original['as_of'], guard=lambda: None)
    b = record_snapshot_facts(second.to_dict(), store=store,
        available_at=original['as_of'], guard=lambda: None)
    assert a['fact_ids'] == b['fact_ids']
    assert store.count() == len(a['fact_ids'])
    assert first.to_dict()['operating_context']['original_snapshot_id'] == original['snapshot_id']


def test_mapping_change_ends_old_epoch(tmp_path):
    from household.action_history import record_snapshot_facts
    from household.state_history import HistoryStore
    from household.state_fields import clock
    from household.features import build_features

    store = HistoryStore(tmp_path / 'history')
    old = snapshot([normalize_observation(receipt(), field_spec=spec(), available_at=NOW)])
    preserved = old.content
    next_at = (clock(NOW) + timedelta(seconds=30)).isoformat()
    raw = {**receipt(71), 'observed_at': next_at, 'received_at': next_at, 'source_ref': 'c' * 64}
    field = normalize_observation(raw, field_spec={**spec(), 'mapping_epoch': 'm2'}, available_at=next_at)
    new = build_household_snapshot(observations=[field], estimates=[], entity_registry={'epoch': 'e1'},
        operating_context={}, as_of=next_at, known_at=next_at, temporal_policy={'groups': {}},
        code_revision='a' * 40, config_revision='b' * 64)
    for state in (old, new):
        record_snapshot_facts(state.to_dict(), store=store, available_at=state.to_dict()['known_at'], guard=lambda: None)
    origin = (clock(NOW) + timedelta(seconds=60)).isoformat()
    rows = store.read_as_known(keys=[field['key']], as_of=origin, known_at=origin)
    assert len(rows) == 2 and len({row['epoch'] for row in rows}) == 2
    for mapping, value in (('m1', 70), ('m2', 71)):
        epoch = identity({'source_epoch': 's1', 'hardware_epoch': 'h1',
                         'mapping_epoch': mapping, 'transform_version': 'identity/v1'})
        assert [r['value'] for r in rows if r['epoch'] == epoch] == [value]
    feature = dict(feature_id='temperature', version='v2', key=field['key'], unit='degF',
        window_seconds=120, transform_id='sample_mean/v2', permitted_use='predictive',
        epoch_policy='single', minimum_samples=1, maximum_gap_seconds=120)
    def evaluate(window):
        return build_features(snapshot=new.to_dict(), history_reader=store.read_as_known,
            feature_specs=[{**feature, 'window_seconds': window}], origin=origin, known_at=origin)['values']['temperature']
    assert evaluate(120)['value'] is None
    assert evaluate(120)['reason'] == 'mixed_or_unknown_epoch'
    assert evaluate(30)['value'] == 71
    assert old.content == preserved and old.to_dict()['fields'][field['key']]['mapping_epoch'] == 'm1'
