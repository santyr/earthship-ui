"""Storage-accounting invariants and chronological charge diagnostic isolation."""
from datetime import datetime,timedelta,timezone
from copy import deepcopy
from unittest.mock import patch
import pytest
from household.codec import canonical
from household.charge_learning import phase_bracket,retained_charge_dataset,evaluate_phase_residual
from household.power_snapshot import charge_regime_context,charger_context_row
from household_pv_model import simulate_storage
from household_charge_accounting import reconcile_charge_episode


def steps(pv=2):
    return [dict(start='2026-10-01T00:00:00Z',end='2026-10-01T01:00:00Z',potential_pv_kwh=pv)]


def test_no_capacity_from_zero_soc_delta():
    terminal=reconcile_charge_episode(ordered_power_intervals=[dict(start=steps()[0]['start'],
        end=steps()[0]['end'],power_w=500)],charge_milestones=[],coverage_policy={})
    assert terminal['terminal_charge_kwh']==.5 and terminal['recoverable_storage_kwh'] is None
    out=simulate_storage(steps=steps(),initial_soc_pct=100,nominal_bank_kwh=20.48,load_ac_w=0)
    assert out['nominal_bank_kwh']==20.48 and out['trajectory'][0]['nominal_soc_pct']==100


def test_no_energy_above_supported_capacity():
    out=simulate_storage(steps=steps(20),initial_soc_pct=99,nominal_bank_kwh=20.48,load_ac_w=0)
    assert out['trajectory'][0]['nominal_energy_kwh']<=20.48
    assert out['modeled_unaccepted_pv_kwh']>19


def test_phase_not_repeated_for_entire_forecast():
    from test_household_charger_context import source
    at=datetime(2026,10,1,tzinfo=timezone.utc)
    row=charger_context_row(source(at=at,stamp=(at-timedelta(seconds=5)).isoformat()),as_of=at)
    context=charge_regime_context({'charger_phase':row},as_of=at,now=at)
    assert context['phase']=='float'
    assert context['scope']=='original_initial_context_not_future_stage_schedule'
    assert context['completion_eta_minutes'] is None
    later=charge_regime_context({'charger_phase':row},as_of=at,now=at+timedelta(hours=1))
    assert later['phase'] is None and later['valid_until']==context['valid_until']


def test_captured_not_potential_pv():
    out=simulate_storage(steps=steps(2),initial_soc_pct=100,nominal_bank_kwh=20.48,load_ac_w=0)
    assert out['potential_pv_kwh']==2 and out['modeled_captured_pv_kwh']==0


def test_losses_not_double_counted():
    out=simulate_storage(steps=steps(2),initial_soc_pct=0,nominal_bank_kwh=20.48,load_ac_w=0)
    assert out['trajectory'][0]['nominal_energy_kwh']==pytest.approx(2*.95)
    # AC is converted once to DC, then the battery discharge loss once.
    out=simulate_storage(steps=steps(0),initial_soc_pct=100,nominal_bank_kwh=20.48,load_ac_w=950)
    assert out['trajectory'][0]['nominal_energy_kwh']==pytest.approx(20.48-1/.95)


def test_missing_charge_model_keeps_conditional_baseline():
    context=charge_regime_context({},as_of=datetime(2026,10,1,tzinfo=timezone.utc),now=datetime(2026,10,1,tzinfo=timezone.utc))
    out=simulate_storage(steps=steps(),initial_soc_pct=50,nominal_bank_kwh=20.48,load_ac_w=200)
    assert out['trajectory'] and not out['physical_calibration_qualified']
    assert context['phase'] is None and context['completion']=='unknown'
    assert not context['acceptance_model_qualified']


def test_retrospective_phase_requires_bracket_and_never_extrapolates():
    at=datetime(2026,10,1,tzinfo=timezone.utc)
    rows=[(at,769.),(at+timedelta(hours=1),773.)]
    assert phase_bracket(rows,(at+timedelta(minutes=30)).isoformat())['phase']=='bulk'
    assert phase_bracket(rows,(at+timedelta(hours=2)).isoformat()) is None
    assert phase_bracket([(at,None),rows[1]],at.isoformat()) is None
    assert phase_bracket([(at,769.),(at+timedelta(days=2),773.)],at.isoformat()) is None
    assert phase_bracket(rows,at.isoformat())['classification']=='retrospective_event_bracket_not_as_served'
    with pytest.raises(ValueError):phase_bracket(list(reversed(rows)),at.isoformat())


def dataset():
    rows=[]
    for day in range(9):
        origin=datetime(2026,10,1,tzinfo=timezone.utc)+timedelta(days=day)
        for hour in range(4):
            t=origin+timedelta(hours=hour)
            rows.append(dict(row_id=f'{day}-{hour}',episode_id=str(day),origin=t.isoformat(),
                target_end=(t+timedelta(hours=1)).isoformat(),label_available_at=(t+timedelta(hours=2)).isoformat(),
                target=95-day,baseline=95,phase='absorption',initial_soc_pct=100,regime='absorption upper_soc',cohort_id='bank1'))
    return dict(dataset_id='d'*64,classification='retrospective_phase_association',rows=rows)


def test_training_phase_residual_cannot_see_held_out_labels():
    data=dataset();a=evaluate_phase_residual(data)
    bdata=deepcopy(data)
    test=a['cohorts'][0]['folds'][0]['test']
    for row in bdata['rows']:
        if row['episode_id'] in test:row['target']=0
    b=evaluate_phase_residual(bdata)
    assert a['cohorts'][0]['folds'][0]==b['cohorts'][0]['folds'][0]
    assert a['cohorts'][0]['comparisons']['all']['matched_count']>0
    assert not a['promotion_allowed'] and not a['selected_model_changed']
    assert a['completion_eta_minutes'] is None and not a['physical_calibration_qualified']


def test_unknown_or_unseen_phase_does_not_borrow_an_unrelated_correction():
    data=dataset()
    for row in data['rows']:
        if int(row['episode_id'])>=3:row['phase']='float'
    out=evaluate_phase_residual(data)
    first=out['cohorts'][0]['folds'][0]
    assert set(first['training_phase_residual_soc_pct'])=={'absorption'}
    assert out['cohorts'][0]['comparisons']['all']['coverage']<1
    for row in data['rows']:row['phase']=None
    assert evaluate_phase_residual(data)['cohorts'][0]['comparisons']['all']['matched_count']==0


def test_bank_epochs_never_share_fitted_charge_residuals():
    data=dataset();data['rows'][-1]['cohort_id']='bank2'
    out=evaluate_phase_residual(data)
    assert len(out['cohorts'])==2
    assert all(not c['comparisons']['all']['promotion_allowed'] for c in out['cohorts'])


def test_mismatched_original_score_cannot_supply_charge_target():
    ref=dict(issued_at='2026-10-01T00:00:00Z',sample_sha256='a'*64,score_file_sha256='b'*64,cohort_id='c'*64)
    index=canonical(dict(schema='earthship-calibrated-outcome-index/v1',origins={'one':ref}))
    sample=dict(origin=dict(issued_at=ref['issued_at'],cohort_id=ref['cohort_id']),score_receipt_sha256='d'*64)
    with patch('household.charge_learning.numeric_rows',return_value=[]), \
         patch('household.charge_learning._private_file',return_value=(index,)), \
         patch('household.charge_learning._read_sample',return_value=sample), \
         patch('household.charge_learning._read_score',return_value=dict(receipt_sha256='e'*64)):
        with pytest.raises(ValueError,match='custody'):
            retained_charge_dataset('/private',cutoff='2026-10-02T00:00:00Z',phase_sources=[{}],index_snapshot='/frozen')


def test_excessive_phase_inventory_is_rejected_before_reading_scores():
    with patch('household.charge_learning.numeric_rows',return_value=[None]*40001):
        with pytest.raises(ValueError,match='inventory'):
            retained_charge_dataset('/private',cutoff='2026-10-02T00:00:00Z',phase_sources=[{}],index_snapshot='/frozen')


def test_historical_bulk_not_relabelled():
    at = datetime(2026, 10, 1, tzinfo=timezone.utc)
    later = at + timedelta(hours=2)
    origin = (at + timedelta(minutes=30)).isoformat()
    rows = [(at, 769.), (later, 773.)]
    assert phase_bracket(rows, origin, through=(later-timedelta(microseconds=1)).isoformat()) is None
    supported = phase_bracket(rows, origin, through=later.isoformat())
    assert (supported['code'], supported['phase']) == (769, 'bulk')
    assert supported['classification'] == 'retrospective_event_bracket_not_as_served'


def test_training_fold_cannot_use_phase_bracket_closed_after_embargo():
    data = dataset()
    before = evaluate_phase_residual(data)
    first = before['cohorts'][0]['folds'][0]
    delayed_episode = first['train'][-1]
    for row in data['rows']:
        if row['episode_id'] == delayed_episode:
            row['phase_bracket'] = dict(right='2026-10-10T01:00:00Z')
    after = evaluate_phase_residual(data)
    assert all(delayed_episode not in fold['train'] for fold in after['cohorts'][0]['folds'])
    assert not after['promotion_allowed']


def test_meter_split_preserves_clocks_epochs_and_coverage():
    from household.charge_learning import meter_episode_dataset
    data = dataset()
    row = dict(data['rows'][0], physical_bank_epoch='bank', bms_epoch='stream')
    data.update(target='endpoint_soc', rows=[
        row, dict(row, row_id='wrong-bank', physical_bank_epoch='prior'),
        dict(row, row_id='wrong-stream', bms_epoch='other'),
        dict(row, row_id='crossing', target_end='2026-10-02T02:00:00Z', label_available_at='2026-10-02T03:00:00Z')])
    bound = dict(id='cycle', physical_bank_epoch='bank', bms_epoch='stream',
                 start='2026-09-30T23:00:00Z', end='2026-10-02T01:00:00Z')
    original = deepcopy(data)
    result = meter_episode_dataset(data, [bound])
    assert data == original and result['outside_whole_episode'] == ['wrong-bank','wrong-stream','crossing']
    selected, = result['rows']
    assert selected['episode_id'] == 'cycle'
    assert selected['forecast_origin'] == row['origin'] and selected['forecast_target'] == row['target_end']
    assert selected['original_label_available_at'] == row['label_available_at']
    assert selected['label_available_at'] == selected['target_end'] == '2026-10-02T01:00:00+00:00'
    with pytest.raises(ValueError, match='overlapping'):
        meter_episode_dataset(data, [bound, dict(bound, id='second')])
    with pytest.raises(ValueError, match='distinct'):
        meter_episode_dataset(data, [bound,bound])
    data['rows'][0] = dict(row, label_available_at=row['origin'])
    with pytest.raises(ValueError, match='ordered'):
        meter_episode_dataset(data, [bound])


def test_meter_episode_endpoints_and_delayed_labels_remain_distinct():
    from household.charge_learning import meter_episode_dataset
    data = dataset()
    row = dict(data['rows'][0], physical_bank_epoch='bank', bms_epoch='stream')
    end = row['target_end']
    later_row = dict(row, row_id='later', origin=end, target_end='2026-10-01T02:00:00Z',
                     label_available_at='2026-10-03T00:00:00Z')
    data.update(target='endpoint_soc', rows=[row, later_row])
    first = dict(id='first', start=row['origin'], end=end, physical_bank_epoch='bank', bms_epoch='stream')
    second = dict(first, id='second', start=end, end=later_row['target_end'])
    result = meter_episode_dataset(data, [second, first])
    a, b = result['rows']
    assert a['episode_id'] == 'first' and b['episode_id'] == 'second'
    assert b['label_available_at'] == '2026-10-03T00:00:00+00:00'
    report = evaluate_phase_residual(result)
    assert report['schema'] == 'earthship-household-charge-experiment/v2'
    assert not report['promotion_allowed'] and not report['cohorts'][0]['folds']


def test_episode_cli_binds_dataset_and_window_inputs(tmp_path):
    from hashlib import sha256
    from pathlib import Path
    import runpy
    from household.codec import identity
    evaluate = runpy.run_path(str(Path(__file__).resolve().parents[2] /
                                  'scripts/evaluate-household-charge-episodes.py'))['evaluate']
    source = dict(target='endpoint_soc', classification='as_known_reconstruction', rows=[])
    pin = identity(source)
    dataset_path, windows = tmp_path/'data.json', tmp_path/'windows.json'
    dataset_path.write_bytes(canonical(dict(source, dataset_id=pin)))
    windows.write_bytes(canonical(dict(bank='bank', episodes=[])))
    for path in (dataset_path, windows):
        path.chmod(0o600)
    window_pin = sha256(windows.read_bytes()).hexdigest()
    result = evaluate(dataset_path, pin, windows, window_pin)
    assert result['rows'] == 0 and not result['experiment']['cohorts']
    with pytest.raises(ValueError, match='dataset identity'):
        evaluate(dataset_path, '0'*64, windows, window_pin)
    windows.write_bytes(canonical(dict(bank='different', episodes=[])))
    with pytest.raises(ValueError, match='inventory differs'):
        evaluate(dataset_path, pin, windows, window_pin)


def test_phase_windows_partition_transitions_and_keep_unqualified_spans():
    from household.charge_learning import retrospective_phase_windows
    start = datetime(2026, 11, 14, tzinfo=timezone.utc)
    times = [start + timedelta(minutes=n) for n in range(6)]
    rows = list(zip(times[1:5], [769, 786, 770, 773]))
    def windows(through):
        return retrospective_phase_windows(rows, start=start.isoformat(),
            end=times[4].isoformat(), through=through.isoformat())
    result = windows(times[5])
    assert [(x['start'], x['end']) for x in result] == [
        (a.isoformat(), b.isoformat()) for a, b in zip(times[:4], times[1:5])]
    assert [x['bracket'] and x['bracket']['phase'] for x in result] == [None, 'bulk', None, 'absorption']
    assert result[-1]['bracket']['right'] == times[4].isoformat()
    with pytest.raises(ValueError, match='completed positive'):
        windows(times[3])
    # A later event may close the final partial span only if known by the assessment.
    ending = (times[3] + timedelta(seconds=10)).isoformat()
    for at, eligible in [(ending, False), (times[4].isoformat(), True)]:
        last = retrospective_phase_windows(rows, start=times[3].isoformat(), end=ending, through=at)[-1]
        assert bool(last['bracket']) is eligible


def test_recorded_float_censors_unknown_or_open_windows_and_dates_negatives():
    from household.charge_learning import recorded_float_outcome
    base = datetime(2026, 11, 13, tzinfo=timezone.utc)
    ticks = [base + timedelta(minutes=n) for n in range(6)]
    def label(codes, end=3, through=5):
        return recorded_float_outcome(list(zip(ticks, codes)), start=ticks[0].isoformat(),
                                     end=ticks[end].isoformat(), through=ticks[through].isoformat())
    assert label([769, 786, 773], through=2)['event_at'] == ticks[2].isoformat()
    assert label([769, 770, 773], end=2)['recorded'] is True
    assert label([769, 786, 770, 769, 773])['recorded'] is None
    assert label([769, 770], through=1)['recorded'] is None
    assert label([769, 769, 769, 769])['label_available_at'] == ticks[3].isoformat()
    assert label([773, 769, 769, 769])['recorded'] is False  # left endpoint is excluded
    rows = [(ticks[0], 769), (ticks[5], 770)]
    args = dict(start=ticks[0].isoformat(), end=ticks[3].isoformat())
    assert recorded_float_outcome(rows, **args, through=ticks[4].isoformat())['recorded'] is None
    assert recorded_float_outcome(rows, **args, through=ticks[5].isoformat())['label_available_at'] == ticks[5].isoformat()
