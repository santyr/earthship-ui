"""Plan story J. The journal describes a report, the inverter measures a load."""
from copy import deepcopy
from datetime import timedelta
import json

import pytest

from household.codec import canonical, identity
from household.load_conditioned_outcomes import diagnose_load_error
from household.multiday_outcomes import outcome_runtime_manifest
from household.state_history import HistoryStore
from household_ac_load_window import build_hour_source
from test_household_multiday_outcomes import ORIGIN, ac_raw, observed, score, setup
from test_household_operator_feedback import report, retain, undo


def final_hour(args, watts, *, count=120):
    observed(args, 6, soc=69.)
    target = ORIGIN + timedelta(hours=6)
    start = target - timedelta(hours=1)
    rows = []
    for i in range(count):
        at = start + timedelta(seconds=30*i)
        packet = json.loads(ac_raw(at, i+1))
        packet['fields']['inverter.ac_output_w']['watts'] = watts
        rows.append((at, json.dumps(packet)))
    args['hour_sources']['6'] = build_hour_source(
        rows=rows, start=start, end=target, requested_at=target+timedelta(minutes=5),
        received_at=target+timedelta(minutes=5, seconds=1), item_id=613)


def diagnose(args, sealed):
    return diagnose_load_error(sealed, runtime_manifest=outcome_runtime_manifest(),
        **{k: args[k] for k in ('candidate', 'state', 'load_source', 'forecast_runtime_id')})


def test_advice_response_keeps_issued_error_and_separate_load_diagnostic(tmp_path,record_property):
    args = setup(hours=6)
    candidate = deepcopy(args['candidate'])
    advice = dict(candidate_id=candidate['candidate_id'], action='defer_discretionary_use',
                  issued_at=(ORIGIN+timedelta(hours=4)).isoformat())
    entry = report(at=(ORIGIN+timedelta(hours=5)).isoformat(),
                   recommendation_id=identity(advice))
    captured = (ORIGIN+timedelta(hours=5, minutes=1)).isoformat()
    store = HistoryStore(tmp_path)
    retain(store, entry, captured)
    assert not store.read_as_known(keys=['human_advice'], as_of=entry['at'], known_at=entry['at'])
    final_hour(args, 100)
    sealed = score(args)
    before = deepcopy(sealed)
    at = args['assessed_at'].isoformat()
    event, = store.read_as_known(keys=['human_advice'], as_of=at, known_at=at)
    assert event['recommendation_id'] == identity(advice)
    assert event['event_kind'] == 'operator_reported' and event['confirmed_value'] is None
    result = diagnose(args, sealed)
    row = result['by_horizon']['6']
    assert row['original'] == before['output']['by_horizon']['6']
    assert row['original']['load']['prediction_kwh'] == pytest.approx(.4)
    error = row['original']['soc']['errors_pct']['multiday_nominal']
    conditioned = row['observed_final_hour_ac']
    assert conditioned['predicted_minus_observed_load_kwh'] == pytest.approx(.3)
    assert error < 0 and conditioned['error_pct'] > error
    assert conditioned['error_pct'] == pytest.approx(conditioned['nominal_soc_pct'] - 69.)
    assert result['score_id'] == sealed['score_id']
    assert not any(result[k] for k in ('causal_benefit_qualified', 'physical_calibration_qualified',
                                      'promotion_allowed', 'automatic_actuation'))
    later = (args['assessed_at'] + timedelta(minutes=1)).isoformat()
    retain(store, undo(at=later, recommendation_id=identity(advice)), later,
           dict(record=entry, captured_at=captured))
    old, correction = store.read_as_known(keys=['human_advice'], as_of=later, known_at=later)
    assert old == event and correction['supersedes_event_id'] == event['event_id']
    assert diagnose(args, sealed) == result
    assert sealed == before and args['candidate'] == candidate
    record_property('story_J',canonical(dict(issue=candidate,proposal=advice,entry=event,correction=correction,
                    original=before['output']['by_horizon']['6'],diagnostic=row,score_id=result['score_id'],
                    causal_effect=result['causal_benefit_qualified'])).decode())


def test_equal_load_reproduces_original_and_partial_hour_is_not_extrapolated():
    args = setup(hours=6)
    final_hour(args, 400)
    sealed = score(args)
    rows = diagnose(args, sealed)['by_horizon']
    assert rows['1']['observed_final_hour_ac'] is None
    assert rows['6']['observed_final_hour_ac']['error_pct'] == pytest.approx(
        rows['6']['original']['soc']['errors_pct']['multiday_nominal'])
    final_hour(args, 100, count=119)
    partial = diagnose(args, score(args))['by_horizon']['6']
    assert partial['original']['load']['status'] == 'scored'
    adjusted = partial['observed_final_hour_ac']
    assert adjusted['baseline_seconds'] == 30
    assert adjusted['baseline_kwh'] == pytest.approx(.4 / 120)
    assert adjusted['diagnostic_ac_kwh'] == pytest.approx((119 * .1 + .4) / 120)
    final_hour(args, 100, count=1)
    sparse = diagnose(args, score(args))['by_horizon']['6']
    assert sparse['original']['load']['status'] == 'insufficient_coverage'
    assert sparse['observed_final_hour_ac'] is None


def test_resealed_score_cannot_change_original_error():
    args = setup(hours=6)
    final_hour(args, 100)
    sealed = score(args)
    sealed['output']['by_horizon']['6']['soc']['errors_pct']['multiday_nominal'] = 0.
    sealed['score_id'] = identity({k:v for k,v in sealed.items() if k != 'score_id'})
    with pytest.raises(ValueError, match='original multiday outcome differs'):
        diagnose(args, sealed)


def test_late_first_hour_only_evaluates_as_retrospective():
    args = setup(hours=1)
    observed(args, 1)
    prospective = diagnose(args, score(args))
    first = prospective['by_horizon']['1']
    assert first['original']['load']['status'] == 'availability_excluded'
    assert first['observed_final_hour_ac'] is None
    args['availability']['population'] = 'retrospective_original_inputs'
    retrospective = diagnose(args, score(args))
    assert retrospective['population'] == 'retrospective_original_inputs'
    assert retrospective['score_id'] != prospective['score_id']
    first = retrospective['by_horizon']['1']
    assert first['observed_final_hour_ac']['predicted_minus_observed_load_kwh'] == pytest.approx(-.6)
    assert first['observed_final_hour_ac']['error_pct'] < first['original']['soc']['errors_pct']['multiday_nominal']


def test_retained_dispatch_binds_exact_forecast_receipt(tmp_path):
    from pathlib import Path
    from household.load_conditioned_outcomes import diagnose_retained_load_error
    from household.multiday_outcome_dispatch import seal_retained_outcomes
    from test_household_multiday_outcome_dispatch import case

    args = case(tmp_path)
    report = seal_retained_outcomes(**args)
    marker = json.loads(Path(args['marker_path']).read_bytes())
    receipt = json.loads(Path(marker['receipt_path']).read_bytes())
    result = diagnose_retained_load_error(report, receipt=receipt, scratch=args['scratch'])
    assert result['score_id'] == report['score']['score_id']
    assert result['by_horizon']['6']['observed_final_hour_ac'] is not None
    receipt['candidate']['load']['trajectory'][5]['mean_ac_w'] = 200.
    with pytest.raises(ValueError, match='retained forecast receipt differs'):
        diagnose_retained_load_error(report, receipt=receipt, scratch=args['scratch'])
    assert not list(args['scratch'].iterdir())
