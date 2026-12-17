"""Retained phase-conditioned endpoint diagnostic; never a taper model selector.

Historical persistence brackets are retrospective associations, not evidence
that a source was fresh or available at an old forecast origin.
"""
from bisect import bisect_right
from hashlib import sha256
from statistics import median
from pathlib import Path
from zoneinfo import ZoneInfo
from .codec import identity, canonical, loads
from .state_fields import clock
from .learning import chronological_folds, score_candidate
from .power_snapshot import CHARGER_STAGES, CHARGER_MAPPING
from household_observation import _private_file
from household_calibrated_score import _read_sample, _read_score
from weather_learning.pv_legacy_history import numeric_rows


def _bounded_phase_history(rows, through):
    if any(rows[i][0] <= rows[i-1][0] for i in range(1, len(rows))):
        raise ValueError('ordered unique original phase events required')
    if through is None:
        return rows
    end = bisect_right(rows, clock(through), key=lambda row: row[0])
    return rows[:end]


def phase_bracket(rows, origin, *, through=None):
    """Both bounding events must be in the retrospective observation window."""
    return _phase_bracket(_bounded_phase_history(rows, through), origin)


def retrospective_phase_windows(rows, *, start, end, through):
    """Partition a historical window at persisted phase events, including unknown spans."""
    left, right = clock(start), clock(end)
    if left >= right or right > clock(through):
        raise ValueError('completed positive phase window required')
    events = _bounded_phase_history(rows, through)
    boundaries = [left] + [at for at, _ in events if left < at < right] + [right]
    return [dict(start=a.isoformat(), end=b.isoformat(), bracket=_phase_bracket(events, a.isoformat()))
            for a, b in zip(boundaries, boundaries[1:])]


def recorded_float_outcome(rows, *, start, end, through):
    """Label a later recorded Float code. Withhold negatives across gaps or an open window."""
    start_at, end_at, cutoff = map(clock, (start, end, through))
    if not start_at < end_at or cutoff < start_at:
        raise ValueError('ordered Float observation window required')
    events = _bounded_phase_history(rows, through)
    first = bisect_right(events, start_at, key=lambda row: row[0])
    for at, code in events[first:]:
        if at > end_at:
            break
        if CHARGER_STAGES.get(code, (None, None))[1] == 'float':
            return dict(recorded=True, event_at=at.isoformat(), label_available_at=at.isoformat())
    if cutoff >= end_at:
        spans = retrospective_phase_windows(events, start=start, end=end, through=through)
        if all(s['bracket'] is not None for s in spans):
            known = max(clock(s['bracket']['right']) for s in spans)
            return dict(recorded=False, event_at=None, label_available_at=max(end_at, known).isoformat())
    return dict(recorded=None, event_at=None, label_available_at=None)


def _phase_bracket(rows, origin):
    i = bisect_right(rows, clock(origin), key=lambda row: row[0])-1
    if i < 0 or i+1 >= len(rows):
        return None
    left, code = rows[i]; right = rows[i+1][0]
    if code not in CHARGER_STAGES or (right-left).total_seconds() > 86400:
        return None
    return dict(phase=CHARGER_STAGES[code][1], code=int(code),
        left=left.isoformat(), right=right.isoformat(),
        classification='retrospective_event_bracket_not_as_served')


def retained_charge_dataset(directory, *, cutoff, phase_sources, index_snapshot,
                            horizon_hours=1, guard=lambda:None):
    if horizon_hours not in (1, 6, 12, 24):
        raise ValueError('supported original charge horizon required')
    if not isinstance(phase_sources, list) or not 1 <= len(phase_sources) <= 32:
        raise ValueError('bounded original phase sources required')
    phases = numeric_rows(phase_sources, item='MPPT60_Native_ChargerStatusCode')
    if len(phases) > 40000:
        raise ValueError('bounded historical phase event inventory required')
    phases = _bounded_phase_history(phases, cutoff)
    store = Path(directory)/'calibrated-energy/outcomes'
    original = _private_file(Path(index_snapshot), 1048576)
    index = loads(original[0])
    if (set(index) != {'schema','origins'} or index['schema'] != 'earthship-calibrated-outcome-index/v1'
            or not isinstance(index['origins'], dict) or len(index['origins']) > 512):
        raise ValueError('bounded original calibrated outcome index required')
    rows, excluded, sources, seen = [], [], [], set()
    for ref in index['origins'].values():
        guard(); origin = ref['issued_at']
        reason = None
        if clock(origin) > clock(cutoff): reason = 'origin_after_cutoff'
        elif ref['sample_sha256'] is None or ref['score_file_sha256'] is None: reason = 'sample_missing'
        if reason:
            excluded.append(dict(origin=origin, reason=reason)); continue
        sample = _read_sample(store, ref); score = _read_score(store, ref)
        if (sample['origin']['issued_at'] != origin or sample['origin']['cohort_id'] != ref['cohort_id']
                or score['receipt_sha256'] != sample['score_receipt_sha256']
                or identity(score) != sample['score_document_sha256']
                or score['inputs']['forecast_document_sha256'] != sample['forecast_document_sha256']
                or canonical(score['output']) != canonical(sample['output'])
                or canonical(score['inputs']['origin']) != canonical(sample['origin'])):
            raise ValueError('original charge score/sample custody differs')
        h = str(horizon_hours); target = sample['output']['by_horizon'][h]; soc = target['soc']
        available = max(clock(sample['verified_at']), clock(sample['assessed_at']))
        if soc['status'] != 'scored': reason = soc['status']
        elif available > clock(cutoff) or clock(target['target_at']) > clock(cutoff): reason = 'label_not_mature'
        if reason:
            excluded.append(dict(origin=origin, reason=reason)); continue
        endpoint_pin = sample['endpoint_source_pins'][h]
        if score['inputs']['endpoint_sources'][h]['source_sha256'] != endpoint_pin:
            raise ValueError('original measured endpoint differs')
        cohort = sample['origin']['cohort']
        if cohort['physical_bank_epoch'] is None or cohort['source_epoch'] is None:
            excluded.append(dict(origin=origin, reason='physical_or_bms_epoch_unknown')); continue
        row_id = identity([sample['forecast_document_sha256'], horizon_hours, endpoint_pin])
        if row_id in seen: continue
        seen.add(row_id)
        bracket = _phase_bracket(phases, origin)
        phase = None if bracket is None else bracket['phase']
        initial = soc['predictions_soc_pct']['hold_soc']
        cohort_id = identity(dict(bank_epoch=cohort['physical_bank_epoch'], bms_epoch=cohort['source_epoch'],
            nominal_bank_kwh=cohort['nominal_bank_kwh'], horizon_hours=horizon_hours))
        rows.append(dict(row_id=row_id, episode_id=clock(origin).astimezone(ZoneInfo('America/Denver')).date().isoformat(),
            origin=origin, target_end=target['target_at'], label_available_at=available.isoformat(),
            target=soc['actual_soc_pct'], baseline=soc['predictions_soc_pct']['calibrated_pv'],
            raw_pv_baseline=soc['predictions_soc_pct']['raw_pv'], initial_soc_pct=initial,
            phase=phase, phase_bracket=bracket, cohort_id=cohort_id,
            physical_bank_epoch=cohort['physical_bank_epoch'], bms_epoch=cohort['source_epoch'],
            nominal_bank_kwh=cohort['nominal_bank_kwh'], original_model_cohort_id=sample['origin']['cohort_id'],
            regime=(phase or 'phase_unknown')+(' upper_soc' if initial >= 95 else ' lower_soc' if initial <= 30 else ' mid_soc'),
            source_sample_sha256=sample['sample_sha256']))
        sources.append(dict(row_id=row_id, score_file_sha256=ref['score_file_sha256'],
            score_receipt_sha256=sample['score_receipt_sha256'], endpoint_source_sha256=endpoint_pin,
            forecast_document_sha256=sample['forecast_document_sha256'], sample_sha256=sample['sample_sha256']))
    if _private_file(Path(index_snapshot),1048576) != original:
        raise ValueError('frozen charge index changed')
    body = dict(schema='earthship-household-charge-dataset/v1', classification='retrospective_phase_association',
        cutoff=cutoff, horizon_hours=horizon_hours, source_index_sha256=sha256(original[0]).hexdigest(),
        phase_source_sha256s=[p['source_sha256'] for p in phase_sources], mapping_sha256=CHARGER_MAPPING,
        feature_availability='historical_native_availability_unknown',
        target='qualified_original_bms_endpoint_soc_pct', baseline='original_selected_calibrated_pv_profiled_storage',
        rows=sorted(rows,key=lambda r:(clock(r['origin']),r['row_id'])), excluded=excluded, sources=sources,
        physical_calibration_qualified=False, action_effect_qualified=False, automatic_actuation=False)
    return {**body,'dataset_id':identity(body)}


def evaluate_phase_residual(dataset, *, train_days=2, embargo_seconds=86400, minimum_phase_rows=3):
    """Training-only median residual per initial phase, with global ablation."""
    if type(minimum_phase_rows) is not int or minimum_phase_rows < 3:
        raise ValueError('predeclared minimum phase support required')
    reports = []
    for cohort in sorted({r['cohort_id'] for r in dataset['rows']}):
        rows = [r for r in dataset['rows'] if r['cohort_id'] == cohort]
        # A measured endpoint can mature before the later phase event that
        # brackets its origin. Keep the endpoint clock intact in the dataset.
        fold_rows = []
        for row in rows:
            bracket = row.get('phase_bracket')
            if bracket and clock(bracket['right']) > clock(row['label_available_at']):
                fold_rows.append({**row, 'label_available_at': bracket['right']})
            else:
                fold_rows.append(row)
        folds = chronological_folds(fold_rows,train_episode_count=train_days,test_episode_count=1,
                                    embargo_seconds=embargo_seconds)
        baseline, candidate, ablated, evaluated, fitted = {}, {}, {}, [], []
        for fold in folds:
            train = [r for r in rows if r['episode_id'] in fold['train'] and r['phase'] is not None]
            test = [r for r in rows if r['episode_id'] in fold['test']]
            if not train: continue
            residual = median(r['target']-r['baseline'] for r in train)
            corrections = {}
            for phase in sorted({r['phase'] for r in train}):
                errors = [r['target']-r['baseline'] for r in train if r['phase']==phase]
                if len(errors) >= minimum_phase_rows: corrections[phase]=median(errors)
            for row in test:
                key = row['row_id']; baseline[key] = row['baseline']
                ablated[key] = min(100,max(0,row['baseline']+residual))
                if row['phase'] in corrections:
                    candidate[key] = min(100,max(0,row['baseline']+corrections[row['phase']]))
                evaluated.append(row)
            fitted.append({**fold,'train_count':len(train),'test_count':len(test),
                'training_global_residual_soc_pct':residual,'training_phase_residual_soc_pct':corrections})
        manifest = {**dataset,'rows':evaluated}
        comparisons = {}
        for name, subset in (('all',evaluated),('upper_soc',[r for r in evaluated if r['initial_soc_pct']>=95]),
                             ('low_soc',[r for r in evaluated if r['initial_soc_pct']<=30 or r['target']<=20])):
            comparisons[name] = score_candidate(baseline=baseline,candidate=candidate,
                dataset_manifest={**manifest,'rows':subset},evaluation_policy={})
        reports.append(dict(cohort_id=cohort,folds=fitted,comparisons=comparisons,
            feature_ablation=score_candidate(baseline=ablated,candidate=candidate,
                dataset_manifest=manifest,evaluation_policy={})))
    body = dict(schema='earthship-household-charge-experiment/v1',hypothesis='H04',
        dataset_id=dataset['dataset_id'],candidate='initial_phase_training_median_endpoint_residual/v1',
        protocol=dict(train_days=train_days,test_days=1,embargo_seconds=embargo_seconds,minimum_phase_rows=minimum_phase_rows,
            preprocessing='training_only',forecast_bounds_soc_pct=[0,100],phase_scope='initial_phase_only'),
        cohorts=reports,decision='retain_baseline',promotion_allowed=False,selected_model_changed=False,
        physical_calibration_qualified=False,action_effect_qualified=False,automatic_actuation=False,
        completion_eta_minutes=None,recoverable_capacity_inference='not_supported',
        limitations=['Retrospective event brackets do not establish as-served phase freshness or availability.',
            'Phase-conditioned endpoint residual is not an identified taper or acceptance curve.',
            'Endpoint SoC labels do not measure terminal energy, losses, recoverable capacity or charge completion.',
            'Low-SoC slices are not independently identified storm episodes or complete discharge cycles.',
            'No fixed promotion policy, independent charge-cycle holdout or prospective qualification.'])
    if dataset.get('schema') == 'earthship-meter-episode-charge-dataset/v1':
        body['schema'] = 'earthship-household-charge-experiment/v2'
        body['protocol']['episode_definition'] = 'meter_observed_return_within_one_bank_and_stream_epoch'
        body['limitations'][-1] = 'Physical cycle independence and prospective qualification remain open.'
    return {**body,'experiment_id':identity(body)}


def meter_episode_dataset(dataset, episodes):
    """Prepare whole-episode splits while retaining original forecast and label clocks.

    Each supplied window describes a meter-observed return in a particular bank
    and stream epoch. A partial forecast window cannot supply a training target.
    The closing observation must be known before an episode can enter training.
    """
    windows = {}
    ids = set()
    for episode in episodes:
        key = (episode['physical_bank_epoch'], episode['bms_epoch'])
        start, end = clock(episode['start']), clock(episode['end'])
        if not all(key) or start >= end or episode['id'] in ids:
            raise ValueError('distinct nonempty meter episodes and epochs required')
        ids.add(episode['id'])
        windows.setdefault(key, []).append((start, end, episode['id']))
    for group in windows.values():
        group.sort()
        if any(left[1] > right[0] for left, right in zip(group, group[1:])):
            raise ValueError('overlapping meter episodes in one bank and stream epoch')

    rows = []
    outside = []
    starts = {key: [w[0] for w in group] for key, group in windows.items()}
    for row in dataset['rows']:
        issued, target, label = map(clock, (row['origin'], row['target_end'], row['label_available_at']))
        if not issued < target <= label:
            raise ValueError('ordered forecast origin, endpoint and label clocks required')
        key = (row['physical_bank_epoch'], row['bms_epoch'])
        position = bisect_right(starts.get(key, ()), issued) - 1
        if position < 0 or target > windows[key][position][1]:
            outside.append(row['row_id'])
            continue
        start, end, episode_id = windows[key][position]
        rows.append(dict(row, episode_id=episode_id, forecast_origin=row['origin'],
                         forecast_target=row['target_end'], original_label_available_at=row['label_available_at'],
                         origin=start.isoformat(), target_end=end.isoformat(),
                         label_available_at=max(label, end).isoformat()))
    body = dict(schema='earthship-meter-episode-charge-dataset/v1', source_dataset_id=dataset['dataset_id'],
                episode_inventory_id=identity(episodes), classification=dataset['classification'],
                target=dataset['target'], outside_whole_episode=outside, rows=rows)
    return {**body, 'dataset_id': identity(body)}
