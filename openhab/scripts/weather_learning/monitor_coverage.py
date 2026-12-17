"""Operational progress for the known, sampled weather outcome queue."""
from .contracts import digest, identity, instant


COUNTS = (
    'sampled_issued', 'unique_target_times', 'eligible', 'matured', 'not_yet_mature',
    'scored', 'pending', 'expired', 'quality_withheld', 'observation_missing',
    'missing_source_evidence', 'due',
)
BASIS = (
    'count_basis', 'eligible_basis', 'reason_counts',
)
ACQUISITION_WINDOWS = ('immature', 'open', 'deadline_within_24h', 'past_deadline')


def _window(performance, *, now, sensor_epoch):
    temperature = performance['temperature']
    value = temperature['coverage_window']
    start, end, assessment = (instant(value[key]) for key in ('start', 'end', 'assessed_at'))
    if not start < end == assessment == now == instant(performance['generated_at']):
        raise ValueError('original temperature coverage clocks required')
    counts = {key: value[key] for key in COUNTS}
    if (any(type(count) is not int or count < 0 for count in counts.values())
            or not counts['scored'] <= counts['matured'] <= counts['eligible']
            or counts['matured'] + counts['not_yet_mature'] != counts['eligible']):
        raise ValueError('bounded sampled temperature counts required')
    basis = {key: value[key] for key in BASIS}
    scope = identity(dict(sensor_epoch=sensor_epoch, basis=basis,
                          observation_policy_sha256=digest(performance['observation_policy_sha256']),
                          evaluation_contract_sha256=digest(temperature['evaluation_contract_sha256'])))
    mature = counts['matured']
    return dict(scope_sha256=scope, start=start.isoformat(), end=end.isoformat(),
                source_report_sha256=digest(performance['report_sha256']), **basis, counts=counts,
                indexed_cursor_caught_up=value['discovery']['indexed_cursor_caught_up'] is True,
                sampled_completion_fraction=counts['scored']/mature if mature else None,
                complete_population_totals=None)


def temperature_coverage(performance, previous, *, now, sensor_epoch):
    """Compare sampled completion only across comparable rolling windows."""
    try:
        window = _window(performance, now=now, sensor_epoch=sensor_epoch)
    except (KeyError, TypeError, ValueError, OverflowError):
        return dict(window=None, comparison=dict(status='unavailable', reason='invalid_current_window'))
    result = dict(window=window)
    try:
        prior = None if previous is None else previous['evaluation'].get('temperature_sampled_coverage')
        if prior is None or prior['window'] is None:
            reason = 'prior_window_unavailable'
        else:
            old = prior['window']
            previous_end = instant(old['end'])
            if (previous_end != instant(previous['generated_at'])
                    or old['source_report_sha256'] != previous['evaluation']['source_report_sha256']):
                raise ValueError('unbound prior temperature coverage window')
            if not previous_end < now < instant(previous['valid_until']):
                reason = 'prior_window_stale_or_not_earlier'
            elif old['scope_sha256'] != window['scope_sha256']:
                reason = 'scope_changed'
            elif previous_end-instant(old['start']) != now-instant(window['start']):
                reason = 'window_length_changed'
            elif not (old['indexed_cursor_caught_up'] and window['indexed_cursor_caught_up']):
                reason = 'indexed_discovery_incomplete'
            elif not (old['counts']['matured'] and window['counts']['matured']):
                reason = 'no_matured_targets'
            else:
                # Compare integer ratios exactly. These are two rolling
                # samples, so composition changes can change the result.
                earlier = old['counts']
                current = window['counts']
                cross_new = current['scored'] * earlier['matured']
                cross_old = earlier['scored'] * current['matured']
                result['comparison'] = dict(
                    status='compared', prior_source_report_sha256=old['source_report_sha256'],
                    prior_end=old['end'], prior_matured=earlier['matured'], prior_scored=earlier['scored'],
                    direction='lower' if cross_new < cross_old else 'higher' if cross_new > cross_old else 'unchanged',
                    basis='rolling_sampled_completion_only', scientific_drift='not_assessed',
                )
                return result
    except (KeyError, TypeError, ValueError, OverflowError):
        reason = 'invalid_prior_window'
    result['comparison'] = dict(status='not_comparable', reason=reason)
    return result


def shared_weather_scoring_progress(performance, *, now):
    """Keep the production queue's maturity buckets distinct from legacy coverage."""
    try:
        shared = performance['production_models']['shared_weather']
        if shared['status'] != 'assessed' or shared['automatic_actuation'] is not False:
            raise ValueError('applied shared scoring observation required')
        if instant(shared['acquisition_windows_as_of']) != now:
            raise ValueError('original shared scoring observation clock required')
        counts = {key: shared[key] for key in (
            'pending', 'completed_scores', 'new_scores', 'expired', 'observations_attempted',
        )}
        windows = {key: shared['pending_by_acquisition_window'][key] for key in ACQUISITION_WINDOWS}
        if (any(type(count) is not int or count < 0 for count in (*counts.values(), *windows.values()))
                or sum(windows.values()) != counts['pending']
                or counts['new_scores'] > counts['completed_scores']):
            raise ValueError('bounded shared scoring counts required')
        return dict(status='observed', scope_sha256=digest(shared['scope_id']),
                    source_report_sha256=digest(performance['report_sha256']),
                    assessed_at=shared['acquisition_windows_as_of'], counts=counts,
                    pending_by_acquisition_window=windows,
                    expired_basis='separately_counted_expired_attempts',
                    complete_population_totals=None)
    except (KeyError, TypeError, ValueError, OverflowError):
        return dict(status='unavailable')
