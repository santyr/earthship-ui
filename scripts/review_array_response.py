"""Retrospective panel sensitivities using the existing issue's shared sky.

This is a separate panel response to the same weather, not a correction to
the site, calibration gain or controller model. Preserve the original forecast
of accepted energy. No sensor readings or subsequent scores may enter.
"""
from datetime import timedelta
from math import fsum, isclose

from household.codec import identity
from household.state_fields import clock
from household_pv_model import array_plane, electrical_response
from review_thermal_inputs import check
from thermal_model.heat_balance import quantity

STEP = timedelta(minutes=5)
HOUR = 12*STEP
# One-factor examples, all defined on the uncorrected raw branch.
EXAMPLES = ('raw', 'selected', 'oblique', 'edge', 'wind_default', 'no_temperature', 'cover')
COLUMNS = ('horizontal', 'local_horizontal', 'poa', *EXAMPLES, 'modeled_capture')
RULE = 'earthship-panel-development/v1'


def powers(array, p, sun, plane):
    """One-at-a-time changes. Keep sky and ground independent of direct beam."""
    def dc(poa, weather=p, wind=sun.wind_mph):
        return electrical_response(array, weather, poa, sun.temperature_f, wind)['potential_dc_w']
    # Trial attenuation at oblique incidence. It is intentionally uncalibrated.
    # Cap the loss fraction at grazing incidence and leave rear beam at zero.
    c = max(0.,min(plane.cosine,1.))
    loss = min(1.,.05*(1./c-1.)) if c else 1.
    edge = sun.horizon is not None and sun.horizon < sun.elevation <= sun.horizon+5.
    return dict(oblique=dc(plane.total-loss*plane.beam),
                edge=dc(plane.total-plane.beam) if edge else None,
                wind_default=dc(plane.total,wind=None),
                no_temperature=dc(plane.total,weather=dict(p,gamma_pdc_per_c=0.)),
                cover=dc(.5*plane.total))


def energy(series, start, end, guard):
    """Coverage-matched 300 s bin integrals, including split native steps."""
    rows, previous = [], start
    check(start < end and (end-start)%STEP == timedelta(0) and end-start <= 24*HOUR, 'panel window')
    seconds, inputs, reasons = 0., [], []
    for a,b,values,reason in series:
        left, right = max(start,a), min(end,b)
        if right <= left:
            continue
        check(left==previous and len(values)==len(COLUMNS), 'different step coverage')
        previous = right
        while left < right:
            boundary = start + (len(rows)+1)*STEP
            n = (min(boundary,right)-left).total_seconds()
            inputs.append([n*quantity(x) for x in values])
            seconds += n
            left = min(boundary,right)
            if reason:
                reasons.append(reason)
            if left == boundary:
                check(seconds==300, 'incomplete five minute support')
                rows.append([*[fsum(v)/300 for v in zip(*inputs,strict=True)],sorted(set(reasons))])
                seconds, inputs, reasons = 0., [], []
                if len(rows)%12==0:
                    guard()
    check(previous==end and not inputs, 'short panel window')
    return rows


def examine(engine, window, raw, electric, guard):
    array,p = raw['array'],raw['assumptions']
    at,until = clock(raw['origin']),clock(raw['through'])
    check(until-at==24*HOUR and electric['native']['forecast_sha256']==raw['forecast_sha256']
          and electric['status']=='matched', 'expected paired native issue')
    products = electric['products']
    potential,capture = (products[k] for k in ('potential_pv','captured_pv'))
    for prod in (potential,capture):
        check((prod['unit'],prod['temporal_kind'])==('kWh','interval_total'), 'electrical boundary')
    limits = electric['calibration']
    check(len(capture['values'])==24 and all(clock(r[0])==at+i*HOUR and quantity(r[1])>=0
          for i,r in enumerate(capture['values'],1)), 'capture clock or sign')
    check(isclose(limits['raw_potential_kwh'],raw['potential_pv_kwh'],abs_tol=1e-8)
          and isclose(limits['calibrated_potential_kwh'],fsum(r[1] for r in potential['values']),abs_tol=1e-8),
          'different raw or selected potential')
    old = engine.counts()
    planes = engine.project(window,array_plane(array,p),guard=guard)
    check(engine.counts()==old, 'unexpected extra solar work')
    series = []
    missing = edge = 0.
    previous = at
    for part,plane,step,selected in zip(window.intervals,planes,raw['steps'],potential['values'],strict=True):
        a,b,sun = part.start,part.end,part.sun
        seconds = part.seconds
        check(clock(step['start'])==a==previous and clock(step['end'])==b==clock(selected[0])
              and quantity(selected[1])>=0 and seconds>0, 'potential partition or sign')
        previous = b
        scale = 3_600_000/seconds
        original = step['potential_pv_kwh'] * scale
        more = powers(array,p,sun,plane)
        if more['edge'] is None:
            more['edge'] = original
        elif plane.beam>0:
            edge += seconds
        if sun.wind_mph is None:
            missing += seconds
        powers_dc = dict(raw=original,selected=selected[1]*scale,**more)
        # Model capture is hourly. Split at the exact origin-relative boundary.
        left = a
        while left < b:
            h = (left-at)//HOUR
            stop = min(at+(h+1)*HOUR,b)
            values = [sun.horizontal_input,sun.local.ghi,plane.total,
                      *[powers_dc[k] for k in EXAMPLES],capture['values'][h][1]*1000]
            series.append((left,stop,values,sun.fallback))
            left = stop
    check(previous==until, 'short original')
    totals = {k:fsum((b-a).total_seconds()*v[i] for a,b,v,_ in series)/3_600_000 for i,k in enumerate(COLUMNS)}
    check(isclose(totals['raw'],raw['potential_pv_kwh'],abs_tol=1e-8)
          and isclose(totals['modeled_capture'],fsum(v for _,v in capture['values']),abs_tol=1e-8),
          'unaligned panel totals')
    # Only seven clock hours are paired with the pre-existing monitoring
    # population. Never impute the time between the issue and the first bin.
    left = at.replace(minute=0,second=0,microsecond=0)+HOUR
    rows = energy(series,left,left+7*HOUR,guard)
    body = dict(schema=RULE, raw=raw['projection_sha256'],resource=window.solar_resource_id,
                issued=identity(electric), model=potential['model_id'], mode=limits['calibration_mode'],
                columns=list(COLUMNS), units='W/m2 horizontal and plane, W DC power, kWh/m2 and kWh DC totals',
                totals=totals, start=left, bins=rows, wind_default_seconds=missing,
                edge_beam_seconds=edge, further_cloud_gain=None, raw_branch_only=True,
                measured=False, promotion_allowed=False,automatic_actuation=False)
    return dict(body,diagnostic_id=identity(body))
