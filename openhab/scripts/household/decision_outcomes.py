"""Link one shadow decision to later scores without scoring a hypothetical action.

An owner score must name the exact confirmed issue. Outcome arrival never
changes the original snapshot, expiry, issue, alternative or selection.
"""
from datetime import timedelta
from math import isclose

from .codec import identity
from .state_fields import clock
from .decision_originals import review_endpoint


def endpoint_samples(review, scores):
    """Project validated owner scores onto the original product scopes."""
    hold, child = review['scenarios']
    start, end = clock(hold['start']), clock(hold['end'])
    if (end != clock(hold['origin']) + timedelta(hours=6) or start != end - timedelta(hours=1)
            or hold['parent_id'] != child['parent_id'] or len(scores) > 2):
        raise ValueError('one shared sixth-hour parent required')
    return scored_values(hold, scores, state_id=review['state_id'], confirmed_at=review['confirmed_at'], lead=6)


def scored_values(hold, scores, *, state_id, confirmed_at, lead):
    """Cross-check owner outputs against exactly one lead of the issued baseline."""
    start, end = clock(hold['start']), clock(hold['end'])
    if (type(lead) is not int or lead not in (1, 6, 12, 24)
            or hold['scenario_id'] != 'baseline' or start != end - timedelta(hours=1)
            or end != clock(hold['origin']) + timedelta(hours=lead) or len(scores) > 2):
        raise ValueError('one supported baseline lead required')
    seen = set()
    rows = {}

    def add(key, unit, value, predicted, **details):
        product = hold['products'][key]
        if product is None:
            return
        if predicted is None or not isclose(predicted, hold['values'][key], rel_tol=0, abs_tol=1e-10):
            raise ValueError('scored prediction differs from the issued product')
        rows[key] = dict(unit=unit, product_id=product['product_id'], qualified=True, value=value,
                         end=hold['end'], available_at=inputs['assessed_at'],
                         source_id=ref['score_file_sha256'], **details)

    for ref, score in scores:
        inputs = score['inputs']
        owner = ref['owner']
        parent = inputs['forecast_origin']
        origin = parent['origin']
        if (owner in seen or ref['state_id'] != state_id or parent['state_id'] != ref['state_id']
                or ref['assessed_at'] != inputs['assessed_at'] or ref['origin_id'] != parent['origin_id']
                or parent['publication_confirmed_at'] != confirmed_at
                or parent['bundle_id'] != hold['bundle_id'] or parent['input_snapshot_id'] != hold['input_snapshot_id']
                or clock(origin['issued_at']) != clock(hold['origin']) or score['output']['automatic_actuation'] is not False):
            raise ValueError('unrelated or duplicate score')
        seen.add(owner)
        if owner == 'shared_thermal' and ref['horizon_hours'] == lead:
            r = score['output']
            if r['horizon_hours'] != lead or clock(r['target_at']) != end:
                raise ValueError('thermal lead differs')
            add('air', 'degF', r['actual_air_f'], r['predictions_f']['model'])
        elif owner == 'shared_energy' and ref['horizon_hours'] is None:
            r = score['output']['by_horizon'][str(lead)]
            if r['horizon_hours'] != lead or clock(r['target_at']) != end or clock(r['window_start']) != start:
                raise ValueError('electrical lead differs')
            soc, demand = r['soc'], r['load']
            if soc['status'] == 'scored':
                add('soc', 'percent', soc['actual_soc_pct'], soc['predictions_soc_pct']['calibrated_pv'])
            if demand['status'] == 'scored':
                # The owner scores only covered intervals. A partial-hour
                # value must never look like the realised full-hour energy.
                add('ac', 'kWh', demand['actual_known_ac_kwh'], origin['by_horizon'][str(lead)]['load_mean_ac_w']/1000,
                    start=hold['start'], coverage_s=demand['covered_seconds'])
        else:
            raise ValueError('unsupported score')
    return rows


def later_review(store, folders, *, decision, later_state_id, guard):
    """Use a later confirmed checkpoint, never today's mutable score index."""
    from .state_confirmation import read_confirmed_state
    from .state_outcome_store import read_checkpoint, read_archived_owner_score

    marker, state = read_confirmed_state(store, later_state_id, guard=guard)
    history = state['history']
    checkpoint, reports = read_checkpoint(store, history['outcome_watermark'], count=history['outcome_count'],
                                          known_at=state['published_at'], guard=guard)
    if clock(checkpoint['captured_at']) < clock(decision['confirmed_at']):
        raise ValueError('outcome checkpoint predates comparison')
    refs = [r for r in reports if r['state_id'] == decision['state_id'] and r['horizon_hours'] in (None, 6)]
    if len(refs) > 2:
        raise ValueError('ambiguous outcome references')
    scores = [(r, read_archived_owner_score(store, folders[r['owner']], r, guard=guard)) for r in refs]
    observations = endpoint_samples(decision, scores)
    result = review_endpoint(decision, at=checkpoint['captured_at'], observations=observations)
    result.update(schema='earthship-comparison-review/v1', as_of=checkpoint['captured_at'],
                  checkpoint=history['outcome_watermark'], confirmed_state_id=later_state_id,
                  confirmation=marker['confirmation_id'], assessed=[dict(owner=r['owner'], assessed_at=r['assessed_at'],
                  receipt=r['score_file_sha256']) for r in refs],
                  covered_ac_seconds=observations.get('ac', {}).get('coverage_s'))
    result['review_id'] = identity(result)
    return result
