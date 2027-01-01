from dataclasses import replace
from datetime import timedelta

import pytest

from review_heat_path import ARMS
from review_heat_response import Hour, scoring
from review_heat_transfer import DAYS, FIRST
from review_slow_mass import SPLIT, report, review_day, traces, window
from thermal_model.heat_balance import Forcing, Plant, State, Wall, advance
from thermal_model.heat_identification import Estimate, HOUR, Sample
from thermal_model.slow_mass import Reservoir


P = Plant(1.7, 11., .4, .09, .05, .37)
X = State(22., 18.)
W = Forcing(FIRST, FIRST+HOUR, -1., 10., 4., .25, .045)


@pytest.mark.parametrize('minutes', [1, 5, 60])
@pytest.mark.parametrize('q, outdoor, base', [(0., 0., 5.), (40., -10., 18.), (0., 33., 23.)])
def test_implicit_flows_close_all_nodes(minutes, q, outdoor, base):
    state = X
    step = timedelta(minutes=minutes)
    for i in range(4):
        u = replace(W, start=FIRST+i*step, end=FIRST+(i+1)*step, outdoor=outdoor,
                    boundary=base, admitted_kw=q if i < 2 else 0.)
        y = SPLIT.advance(P, state, u)
        h, end = u.hours, y.state
        cs = SPLIT.fraction * P.cm
        slow = state.mass if i == 0 else state.slow
        assert y.residual == pytest.approx(0, abs=1e-10)
        assert y.solar == h*u.admitted_kw and y.internal == h*u.internal_kw
        assert y.outside_loss == pytest.approx(h*(P.hao+u.extra_loss_kw_k)*(end.air-outdoor))
        assert y.boundary_loss == pytest.approx(h*P.hmb*(end.mass-base))
        assert y.mass_to_air == pytest.approx(h*P.ham*(end.mass-end.air))
        assert y.mass_to_slow == pytest.approx(h*cs/SPLIT.relaxation_hours*(end.mass-end.slow))
        assert y.slow_change == pytest.approx(cs*(end.slow-slow))
        assert y.mass_change == pytest.approx((P.cm-cs)*(end.mass-state.mass))
        assert y.air_change == pytest.approx(P.ca*(end.air-state.air))
        assert y.air_change == pytest.approx(y.solar*P.air_share+y.internal+y.mass_to_air-y.outside_loss)
        assert y.mass_change == pytest.approx(y.solar*(1-P.air_share)-y.boundary_loss-y.mass_to_air-y.mass_to_slow)
        assert y.slow_change == pytest.approx(y.mass_to_slow)
        state = end


def test_closed_system_and_fast_coupling_limit():
    p = replace(P, hmb=0., hao=0.)
    s = X
    for i in range(72):
        w = replace(W, start=FIRST+i*HOUR, end=FIRST+(i+1)*HOUR, internal_kw=0.,
                    extra_loss_kw_k=0., admitted_kw=8. if i < 3 else 0.)
        result = SPLIT.advance(p, s, w)
        s = result.state
        assert result.boundary_loss == result.outside_loss == 0.
        inventory = p.ca*s.air+p.cm*(.5*s.mass+.5*s.slow)
        assert inventory == pytest.approx(p.relative_heat(X, 0)+8*min(i+1,3))
    collapsed = Reservoir(.5, 1e-10).advance(P, X, W)
    simple = advance(P, X, W)
    assert collapsed.state.air == pytest.approx(simple.state.air, abs=1e-9)
    assert collapsed.state.mass == pytest.approx(simple.state.mass, abs=1e-9)


def test_delayed_release_is_internal_and_never_adds_solar_input():
    y = SPLIT.advance(P, X, W)
    warmer = replace(y.state, slow=26.)
    dark = replace(W, start=W.end, end=W.end+HOUR, admitted_kw=0., internal_kw=0.)
    a, b = (SPLIT.advance(P, s, dark) for s in (y.state, warmer))
    assert a.solar == b.solar == 0.
    assert b.mass_to_slow < 0 and b.state.air > a.state.air
    with pytest.raises(ValueError, match='consecutive'):
        SPLIT.advance(P, b.state, dark)


@pytest.mark.parametrize('fraction, tau', [(0,3.), (1,24.), (.7,0.), (.5,-2.), (.1,float('nan')), (.8,True)])
def test_nonphysical_splits_rejected(fraction, tau):
    with pytest.raises(ValueError):
        Reservoir(fraction, tau)


def fixtures():
    models = {name:(Estimate(P, .2, Wall(0.,0.), {}),None) for name in ARMS}
    data = {}
    for i in range(72):
        t = FIRST+i*HOUR
        q = 4. if i%24 < 8 else 0.
        x = Sample(t, t+HOUR, 18., 17., 18., 17., 6., 2., q, q == 0.)
        data[t] = Hour(x, q, q, 0., 0., q)
    return models, data


def test_untouched_paths_clock_break_and_no_future_measurement_reset():
    models, data = fixtures()
    steps, reason = window(data, {}, FIRST)
    assert len(steps)==72 and reason is None
    before = traces(steps, 'glass', models['glass'][0], lambda:None)
    changed = list(steps)
    changed[-1] = replace(steps[-1], sample=replace(steps[-1].sample, end_air=34.))
    after = traces(changed, 'glass', models['glass'][0], lambda:None)
    assert before[0]!=after[0] and before[1:] == after[1:]
    with pytest.raises(ValueError, match='consecutive'):
        traces(steps[:4]+steps[5:], 'glass', models['glass'][0], lambda:None)
    def cancel():
        raise TimeoutError
    with pytest.raises(TimeoutError):
        traces(steps, 'glass', models['glass'][0], cancel)
    missing = FIRST + 24*HOUR
    data.pop(missing)
    short, stop = window(data, {missing:'missing_wall'}, FIRST)
    assert stop=='missing_wall' and len(short)==24


def test_old_matched_before_scoring_and_independent_long_starts():
    models, hours = fixtures()
    obs, base, _ = traces(list(hours.values())[:24], 'glass', models['glass'][0], lambda:None)
    scores = {name:scoring(base, obs, FIRST) for name in ARMS}
    scores['observation'] = scoring(obs, obs, FIRST)
    control = dict(date=DAYS[0], origin=FIRST.isoformat(), consecutive_hours=24, errors=scores)
    def run():
        return review_day(DAYS[0], control, models, hours, {}, lambda:None)
    r = run()
    assert r['hours']==72
    absent = [dict(date=d, hours=0, arms={}, stopped_by='gap') for d in DAYS[1:]]
    v = report([r,*absent],'glass.slow')
    assert [v['endpoint'][k]['scheduled'] for k in ('24','48','72')] == [29,15,10]
    assert v['endpoint']['72']['count']==1 and len(v['endpoint']['48']['missing'])==14
    scores['glass']['lead_error_f']['1'][0] += .25
    with pytest.raises(ValueError, match='changed frozen'):
        run()
