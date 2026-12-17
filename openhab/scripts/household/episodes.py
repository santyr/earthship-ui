"""Reproducible observed targets; no forecast or requested action becomes truth.

Builders accept original ledger facts, not untyped telemetry arrays. They return
censored episodes when an observation window is incomplete. Day boundaries use
the site's civil calendar, while duration and integration always use UTC.
"""
from datetime import date, datetime, time, timedelta, timezone
from math import fsum
from zoneinfo import ZoneInfo
from .codec import identity
from .state_fields import clock
from .state_history import _validated


def _facts(samples, *, key, unit, known_at):
    if not isinstance(samples, list) or len(samples) > 8192:
        raise ValueError('bounded original target observations required')
    cutoff = clock(known_at)
    rows = {}
    for original in samples:
        row, identifier, _, kind = _validated(original)
        if kind != 'fact' or row['key'] != key or row.get('unit') != unit:
            raise ValueError('target source field or native unit differs')
        if clock(row['available_at']) <= cutoff:
            rows[identifier] = row
    superseded = {r.get('supersedes_id') for r in rows.values()}
    return sorted((r for identifier, r in rows.items() if identifier not in superseded),
                  key=lambda r: (clock(r['event_at']), clock(r['available_at']), r['fact_id']))


def _usable(row):
    return (row.get('kind') == 'measurement' and type(row.get('value')) in (int, float)
            and row.get('epoch') is not None and row.get('valid_until') is not None
            and row.get('reason') is None)


def _episode(*, domain, start, end, known_at, key, unit, target, source_ids,
             reasons, coverage_seconds, epochs, extra=None):
    reasons = sorted(set(reasons))
    body = dict(schema='earthship-household-target-episode/v1', domain=domain,
                target_start=start.isoformat(), target_end=end.isoformat(),
                label_available_at=known_at, key=key, unit=unit,
                target=None if reasons else target, label_kind='measurement',
                censored=bool(reasons), censor_reasons=reasons,
                observed_coverage_seconds=coverage_seconds,
                duration_seconds=(end-start).total_seconds(),
                epochs=sorted(epochs), source_ids=sorted(set(source_ids)),
                qualification='observed_prediction_target_only',
                action_effect_qualified=False, automatic_actuation=False,
                context=extra or {})
    return {**body, 'episode_id':identity(body)}


def build_demand_days(*, samples, key, first_day, day_count, known_at,
                      maximum_gap_seconds, timezone_name='America/Denver'):
    """Integrate measured positive AC demand, never DC bus output.

    Linear interpolation is restricted to adjacent, fresh, same-epoch measured
    endpoints within the caller's explicit gap policy. No missing period is zero.
    This integration method is versioned by the episode schema and context.
    """
    if type(day_count) is not int or not 1 <= day_count <= 31:
        raise ValueError('bounded demand-day cohort required')
    if type(maximum_gap_seconds) is not int or not 1 <= maximum_gap_seconds <= 3600:
        raise ValueError('explicit bounded integration gap required')
    local_day = date.fromisoformat(first_day)
    zone = ZoneInfo(timezone_name)
    rows = _facts(samples, key=key, unit='W', known_at=known_at)
    result = []
    for offset in range(day_count):
        day = local_day + timedelta(days=offset)
        start = datetime.combine(day, time(), zone).astimezone(timezone.utc)
        end = datetime.combine(day+timedelta(days=1), time(), zone).astimezone(timezone.utc)
        reasons, refs, epochs, covered, energy = [], [], set(), [], []
        if clock(known_at) < end:
            reasons.append('target_not_mature')
        # Duplicate event clocks are ambiguous unless they are the same fact.
        duplicates = {clock(r['event_at']) for i, r in enumerate(rows[1:], 1)
                      if clock(r['event_at']) == clock(rows[i-1]['event_at'])}
        for a, b in zip(rows, rows[1:]):
            at, bt = clock(a['event_at']), clock(b['event_at'])
            left, right = max(at, start), min(bt, end)
            if right <= left:
                continue
            refs.extend((a['fact_id'], b['fact_id']))
            if at in duplicates or bt in duplicates:
                reasons.append('ambiguous_observation_clock'); continue
            if not _usable(a) or not _usable(b):
                reasons.append('unqualified_observation'); continue
            epochs.update((a['epoch'], b['epoch']))
            if a['epoch'] != b['epoch']:
                reasons.append('mixed_source_epochs'); continue
            if min(a['value'], b['value']) < 0:
                reasons.append('negative_demand_observation'); continue
            seconds = (bt-at).total_seconds()
            if seconds > maximum_gap_seconds or clock(a['valid_until']) < bt:
                reasons.append('observation_gap'); continue
            av = a['value']+(b['value']-a['value'])*(left-at).total_seconds()/seconds
            bv = a['value']+(b['value']-a['value'])*(right-at).total_seconds()/seconds
            span = (right-left).total_seconds()
            covered.append(span); energy.append((av+bv)/2*span/3600000)
        coverage = fsum(covered)
        if coverage != (end-start).total_seconds():
            reasons.append('incomplete_window_coverage')
        if len(epochs) > 1:
            reasons.append('mixed_source_epochs')
        result.append(_episode(domain='ac_demand_day', start=start, end=end,
            known_at=known_at, key=key, unit='kWh', target=fsum(energy),
            source_ids=refs, reasons=reasons, coverage_seconds=coverage, epochs=epochs,
            extra=dict(local_day=day.isoformat(), timezone=timezone_name,
                       transform_id='adjacent_linear_power_integral/v1',
                       maximum_gap_seconds=maximum_gap_seconds)))
    return result


def build_thermal_endpoint(*, samples, key, target_at, origin, known_at,
                           maximum_endpoint_age_seconds):
    """Observed sensor-location temperature, not a whole-building heat label."""
    if (type(maximum_endpoint_age_seconds) is not int
            or not 0 <= maximum_endpoint_age_seconds <= 3600):
        raise ValueError('explicit bounded endpoint policy required')
    start, end = clock(origin), clock(target_at)
    if end <= start:
        raise ValueError('thermal endpoint must follow forecast origin')
    rows = _facts(samples, key=key, unit='degF', known_at=known_at)
    eligible = [r for r in rows if clock(r['event_at']) <= end]
    reasons, target, refs, epochs = [], None, [], set()
    if clock(known_at) < end:
        reasons.append('target_not_mature')
    if not eligible:
        reasons.append('endpoint_missing')
    else:
        row = eligible[-1]; refs = [row['fact_id']]
        if not _usable(row):
            reasons.append('unqualified_endpoint')
        elif ((end-clock(row['event_at'])).total_seconds() > maximum_endpoint_age_seconds
              or clock(row['valid_until']) <= end):
            reasons.append('endpoint_stale')
        elif sum(clock(r['event_at']) == clock(row['event_at']) for r in eligible) != 1:
            reasons.append('ambiguous_observation_clock')
        else:
            target = row['value']; epochs.add(row['epoch'])
    return _episode(domain='thermal_endpoint', start=start, end=end,
        known_at=known_at, key=key, unit='degF', target=target, source_ids=refs,
        reasons=reasons, coverage_seconds=0, epochs=epochs,
        extra=dict(scope='sensor_location', transform_id='latest_before_endpoint/v1',
                   maximum_endpoint_age_seconds=maximum_endpoint_age_seconds))


def _build_action_outcomes_v1(*, events, samples, key, unit, domain, entity_id, known_at,
                          outcome_seconds, maximum_endpoint_age_seconds):
    """Observed changes around actions, for predictive analysis, never benefit.

    A request, preview, transport acceptance or acknowledgement cannot create a
    confirmed action. Even physical feedback plus a later temperature change is
    an observational association: no untreated counterfactual is available.
    """
    if (domain not in ('shade', 'vent', 'fan') or unit not in ('degF', 'W')
            or not isinstance(entity_id, str) or not 1 <= len(entity_id) <= 128):
        raise ValueError('explicit supported action target domain required')
    if (not isinstance(events, list) or len(events) > 1024
            or type(outcome_seconds) is not int or not 1 <= outcome_seconds <= 86400
            or type(maximum_endpoint_age_seconds) is not int
            or not 0 <= maximum_endpoint_age_seconds <= 3600):
        raise ValueError('bounded action observation window required')
    rows = _facts(samples, key=key, unit=unit, known_at=known_at)
    actions = {}
    for original in events:
        event, identifier, _, kind = _validated(original)
        if kind != 'action' or event['entity_id'] != entity_id:
            raise ValueError('original action event and bound entity required')
        if clock(event['available_at']) <= clock(known_at):
            actions[identifier] = event
    superseded = {e.get('supersedes_event_id') for e in actions.values()}
    result = []
    for identifier, event in sorted(actions.items(), key=lambda pair:(clock(pair[1]['event_at']), pair[0])):
        if identifier in superseded:
            continue
        start = clock(event['event_at']); end = start+timedelta(seconds=outcome_seconds)
        reasons, refs, epochs, endpoints = [], [identifier], set(), []
        confirmed = (event['event_kind'] in ('feedback_observed', 'manual_change_observed')
                     and event['evidence_class'] == 'physical_feedback'
                     and event['confirmed_value'] is not None and event['mapping_epoch'] is not None)
        if not confirmed:
            reasons.append('action_not_physically_confirmed')
        if clock(known_at) < end:
            reasons.append('target_not_mature')
        for target in (start, end):
            eligible = [r for r in rows if clock(r['event_at']) <= target]
            if not eligible:
                reasons.append('endpoint_missing'); continue
            row = eligible[-1]; refs.append(row['fact_id'])
            if not _usable(row):
                reasons.append('unqualified_endpoint'); continue
            if ((target-clock(row['event_at'])).total_seconds() > maximum_endpoint_age_seconds
                    or clock(row['valid_until']) <= target):
                reasons.append('endpoint_stale'); continue
            if sum(clock(r['event_at']) == clock(row['event_at']) for r in eligible) != 1:
                reasons.append('ambiguous_observation_clock'); continue
            epochs.add(row['epoch']); endpoints.append(row['value'])
        if len(epochs) > 1:
            reasons.append('mixed_source_epochs')
        target = endpoints[1]-endpoints[0] if len(endpoints) == 2 else None
        result.append(_episode(domain=domain+'_observed_change', start=start, end=end,
            known_at=known_at, key=key, unit=unit, target=target, source_ids=refs,
            reasons=reasons, coverage_seconds=0, epochs=epochs,
            extra=dict(transform_id='action_endpoint_difference/v1',
                action_event_id=identifier, entity_id=event['entity_id'],
                event_kind=event['event_kind'], action_physically_confirmed=confirmed,
                action_mapping_epoch=event['mapping_epoch'],
                recommendation_id=event['recommendation_id'], scenario_id=event['scenario_id'],
                scope='observed_association_not_action_effect',
                maximum_endpoint_age_seconds=maximum_endpoint_age_seconds)))
    return result


ACTION_TRANSFORM_V1 = 'action_endpoint_difference/v1'
ACTION_TRANSFORM_V2 = 'action_endpoint_difference/v2'


def build_action_outcomes(*, events, samples, key, unit, domain, entity_id, known_at,
                          outcome_seconds, maximum_endpoint_age_seconds,
                          transform_id=ACTION_TRANSFORM_V2):
    """Versioned observed associations with original-validity window coverage.

    Explicit v1 retains the original endpoint-only replay. New v2 episodes also
    require continuous same-epoch measurement support through the action window;
    a later valid endpoint cannot repair an intervening native gap.
    """
    if transform_id not in (ACTION_TRANSFORM_V1, ACTION_TRANSFORM_V2):
        raise ValueError('registered action outcome transform required')
    result = _build_action_outcomes_v1(events=events, samples=samples, key=key,
        unit=unit, domain=domain, entity_id=entity_id, known_at=known_at,
        outcome_seconds=outcome_seconds,
        maximum_endpoint_age_seconds=maximum_endpoint_age_seconds)
    if transform_id == ACTION_TRANSFORM_V1:
        return result
    rows = _facts(samples, key=key, unit=unit, known_at=known_at)
    for episode in result:
        start, end = clock(episode['target_start']), clock(episode['target_end'])
        # Include the latest observation at/before start, every observation
        # within the window, and the endpoint. Duplicate clocks are barriers.
        prior = [r for r in rows if clock(r['event_at']) <= start]
        lower = clock(prior[-1]['event_at']) if prior else start
        window = [r for r in rows if lower <= clock(r['event_at']) <= end]
        counts = {}
        for row in window:
            at = clock(row['event_at'])
            counts[at] = counts.get(at, 0) + 1
        reasons = set(episode['censor_reasons'])
        refs, epochs, spans = set(episode['source_ids']), set(episode['epochs']), []
        for index, row in enumerate(window):
            at = clock(row['event_at']); refs.add(row['fact_id'])
            if counts[at] != 1:
                reasons.add('ambiguous_observation_clock')
                continue
            if not _usable(row):
                reasons.add('unqualified_observation')
                continue
            epochs.add(row['epoch'])
            next_at = clock(window[index+1]['event_at']) if index+1 < len(window) else end
            left, right = max(start, at), min(end, next_at, clock(row['valid_until']))
            if right > left:
                spans.append((right-left).total_seconds())
        coverage = fsum(spans)
        if coverage != (end-start).total_seconds():
            reasons.add('incomplete_window_coverage')
        if len(epochs) > 1:
            reasons.add('mixed_source_epochs')
        episode.update(censor_reasons=sorted(reasons), censored=bool(reasons),
            observed_coverage_seconds=coverage, epochs=sorted(epochs), source_ids=sorted(refs))
        if reasons:
            episode['target'] = None
        episode['context'].update(transform_id=ACTION_TRANSFORM_V2,
            continuity_policy='native_validity_bounded/v1')
        episode['episode_id'] = identity({k:v for k,v in episode.items() if k!='episode_id'})
    return result
