"""Offline bias check on earlier, fully observed 24-hour response errors.

Apply the same support and embargo to all requested leads. Keep each
receiver and lead separate. A shift never changes the physical state.
"""
from datetime import timedelta
from statistics import median

from household.codec import identity
from household.state_fields import DIGEST
from thermal_model.heat_balance import instant, quantity
from thermal_model.offline_training import require_fitting_optin
from thermal_model.heat_identification import ZONE


DAY = timedelta(days=1)
LEADS = ('1', '3', '6', '12', '24')
LIMIT_F = .5


def _offset(errors):
    midpoint = len(errors)//2
    # The sign must hold in both chronological halves. Predict minus observed
    # is positive for a warm bias, so the additive correction is negative.
    left, right = median(errors[:midpoint]), median(errors[midpoint:])
    if not (left > 0 and right > 0 or left < 0 and right < 0):
        return None
    return max(-LIMIT_F, min(-median(errors), LIMIT_F))


def proposal(previous, *, at, lineage, first_holdout):
    """Accept only complete prior controls. No target from the new day."""
    require_fitting_optin()
    current, first = map(instant, (at, first_holdout))
    if current < first or not DIGEST.fullmatch(lineage) or len(previous) > 70:
        raise ValueError('bounded, out-of-sample history required')
    cutoff = current - DAY
    dates = set()
    last = None
    for row in previous:
        start, available = instant(row['start']), instant(row['available'])
        local = start.astimezone(ZONE)
        if (row['lineage'] != lineage or row['hours'] != 24
                or not max(current-70*DAY, first) <= start < start+DAY <= available <= cutoff
                or (last is not None and start < last+DAY)
                or local.date() in dates or local.time() != current.astimezone(ZONE).time()):
            raise ValueError('late or mismatched bias evidence')
        if set(row['errors_f']) != set(LEADS):
            raise ValueError('incomplete lead series')
        for values in row['errors_f'].values():
            if len(values) != 2:
                raise ValueError('missing response error')
            for value in values:
                quantity(value)
        dates.add(local.date())
        last = start
    days = len(dates)
    span = (last+DAY-instant(previous[0]['start']))/DAY if days else 0.
    basis = dict(lineage=lineage, count=days, span_days=span, embargo=cutoff,
                 inputs=identity(previous), latest=max((r['available'] for r in previous), default=None))
    if days < 28 or span < 42:
        return dict(**basis, status='insufficient_support', offsets_f=None)
    shifts = {h: [_offset([r['errors_f'][h][i] for r in previous]) for i in range(2)]
              for h in LEADS}
    return dict(**basis, status='diagnostic', offsets_f=shifts)


def walk_forward(rows, *, lineage, first_holdout, guard):
    """Conditional glass response only. All measured weather remains ex post."""
    if not 1 <= len(rows) <= 70:
        raise ValueError('bounded study required')
    priors, review = [], []
    last = None
    for day in rows:
        guard()
        t = instant(day['origin'])
        if last is not None and t <= last:
            raise ValueError('unordered diagnostic origins')
        last = t
        past = [r for r in priors if r['available'] <= t-DAY and r['start'] >= t-70*DAY]
        result = proposal(past, at=t, lineage=lineage, first_holdout=first_holdout)
        evaluated = dict(date=day['date'], origin=t, **result, shifted_error_f=None)
        review.append(evaluated)
        if day['hours'] >= 24:
            errors = day['arms']['glass']['lead_error_f']
            values = {h:errors[h] for h in LEADS}
            # Score separately after proposing. Missing offsets preserve the
            # physics-only path. Neither track enters a subsequent forecast.
            if result['offsets_f'] is not None:
                evaluated['shifted_error_f'] = {
                    h: [values[h][i] + (delta or 0.) for i,delta in enumerate(v)]
                    for h,v in result['offsets_f'].items()}
            available = instant(day['first_day_known'])
            if available < t+DAY:
                raise ValueError('outcome precedes target')
            priors.append(dict(start=t, available=available, lineage=lineage, hours=24, errors_f=values))
    return dict(scope='glass_observed_weather', shifts='air_then_wall_degF', limit_f=LIMIT_F,
                diagnostics=review, forecast=False, qualified=False, selection_allowed=False)
