"""Chronology and invalidation gaps in the original shared-state register."""
from datetime import timedelta
import pytest

from household.features import build_features, build_training_dataset
from household.forecast_compute import evaluate_profiled_cycle
from household.forecast_graph import NumericalCache
from test_household_ac_load_model import END, hours, learn
from test_household_state_features import ORIGIN, sample, spec


def value(key, unit, rows, known=ORIGIN):
    def history(**q):
        assert q['as_of'] == ORIGIN and q['known_at'] == known and q['keys'] == [key]
        # Include invisible rows to check the transform's own cutoff as well.
        return [dict(r, key=key, unit=unit) for r in rows]

    feature = dict(spec(), key=key, unit=unit, feature_id='native', minimum_samples=1,
                   maximum_gap_seconds=3600, transform_id='latest/v2')
    result = build_features(snapshot={'snapshot_id':'a'*64}, history_reader=history,
        feature_specs=[feature], origin=ORIGIN, known_at=known)
    return result['values']['native']


def test_late_weather_not_historical_input():
    before = sample(30, 61, valid_until='2026-10-31T11:05:00Z')
    after = sample(45, 99, available_at='2026-10-31T11:00:01Z', valid_until=before['valid_until'])
    item = value('weather/outdoor/air_temperature/sensor_location', 'degF', [after, before])
    assert item['value'] == 61 and item['source_ids'] == [before['fact_id']]


def test_operator_report_available_when_entered():
    record = sample(30, 1, kind='operator_report', available_at='2026-10-31T10:58:04Z',
                    valid_until='2026-10-31T11:10:00Z')
    key = 'thermal/hallway/window_opening/operator_report'
    assert value(key, 'percent', [record], '2026-10-31T10:58:03Z')['value'] is None
    assert value(key, 'percent', [record], record['available_at'])['value'] == 1


def test_mixed_bank_epochs_refused():
    rows = [sample(m, 95, epoch=epoch, valid_until='2026-10-31T11:02:00Z')
            for m, epoch in [(30, 'historic'), (50, 'new')]]
    item = value('energy/battery_bank/reported_soc/bms_aggregate', 'percent', rows)
    assert item['value'] is None and item['reason'] == 'mixed_or_unknown_epoch'


def dataset(*, kind='measurement', cutoff='2026-10-31T12:00:30Z'):
    episode = dict(episode_id='one', snapshot={'snapshot_id':'b'*64}, history_reader=lambda **k: [],
                   target_end='2026-10-31T12:00:00Z', label_available_at='2026-10-31T12:00:30Z',
                   label_kind=kind, target=70)
    return build_training_dataset(feature_specs=[spec()], episode_index=lambda t: episode,
        origins=[ORIGIN], cutoff=cutoff, policy={'classification':'as_known_reconstruction'})


def test_label_not_available_before_cutoff():
    early = dataset(cutoff='2026-10-31T12:00:29Z')
    assert not early['rows'] and early['excluded'][0]['reason'] == 'label_not_mature'
    assert len(dataset()['rows']) == 1


@pytest.mark.parametrize('kind', ['forecast', 'derived_estimate', 'operator_report'])
def test_future_prediction_not_measured_label(kind):
    result = dataset(kind=kind)
    assert not result['rows'] and result['excluded'][0]['reason'] == 'label_not_observed_or_censored'


def test_behavior_change_invalidates_dependents():
    origin = END + timedelta(hours=3)
    cache = NumericalCache()
    steps = [dict(start=(origin+timedelta(hours=i)).isoformat(), end=(origin+timedelta(hours=i+1)).isoformat(),
                  potential_pv_kwh=.05) for i in range(24)]
    args = dict(pv_steps=steps, original_storage=dict(status='conditional_nominal_simulation',
                initial_soc_pct=90., nominal_bank_kwh=20.48), origin=origin, now=origin+timedelta(seconds=1),
                runtime_id='f'*64, cache=cache, guard=lambda: None)
    ordinary = learn()[1]
    higher = learn([dict(r, known_ac_kwh=r['known_ac_kwh']+.2) for r in hours()])[1]
    original = evaluate_profiled_cycle(profile=ordinary, **args)
    changed = evaluate_profiled_cycle(profile=higher, **args)
    assert original['load_forecast'] != changed['load_forecast']
    assert original['profiled_storage']['storage'] != changed['profiled_storage']['storage']
    assert evaluate_profiled_cycle(profile=ordinary, **args) == original
    counts = cache.observations()['counts']
    assert counts['inference_completed'] == 4 and counts['cache_hits'] == 2
