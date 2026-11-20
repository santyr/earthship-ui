"""Demand experiment from retained operational measurements and selected baseline.

No acquisition, model selection or action transport. The current AC anomaly is
an observed predictor, not proof of a behavioral mode or response to advice.
"""
from pathlib import Path
from datetime import timedelta
from hashlib import sha256
from statistics import median
from math import ceil, isfinite
from zoneinfo import ZoneInfo
from .codec import identity, loads, canonical
from .state_fields import clock
from .learning import chronological_folds, score_candidate
from household_observation import _private_file
from household_calibrated_score import _read_sample, _read_score


def retained_demand_dataset(directory, *, cutoff, horizon_hours=1, index_snapshot=None, guard=lambda:None):
    if type(horizon_hours) is not int or horizon_hours not in (1, 6, 12, 24):
        raise ValueError('supported original demand horizon required')
    store = Path(directory)/'calibrated-energy/outcomes'
    index_path = store/'index.json' if index_snapshot is None else Path(index_snapshot)
    original = _private_file(index_path, 1048576)
    index = loads(original[0])
    if (set(index) != {'schema', 'origins'} or index['schema'] != 'earthship-calibrated-outcome-index/v1' or not isinstance(index['origins'], dict)
            or len(index['origins']) > 512):
        raise ValueError('bounded original calibrated outcome index required')
    rows, excluded, sources, seen = [], [], [], set()
    for ref in index['origins'].values():
        guard()
        origin = ref['issued_at']
        if clock(origin) > clock(cutoff):
            excluded.append(dict(origin=origin, reason='origin_after_cutoff')); continue
        if ref['sample_sha256'] is None or ref['score_file_sha256'] is None:
            excluded.append(dict(origin=origin, reason='sample_missing')); continue
        sample = _read_sample(store, ref)
        if sample['origin']['issued_at'] != origin or sample['origin']['cohort_id'] != ref['cohort_id']:
            raise ValueError('sampled origin or cohort differs from index')
        score = _read_score(store, ref)
        if (score['receipt_sha256'] != sample['score_receipt_sha256']
                or identity(score) != sample['score_document_sha256']
                or score['inputs']['forecast_document_sha256'] != sample['forecast_document_sha256']
                or canonical(score['output']) != canonical(sample['output'])
                or canonical(score['inputs']['origin']) != canonical(sample['origin'])):
            raise ValueError('complete original score differs from verified sample')
        target = sample['output']['by_horizon'][str(horizon_hours)]
        measured = target['load']
        if measured['status'] != 'scored':
            excluded.append(dict(origin=origin, reason=measured['status'])); continue
        available = max(clock(sample['verified_at']), clock(sample['assessed_at']))
        if available > clock(cutoff) or clock(target['target_at']) > clock(cutoff):
            excluded.append(dict(origin=origin, reason='label_not_mature')); continue
        forecast = sample['origin']['by_horizon'][str(horizon_hours)]
        baseline = measured['predictions_kwh']['learned_ac']
        anomaly = (None if forecast['current_load_w'] is None else
                   forecast['current_load_w'] - forecast['load_mean_ac_w'])
        source = sample['hour_source_pins'][str(horizon_hours)]
        row_id = identity([sample['forecast_document_sha256'], horizon_hours, source])
        if row_id in seen:
            continue
        seen.add(row_id)
        local = clock(origin).astimezone(ZoneInfo('America/Denver'))
        cohort = sample['origin']['cohort']
        # Keep AC stream epochs separate; retain each origin's selected model
        # identity as the baseline changes through normal daily retraining.
        from earthship_energy.ac_evidence import parse_ac_evidence
        hour_source = score['inputs']['hour_sources'][str(horizon_hours)]
        if hour_source['source_sha256'] != source:
            raise ValueError('retained original AC source differs')
        ac_epochs = set()
        for persisted, raw in hour_source['rows']:
            receipt = None if raw is None else parse_ac_evidence(raw,clock(persisted))
            if receipt is not None:
                ac_epochs.add(receipt.stream_epoch)
        if len(ac_epochs) != 1:
            excluded.append(dict(origin=origin,reason='mixed_or_unknown_ac_epoch')); continue
        cohort_id = identity(dict(ac_epoch=next(iter(ac_epochs)),
            physical_bank_epoch=cohort['physical_bank_epoch'],
            baseline_identity_policy='original_selected_load_model_retained_per_row'))
        rows.append(dict(row_id=row_id, episode_id=local.date().isoformat(), origin=origin,
            target_end=target['target_at'], target_start=target['window_start'],
            label_available_at=available.isoformat(), target=measured['actual_known_ac_kwh'],
            baseline=baseline, current_ac_baseline=measured['predictions_kwh']['current_ac'],
            coverage=measured['coverage'], covered_seconds=measured['covered_seconds'],
            cohort_id=cohort_id, load_model_sha256=sample['origin']['load_model_sha256'],
            ac_epoch=next(iter(ac_epochs)), feature_current_ac_anomaly_w=anomaly,
            local_hour=local.hour, regime='behavior_mode_unobserved',
            source_sample_sha256=sample['sample_sha256']))
        sources.append(dict(row_id=row_id, score_file_sha256=ref['score_file_sha256'],
            score_receipt_sha256=sample['score_receipt_sha256'],
            forecast_document_sha256=sample['forecast_document_sha256'],
            hour_source_sha256=source, sample_sha256=sample['sample_sha256']))
    if _private_file(index_path, 1048576) != original:
        raise ValueError('original calibrated index changed during reconstruction')
    body = dict(schema='earthship-household-demand-dataset/v1',
        classification='as_known_reconstruction', cutoff=cutoff, horizon_hours=horizon_hours,
        source_index_sha256=sha256(original[0]).hexdigest(),
        target='qualified_ac_energy_over_covered_hour_intervals_kwh',
        baseline='original_selected_learned_ac_prediction_over_identical_covered_intervals',
        feature_registry_id=identity(dict(transform='current_ac_minus_selected_hour_mean/v1',
            source='retained_operational_origin', unit='W')),
        rows=sorted(rows,key=lambda r:(clock(r['origin']),r['row_id'])),
        excluded=excluded, sources=sources, action_effect_qualified=False)
    return {**body,'dataset_id':identity(body)}


def _regime_metrics(rows, high_demand, baseline, candidate, manifest):
    """Diagnostic errors in kWh on matched targets, with missing predictions counted."""
    def summarize(group):
        comparison = score_candidate(baseline=baseline, candidate=candidate,
            dataset_manifest={**manifest, 'rows':group}, evaluation_policy={}, include_bias=True)
        return {'eligible_count':len(group), **{key:comparison[key] for key in (
            'matched_count','independent_episode_count','coverage','baseline_mae','candidate_mae',
            'baseline_bias','candidate_bias')}}

    weeks = {name:[] for name in ('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')}
    seasons = {name:[] for name in ('winter','spring','summer','autumn')}
    zone = ZoneInfo('America/Denver')
    weekdays = tuple(weeks)
    season_names = tuple(seasons)
    for row in rows:
        local = clock(row['target_start']).astimezone(zone)
        weeks[weekdays[local.weekday()]].append(row)
        seasons[season_names[(local.month % 12)//3]].append(row)
    total = summarize(rows)
    # The original AC receipts contain no confirmed behavior labels.
    unknown_behavior = {label:summarize([]) for label in ('ordinary','established_cloudy','extra_conservation')}
    unknown_behavior['unknown'] = total
    return dict(all=total, high_demand=summarize(high_demand), behavior=unknown_behavior,
        weekday={key:summarize(group) for key,group in weeks.items()},
        season={key:summarize(group) for key,group in seasons.items()})


def evaluate_demand_anomaly(dataset, *, train_days=2, embargo_seconds=86400, by_target_hour=False, regime_metrics=False):
    """Predeclared candidate and global-residual ablation, fit on training days."""
    if (not isinstance(dataset, dict) or dataset.get('schema') != 'earthship-household-demand-dataset/v1'
            or dataset.get('classification') != 'as_known_reconstruction'
            or dataset.get('target') != 'qualified_ac_energy_over_covered_hour_intervals_kwh'
            or not isinstance(dataset.get('rows'), list) or len(dataset['rows']) > 512
            or type(dataset.get('horizon_hours')) is not int or dataset['horizon_hours'] not in (1, 6, 12, 24)
            or dataset.get('dataset_id') != identity({k:v for k,v in dataset.items() if k != 'dataset_id'})):
        raise ValueError('original demand dataset required')
    cutoff = clock(dataset['cutoff'])
    horizon = timedelta(hours=dataset['horizon_hours'])
    zone = ZoneInfo('America/Denver')
    seen_rows, seen_targets = set(), set()
    for row in dataset['rows']:
        issued, start, end = (clock(row[k]) for k in ('origin', 'target_start', 'target_end'))
        target = (row['cohort_id'], end)
        if (end != issued+horizon or start != end-timedelta(hours=1)
                or not end+timedelta(minutes=5) <= clock(row['label_available_at']) <= cutoff
                or row['episode_id'] != issued.astimezone(zone).date().isoformat()
                or row['row_id'] in seen_rows or target in seen_targets):
            raise ValueError('unique mature original demand target and local issue day required')
        for value in (row['target'],row['baseline']):
            if type(value) not in (float,int) or not isfinite(value) or value < 0:
                raise ValueError('finite nonnegative original demand energy required')
        anomaly = row['feature_current_ac_anomaly_w']
        if anomaly is not None and (type(anomaly) not in (float,int) or not isfinite(anomaly)):
            raise ValueError('finite original AC anomaly required')
        seen_rows.add(row['row_id'])
        seen_targets.add(target)

    reports = []
    for cohort in sorted({r['cohort_id'] for r in dataset['rows']}):
        rows = [r for r in dataset['rows'] if r['cohort_id'] == cohort]
        folds = chronological_folds(rows,train_episode_count=train_days,
            test_episode_count=1,embargo_seconds=embargo_seconds)
        baseline, candidate, ablated, evaluated, fitted = {}, {}, {}, [], []
        high_demand = []
        for fold in folds:
            train = [r for r in rows if r['episode_id'] in fold['train']
                     and r['feature_current_ac_anomaly_w'] is not None]
            test = [r for r in rows if r['episode_id'] in fold['test']]
            if not train:
                continue
            split = median(r['feature_current_ac_anomaly_w'] for r in train)
            residual = median(r['target']-r['baseline'] for r in train)
            corrections = {}
            for group in (False, True):
                errors = [r['target']-r['baseline'] for r in train
                          if (r['feature_current_ac_anomaly_w']>split) == group]
                corrections[group] = median(errors) if errors else residual
            for row in test:
                key = row['row_id']; baseline[key] = row['baseline']
                ablated[key] = max(0,row['baseline']+residual)
                if row['feature_current_ac_anomaly_w'] is not None:
                    candidate[key] = max(0,row['baseline']+corrections[row['feature_current_ac_anomaly_w']>split])
                evaluated.append(row)
            fitted.append({**fold,'train_count':len(train),'test_count':len(test),
                'training_anomaly_split_w':split,'training_global_residual_kwh':residual,
                'training_group_residual_kwh':{str(k):v for k,v in corrections.items()}})
            if regime_metrics:
                training_kwh = sorted(r['target'] for r in rows if r['episode_id'] in fold['train'])
                threshold = training_kwh[ceil(0.9*len(training_kwh))-1]
                fitted[-1]['high_demand_threshold_kwh'] = threshold
                high_demand.extend(row for row in test if row['target'] >= threshold)
        manifest = {**dataset,'rows':evaluated}
        reports.append(dict(cohort_id=cohort,folds=fitted,
            comparison=score_candidate(baseline=baseline,candidate=candidate,
                dataset_manifest=manifest,evaluation_policy={}),
            feature_ablation=score_candidate(baseline=ablated,candidate=candidate,
                dataset_manifest=manifest,evaluation_policy={})))
        if regime_metrics:
            reports[-1]['regime_metrics'] = _regime_metrics(evaluated, high_demand, baseline, candidate, manifest)
        if by_target_hour:
            groups = [[] for _ in range(24)]
            for row in evaluated:
                groups[clock(row['target_start']).astimezone(zone).hour].append(row)
            hours = []
            for hour, group in enumerate(groups):
                comparison = score_candidate(baseline=baseline, candidate=candidate,
                    dataset_manifest={**manifest, 'rows':group}, evaluation_policy={})
                hours.append(dict(hour=hour, eligible_count=len(group),
                    matched_count=comparison['matched_count'], independent_episode_count=comparison['independent_episode_count'],
                    coverage=comparison['coverage'], baseline_mae_kwh=comparison['baseline_mae'],
                    candidate_mae_kwh=comparison['candidate_mae']))
            reports[-1]['target_hours'] = hours
    body = dict(schema='earthship-household-demand-experiment/v1', hypothesis='H01',
        dataset_id=dataset['dataset_id'],candidate='training_median_ac_anomaly_residual/v1',
        protocol=dict(train_days=train_days,test_days=1,embargo_seconds=embargo_seconds,
                      preprocessing='training_only',cohort_policy='physical_source_epoch_with_per_origin_selected_baseline_identity'),
        cohorts=reports,promotion_allowed=False,selected_model_changed=False,
        action_effect_qualified=False,automatic_actuation=False,
        limitations=['Cloud and conservation actions are not observed behavior labels.',
                     'Candidate uses current AC anomaly, not a confirmed household mode.',
                     'Reconstructed experiment features are not retained serving vectors.',
                     'No fixed promotion policy or prospective qualification.'])
    if by_target_hour:
        body['schema'] = 'earthship-household-demand-experiment/v2'
        body['protocol']['target_hour'] = 'target_window_start_in_America/Denver'
    if regime_metrics:
        body['schema'] = 'earthship-household-demand-experiment/v3'
        body['protocol']['regime_metrics'] = dict(unit='kWh',bias='prediction_minus_observation',
            calendar='Denver target-window start, meteorological seasons',
            high_demand='at or above nearest-rank 90th percentile of observed training-fold targets',
            behavior='unknown without original observed behavior label')
    return {**body,'experiment_id':identity(body)}
