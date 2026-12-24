"""Compare two independently verified full schedule populations offline."""
from collections import Counter
from datetime import timedelta
from review_multiday_scores import LEADS, metrics, review, stamp


def _index(rows, at):
    if not 1 <= len(rows) <= 4096:
        raise ValueError('bounded nonempty schedule required')
    review(rows, at)
    index = {r['key']: r for r in rows}
    if len(index) != len(rows) or stamp(rows[-1]['origin']) > at:
        raise ValueError('repeated key or future schedule origin')
    return index


def compare(before, start, after, end):
    """Use UTC assessment times and chronological rows returned by ordered()."""
    if start >= end or any(t.utcoffset() != timedelta(0) for t in (start, end)):
        raise ValueError('advancing UTC assessments required')
    old, current = _index(before, start), _index(after, end)
    for key, prior in old.items():
        row = current.get(key)
        if row is None or any(row.get(k) != prior[k] for k in
                              ('origin', 'initial', 'cutoff', 'low', 'cohort') if k in prior):
            raise ValueError('prior issue missing or changed')
        for lead, point in prior['scores'].items():
            latest = row['scores'].get(lead, {})
            for field, evidence in [('soc', ('actual', 'forecast')),
                                    ('load', ('covered', 'load_err'))]:
                if point.get(field) == 'scored' and (
                    latest.get(field) != 'scored' or any(latest.get(k) != point[k] for k in evidence)
                ):
                    raise ValueError('prior scored measurement or prediction changed')
    result = {}
    for hours in LEADS:
        new, late, enrolled, missing = [], [], [], Counter()
        for key, row in current.items():
            target = stamp(row['origin']) + timedelta(hours=hours)
            if target > end:
                continue
            point = row['scores'].get(str(hours), {})
            if target > start:
                if point.get('soc') == 'scored':
                    new.append(point)
                else:
                    missing[point.get('soc_reason') or point.get('soc', 'no_report')] += 1
            elif point.get('soc') == 'scored':
                if key not in old:
                    enrolled.append(point)
                    continue
                previous = old[key].get('scores', {}).get(str(hours), {})
                if previous.get('soc') != 'scored':
                    late.append(point)
        result[hours] = dict(new=metrics(new), late=metrics(late),
                             later_enrollment=metrics(enrolled), missing=dict(missing))
    return result
