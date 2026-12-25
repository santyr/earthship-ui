"""Descriptive slices of an already verified dc_schedule.review result."""
from datetime import timedelta

from review_dc_forecast import issues, select
from review_multiday_scores import LEADS, spaced_origins, stamp
from score_dc_forecast import summary


def describe(review):
    """Keep the fixed panel intact. No re-selection or promotion authority."""
    at = stamp(review['assessed_at'])
    rows = review['rows']
    slots = issues()
    if (review['automatic_actuation'] is not False or review['promotion_allowed'] is not False
            or len(rows) + len(review['absent']) != len(slots)):
        raise ValueError('expected a complete offline panel')
    panel = select(rows)
    if sum(row is not None for row in panel.values()) != len(rows):
        raise ValueError('unexpected issue outside fixed panel')
    expected = [dict(origin=t.isoformat(), status='future' if t > at else 'missing')
                for t, row in panel.items() if row is None]
    future = sum(t > at for t in slots)
    if (review['absent'] != expected or review['starts'] !=
            dict(future=future, present=len(rows), missing=len(expected)-future)):
        raise ValueError('issue coverage differs')

    result = {}
    lag = timedelta(minutes=5)
    for h in LEADS:
        key = str(h)
        if summary(rows, h, at) != review['by_lead'][key]:
            raise ValueError('paired summary differs')
        # Fix the spacing before looking at missing starts or measured outcomes.
        chosen = list(spaced_origins(slots, h, at-lag))
        present = [panel[t] for t in chosen if panel[t] is not None]
        reserve, conserve = [], []
        for row in rows:
            point = row['scores'].get(key, {})
            if point.get('soc') != 'scored':
                continue
            if stamp(row['assessed']) < stamp(row['origin']) + timedelta(hours=h) + lag:
                raise ValueError('premature endpoint')
            if point['actual'] <= 40:
                reserve.append(row)
            if point['actual'] < 30:
                conserve.append(row)
        result[key] = dict(slots=len(chosen), missing_starts=len(chosen)-len(present),
                           spaced=summary(present, h, at), reserve=summary(reserve, h, at),
                           conserve=summary(conserve, h, at))
    return result
