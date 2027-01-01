"""Aggregate retrospective heat errors. Preserve paired slices and support."""
from collections import Counter
from datetime import timedelta
from math import fsum
from statistics import fmean

from household.codec import identity
from household.state_fields import clock
from paired_error import Target, paired, DRAWS, SEED
from review_thermal_inputs import check
from score_issued_heat import DAYS, FIRST, HOUR, LEADS, ROLES, SERIES, BOUNDS

RULE = 'earthship-heat-error-review/v1'


def noon_band(row, start):
    """Forecast noon cloud only. Never an observation of the local sky."""
    source = row.get('solar_context',{}).get('electrical',{})
    if source.get('status') == 'matched':
        noon = start.replace(hour=12, second=0)
        points = [p for p in source.get('display',[]) if clock(p['at']) == noon]
        if len(points)==1 and points[0].get('isDay') is True:
            cloud = points[0].get('cloudPct')
            if type(cloud) in (float,int) and 0 <= cloud <= 100:
                # Same thresholds as the issued-demand weather review.
                return 'low' if cloud < 25 else 'middle' if cloud < 75 else 'high'
    return 'unknown'


def context(originals):
    result = {}
    spell = None
    for i,day in enumerate(DAYS):
        start = FIRST + timedelta(days=i, seconds=15)
        row = originals[day]
        check(row['day']==day, 'reordered issue')
        band = noon_band(row,start)
        if band=='high':
            spell = spell or day
        else:
            spell = None
        result[day] = (start, band, spell)
    return result


def _series(rows, role, arm, ref, ctx, lead):
    scheduled = []
    for row in rows:
        start,band,spell = ctx[row['day']]
        support = row.get('roles',{}).get(role)
        values = (None,None,None)
        if support:
            traces = support['predictions']
            actual = support['temperature_f']
            if type(lead) is int:
                values = actual[lead-1], traces[ref][lead-1], traces[arm][lead-1]
            else:
                def extreme(v):
                    if None in v:
                        return None
                    return {'high':max, 'low':min}[lead](v)
                values = extreme(actual),extreme(traces[ref]),extreme(traces[arm])
        n = lead if type(lead) is int else 24
        scheduled.append(Target(row['day'], start, start+n*HOUR, *values, regime=band, spell=spell))
    return paired(f'{role}/{lead}h/{arm}-vs-{ref}' if type(lead) is int else f'{role}/{lead}/{arm}-vs-{ref}',
                  scheduled, floor=.5)


def _days(rows, role, arm, reference):
    samples = []
    counts = Counter()
    for row in rows:
        data = row.get('roles',{}).get(role)
        if data:
            counts.update(data['support'])
            e = data['errors']
            if e[arm]['daily'] and e[reference]['daily']:
                samples.append((row['day'], e[reference]['daily'], e[arm]['daily']))
    result = dict(matched=len(samples), dates=[s[0] for s in samples], measured_support=dict(counts))
    if samples:
        for i,label in enumerate(('reference','proposed'), 1):
            records = [s[i] for s in samples]
            cols = ('high','low','night_low','overnight_change','high_time')
            m = {k+'_mae':fmean(abs(r[k]) for r in records) for k in cols}
            m.update(mae=fmean(r['mae'] for r in records),bias=fmean(r['bias'] for r in records),
                     rmse=(fmean(r['rmse']**2 for r in records))**.5)
            if role=='air':
                m['degree_hours_mae'] = fmean(abs(r['discomfort_error_f_hours']) for r in records)
                m['crossings'] = {}
                for key in BOUNDS:
                    events = [r['crossings'][key] for r in records]
                    dt = [abs(e['error_h']) for e in events if e['error_h'] is not None]
                    m['crossings'][key] = dict(actual=sum(e['observed_h'] is not None for e in events),
                                     misses=sum(e['missed'] for e in events),
                                     false_alarms=sum(e['false_alarm'] for e in events),
                                     paired=len(dt),mae_h=fmean(dt) if dt else None)
            result[label] = m
        deltas = [(d, a['mae']-b['mae']) for d,a,b in samples]
        result.update(losing=[d for d,gain in deltas if gain<0],
                      average_improvement=fsum(g for _,g in deltas)/len(deltas))
    return result


def report(rows, originals, *, guard):
    check([v['day'] for v in rows]==list(DAYS) and len(set(v['fit'] for v in rows))==1 and
          all(identity(originals[r['day']])==r['input'] for r in rows), 'incomplete or mixed comparison')
    ctx = context(originals)
    out = {}
    # Bucket each scheduled issue before outcomes are examined. Independent
    # weather episodes are unknown in this retrospective cohort.
    for role in ROLES:
        totals = out[role] = {}
        choices = [(a,'issued') for a in SERIES if a!='issued']
        choices.extend(('glass',group) for group in ('persistence','recent','horizontal'))
        for arm, reference in choices:
            guard()
            totals[arm+'_'+reference] = dict(days=_days(rows, role, arm, reference),
                    leads={str(h):_series(rows,role,arm,reference,ctx,h) for h in (*LEADS,'high','low')})
    return dict(schema=RULE, method='retrospective_only', status=dict(Counter(r['status'] for r in rows)),
                approvals=False, selected_model_changed=False, automatic_actuation=False, forecast_unit='degF',
                observed_weather='unknown', subgroup='issued_noon_cloud', connected_touching=True,
                treatments='within_issue', origins={d:ctx[d][1] for d in DAYS}, fit=rows[0]['fit'],
                sources=identity(rows), planned=len(DAYS), draws=DRAWS, seed=SEED, results=out)
