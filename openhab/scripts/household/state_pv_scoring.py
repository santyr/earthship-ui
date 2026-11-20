"""Original selected PV inputs for the existing scorer's future handoff.

No acquisition, inference, publication or scoring is performed. Callers must
obtain the original state from its committed archive, rather than a current
pointer substituted for the forecast that existed before an outcome. This new
population must not be merged into legacy published-daily-total scores.
"""
from datetime import timedelta
from math import fsum
from hashlib import sha256
from pathlib import Path
from .codec import canonical, loads
from .codec import identity
from .state_fields import clock, DIGEST
from .state_contracts import validate_household_state, MAX_STATE_BYTES
from .forecast_views import select_state_product
from .state_calendar_pv import calendar_pv_projection


class PVScoreUnavailable(ValueError):
    """A valid original root cannot supply the requested five-minute forecast."""


def selected_pv_scoring_inputs(state, *, start, end, confirmation=None):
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
    if confirmation is not None:
        bundle = s['forecast']
        if (confirmation['bundle_id'] != (bundle['bundle_id'] if bundle else None)
                or not published <= clock(confirmation['confirmed_at']) <= a):
            raise ValueError('PV root confirmation must precede outcome and expiry')
    p = select_state_product(s, target='potential_pv', now=s['published_at'])
    if p is None:
        raise PVScoreUnavailable('selected PV unavailable at original publication')
    calendar = calendar_pv_projection(s, now=s['published_at'],
        distribution='uniform_within_native_step')
    if calendar['product_id'] != p['product_id']:
        raise ValueError('selected calendar and interval product differ')
    if confirmation is not None and clock(confirmation['confirmed_at']) >= clock(calendar['valid_until']):
        raise ValueError('PV root confirmation must precede outcome and expiry')
    native = []
    for row in p['intervals']:
        left, right = clock(row['start']), clock(row['end'])
        if right <= a or left >= z:
            continue
        if right-left > timedelta(minutes=5):
            raise PVScoreUnavailable('complete original five-minute PV bins required')
        if right <= left:
            raise ValueError('positive original PV interval required')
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
            raise PVScoreUnavailable('complete original five-minute PV bins required')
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


def read_confirmed_pv_scoring_inputs(store, *, state_id, emission_id, start, end, guard):
    """Reuse existing actual root-readback custody; create no new publisher.

    The weather emission pins the entire committed state, including PV. This
    admission covers only roots with that existing confirmation; weather-less
    roots are not retroactively declared published. The weather score population
    itself is untouched and does not become a PV scoring policy.
    """
    from household_observation import _private_file, _directory
    if any(not isinstance(v, str) or not DIGEST.fullmatch(v) for v in (state_id, emission_id)):
        raise ValueError('fixed original state and emission identities required')
    root=Path(store)
    guard(); directories={p:_directory(p) for p in (root, root/'objects', root/'weather-emissions')}
    state_path=root/'objects'/(state_id+'.json')
    marker_path=root/'weather-emissions'/(emission_id+'.json')
    original=_private_file(state_path, MAX_STATE_BYTES)
    marker_original=_private_file(marker_path, 524288)
    state=loads(original[0]); marker=loads(marker_original[0])
    expected={'schema','state_id','bundle_id','weather_id','production_issue_id','evidence_id',
        'state_bytes_sha256','root_published_at','confirmed_at','issued','publication_target',
        'local_coverage_qualified','probability_claim','automatic_actuation','score_policy_id',
        'evaluation_population','published_rows','score_rows','emission_id'}
    if (not isinstance(marker,dict) or set(marker)!=expected or
        marker['schema']!='earthship-confirmed-shared-weather-emission/v2' or
        marker['emission_id']!=emission_id or
        identity({k:v for k,v in marker.items() if k!='emission_id'})!=emission_id or
        marker['issued'] is not True or marker['automatic_actuation'] is not False or
        marker['publication_target']!='household_shared_state' or
        marker['state_id']!=state_id or state.get('state_id')!=state_id or
        marker_original[0]!=canonical(marker) or
        marker['state_bytes_sha256']!=sha256(original[0]).hexdigest() or
        marker['root_published_at']!=state['published_at']):
        raise ValueError('actual original root readback confirmation required')
    try:
        result=selected_pv_scoring_inputs(state,start=start,end=end,confirmation=marker)
    finally:
        guard()
        if (_private_file(state_path,MAX_STATE_BYTES)!=original or
            _private_file(marker_path,524288)!=marker_original or
            any(_directory(p)!=value for p,value in directories.items())):
            raise ValueError('original PV publication custody changed')
    result.pop('inputs_id')
    result.update(publication_emission_id=emission_id,
        publication_confirmed_at=marker['confirmed_at'],
        publication_custody='existing_full_state_readback_weather_emission')
    return {**result,'inputs_id':identity(result)}


def read_confirmed_state_pv_scoring_inputs(store,*,state_id,confirmation_id,start,end,guard):
    """PV admission from domain-independent actual root readback custody."""
    from .state_confirmation import read_confirmed_state
    marker,state=read_confirmed_state(store,state_id,guard=guard)
    if marker['confirmation_id']!=confirmation_id:raise ValueError('fixed original root confirmation required')
    try:
        result=selected_pv_scoring_inputs(state,start=start,end=end,confirmation=marker)
    finally:
        if read_confirmed_state(store,state_id,guard=guard)!=(marker,state):
            raise ValueError('original PV root custody changed')
    result.pop('inputs_id')
    # Retain the public identifier field used by the existing scoring envelope.
    # Version/custody explicitly identify the new marker type; no weather marker
    # is manufactured or backdated.
    result.update(schema='earthship-selected-pv-score-inputs/v2',publication_emission_id=confirmation_id,
        publication_confirmed_at=marker['confirmed_at'],publication_custody='domain_independent_full_state_readback')
    return {**result,'inputs_id':identity(result)}
