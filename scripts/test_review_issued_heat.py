"""Refuse unsafe weather substitution and avoid resetting to measured endpoints."""
from datetime import timedelta
from types import SimpleNamespace

import pytest

from review_issued_heat import conditioned, continue_one, STEP, HOUR
from review_heat_transfer import FIRST
from thermal_model.heat_balance import Plant, Wall
from thermal_model.heat_identification import Estimate


def example():
    source=dict(origin=FIRST.isoformat(), issued_at=(FIRST-HOUR).isoformat(),
                captured_at=(FIRST-2*STEP).isoformat(), available_by=(FIRST-STEP).isoformat(),
                snapshot_sha256='a'*64)
    steps = [[(FIRST+i*STEP).isoformat(),50.,300.,10.,190.] for i in range(1,289)]
    raw=dict(step_fields=['end','outdoor_f','radiation_wm2','elevation','azimuth'],
             source=source, conditioned_steps=steps)
    return raw, source.copy(), SimpleNamespace(area_m2=40.,beam_shgc=[.75])


def test_same_source_requires_original_adapter_clocks_and_snapshot():
    data, original, glass = example()
    data['conditioned_steps'][1][3] = -3.
    values, matched = conditioned(data, original, FIRST, glass)
    assert matched and len(values)==24
    assert values[0]==pytest.approx((10.,8.25)) and values[1]==pytest.approx((10.,9.))
    assert not conditioned(data,dict(original,snapshot_sha256='b'*64), FIRST, glass)[1]
    assert not conditioned(data,dict(original,captured_at=original['issued_at']), FIRST, glass)[1]


@pytest.mark.parametrize('case', ['late','shifted','nonfinite','absent','order'])
def test_early_weather_only(case):
    data, original, glass = example()
    if case == 'late':
        data['source']['available_by']=(FIRST+timedelta(microseconds=1)).isoformat()
    if case == 'shifted':
        data['conditioned_steps'][25][0]=data['conditioned_steps'][26][0]
    if case == 'nonfinite':
        data['conditioned_steps'][3][2]=float('nan')
    if case == 'absent':
        data['conditioned_steps'].pop()
    if case == 'order':
        data['step_fields'][1:3]=['radiation_wm2','outdoor_f']
    with pytest.raises(ValueError):
        conditioned(data, original, FIRST, glass)


def test_delayed_solar_gain_and_missing_forcing_stop_only_one_scenario():
    estimate = Estimate(Plant(1.,9.,.2,.35,.05,.7),.1,Wall(.1,0.),{})
    initial = (19.,18.)
    sky = [(1.,4.), (0.,0.), (2.,0.)]
    a = continue_one(estimate, initial, FIRST, sky)
    b = continue_one(estimate, initial, FIRST, [(1.,0.), *sky[1:]])
    assert a[2][1] > b[2][1] and a[2][0] > b[2][0]
    assert continue_one(estimate, initial, FIRST, [sky[0], (0.,None), sky[-1]]) == a[:1]
    assert continue_one(None, initial, FIRST, sky) == []
