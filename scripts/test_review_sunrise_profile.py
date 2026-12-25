from datetime import datetime, timedelta, timezone
from math import fsum
import pytest
from weather_learning.solar_components import reconstruct_hour
from review_sunrise_profile import elevation_profile


def sample(total=200000, direct=150000, night=False):
    start = datetime(2026, 12, 24, 14, tzinfo=timezone.utc)
    positions = [
        dict(at=(start + timedelta(minutes=5 * (i + 1))).isoformat(),
             azimuth_degrees=120.0, elevation_degrees=-1.0 if night else float(i + 1))
        for i in range(12)
    ]
    packet = reconstruct_hour(start=start, end=start + timedelta(hours=1),
                              total_j_m2=total, direct_j_m2=direct, positions=positions)
    assert packet['status'] == 'native_components'
    return packet['segments']


def test_energy_before_terrain():
    r = sample()
    r[0]['direct_beam_visible'] = False
    c = elevation_profile(r)
    assert c[0]['dni_w_m2'] == 0 < c[0]['raw_dni_w_m2']
    assert c[1]['dni_w_m2'] < r[1]['dni_w_m2'] < c[-1]['dni_w_m2']
    for key, total in [('raw_ghi_w_m2', 200000), ('raw_bhi_w_m2', 150000), ('raw_dhi_w_m2', 50000)]:
        assert fsum((x[key] * 300 for x in c)) == pytest.approx(total)


def test_dark():
    assert elevation_profile(sample(0, 0, True)) == sample(0, 0, True)
    assert elevation_profile(sample(10000, 0)) == sample(10000, 0)


def test_bounds():
    with pytest.raises(ValueError):
        elevation_profile(sample()[:-1])
    with pytest.raises(ValueError):
        elevation_profile(sample(700000, 700000))


@pytest.mark.parametrize('field,value', [
    ('raw_bhi_w_m2', float('nan')),
    ('raw_ghi_w_m2', -1),
    ('direct_beam_visible', 1), ('elevation_degrees', 91),
    ('end', '2026-12-24T14:00:30+00:00')])
def test_invalid_source(field, value):
    rows = sample()
    rows[0][field] = value
    with pytest.raises(ValueError):
        elevation_profile(rows)
