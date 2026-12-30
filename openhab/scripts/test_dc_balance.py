"""Read-only DC bus experiment. No equipment drivers, service or live state."""
from datetime import datetime, timedelta, timezone
from dataclasses import replace
from math import fsum

import pytest

from household.dc_balance import Limits, Supply, Bank, step, simulate
from household_pv_model import simulate_storage, STORAGE_ASSUMPTIONS

T = datetime(2026,11,1,7,30,tzinfo=timezone.utc)
H = timedelta(hours=1)
B = Bank('fixture-bank',20.,10.,.96,.95,.94,.93,.047,'fixture')


def leg(i=0, pv=2., ac=.4, limits=Limits('bulk')):
    return Supply((T+i*H).isoformat(),(T+(i+1)*H).isoformat(),pv,ac,0.,limits,'assumed_absent')


def study(soc,rows):
    return simulate(B,soc,rows,origin=T.isoformat(),parent_id='same-sky')


def test_limit_at_full_does_not_change_available_generation_or_invent_storage():
    x=leg(pv=4.,ac=.475)
    depleted,full,higher=[step(B,e,replace(x,load_ac_kwh=w)) for e,w in [(5.,.475),(20.,.475),(20.,.95)]]
    assert depleted['potential_kwh']==full['potential_kwh']==higher['potential_kwh']==4
    assert depleted['controller_output_kwh']>higher['controller_output_kwh']>full['controller_output_kwh']
    assert full['unused_potential_kwh']>higher['unused_potential_kwh']
    assert full['nominal_kwh']==higher['nominal_kwh']==20
    assert full['controller_output_kwh']==pytest.approx(.547)
    assert full['gauge_pct'] is None
    # Independent absorption evidence is possible even with the entire nominal inventory occupied.
    finishing=step(B,20.,replace(x,limits=Limits('absorption',finishing_kw=1.25)))
    assert finishing['terminal_charge_kwh']==pytest.approx(1.25)
    assert finishing['finishing_unassigned_kwh']==pytest.approx(1.25)
    assert finishing['nominal_kwh']==20.
    assert finishing['controller_output_kwh']>full['controller_output_kwh']


def test_voltage_controller_and_declared_taper_constraints():
    l=Limits('absorption',bus_v=50.,output_a=30.,controller_input_kw=3.,battery_charge_a=12.,
             taper=((0,1.2),(90,.6),(100,.4)))
    x=leg(limits=l,pv=4.)
    assert step(B,15,x)['terminal_charge_kwh']==pytest.approx(.6)
    assert step(B,19,x)['terminal_charge_kwh']==pytest.approx(.5)
    output=step(B,8,replace(x,load_ac_kwh=3.))
    assert output['controller_output_kwh']==1.5 and output['terminal_discharge_kwh']>0
    assert output['accepted_mppt_kwh']==pytest.approx(1.5/.96)
    assert step(B,8,replace(x,limits=Limits('bulk',controller_input_kw=.8)))['accepted_mppt_kwh']==pytest.approx(.8)


@pytest.mark.parametrize('phase',['unknown','bulk','off','fault'])
def test_explicit_non_solar_supply_and_signed_closure(phase):
    x = replace(leg(limits=Limits(phase)),other_dc_kwh=3.5,supplemental='measured_dc')
    r = step(B,20,x)
    assert r['controller_output_kwh']==0 and r['external_residual_kwh']>0
    assert r['unused_potential_kwh']==x.potential_kwh
    assert abs(r['bus_closure_error_kwh'])<1e-12
    assert step(B,16,leg(limits=x.limits))['accepted_mppt_kwh']==(0 if phase in ('off','fault') else 2)
    missing=replace(leg(i=1),supplemental='unknown',other_dc_kwh=None)
    stop=study(80,[x,missing,leg(2)])
    assert stop['partial_reason']=='other_dc_supply_unknown' and stop['through']==T+H
    assert stop['unmodeled_phase_intervals']==int(phase=='unknown')


def test_first_early_deficit_is_not_erased_by_cloudy_recovery():
    series=[leg(i,pv=v,ac=.95) for i,v in enumerate([0,0,.4,1.7,4.])]
    r=study(14,series)
    assert r['minimum']==(T+H,10.)
    assert r['first_floor_endpoint']==r['first_unmet_endpoint']==T+H
    assert r['first_recharge_after_minimum']==T+4*H
    assert r['trajectory'][-1]['nominal_pct']>14
    assert all(abs(p['bus_closure_error_kwh'])<1e-12 and
               min(p['terminal_charge_kwh'],p['terminal_discharge_kwh'])==0 for p in r['trajectory'])
    assert not r['automatic_actuation'] and not r['qualified']
    assert study(90,series)['study_id'] != r['study_id']
    assert study(8,series)['trajectory'][0]['nominal_pct']==8


def test_ideal_controller_matches_original_kernel_on_its_declared_boundary():
    p=STORAGE_ASSUMPTIONS
    bank=replace(B,controller_efficiency=1.,floor_pct=0.,inverter_efficiency=p['inverter_efficiency'],
        charge_efficiency=p['charge_efficiency'],discharge_efficiency=p['discharge_efficiency'],
        auxiliary_kw=p['system_dc_overhead_w']/1000)
    steps=[leg(i,pv=v,ac=.8) for i,v in enumerate([0,1,2,3,2,4,5,6,4,2,0,0])]
    rows=[dict(start=r.start,end=r.end,potential_pv_kwh=r.potential_kwh) for r in steps]
    for initial in (0,11,55,95,100):
        base=simulate_storage(steps=rows,initial_soc_pct=initial,nominal_bank_kwh=bank.kwh,load_ac_w=800.)
        trial=simulate(bank,initial,steps,origin=T.isoformat(),parent_id='same')['trajectory']
        for a,b in zip(base['trajectory'],trial,strict=True):
            assert a['nominal_soc_pct']==pytest.approx(b['nominal_pct'],abs=1e-10)
        assert fsum(x['accepted_mppt_kwh'] for x in trial)==pytest.approx(base['modeled_captured_pv_kwh'])
        assert fsum(x['unmet_dc_kwh'] for x in trial)==pytest.approx(base['modeled_unserved_dc_kwh'])


def test_refuse_invalid_support_and_mixed_clocks():
    for make in (lambda:Limits('unknown',taper=((0.,1.),(100.,.6))),
                 lambda:Limits('float',battery_charge_a=80.),lambda:Limits('unknown',finishing_kw=2.),
                 lambda:Limits('bulk',taper=((0.,1.),(92.,1.))),
                 lambda:study(60,[leg(),leg(2)]),lambda:study(60,[leg(),leg()]),
                 lambda:replace(B,controller_efficiency=0),lambda:replace(B,floor_pct=100),
                 lambda:step(B,4,replace(leg(),other_dc_kwh=1.)),lambda:leg(ac=float('nan'))):
        with pytest.raises(ValueError):
            make()
