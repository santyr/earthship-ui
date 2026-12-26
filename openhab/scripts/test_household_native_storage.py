"""Regression for a storage low that recovers before the hourly target."""
from datetime import datetime, timedelta, timezone

import pytest

from household.codec import canonical, identity
from household_ac_load_model import RULE
from household_profiled_storage import simulate_profiled_storage, project_cutoff_unmet_demand


def inputs(hours=24, initial=11., watts=361.):
    origin = datetime(2026, 11, 1, 7, tzinfo=timezone.utc)
    def at(minutes):
        return (origin + timedelta(minutes=minutes)).isoformat()
    load = dict(schema=f'earthship-ac-load-forecast/v{1 if hours == 24 else 2}',
                model_rule=RULE, status='projected', origin=at(0), model_sha256='a'*64,
                horizon_hours=hours, total_ac_kwh=watts * hours / 1000,
                trajectory=[dict(at=at(i*60), mean_ac_w=watts, ac_kwh=watts/1000)
                            for i in range(1, hours+1)])
    if hours == 72:
        load['horizon_qualification'] = 'conditional_unvalidated_multiday_profile'
    load['forecast_sha256'] = identity(load)
    def step(a, b, pv):
        return dict(start=at(a), end=at(b), potential_pv_kwh=pv)
    steps = [step(0, 30, 0.), step(30, 60, 1.)]
    steps.extend(step(i*60, (i+1)*60, 0.8) for i in range(1, hours))
    return dict(steps=steps, initial_soc_pct=initial, nominal_bank_kwh=10., load_forecast=load)


@pytest.mark.parametrize('hours', [24, 72])
def test_recovery_before_the_first_hour_does_not_hide_an_unserved_load(hours):
    data = inputs(hours)
    original = simulate_profiled_storage(**data)
    assert min(p['nominal_soc_pct'] for p in original['trajectory']) > 11
    deficit = project_cutoff_unmet_demand(**data, discharge_floor_soc_pct=10.)
    assert deficit == pytest.approx([.095]*hours)
    result = simulate_profiled_storage(**data, include_native_points=True)
    points = result.pop('native_points')
    assert canonical(result) == canonical(original)
    assert len(points) == hours+2
    assert points[0] == dict(at=data['load_forecast']['origin'], soc_pct=11.)
    assert points[1]['at'] == data['steps'][0]['end']
    assert points[1]['soc_pct'] == pytest.approx(9.)
    assert [p['soc_pct'] for p in points[2:]] == [p['nominal_soc_pct'] for p in original['trajectory']]
    from household.advisories import energy_outlook
    outlook = energy_outlook(points, measured_soc=None, policy={'reserve_soc_pct':30},
                             now=points[0]['at'], valid_until=points[-1]['at'])
    assert outlook['status'] == 'cutoff_risk'
    assert outlook['first_cutoff_at'] == outlook['minimum_at'] == points[1]['at']


def test_exact_floor_and_equal_lows_keep_the_earliest_point():
    from household.advisories import energy_outlook
    data = inputs(initial=10., watts=0.)
    points = simulate_profiled_storage(**data, include_native_points=True)['native_points']
    assert points[0]['soc_pct'] == points[1]['soc_pct'] == 10
    result = energy_outlook(points, measured_soc=None, policy={}, now=points[0]['at'], valid_until=points[-1]['at'])
    assert result['status'] == 'cutoff_risk'
    assert result['first_cutoff_at'] == result['minimum_at'] == points[0]['at']
    assert not any(project_cutoff_unmet_demand(**data, discharge_floor_soc_pct=10.))


def test_compact_turns_keep_hourly_scores_and_native_first_crossing():
    from household_profiled_storage import storage_point_intervals, storage_turns
    data = inputs()
    storage = simulate_profiled_storage(**data, include_native_points=True)
    points = storage.pop('native_points')
    storage['native_turns'] = storage_turns(points)
    assert storage['native_turns'] == [points[1]]
    rows = storage_point_intervals(storage, points[0]['at'])
    assert len(rows) == 25
    assert rows[0]['value'] == pytest.approx(9)
    assert [r['value'] for r in rows[1:]] == [p['nominal_soc_pct'] for p in storage['trajectory']]
    assert all(a['end'] == b['start'] for a, b in zip(rows, rows[1:]))
    storage['native_turns'] *= 2
    with pytest.raises(ValueError):
        storage_point_intervals(storage, points[0]['at'])


def test_multiday_extrema_keep_the_first_crossing_and_ignore_a_later_recovery():
    from household.multiday_energy import _summaries
    data = inputs(hours=72)
    storage = simulate_profiled_storage(**data, include_native_points=True)
    points = storage.pop('native_points')
    summaries = _summaries(storage, points[0]['at'], 10., points)
    for summary in summaries.values():
        assert summary['minimum_soc_pct'] == pytest.approx(9.)
        assert summary['first_cutoff_at'] == summary['minimum_at'] == points[1]['at']
        assert summary['final_soc_pct'] > 95


@pytest.mark.parametrize('count',[13,24,25,26,553])
def test_trace_preserves_energy_and_real_clocks_on_split_hours(count):
    data = inputs(initial=85.)
    rows = data['steps']
    start = datetime.fromisoformat(rows[0]['start'])
    # A short first step followed by uneven intervals, including a chunk
    # boundary and the 576-step whole-forecast limit.
    offsets = [0,1]+[1+(3599*i)//(count-1) for i in range(1,count)]
    rows[:2] = [dict(start=(start+timedelta(seconds=a)).isoformat(),
                     end=(start+timedelta(seconds=b)).isoformat(),potential_pv_kwh=0.)
                for a,b in zip(offsets,offsets[1:])]
    original = simulate_profiled_storage(**data)
    traced = simulate_profiled_storage(**data,include_native_points=True)
    points = traced.pop('native_points')
    assert canonical(original) == canonical(traced)
    assert len(points) == len(rows)+1
    for point,offset in zip(points[:count+1],offsets,strict=True):
        assert datetime.fromisoformat(point['at']) == start+timedelta(seconds=offset)
        # 361 W AC at .95 inverter and .95 discharge efficiency drains
        # four percentage points from the 10 kWh bank per elapsed hour.
        assert point['soc_pct'] == pytest.approx(85-4*offset/3600,abs=1e-10)
    assert traced['trajectory'][0]['cumulative_potential_pv_kwh'] == 0
    assert traced['trajectory'][0]['cumulative_modeled_captured_pv_kwh'] == 0
