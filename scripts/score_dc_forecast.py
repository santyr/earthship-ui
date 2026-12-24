"""Offline comparison for the fixed DC replay. Caller verifies archive custody."""
from collections import Counter
from datetime import timedelta
from statistics import mean

from household.battery_outcomes import endpoint_value
from household.codec import identity
from household.state_fields import clock
from review_dc_forecast import select, replay
from review_multiday_scores import sensitivity

EPOCH = 'd7e76167cd5ae829a985640f01220f5f38182fa64c44075ebfa761cec323ccca'
LEADS = (24, 1, 6, 12, 48, 72)


def epoch(c):
    return identity([c['bank_epoch'], c['nominal_bank_kwh'], c['ac_source_epoch'], c['soc_source_epoch']])


def paired(receipt, score, at):
    alt = replay(receipt)
    c = receipt['candidate']
    origin = clock(c['origin'])
    row = dict(origin=c['origin'], candidate_id=c['candidate_id'], initial=c['storage']['initial_soc_pct'], scores={})
    if origin > at:
        raise ValueError('future issue')
    if score is None:
        return row
    inputs, output = score['inputs'], score['output']
    cohort, availability = output['cohort'], inputs['availability']
    assessed = clock(inputs['assessed_at'])
    available = clock(availability['available_at'])
    if (identity({k: v for k, v in score.items() if k != 'score_id'}) != score['score_id']
            or identity(cohort) != output['cohort_id']
            or not origin <= available <= assessed <= at
            or inputs['candidate_id'] != c['candidate_id'] or availability['candidate_id'] != c['candidate_id']
            or inputs['state_id'] != c['state_id'] or inputs['forecast_runtime_id'] != c['runtime_id']
            or any(x['population'] != 'prospective_candidate' for x in (output, cohort, availability))
            or output['automatic_actuation'] is not False or output['promotion_allowed'] is not False):
        raise ValueError('invalid outcome binding or clock')
    row.update(assessed=assessed.isoformat(), cohort=output['cohort_id'], score_id=score['score_id'])
    for h in LEADS:
        key = str(h)
        target = origin + timedelta(hours=h)
        point = output['by_horizon'][key]
        s = point['soc']
        if point['horizon_hours'] != h or clock(point['target_at']) != target:
            raise ValueError('lead differs')
        if epoch(cohort) != EPOCH:
            row['scores'][key] = dict(soc='excluded', soc_reason='epoch_changed')
        elif s['status'] != 'scored':
            row['scores'][key] = dict(soc=s['status'], soc_reason=s['reason'])
        else:
            y, reason = endpoint_value(inputs['endpoint_sources'].get(key), target=target,
                                       assessed=assessed, source_epoch=cohort['soc_source_epoch'])
            forecast = c['storage']['trajectory'][h-1]['nominal_soc_pct']
            predictions = dict(multiday_nominal=forecast, hold_initial_soc=row['initial'])
            if (reason is not None or y is None or y != s['actual_soc_pct'] or available >= target
                    or assessed < target + timedelta(minutes=5) or predictions != s['predictions_pct']
                    or {k: v-y for k, v in predictions.items()} != s['errors_pct']):
                raise ValueError('charge measurement or original forecast differs')
            row['scores'][key] = dict(soc='scored', actual=y, forecast=forecast,
                                      alternate=alt['adjusted'][h-1], **s['errors_pct'])
    return row


def summary(rows, hours, at):
    result = sensitivity(rows, hours, at)
    points = [r['scores'][str(hours)] for r in rows if r['scores'].get(str(hours), {}).get('soc') == 'scored']
    result['reserve_observations'] = sum(x['actual'] <= 40 for x in points)
    result['below_30'] = sum(x['actual'] < 30 for x in points)
    result['hold'] = None
    result['regressions'] = []
    if points:
        for label, key in [('issued', 'forecast'), ('alternate', 'alternate')]:
            result[label]['max_over'] = max(0, max(x[key] - x['actual'] for x in points))
        holds = [x['hold_initial_soc'] for x in points]
        result['hold'] = dict(mae=result['issued']['hold_mae'], p90=result['issued']['hold_p90'],
                              bias=mean(holds), max_over=max(0, max(holds)))
        result['regressions'] = [k for k in ('mae', 'p90', 'max_over')
                                 if result['alternate'][k] > result['issued'][k]]
    return result


def evaluate(records, at):
    """Each record supplies origin, receipt and score from the verified schedule."""
    starts = Counter(future=0, missing=0, present=0)
    rows = []
    absent = []
    for origin, record in select(records).items():
        if record is None:
            status = 'future' if origin > at else 'missing'
            starts[status] += 1
            absent.append(dict(origin=origin.isoformat(), status=status))
            continue
        if clock(record['receipt']['candidate']['origin']) != origin:
            raise ValueError('issue differs')
        rows.append(paired(record['receipt'], record['score'], at))
        starts['present'] += 1
    return dict(starts=dict(starts), absent=absent, rows=rows, by_lead={str(h): summary(rows, h, at) for h in LEADS},
                promotion_allowed=False, automatic_actuation=False)
