from dataclasses import replace
from datetime import datetime, timezone

import pytest

from review_heat_path import (DAY, HOUR, ZONE, Plant, Estimate, complete_days,
                              estimate_paths, summarize, comparison, _trajectory)
from thermal_model.heat_balance import Wall
from thermal_model.heat_identification import Sample


START = datetime(2026, 10, 12, 6, tzinfo=timezone.utc)
STOP = START + 46*DAY
CUTOFF = STOP + DAY
SEED = Estimate(Plant(2., 20., .5, .08, .05, .56), .3, Wall(.2, .1), {})


def examples(air, factor):
    """Build two receiver histories from one known causal response."""
    model = Estimate(Plant(2.*factor, 20.*factor, .5*factor, .08*factor, .05*factor, air),
                     .3*factor, SEED.operator, {})
    current = model.operator.inverse(21., 18.)
    result = []
    for i in range(46*24):
        t = START+i*HOUR
        local = t.astimezone(ZONE)
        q = max(0., (5-abs(local.hour-13))*(.5+i%6/6))
        step = Sample(t, t+2*HOUR, current.air, model.operator.predicted(current), 1., 1.,
                      2.+i%9, 4., q, q == 0.)
        current = model.simulate(current, step).state
        result.append(replace(step, end_air=current.air, end_wall=model.operator.predicted(current)))
    return model, result


@pytest.mark.parametrize('air,factor',[(.18,.75),(.86,1.6),(0.,1.),(1.,2.1)])
def test_recovers_both_sources_and_preserves_dark_transition(monkeypatch, air, factor):
    monkeypatch.setenv('EARTHSHIP_QUALIFICATION_FIT','1')
    truth, hours = examples(air,factor)
    fitted = estimate_paths(SEED, hours, START, STOP, CUTOFF, lambda:None)
    assert fitted.plant.ca == pytest.approx(truth.plant.ca)
    assert fitted.plant.air_share == pytest.approx(air)
    assert _trajectory(fitted, hours[:48], True) == pytest.approx(_trajectory(SEED,hours[:48],True))
    assert _trajectory(fitted, hours[-24:], False) == pytest.approx(_trajectory(truth,hours[-24:],False))
    assert fitted.support['capacity_identified'] is fitted.support['automatic_actuation'] is False


def test_windows_skip_outages_and_never_repeat_local_clock():
    _, hours = examples(.25,1.)
    full = list(complete_days(hours,START,STOP,CUTOFF))
    assert len(full)==45
    assert {len(v) for v in full}=={24}
    assert {v[0].start.astimezone(ZONE).hour for v in full}=={6}
    assert len({r.start for v in full for r in v})==len(full)*24
    # Encompasses the local fall transition. The extra hour stays outside both origins.
    assert sum(a[-1].start+2*HOUR == b[0].start for a,b in zip(full,full[1:])) == 1
    missing = list(complete_days(hours[:31]+hours[32:],START,STOP,CUTOFF))
    assert len(missing)==len(full)-1
    for changed in (hours+[hours[-1]],list(reversed(hours)),
                    [replace(hours[0],available_at=CUTOFF+HOUR),*hours[1:]],
                    [*hours[:29],replace(hours[29],wall=0.),*hours[30:]]):
        with pytest.raises(ValueError):
            list(complete_days(changed,START,STOP,CUTOFF))


def test_no_reset_on_an_observation_and_no_default_training(monkeypatch):
    monkeypatch.delenv('EARTHSHIP_QUALIFICATION_FIT', raising=False)
    monkeypatch.delenv('EARTHSHIP_REMOTE_QUALIFICATION_FIT', raising=False)
    _, samples = examples(.43,.8)
    with pytest.raises(ValueError,match='opt-in'):
        estimate_paths(SEED, samples, START, STOP, CUTOFF, lambda:None)
    changed = [samples[0], *[replace(s, air=10.,wall=10.,end_air=8., end_wall=8.) for s in samples[1:24]]]
    assert _trajectory(SEED,samples[:24],False) == _trajectory(SEED,changed,False)
    monkeypatch.setenv('EARTHSHIP_QUALIFICATION_FIT','1')
    with pytest.raises(ValueError,match='insufficient'):
        estimate_paths(SEED, samples[:24*27], START, STOP, CUTOFF, lambda:None)
    with pytest.raises(ValueError,match='unobserved'):
        estimate_paths(SEED, [replace(s, heat=0.) for s in samples], START, STOP, CUTOFF, lambda:None)
    with pytest.raises(ValueError,match='late'):
        estimate_paths(SEED,samples, START, STOP, STOP, lambda:None)


def test_partial_days_support_only_their_exact_leads():
    rows = [dict(date='2026-12-09',hours=1,arms={
        'glass':dict(lead_error_f={'1':[-2.,1.]},first_day=None)})]
    result = summarize(rows,'glass')
    assert result['endpoint']['1']==dict(count=1,mae_f=[2.,1.])
    assert result['endpoint']['3']==dict(count=0,mae_f=None)
    assert result['day_mae_f'] is None and result['full']==0
    assert comparison([])['differences_f']['glass']==dict(won=0,lost=0,paired={})
