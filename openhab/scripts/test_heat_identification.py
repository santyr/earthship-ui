from dataclasses import replace
from datetime import datetime, timedelta, timezone
from math import sin, pi
import pytest
from thermal_model.heat_balance import State, Plant, Forcing, Wall, advance
from thermal_model.heat_identification import Sample, fit

ZERO = datetime(2025,12,1,tzinfo=timezone.utc)
H = timedelta(hours=1)
LIMIT = ZERO + 42*24*H
MODEL = Plant(1.25,12.5,.45,.075,.035,.3)
SENSOR = Wall(.2,-.75)


def synthesize():
    rows = []
    x = State(20.,17.)
    for k in range(42*24):
        a = ZERO+k*H
        outside = 7+5*sin(k*pi/12)+4*sin(k*pi/47)
        solar = max(0,4*sin((k%24-6)*pi/12)) if 6 < k%24 < 18 else 0
        forcing = Forcing(a,a+H,outside, outside, solar,.14)
        y = advance(MODEL,x,forcing).state
        rows.append(Sample(a,LIMIT,x.air,SENSOR.predicted(x),y.air,SENSOR.predicted(y),
                           outside,outside,solar,solar==0))
        x = y
    return rows


def estimate(rows):
    return fit(rows, ratio=10, operator=SENSOR,from_time=ZERO,through=LIMIT,cutoff=LIMIT+24*H,
               mass_boundary=True,guard=lambda:None)


def test_scope_is_opt_in_and_excludes_future_receipts(monkeypatch):
    for key in ('EARTHSHIP_QUALIFICATION_FIT','EARTHSHIP_REMOTE_QUALIFICATION_FIT'):
        monkeypatch.delenv(key,raising=False)
    rows = synthesize()
    with pytest.raises(ValueError,match='opt-in'):
        estimate(rows)
    monkeypatch.setenv('EARTHSHIP_QUALIFICATION_FIT','1')
    for bad in (rows[:240], rows+[rows[-1]], rows[:-1]+[replace(rows[-1],available_at=LIMIT+25*H)]):
        with pytest.raises(ValueError):
            estimate(bad)


def test_separate_night_and_day_recover_known_solution_not_absolute_scale(monkeypatch):
    monkeypatch.setenv('EARTHSHIP_QUALIFICATION_FIT','1')
    rows = synthesize()
    result = estimate(rows)
    for k in MODEL.__slots__:
        assert getattr(result.plant,k) == pytest.approx(getattr(MODEL,k))
    assert result.assumed_internal_kw == pytest.approx(.14)
    assert not result.support['capacity_identified']
    altered = estimate([replace(x,heat=2*x.heat) for x in rows])
    assert altered.plant.cm == pytest.approx(2*MODEL.cm)
    assert altered.plant.air_share == pytest.approx(MODEL.air_share)
    assert altered.assumed_internal_kw == pytest.approx(2*.14)
    initial = State(21., 20.)
    # The measured endpoint must not be used to update the forecast during propagation.
    assert result.simulate(initial,rows[0]) == result.simulate(initial,replace(rows[0],end_air=38,end_wall=10))
