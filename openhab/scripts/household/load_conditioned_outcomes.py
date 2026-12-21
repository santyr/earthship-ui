"""Offline sensitivity to observed final-hour AC load, separate from issued errors."""
from household_profiled_storage import storage_steps
from household_pv_model import simulate_storage
from .codec import canonical
from hashlib import sha256
from .state_fields import clock
from .multiday_outcomes import replay_multiday_outcomes


def diagnose_load_error(score, *, candidate, state, load_source, forecast_runtime_id,
                        runtime_manifest, forecast_snapshot=None, guard=lambda: None):
    """Hold earlier forecast hours, bank and PV fixed. Never infer an intervention.

    A horizon's AC outcome covers only the hour ending there. Applying that
    observation to preceding hours would leak a behavior assumption into them.
    """
    original = replay_multiday_outcomes(
        score, candidate=candidate, state=state, load_source=load_source,
        forecast_runtime_id=forecast_runtime_id, runtime_manifest=runtime_manifest,
        forecast_snapshot=forecast_snapshot, guard=guard)
    return _diagnose(original, candidate, state, guard)


def diagnose_retained_load_error(report, *, receipt, scratch, guard=lambda: None):
    """Use the original dispatcher when the forecast and scorer runtimes differ."""
    from .multiday_outcome_dispatch import replay_retained_outcomes

    original = replay_retained_outcomes(report, scratch=scratch, guard=guard)
    replay = original['forecast_replay']
    if sha256(canonical(receipt)).hexdigest() != replay['receipt_bytes_sha256']:
        raise ValueError('retained forecast receipt differs')
    return _diagnose(original['score'], receipt['candidate'], receipt['inputs']['state'], guard)


def _diagnose(original, candidate, state, guard):
    result = dict(schema='earthship-final-hour-ac-diagnostic/v1',
                  score_id=original['score_id'], candidate_id=candidate['candidate_id'],
                  population=original['output']['population'], by_horizon={},
                  causal_benefit_qualified=False, physical_calibration_qualified=False,
                  promotion_allowed=False, automatic_actuation=False)
    steps = None
    for key, pair in original['output']['by_horizon'].items():
        guard()
        load, soc = pair['load'], pair['soc']
        row = result['by_horizon'][key] = dict(
            original=pair, observed_final_hour_ac=None)
        if load['status'] != 'scored' or soc['status'] != 'scored':
            row['reason'] = 'paired_scores_required'
            continue
        if steps is None:
            pv, = (p for p in state['forecast']['products']
                   if p['target'] == 'potential_pv' and p['product_id'] == candidate['pv_product_id'])
            steps = storage_steps(pv['intervals'], origin=candidate['origin'], hours=72)
        start, end = clock(pair['window_start']), clock(pair['target_at'])
        hour = [s for s in steps if start <= clock(s['start']) < end]
        storage = candidate['storage']
        h = pair['horizon_hours']
        initial = (storage['initial_soc_pct'] if h == 1 else
                   storage['trajectory'][h - 2]['nominal_soc_pct'])
        # The scorer's qualified measurement covers only its original seconds.
        # Keep the issued assumption for the remainder, including subsecond gaps.
        missing = max(0., 3600 - load['covered_seconds'])
        baseline_w = candidate['load']['trajectory'][h - 1]['mean_ac_w']
        retained_kwh = baseline_w * missing / 3600000
        final_hour_kwh = load['actual_known_ac_kwh'] + retained_kwh
        model = simulate_storage(steps=hour, initial_soc_pct=initial,
                                 nominal_bank_kwh=storage['nominal_bank_kwh'],
                                 load_ac_w=final_hour_kwh * 1000)
        point, = model['trajectory']
        row['observed_final_hour_ac'] = dict(
            baseline_seconds=missing, baseline_kwh=retained_kwh,
            diagnostic_ac_kwh=final_hour_kwh,
            predicted_minus_observed_load_kwh=load['error_kwh'],
            nominal_soc_pct=point['nominal_soc_pct'],
            error_pct=point['nominal_soc_pct'] - soc['actual_soc_pct'])
    return result
