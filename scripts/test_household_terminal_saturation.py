from datetime import timedelta
import json
import pytest

from test_weather_energy_history import source, START, END
from weather_learning.contracts import identity
from household_terminal_saturation import reconcile_hour


def reseal(hour):
    hour['source_sha256'] = identity({k: v for k, v in hour.items() if k != 'source_sha256'})
    return hour


def reading(row, watts):
    wire = json.loads(row[1])
    wire['fields']['battery.dc_power_w']['watts'] = watts
    row[1] = json.dumps(wire)


def test_full_charge_then_discharge_is_not_a_capacity_test():
    hour = source(100)
    for index, row in enumerate(hour['rows']['power']):
        reading(row, 500 if index < 30 else -100)
    r = reconcile_hour(reseal(hour))
    full = r['at_100']
    assert full['terminal_charge_kwh'] == pytest.approx(.25)
    assert full['terminal_discharge_kwh'] == pytest.approx(.05)
    assert full['covered_seconds'] == full['soc_seconds'] == 3600
    assert r['recoverable_storage_kwh'] is None and not r['capacity_qualified']
    assert r['completion'] == 'unknown' and r['automatic_actuation'] is False
    assert r['below_100']['terminal_charge_kwh'] is None


def test_crossing_and_expiry_split_a_power_interval_without_bridging():
    hour = source(100)
    soc = hour['rows']['soc']
    first = source(99)['rows']['soc'][0]
    at, raw = soc[1]
    # Recorded at second 60, persisted at second 75, expires at second 180.
    hour['rows']['soc'] = [first, [(START + timedelta(seconds=75)).isoformat(), raw]]
    r = reconcile_hour(reseal(hour))
    assert r['below_100']['covered_seconds'] == 60
    assert r['at_100']['covered_seconds'] == 105
    assert r['at_100']['terminal_charge_kwh'] == pytest.approx(105 / 3600)
    assert r['unknown_soc']['covered_seconds'] == 3435
    assert r['total']['terminal_charge_kwh'] == pytest.approx(1)


def test_missing_power_is_unknown_and_observed_zero_is_measured():
    hour = source(100)
    for row in hour['rows']['power']:
        reading(row, 0)
    assert reconcile_hour(reseal(hour))['at_100']['terminal_charge_kwh'] == 0
    hour['rows']['power'] = []
    r = reconcile_hour(reseal(hour))['at_100']
    assert r['terminal_charge_kwh'] is None and r['terminal_discharge_kwh'] is None
    assert r['missing_seconds'] == 3600


def test_before_bank_epoch_and_ambiguous_evidence():
    hour = source(100)
    hour['bank_start'] = (START + timedelta(minutes=15)).isoformat()
    with pytest.raises(ValueError):
        reconcile_hour(hour)
    result = reconcile_hour(reseal(hour))
    assert result['at_100']['soc_seconds'] == 2700
    assert result['unknown_soc']['soc_seconds'] == 900
    hour['rows']['power'].append(hour['rows']['power'][-1])
    with pytest.raises(ValueError):
        reconcile_hour(reseal(hour))


def test_known_at_and_hour_are_bound_to_the_original():
    hour = source(100)
    with pytest.raises(ValueError):
        reconcile_hour(hour, known_at=END)
    with pytest.raises(ValueError):
        reconcile_hour(hour, expected_start=END)
    report = reconcile_hour(hour)
    assert report['source_sha256'] == hour['source_sha256']
    assert report['available_at'] == hour['received_at']
    assert report['report_id'] == identity({k:v for k,v in report.items() if k != 'report_id'})


def test_sequence_keeps_explicit_missing_hours_and_checks_source_clock(tmp_path):
    import gzip
    from household_terminal_saturation import replay
    path = tmp_path / START.strftime('%Y%m%dT%H.energy.json.gz')
    path.write_bytes(gzip.compress(json.dumps(source(100)).encode()))
    now = END + timedelta(hours=2)
    observed, missing = replay(tmp_path, START, 2, known_at=now)
    assert observed['at_100']['covered_seconds'] == 3600
    assert missing == dict(start=END.isoformat(), status='missing_original')
    with pytest.raises(ValueError):
        list(replay(tmp_path, START, 2, known_at=END))
    path.rename(tmp_path / END.strftime('%Y%m%dT%H.energy.json.gz'))
    with pytest.raises(ValueError):
        list(replay(tmp_path, END, 1, known_at=now))


def test_saturated_half_kwh_and_missing_soc_leave_terminal_total_intact():
    hour = source(100)
    for row in hour['rows']['power']:
        reading(row, 500)
    valid = reconcile_hour(reseal(hour))
    assert valid['at_100']['terminal_charge_kwh'] == pytest.approx(.5)
    hour['rows']['soc'] = []
    missing = reconcile_hour(reseal(hour))
    assert missing['total'] == valid['total']
    assert missing['unknown_soc'] == valid['at_100']
    assert missing['at_100']['terminal_charge_kwh'] is None
