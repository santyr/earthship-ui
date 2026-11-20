"""Offline H01 walk-forward comparison using weather as originally published."""
from collections import defaultdict
from statistics import median
from zoneinfo import ZoneInfo

from .codec import identity
from .learning import chronological_folds, score_candidate
from .state_fields import clock


def compare_weather_candidate(origins):
    """Fit positive-baseline scale factors by cloud band and native daylight.

    The fitted factor multiplies every interval in the selected hourly profile,
    so evaluating it on the originally covered intervals needs no prediction
    of future meter coverage. Assessment time is the conservative label clock.
    """
    zone = ZoneInfo('America/Denver')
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
            groups[cohort].append(dict(row_id=identity([origin['origin_id'], lead]),
                episode_id=confirmed.astimezone(zone).date().isoformat(), origin=origin['confirmed_at'],
                label_available_at=origin['assessed_at'], target_end=row['end'], regime=regime,
                target=row['actual_known_ac_kwh'], baseline=row['selected_prediction_kwh']))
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
            buckets = defaultdict(list)
            for r in training:
                if r['regime'] != 'unknown':
                    buckets[r['regime']].append(r)
            factors = {k:median(r['target']/r['baseline'] for r in bucket)
                for k,bucket in buckets.items() if len({r['episode_id'] for r in bucket}) == 2}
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
    body = dict(schema='earthship-demand-weather-candidate/v1', hypothesis='H01',
        excluded=dict(excluded), cohorts=reports, train_days=2, embargo_seconds=86400,
        weather_bins='native daylight and forecast cloud percent: [0,25), [25,75), [75,100]',
        fitting='median observed/selected AC kWh within each training bin represented on both training days',
        behavior='unknown', promotion_allowed=False, action_effect_qualified=False, automatic_actuation=False)
    return {**body, 'experiment_id':identity(body)}
