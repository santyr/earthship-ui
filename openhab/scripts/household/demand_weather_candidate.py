"""Offline H01 walk-forward comparison using weather as originally published."""
from collections import defaultdict
from math import fsum, isfinite
from statistics import median
from zoneinfo import ZoneInfo

from .codec import identity
from .learning import chronological_folds, score_candidate
from .state_fields import clock


def _energy_errors(errors):
    if not errors:
        return dict(mae_kwh=None, net_error_kwh=None, underpredicted_kwh=None)
    return dict(mae_kwh=fsum(map(abs, errors))/len(errors), net_error_kwh=fsum(errors),
                underpredicted_kwh=fsum(max(0, -error) for error in errors))


def _held_out_energy(rows, windows, predictions):
    """Compare identical measured subintervals within one cohort, epoch and lead."""
    reports = {}
    for label in ('night', 'cloudy_day'):
        eligible = [r for r in rows if windows[r['row_id']][0] == label]
        matched = [r for r in eligible if r['row_id'] in predictions['selected']]
        measured = fsum(windows[r['row_id']][1] for r in matched)
        possible = fsum(windows[r['row_id']][2] for r in eligible)
        scores = {}
        for name, estimates in predictions.items():
            errors = [estimates[r['row_id']] - r['target'] for r in matched]
            scores[name] = _energy_errors(errors)
        reports[label] = dict(eligible_scored_windows=len(eligible), matched_windows=len(matched),
            matched_measured_seconds=measured, eligible_window_seconds=possible,
            matched_meter_coverage=measured/possible if possible else None, scores=scores,
            eligible_measured_seconds=fsum(windows[r['row_id']][1] for r in eligible),
            selected_on_eligible_windows=_energy_errors([r['baseline'] - r['target'] for r in eligible]))
    return reports


def demand_evaluation_groups(origins, *, regime_errors=False):
    """Collect time-eligible AC targets under their original cohort, epoch and lead."""
    zone = ZoneInfo('America/Denver')
    windows = {}
    seen = set()
    groups = defaultdict(list)
    excluded = defaultdict(int)
    for origin in origins:
        confirmed = clock(origin['confirmed_at'])
        for row in origin['rows']:
            lead = row['horizon_hours']
            if row['status'] != 'scored':
                excluded[row['status']] += 1
                continue
            start = clock(row['start'])
            if confirmed > start:
                excluded['confirmed_after_window_start'] += 1
                continue
            if len(row['ac_stream_epochs']) != 1:
                excluded['mixed_or_missing_meter_epoch'] += 1
                continue
            cohort = (origin['forecast_cohort_id'], row['ac_stream_epochs'][0], lead)
            key = (cohort, row['end'])
            if key in seen:
                raise ValueError('unique covered target per forecast cohort and lead required')
            seen.add(key)
            weather = row['weather']
            cloud = weather['cloud_pct']
            regime = 'unknown'
            if weather['status'] == 'original_point' and weather['daylight'] is not None and cloud is not None:
                band = 'low' if cloud < 25 else 'middle' if cloud < 75 else 'high'
                regime = ('day' if weather['daylight'] else 'night') + '_' + band
            row_id = identity([origin['origin_id'], lead])
            if regime_errors:
                duration = (clock(row['end']) - start).total_seconds()
                measured = row['covered_seconds']
                if not isfinite(measured) or not 0 < measured <= duration + 1e-6:
                    raise ValueError('bounded measured AC interval required')
                category = None
                if weather['status'] == 'original_point' and weather['daylight'] is False:
                    category = 'night'
                elif regime == 'day_high':
                    category = 'cloudy_day'
                windows[row_id] = (category, measured, duration)
            groups[cohort].append(dict(row_id=row_id,
                episode_id=confirmed.astimezone(zone).date().isoformat(), origin=origin['confirmed_at'],
                label_available_at=origin['assessed_at'], target_end=row['end'], regime=regime,
                target=row['actual_known_ac_kwh'], baseline=row['selected_prediction_kwh']))
    return groups, excluded, windows


def demand_scale_factors(training, axis):
    buckets = defaultdict(list)
    for row in training:
        if row[axis] is not None and row[axis] != 'unknown':
            buckets[row[axis]].append(row)
    return {key:median(row['target']/row['baseline'] for row in bucket)
            for key,bucket in buckets.items() if len({row['episode_id'] for row in bucket}) == 2}


def compare_weather_candidate(origins, *, regime_errors=False):
    """Fit positive-baseline scale factors by cloud band and native daylight.

    The fitted factor multiplies every interval in the selected hourly profile,
    so evaluating it on the originally covered intervals needs no prediction
    of future meter coverage. Assessment time is the conservative label clock.
    """
    groups, excluded, windows = demand_evaluation_groups(origins, regime_errors=regime_errors)
    reports = []
    for (forecast_cohort, epoch, lead), rows in sorted(groups.items()):
        folds = chronological_folds(rows, train_episode_count=2, test_episode_count=1, embargo_seconds=86400)
        baseline, unconditioned, candidate = {}, {}, {}
        evaluated, fitted = [], []
        for fold in folds:
            training = [r for r in rows if r['episode_id'] in fold['train'] and r['baseline'] > 0]
            if len({r['episode_id'] for r in training}) < 2:
                continue
            global_factor = median(r['target']/r['baseline'] for r in training)
            factors = demand_scale_factors(training, 'regime')
            fitted.append({**fold, 'global_factor':global_factor, 'weather_factors':factors})
            for r in rows:
                if r['episode_id'] not in fold['test']:
                    continue
                evaluated.append(r)
                factor = factors.get(r['regime'])
                if factor is None:
                    continue
                key = r['row_id']
                baseline[key] = r['baseline']
                unconditioned[key] = r['baseline'] * global_factor
                candidate[key] = r['baseline'] * factor
        manifest = dict(rows=evaluated, dataset_id=identity(rows), classification='as_known_reconstruction')
        def comparison(reference):
            return score_candidate(baseline=reference, candidate=candidate, dataset_manifest=manifest,
                                   evaluation_policy={}, include_bias=True)
        reports.append(dict(forecast_cohort_id=forecast_cohort, ac_stream_epoch=epoch,
            horizon_hours=lead, eligible=len(rows), test_count=len(evaluated), folds=fitted,
            original_baseline=comparison(baseline), weather_ablation=comparison(unconditioned)))
        if regime_errors:
            reports[-1]['held_out_energy'] = _held_out_energy(evaluated, windows,
                dict(selected=baseline, weather=candidate, unconditioned=unconditioned))
    body = dict(schema='earthship-demand-weather-candidate/v1', hypothesis='H01',
        excluded=dict(excluded), cohorts=reports, train_days=2, embargo_seconds=86400,
        weather_bins='native daylight and forecast cloud percent: [0,25), [25,75), [75,100]',
        fitting='median observed/selected AC kWh within each training bin represented on both training days',
        behavior='unknown', promotion_allowed=False, action_effect_qualified=False, automatic_actuation=False)
    if regime_errors:
        body.update(schema='earthship-demand-weather-candidate/v2',
            energy_basis='held-out scored windows on identical measured AC intervals per cohort, meter epoch and lead',
            energy_regimes='native nighttime; native daytime with original forecast cloud cover at least 75 percent',
            deficit_basis='sum of positive observed minus predicted AC kWh; net error is predicted minus observed')
    return {**body, 'experiment_id':identity(body)}
