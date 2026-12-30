"""Non-operational physical balance checks without synthetic production traffic."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import math
import pytest
from thermal_model.heat_balance import (
    Wall, State, Plant, Forcing, advance, rollout, discomfort, reset_energy
)

T = datetime(2026, 12, 21, 14, tzinfo=timezone.utc)
H = timedelta(hours=1)
P = Plant(1., 10., 2., .3, .04, .2)
F = Forcing(T, T+H, -10., 5., 8., .3)


@pytest.mark.parametrize('period', [1, 5, 15, 60])
@pytest.mark.parametrize('share', [0., .4, 1.])
def test_two_nodes_close_before_reset(period, share):
    p = replace(P, air_share=share)
    b = advance(p, State(20., 22.), replace(F, end=T+timedelta(minutes=period)))
    assert b.air_change == pytest.approx(share*b.solar + b.internal + b.mass_to_air - b.outside_loss)
    assert b.mass_change == pytest.approx((1-share)*b.solar - b.mass_to_air - b.boundary_loss)
    assert abs(b.residual) < 1e-12
    assert reset_energy(p, b.state, State(b.state.air+1, b.state.mass-1)) == pytest.approx(dict(air=1, mass=-10))


def test_insulated_net_energy_exact_and_stiff_limit():
    p = Plant(2., 100., 10000., 0., 0., .6)
    state = State(25., 15.)
    for _ in range(8):
        b = advance(p,state,replace(F,admitted_kw=0.,internal_kw=0.))
        state = b.state
        assert 15 <= state.mass <= state.air+1e-12 <= 25
        assert p.relative_heat(state,15) == pytest.approx(20)
    assert state.air == pytest.approx(15+20/102)


def test_scaling_the_unobserved_heat_input_and_capacities_does_not_identify_reserve():
    initial = State(21., 19.)
    base = advance(P, initial, F)
    other = replace(P, ca=2*P.ca, cm=2*P.cm, ham=2*P.ham, hao=2*P.hao, hmb=2*P.hmb)
    scaled = advance(other, initial, replace(F, admitted_kw=2*F.admitted_kw, internal_kw=2*F.internal_kw))
    assert base.state == scaled.state and scaled.solar == 2*base.solar
    assert other.relative_heat(base.state, 10) == 2*P.relative_heat(base.state, 10)


def test_observation_operator_and_no_hindsight_reset():
    o = Wall(.25, 1.5)
    s = State(23., 19.)
    assert o.predicted(s) == 21.5 and o.inverse(s.air,21.5) == s
    one = rollout(P, s, [F], start=T)
    two = rollout(P, s, [F,replace(F,start=F.end,end=T+2*H)], start=T)
    assert two[:1] == one
    assert advance(P, one[0][1].state, F) == two[1][1]
    with pytest.raises(ValueError):
        rollout(P, s, [F,F], start=T)
    for fn in (lambda: Wall(1,0),lambda: State(0, math.nan),lambda: replace(F, outdoor=None),
               lambda: replace(P, ca=0),lambda: replace(P, ham=-1),lambda: replace(P, air_share=1.1),
               lambda: replace(F, admitted_kw=-1),lambda: replace(F,start=T.replace(tzinfo=None))):
        with pytest.raises(ValueError):
            fn()


def test_first_crossing_visible_even_after_recovery():
    c = discomfort([(T,22),(T+H,18),(T+2*H,22),(T+3*H,26)],lower=20,upper=24)
    assert c['first_below'] == T+H/2 and c['first_above'] == T+2.5*H
    assert c['hours_below'] == c['cold_k_hours'] == 1
    assert c['hot_k_hours'] == c['hours_above'] == .5
    assert c['low'] == (T+H,18) and c['thermal_soc'] is None
    assert discomfort([(T,20),(T+H,21)],lower=20,upper=24)['first_below'] is None
    with pytest.raises(ValueError):
        discomfort([(T,10),(T+2*H,8)],lower=18,upper=20)


def test_repeated_clock_hour_is_one_elapsed_hour():
    denver = ZoneInfo('America/Denver')
    a = datetime(2026, 11, 1, 1, 30, fold=0,tzinfo=denver)
    b = a.replace(fold=1)
    assert replace(F, start=a, end=b).hours == 1
    assert discomfort([(a,14),(b,16)], lower=20,upper=24)['cold_k_hours'] == 5
