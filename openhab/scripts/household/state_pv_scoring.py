"""Original selected PV inputs for the existing scorer's future handoff.

No acquisition, inference, publication or scoring is performed. Callers must
obtain the original state from its committed archive, rather than a current
pointer substituted for the forecast that existed before an outcome. This new
population must not be merged into legacy published-daily-total scores.
"""
from datetime import timedelta
from math import fsum
from .codec import identity
from .state_fields import clock
from .state_contracts import validate_household_state
from .forecast_views import select_state_product
from .state_calendar_pv import calendar_pv_projection


def selected_pv_scoring_inputs(state, *, start, end):
    """Integrate original constant-power steps over exact outcome bins.

    Validate availability at original publication, not at the later score time:
    expiry prevents new operational use, not evaluation of retained predictions.
    A selected forecast supplies no raw-model ablation or measured energy claim.
    """
    a, z = clock(start), clock(end)
    if a.minute or a.second or a.microsecond or z-a != timedelta(hours=1):
        raise ValueError('exact UTC outcome hour required')
    s = validate_household_state(state, now=state['published_at'])
    published = clock(s['published_at'])
    if published > a:
        raise ValueError('original state must be published before outcome hour')
    p = select_state_product(s, target='potential_pv', now=s['published_at'])
    if p is None:
        raise ValueError('selected PV unavailable at original publication')
    calendar = calendar_pv_projection(s, now=s['published_at'],
        distribution='uniform_within_native_step')
    if calendar['product_id'] != p['product_id']:
        raise ValueError('selected calendar and interval product differ')
    native = []
    for row in p['intervals']:
        left, right = clock(row['start']), clock(row['end'])
        if right <= a or left >= z:
            continue
        if not timedelta(0) < right-left <= timedelta(minutes=5):
            raise ValueError('complete original five-minute PV bins required')
        if row['value'] < 0:
            raise ValueError('nonnegative original PV energy required')
        native.append((left, right, row['value']))
    steps = []
    for i in range(12):
        left = a+timedelta(minutes=5*i); right = left+timedelta(minutes=5)
        previous = left; pieces = []
        for x, y, energy in native:
            lo, hi = max(x, left), min(y, right)
            if lo >= hi:
                continue
            if lo != previous:
                raise ValueError('complete original five-minute PV bins required')
            pieces.append(dict(native_start=x.isoformat(), native_end=y.isoformat(),
                start=lo.isoformat(), end=hi.isoformat(),
                potential_kwh=energy*(hi-lo).total_seconds()/(y-x).total_seconds()))
            previous = hi
        if previous != right:
            raise ValueError('complete original five-minute PV bins required')
        steps.append(dict(start=left.isoformat(), end=right.isoformat(),
            potential_w=fsum(r['potential_kwh'] for r in pieces)*3600000/300,
            original_constituents=pieces))
    b = s['forecast']
    result = dict(schema='earthship-selected-pv-score-inputs/v1',
        state_id=s['state_id'], snapshot_id=s['snapshot']['snapshot_id'],
        input_snapshot_id=b['input_snapshot_id'], bundle_id=b['bundle_id'],
        scenario_id=b['scenario_id'], product_id=p['product_id'],
        model_id=p['model_id'], calendar_projection_id=calendar['projection_id'],
        issued_at=b['origin'], published_at=s['published_at'],
        original_valid_until=calendar['valid_until'], start=start, end=end,
        metric_population='selected_array_dc_original_five_minute_power',
        energy_domain='array_dc_potential', steps=steps,
        distribution='uniform_within_native_step',
        baseline_available=False, physical_calibration_qualified=False,
        automatic_actuation=False)
    return {**result, 'inputs_id': identity(result)}
