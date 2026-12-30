"""The dark counterfactual is a loss-offset experiment, never a household controller."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from thermal_model.heat_balance import Forcing, Plant, State
from thermal_model.heat_reserve import study

ORIGIN = datetime(2026, 12, 23, 1, tzinfo=timezone.utc)
PLANT = Plant(ca=1., cm=10., ham=.5, hao=.3, hmb=.01, air_share=.3)


def sequence(n=24, *, sun=0., outdoor=0., internal=0.):
    def t(i):
        return ORIGIN+timedelta(hours=i)
    return tuple(Forcing(t(i),t(i+1),outdoor,outdoor,sun,internal) for i in range(n))


def assess(*, state=State(23.,22.), steps=None, plant=PLANT, guard=lambda:None):
    return study(plant,state,sequence() if steps is None else steps,start=ORIGIN,
                 lower=20.,upper=24.,guard=guard)


def test_exact_air_draw_and_disconnected_mass():
    # The two excess degree-hours in the accessible node offset 2 kWh at
    # 1 kWh/K. The distant 5 K * 10 kWh/K cannot cross a zero conductance.
    p=replace(PLANT,ham=0.,hmb=0.)
    x=assess(state=State(22,25),plant=p,steps=sequence(1))
    assert x['empty_make_up_kwh_th']==pytest.approx(6)
    assert x['make_up_kwh_th']==pytest.approx(4)
    assert x['above_floor']==pytest.approx(dict(initial_kwh_th=52.,used_kwh_th=2.,
                                            lost_kwh_th=0.,remaining_kwh_th=50.))
    assert x['rough_signed_kwh_th']==52
    assert x['no_more_sun']['first_below']>ORIGIN
    assert x['conditioned']==x['no_more_sun']
    assert x['thermal_soc'] is None and not x['qualified'] and not x['automatic_actuation']


def test_warm_weather_does_not_manufacture_demand():
    x=assess(steps=sequence(outdoor=25.,sun=1.))
    assert x['make_up_kwh_th']==x['empty_make_up_kwh_th']==0
    assert x['above_floor']['initial_kwh_th']>0 and x['net_avoided_kwh_th']==0
    assert x['no_more_sun']['first_below'] is None
    assert x['conditioned']['hot_k_hours']>x['no_more_sun']['hot_k_hours']


@pytest.mark.parametrize('air,mass',[(15.,21.),(25.,19.),(20.,20.),(18.,17.),(27.,28.)])
def test_account_separately_for_initial_cold_and_warm_nodes(air,mass):
    x=assess(state=State(air,mass))
    surplus,debt=x['above_floor'],x['below_floor']
    assert surplus['initial_kwh_th']==max(air-20,0)+10*max(mass-20,0)
    assert debt['initial_kwh_th']==max(20-air,0)+10*max(20-mass,0)
    for z in (surplus,debt):
        assert min(z.values())>=0
        assert z['initial_kwh_th']==pytest.approx(z['lost_kwh_th']+z['used_kwh_th']+z['remaining_kwh_th'])
    assert x['net_avoided_kwh_th']==pytest.approx(surplus['used_kwh_th']-debt['used_kwh_th'])
    assert x['rough_signed_kwh_th']==pytest.approx(surplus['initial_kwh_th']-debt['initial_kwh_th'])
    if air<20:
        assert x['conditioned']['first_below']==ORIGIN


def test_horizon_and_solar_change_only_the_expected_results():
    a=assess(steps=sequence(1))
    b=assess()
    c=assess(steps=sequence(sun=3.))
    assert a['above_floor']['used_kwh_th']<b['above_floor']['used_kwh_th']
    assert b['net_avoided_kwh_th']==c['net_avoided_kwh_th']
    assert b['conditioned']!=c['conditioned'] and b['no_more_sun']==c['no_more_sun']
    assert c['through']==ORIGIN+timedelta(days=1)
    assert b['gross_release_kwh_th']>0


def test_scaling_capacity_and_flux_together_preserves_temperature_not_energy():
    p=PLANT
    twice=Plant(2*p.ca,2*p.cm,2*p.ham,2*p.hao,2*p.hmb,p.air_share)
    a=assess(steps=sequence(sun=3.,internal=.1))
    b=assess(plant=twice,steps=sequence(sun=6.,internal=.2))
    for k in ('conditioned','no_more_sun'):
        assert a[k]==b[k]
    assert b['net_avoided_kwh_th']==pytest.approx(2*a['net_avoided_kwh_th'])
    assert a['scale_identified'] is False


def test_never_skip_an_hour_or_extend_an_expired_budget():
    with pytest.raises(ValueError):
        assess(steps=())
    with pytest.raises(ValueError):
        assess(steps=sequence(4)[::2])
    with pytest.raises(ValueError):
        assess(steps=sequence(73))
    n=0
    def deadline():
        nonlocal n
        n+=1
        if n>34:
            raise TimeoutError
    with pytest.raises(TimeoutError):
        assess(guard=deadline)
    assert n==35
