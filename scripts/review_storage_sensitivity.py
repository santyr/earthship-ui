"""One-change-at-a-time diagnostics on *verified* candidate trajectories.

Preserve original controller, AC and PV boundaries. Do not use this
retrospective analysis as a replacement for the registered DC experiment.
"""
from dataclasses import replace
from datetime import timedelta
from math import fsum, isclose
from household.dc_balance import Limits, Supply, Bank, simulate
from household.state_fields import clock
from household_pv_model import STORAGE_ASSUMPTIONS
from review_dc_forecast import DC_W

H = timedelta(hours=1)


def original(candidate):
    """Accept the previously verified storage grid and hourly expectations."""
    c = candidate
    if (c['selected'] is not False or c['automatic_actuation'] is not False or
            len(c['points']) != 72 or c['cohort']['nominal_bank_kwh'] != c['charge_capacity'] or
            c['assumptions'] != dict(STORAGE_ASSUMPTIONS)):
        raise ValueError('verified conditional 72-hour cohort required')
    p = c['assumptions']
    if p['charging_power_limit_w'] is not None or p['charging_taper_modeled']:
        raise ValueError('original kernel changed')
    bank = Bank(c['cohort']['bank_epoch'], c['charge_capacity'], 0., 1.,
                p['inverter_efficiency'],p['charge_efficiency'],p['discharge_efficiency'],
                p['system_dc_overhead_w']/1000,'conditional')
    zero = t = clock(c['original'])
    steps = []
    for s in c['steps']:
        h = (t-zero)//H
        end = clock(s['end'])
        if clock(s['start'])!=t or h >= 72 or not t < end <= zero+(h+1)*H:
            raise ValueError('wrong load or generation interval')
        row=c['points'][h]
        if clock(row['end']) != zero+(h+1)*H:
            raise ValueError('wrong load hour')
        steps.append(Supply(s['start'], s['end'],s['potential_pv_kwh'], row['ac']*((end-t)/H),
                            0.,Limits('unknown'),'assumed_absent'))
        t=end
    if t!=zero+72*H:
        raise ValueError('incomplete exposure')
    baseline = simulate(bank,c['start_soc'],steps,origin=c['original'],parent_id=c['candidate'])
    j=0
    for hour in c['points']:
        part=[]
        while j<len(steps) and clock(steps[j].end)<=clock(hour['end']):
            part.append(baseline['trajectory'][j])
            j+=1
        for name,expected in (('potential_kwh','potential'), ('controller_output_kwh','capture'),
                              ('unused_potential_kwh','spill'), ('ac_kwh','ac')):
            if not isclose(fsum(r[name] for r in part),hour[expected],rel_tol=0,abs_tol=1e-9):
                raise ValueError('balance does not match the original kernel')
        if not isclose(part[-1]['nominal_pct'],hour['soc'],rel_tol=0,abs_tol=1e-8):
            raise ValueError('original nominal charge differs')
    return bank,steps,baseline


def summarize(trial, origin):
    out={}
    for lead in (6,12,24,48,72):
        end=clock(origin)+lead*H
        items=[r for r in trial['trajectory'] if clock(r['end'])<=end]
        if not items or clock(items[-1]['end'])!=end:
            continue
        points=[trial['initial']]+[(clock(r['end']),r['nominal_pct']) for r in items]
        low=min(points,key=lambda pair:pair[1])
        def first(pred):
            return next((at for at,v in points if pred(at,v)),None)
        totals={key:fsum(r[key] for r in items) for key in (
            'potential_kwh','accepted_mppt_kwh','controller_output_kwh','unused_potential_kwh',
            'ac_kwh','auxiliary_kwh','external_dc_kwh','external_residual_kwh','terminal_charge_kwh','terminal_discharge_kwh','unmet_dc_kwh')}
        out[str(lead)]=dict(end=points[-1],minimum=low,recharge=first(lambda t,v:t>low[0] and v>low[1]),
            plan=first(lambda t,v:v<=40),conserve=first(lambda t,v:v<30),reference_12=first(lambda t,v:v<=12),
            reference_10=first(lambda t,v:v<=10),totals=totals)
    return dict(study=trial['study_id'],hours=out,clock='first_supported_endpoint')


def contrasts(candidate, *, initial=None, ac_hours=None, controller_efficiency=None):
    bank,steps,base=original(candidate)
    t=candidate['original']
    def create(case,intervals=steps,start=candidate['start_soc']):
        return summarize(simulate(case,start,intervals,origin=t,parent_id=candidate['candidate']),t)
    results=dict(replicated=summarize(base,t),planning_floor=create(replace(bank,floor_pct=10.)),
                 nearly_full=create(bank,start=99.),depleted=create(bank,start=20.),
                 auxiliary_only=create(replace(bank,auxiliary_kw=DC_W/1000)))
    if controller_efficiency is not None:
        results['controller_only']=create(replace(bank,controller_efficiency=controller_efficiency))
    if initial is not None:
        results['later_gauge_at_origin']=create(bank,start=initial)
    if ac_hours is not None:
        if len(ac_hours)!=24:
            raise ValueError('one elapsed day of matched AC observations required')
        measured=[]
        for i,x in enumerate(ac_hours):
            a=clock(t)+i*H
            if x is None:
                break
            if clock(x['start'])!=a or clock(x['end'])!=a+H:
                raise ValueError('AC endpoints differ')
            meter=x['values']['inverter_output']
            if not isclose(meter['seconds'],3600,abs_tol=1e-6,rel_tol=0):
                break
            measured.append(meter['positive_kwh'])
        if measured:
            adjusted=[]
            for s in steps:
                j=(clock(s.start)-clock(t))//H
                if j>=len(measured):
                    break
                # Same flat-within-hour convention as the original load. No imputation.
                adjusted.append(replace(s,load_ac_kwh=measured[j]*((clock(s.end)-clock(s.start))/H)))
            results['measured_hourly_ac_only']=dict(create(bank,adjusted),supported_hours=len(measured))
    return dict(candidate=candidate['candidate'],origin=t,results=results,original_selected=False,
                release_authorized=False,automatic_actuation=False,training_allowed=False)


def flat_meter_cases(candidate, hours, ac_range_w):
    """Conditional substitutions, never re-label a partially metered hour.

    Use the measured sign on known seconds. For missing AC seconds stress
    both extremes of the *data contract*, not inverter ratings. A separate
    diagnostic replaces modeled controller DC with the known export only.
    The latter is a partial-flow experiment, not an estimate of available PV.
    Hourly mean timing cannot resolve within-hour peaks or charge cycling.
    """
    if len(hours) != 24:
        raise ValueError('one elapsed day of evidence required')
    lo, hi = ac_range_w
    if lo != 0 or hi <= lo:
        raise ValueError('nonnegative AC limits required')
    bank, steps, _ = original(candidate)
    t = candidate['original']
    evidence = []
    for i, m in enumerate(hours):
        a = clock(t)+i*H
        if not m:
            evidence.append(None)
            continue
        if clock(m['start']) != a or clock(m['end']) != a+H:
            raise ValueError('different meter clocks')
        row = {}
        for key in ('controller_output', 'inverter_output'):
            v = m['values'][key]
            seconds = v['seconds']
            if not 0 <= seconds <= 3600.000001:
                raise ValueError('invalid coverage')
            if seconds and not v['negative_kwh']:
                row[key] = dict(known=v['positive_kwh'], missing=max(0., 3600-seconds))
        evidence.append(row)

    def substitute(key, gap_w):
        changed = []
        for s in steps:
            i = (clock(s.start)-clock(t))//H
            if i >= len(evidence) or not evidence[i] or key not in evidence[i]:
                break
            m = evidence[i][key]
            value = m['known'] + m['missing']*gap_w/3600000
            part = value*((clock(s.end)-clock(s.start))/H)
            if key == 'inverter_output':
                altered = replace(s, load_ac_kwh=part)
            else:
                # Explicit injection at the DC bus. Unabsorbed excess remains a residual.
                altered = replace(s, potential_kwh=0., other_dc_kwh=part, supplemental='conditional_dc')
            changed.append(altered)
        if not changed:
            return None
        trial = simulate(bank, candidate['start_soc'], changed, origin=t, parent_id=candidate['candidate'])
        return dict(summarize(trial, t), through=trial['through'], missing_seconds_assumption_w=gap_w)

    return dict(candidate=candidate['candidate'], meter_hours=evidence, exploratory=True,
                original_selected=False, training_allowed=False, automatic_actuation=False,
                ac_partial_low=substitute('inverter_output', lo),
                ac_partial_high=substitute('inverter_output', hi),
                controller_known_only=substitute('controller_output', 0.))
