from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from review_forecast_weather import reconcile_irradiance

HOUR = timedelta(hours=1)


def example(origin='2026-12-30T00:30:15+00:00', n=26):
    start = datetime.fromisoformat(origin)
    boundary = start + 24 * HOUR
    hour = start.replace(minute=0, second=0, microsecond=0)
    profiles = {}
    clocks = {}
    for i, (name, value) in enumerate((('nearTerm', 500.0), ('extended', 250.0))):
        stamp = (hour - (2 + i) * HOUR).isoformat()
        capture = (hour - HOUR).isoformat()
        digest = str(i + 1) * 64
        clocks[name] = dict(status='AVAILABLE', source=dict(
            snapshot_sha256=digest, initialized_at=stamp, ingestion_completed_at=capture))
        rows = []
        for j in range(1, n + 1):
            at = hour + j * HOUR
            rows.append(dict(at=at.isoformat(), radiationWm2=value, solar=dict(
                start=(at-HOUR).isoformat(), end=at.isoformat(), total_j_m2=value*3600)))
        profiles[name] = dict(origin=origin, snapshot_sha256=digest, issued_at=stamp,
                              captured_at=capture, available_by=origin, rows=rows)
    hours = []
    intervals = []
    left = start
    for j in range(1, n + 1):
        right = hour + j * HOUR
        name = 'nearTerm' if j <= 25 else 'extended'
        hours.append(dict(at=right.isoformat(), forecastProfile=name,
                          radiationWm2=profiles[name]['rows'][j-1]['radiationWm2'],
                          cloudPct=0 if j == 1 else 80, isDay=j <= 2))
        while left < right:
            limit = min(right, boundary) if left < boundary else right
            end = min(left + timedelta(minutes=5), limit) if left < boundary else limit
            intervals.append(dict(start=left.isoformat(), end=end.isoformat(), value=(end-left)/HOUR))
            left = end
    return dict(origin=origin, profiles=profiles, intervals=intervals, detail=dict(
        timezone='America/Denver', days=[dict(hours=hours)], profiles=clocks))


def test_native_hour_end_and_subhour_handoff():
    data = example()
    before = deepcopy(data)
    report = reconcile_irradiance(**data)
    rows = report['hours']
    assert data == before
    assert len(rows) == 26
    assert (report['matched'], report['different'], report['missing']) == (26, 0, 0)
    assert rows[0]['irradiation_wh_m2'] == pytest.approx(500 * 1785/3600)
    assert rows[0]['potential_kwh'] == pytest.approx(1785/3600)
    assert rows[0]['cloud_pct'] == 0
    assert rows[23]['profiles'] == ['nearTerm']
    assert rows[24]['profiles'] == ['nearTerm', 'extended']
    assert rows[24]['display_profile'] == 'nearTerm'
    assert rows[24]['irradiation_wh_m2'] == pytest.approx((500 * 1815 + 250 * 1785)/3600)
    assert rows[24]['potential_kwh'] == pytest.approx(1)
    assert rows[25]['profiles'] == ['extended']
    assert report['days'][0]['mean_daylight_cloud_pct'] == 40
    assert report['days'][1]['mean_daylight_cloud_pct'] is None


def test_report_disagreement_without_replacing_original():
    data = example()
    shown = data['detail']['days'][0]['hours']
    shown[11]['radiationWm2'] = 0
    shown[-2]['radiationWm2'] = 250
    shown.pop()
    result = reconcile_irradiance(**data)
    assert (result['matched'], result['different'], result['missing']) == (23, 2, 1)
    assert result['hours'][11]['display_w_m2'] == 0
    assert result['hours'][11]['source_w_m2'] == 500
    assert result['hours'][-1]['display_w_m2'] is None
    assert result['hours'][-1]['irradiation_wh_m2'] == 250
    assert result['hours'][-1]['cloud_pct'] is None
    assert result['hours'][-1]['potential_kwh'] == 1


@pytest.mark.parametrize('at,count', [
    ('2026-03-08T07:00:00+00:00', 23),
    ('2026-11-01T06:00:00+00:00', 25),
])
def test_local_clock_changes_and_midnight(at, count):
    data = example(origin=at, n=49)
    result = reconcile_irradiance(**data)
    day = result['days'][0]
    assert day['date'] == at[:10]
    assert day['duration_hours'] == day['potential_kwh'] == count
    assert sum(d['duration_hours'] for d in result['days']) == 49
    assert len({x['start'] for x in result['hours']}) == 49
    assert result['hours'][24]['profiles'] == ['extended']
    assert result['hours'][24]['display_profile'] == 'nearTerm'


def test_zero_is_not_missing():
    data = example()
    for step in data['intervals']:
        step['value'] = 0
    row = data['profiles']['nearTerm']['rows'][0]
    row['radiationWm2'] = row['solar']['total_j_m2'] = 0
    shown = data['detail']['days'][0]['hours'][0]
    shown.update(radiationWm2=0, isDay=None)
    result = reconcile_irradiance(**data)
    assert result['matched'] == 26
    assert result['days'][0]['mean_daylight_cloud_pct'] == 80
    assert result['hours'][0]['irradiation_wh_m2'] == result['hours'][0]['potential_kwh'] == 0


@pytest.mark.parametrize('damage', [
    lambda d: d['profiles']['nearTerm'].update(snapshot_sha256='3'*64),
    lambda d: d['profiles']['extended'].update(issued_at=d['origin']),
    lambda d: d['profiles']['extended'].update(available_by='2027-01-01T00:00:00+00:00'),
    lambda d: d['profiles']['nearTerm']['rows'][0]['solar'].update(total_j_m2=1),
    lambda d: d['profiles']['nearTerm']['rows'][0]['solar'].update(start=d['origin']),
    lambda d: d['profiles']['extended']['rows'].pop(),
    lambda d: d['profiles']['nearTerm']['rows'].append(d['profiles']['nearTerm']['rows'][1]),
    lambda d: d['profiles']['nearTerm'].update(origin='2026-12-29T23:00:00+00:00'),
    lambda d: d['profiles']['nearTerm']['rows'][0].update(radiationWm2=float('inf')),
    lambda d: d['detail']['days'].append(d['detail']['days'][0]),
    lambda d: d['detail']['days'][0]['hours'][1].update(forecastProfile='unknown'),
    lambda d: d['detail']['days'][0]['hours'][1].update(cloudPct=True),
    lambda d: d['detail']['days'][0]['hours'][1].update(isDay=1),
    lambda d: d['detail']['days'][0]['hours'][1].update(radiationWm2=-1),
    lambda d: d['intervals'][0].update(value=True),
    lambda d: d['intervals'][1].update(value=float('nan')),
    lambda d: d['intervals'][2].update(value=-0.1),
    lambda d: d['intervals'][0].update(start='2026-12-30T00:00:00+00:00'),
    lambda d: d['intervals'].pop(0),
    lambda d: d['intervals'].pop(12),
    lambda d: d['intervals'].extend(d['intervals']),
    lambda d: d['intervals'][-1].update(end='2026-12-31T01:59:59+00:00'),
    lambda d: d['detail'].update(timezone='Asia/Kathmandu'),
])
def test_malformed_or_misaligned_original_fails_closed(damage):
    data = example()
    damage(data)
    with pytest.raises(ValueError):
        reconcile_irradiance(**data)


def test_admission_interrupt_propagates():
    def cancelled():
        raise TimeoutError
    with pytest.raises(TimeoutError):
        reconcile_irradiance(**example(), guard=cancelled)
