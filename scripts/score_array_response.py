"""December 06:00:15 Denver forecast vs retained five-minute and hourly meters.

Distinct from the rolling pre-hour study and the frozen forward experiment.
A proxy eligibility flag is not proof that the array was unconstrained.
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from math import fsum
from statistics import fmean

from charge_phase_review import matched_full_charge
from household.codec import identity
from household.state_fields import clock
from paired_error import _variation
from review_array_response import COLUMNS, EXAMPLES, HOUR, RULE, STEP
from review_household_meters import join_hour
from review_thermal_inputs import check
from thermal_model.heat_balance import quantity

OFFSET = timedelta(seconds=15)
SCHEDULE = tuple(datetime(2026,12,i,14,tzinfo=timezone.utc) for i in range(13,30))


def errors(pairs):
    if not pairs:
        return dict(n=0)
    diffs = [quantity(f)-quantity(m) for f,m in pairs]
    return dict(n=len(diffs), predicted=fsum(f for f,_ in pairs), measured=fsum(m for _,m in pairs),
                mae=fmean(map(abs,diffs)), bias=fmean(diffs), worst_low=min(0.,min(diffs)),
                worst_high=max(0.,max(diffs)))


def by_date(rows, key):
    points = defaultdict(list)
    for d,x,y in rows:
        points[d].append((x,y))
    days = {d:errors(v) for d,v in points.items()}
    metrics = errors([(x,y) for d,x,y in rows])
    return dict(target=key, all_points=metrics, days=days,
                day_mae=fmean(v['mae'] for v in days.values()) if days else None,
                day_bias=fmean(v['bias'] for v in days.values()) if days else None)


def potential(rows):
    # Identical matched support for every branch, including the raw control.
    metrics = {}
    for k in EXAMPLES:
        by_day = by_date([(d,v[k],actual) for d,v,actual in rows], 'mppt_input_w')
        if k!='raw':
            groups = defaultdict(list)
            for d,day in by_day['days'].items():
                ref = metrics['raw']['days'][d]
                groups[(int(d[-2:])-13)//3].append(ref['mae']-day['mae'])
            by_day['block_improvement_w'] = _variation(groups)
        metrics[k] = by_day
    return metrics


def matched_case(day, row, trial):
    check(row['day']==trial['day']==day.date().isoformat() and trial['inputs']==identity(row),
          'wrong retained episode')
    if 'unavailable' in trial:
        check(trial['unavailable']=='no_original_pair', 'unexpected refusal')
        return None
    electric = row['solar_context']['electrical']
    panel = trial['array']
    origin = day-HOUR+OFFSET
    check(clock(row['issue'])==clock(trial['origin'])==origin and row['bundle']==trial['bundle']
          and row['state']==trial['state'] and origin<=clock(row['confirmed_at'])<day
          and trial['review_id']==identity({k:v for k,v in trial.items() if k!='review_id'})
          and panel['diagnostic_id']==identity({k:v for k,v in panel.items() if k!='diagnostic_id'})
          and panel['schema']==RULE and panel['issued']==identity(electric) and panel['raw']==trial['sources']['raw']
          and panel['resource']==trial['sources']['solar'] and panel['columns']==list(COLUMNS)
          and len(panel['bins'])==84 and clock(panel['start'])==day
          and all(panel[k] is False for k in ('automatic_actuation','measured','promotion_allowed')),
          'unconfirmed issue or incompatible panel trace')
    return panel,electric


def point_value(product, end, unit, kind):
    check(product['unit']==unit and product['temporal_kind']==kind, 'unit or clock mismatch')
    points = [quantity(v) for t,v in product['values'] if clock(t)==end]
    check(len(points)<=1, 'ambiguous target')
    return points[0] if points else None


def dose(matched, actual, day, i, samples, counts):
    panel,electric = matched
    h = actual['hours'][i]
    k = day.date().isoformat()
    start = day+i*HOUR
    check(h['model']==panel['model'], 'unmatched model cohort')
    cloud = [r['cloudPct'] for r in electric['display'] if clock(r['at'])==start+HOUR]
    check(len(cloud)<=1,'ambiguous sky fraction')
    pct = cloud[0] if cloud else None
    if pct is not None:
        check(0<=quantity(pct)<=100, 'invalid cloud cover')
    light = []
    for j,b in enumerate(h['bins']):
        check(clock(b['start'])==start+j*STEP, 'unaligned power bin')
        a = panel['bins'][12*i+j]
        values = dict(zip(COLUMNS, a[:-1],strict=True))
        check(type(a[-1]) is list and all(0<=quantity(x) for x in values.values()), 'invalid power')
        if b['solar'] is not None:
            light.append((values['horizontal'],b['solar']))
        counts[b['scope']] += 1
        if b['scope'] not in ('reference','high_bulk'):
            continue
        check(285<=b['covered']<=300 and quantity(b['watts'])>=100 and b['soc'] is not None and
              b['battery_w']>0, 'unsupported diagnostic measurement')
        point = (k,values,b['watts'])
        if b['scope']=='high_bulk':
            check(b['phase']=='bulk' and max(b['soc'])>90, 'not a high bulk interval')
            samples['high_bulk_only'].append(point)
            continue
        check(max(b['soc'])<=90,'changed historical diagnostic')
        samples['reference'].append(point)
        samples['fallback' if a[-1] else 'native'].append(point)
        samples['before_09' if start.hour<16 else 'later'].append(point)
        samples['cloud_unknown' if pct is None else 'cloud_ge_50' if pct>=50 else 'cloud_lt_50'].append(point)
    return (k,fmean(f for f,_ in light),fmean(m for _,m in light)) if len(light)==12 else None


def energy_pair(product, hour, meter):
    observed = hour['values'][meter]
    fraction = observed['seconds']/3600
    if fraction < .95:
        return None
    check(fraction<=1+1e-9, 'excess meter duration')
    value = point_value(product,clock(hour['end']),'kWh','interval_total')
    if value is None:
        return None
    check(quantity(observed['positive_kwh'])>=0 and value>=0, 'invalid forecast or outcome')
    return value*fraction,observed['positive_kwh'],observed['seconds']


def review(issues, trials, measurements, *, through, guard):
    days = [t.date().isoformat() for t in SCHEDULE]
    for group in (issues,trials,measurements):
        check(sorted(group)==days,'all seventeen opportunities required')
    hours = [h for d in days for h in measurements[d]['hours'] if 'bins' in h]
    verified = matched_full_charge(hours,through=through)
    samples, counts = defaultdict(list), Counter()
    light, gauge = [], []
    metrics, seconds = defaultdict(list), defaultdict(list)
    ledger = []
    for day in SCHEDULE:
        guard()
        k = day.date().isoformat()
        actual = measurements[k]
        check(actual['date']==day.day and len(actual['hours'])==len(actual['reductions'])==7,
              'different station day')
        match = matched_case(day,issues[k],trials[k])
        record = dict(day=k, supporting_digest=identity(actual), issue=trials[k].get('review_id'),
                      excluded=trials[k].get('unavailable'), scores=[], observations=[])
        ledger.append(record)
        if match:
            record.update(totals=match[0]['totals'],mode=match[0]['mode'],
                          wind_default_seconds=match[0]['wind_default_seconds'],
                          edge_seconds=match[0]['edge_beam_seconds'])
        for i,(h,m) in enumerate(zip(actual['hours'],actual['reductions'],strict=True)):
            start = day+i*HOUR
            check(clock(h['start'])==start and (m is not None)==('bins' in h), 'different meter date or gap')
            record['scores'].append(h.get('score'))
            if m is None or not match:
                counts['no_meter' if not m else 'no_forecast']+=12
                continue
            check(clock(m['start'])==start and clock(m['parts'][1]['start'])==start+OFFSET,
                  'wrong split time')
            solar = dose(match,actual,day,i,samples,counts)
            if solar:
                light.append(solar)
            p = match[1]['products']
            reported = point_value(p['reported_soc'],start+OFFSET,'percent','point')
            soc = m['parts'][1]['soc']
            interval = dict(at=start+OFFSET,predicted_pct=reported,observed_pct=soc)
            record['observations'].append(interval)
            if reported is not None and soc is not None and len(m['epochs']['soc'])==1:
                check(0<=reported<=100 and 0<=quantity(soc)<=100,'invalid gauge')
                gauge.append((k,reported,soc))
            if i==6 or actual['reductions'][i+1] is None:
                continue
            joined = join_hour(m,actual['reductions'][i+1])
            for product,field in (('captured_pv','controller_output'),('household_demand','inverter_output')):
                pair = energy_pair(p[product],joined,field)
                if pair:
                    predicted, measured, duration = pair
                    metrics[field].append((k,predicted,measured))
                    seconds[field].append(duration)
                    interval[field] = pair
    check(sum(counts.values())==17*84, 'lost intervals')
    for key in ('reference','high_bulk_only','native','fallback','cloud_ge_50','cloud_lt_50'):
        samples.setdefault(key,[])
    diagnostic = {k:potential(v) for k,v in samples.items()}
    electrical = {k:dict(by_date(metrics[k],k+'_kwh'),covered_seconds=fsum(seconds[k]),eligible=17*6)
                  for k in ('controller_output','inverter_output')}
    critical = {str(t):dict(actual=sum(v<=t for _,_,v in gauge),
                missed=sum(u>t>=v for _,u,v in gauge)) for t in (10,12,40)}
    critical['below_30']=dict(actual=sum(v<30 for _,_,v in gauge),missed=sum(u>=30>v for _,u,v in gauge))
    body = dict(schema='earthship-december-panel-transfer/v1', coverage=dict(counts), ledger=ledger,
                original_outcomes=identity(verified), paired_hours_eligible=17*7, potential=diagnostic,
                confirmed_unconstrained=None, gauge=by_date(gauge,'reported_pct'), point_misses=critical,
                energy=electrical, proxy_w_m2=by_date(light,'station_horizontal_proxy_w_m2'),
                qualified=False,automatic_actuation=False,promotion_allowed=False)
    return dict(body,digest=identity(body))
