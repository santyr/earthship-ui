"""Synthetic gauge evidence only. No database connection or live receipt."""
from datetime import date, timedelta
import json
from types import SimpleNamespace

import pytest

from advisory_windows import trough_window
from review_overnight_storage import review_night

EPOCH = '6b9985da-9469-4d84-a174-a1a00ae97390'
NEW = '6b9985da-9469-4d84-a174-a1a00ae97391'


def evidence(at, value, epoch=EPOCH):
    ms = int(at.timestamp() * 1000)
    return at, json.dumps(dict(version=1, streamEpoch=epoch, recordedAt=ms, status='valid',
                               reason='ok', observedAt=ms, scaleObservedAt=ms, validUntil=ms + 120000, soc=value))


def case(day=date(2026, 12, 15)):
    zone = 'America/Denver'
    night = trough_window(day, zone)
    issue, peak = night.start - timedelta(hours=1), night.start + timedelta(minutes=65)
    rows = [evidence(night.start + timedelta(minutes=n), 82)
            for n in range(int((night.end - night.start).total_seconds() // 60))]
    data = dict(product_id='pct', origin=issue.isoformat(), temporal_kind='point', target='reported_soc',
                initial_value=82, scenario_id='baseline', unit='percent', quality='conditional',
                physical_scope='nominal_storage', available_at=(issue + timedelta(seconds=31)).isoformat(),
                valid_until=(issue + timedelta(minutes=15)).isoformat(), horizon_end=night.end.isoformat(),
                intervals=[dict(start=issue.isoformat(), end=peak.isoformat(), value=38.5),
                           dict(start=peak.isoformat(), end=night.end.isoformat(), value=92)])
    return dict(zone=zone, prediction_day=day, product=data, observations=rows,
                frozen=dict(product='pct', issue=issue.isoformat(), target=peak.isoformat(), predicted=38.5,
                            at=(issue + timedelta(seconds=60)).isoformat(), epoch=EPOCH),
                cohort=dict(physical_bank_epoch='bank', source_epoch=EPOCH),
                bank=SimpleNamespace(epoch_id='bank', start_local_date=day, end_local_date_exclusive=None),
                plan_limit=40, conserve_limit=30, assessed_at=night.end + timedelta(minutes=5))


@pytest.mark.parametrize('day,length', [(date(2026, 3, 7), 14), (date(2026, 10, 31), 16),
                                        (date(2026, 12, 15), 15)])
def test_clock_ties_and_observed_crossings(day, length):
    args = case(day)
    rows = args['observations']
    for n, soc in ((5, 40), (10, 30), (42, 29), (80, 29)):
        rows[n] = evidence(rows[n][0], soc)
    report = review_night(**args)
    assert report['measurement']['covered_seconds'] == length * 3600
    assert report['reason'] is None and report['difference_pp'] == -9.5
    assert report['observed_minus_predicted_first_seconds'] == -23 * 60
    observed = report['observation']
    assert observed['first_observed_at_or_below_plan'] == rows[5][0].isoformat()
    assert observed['first_observed_below_conserve'] == rows[42][0].isoformat()
    assert observed['minimum_segments'] == 2 and observed['last_minimum_end'] == rows[81][0].isoformat()
    assert observed['gaps'] == 0
    assert not report['training'] and not report['automatic_actuation']


def test_expiry_barriers_and_partial_support():
    args = case()
    rows = args['observations']
    rows[3] = (rows[3][0], 'bad entry')
    del rows[60:65]
    report = review_night(**args)
    assert report['observation']['gaps'] == 2 and report['observation']['gap_seconds'] == 300
    assert report['observation']['longest_gap_seconds'] == 240
    assert report['difference_pp'] == 43.5
    args['observations'] = rows[:4]
    missing = review_night(**args)
    assert missing['reason'] == 'insufficient_validated_coverage'
    assert missing['measurement']['observed_min_soc_pct'] == 82 and missing['difference_pp'] is None
    args['observations'] = []
    empty = review_night(**args)
    assert empty['measurement']['observed_min_soc_pct'] is None
    assert empty['observation']['gap_seconds'] == 54000 and empty['observation']['first_minimum'] is None


def test_ambiguous_or_changed_origin_does_not_score():
    args = case()
    rows = args['observations']
    rows[-1] = rows[-2]
    assert review_night(**args)['reason'] == 'ambiguous_evidence_sequence'
    rows[-1] = evidence(rows[-2][0] + timedelta(minutes=1), 0, NEW)
    report = review_night(**args)
    assert report['reason'] == 'source_epoch_changed' and report['difference_pp'] is None
    assert report['observation'] is None
    args['observations'] = rows * 12
    assert review_night(**args)['reason'] == 'observation_limit_exceeded'
    args['bank'].epoch_id = 'replacement'
    with pytest.raises(ValueError, match='physical bank'):
        review_night(**args)


def test_never_consume_an_immature_night_or_score_an_altered_minimum():
    args = case()
    args.update(observations=None, assessed_at=args['assessed_at'] - timedelta(microseconds=1))
    assert review_night(**args)['reason'] == 'not_mature'
    args['product']['intervals'][0]['value'] = 39
    with pytest.raises(ValueError, match='declared minimum'):
        review_night(**args)
    args = case()
    args['frozen']['at'] = args['product']['valid_until']
    with pytest.raises(ValueError, match='timely original'):
        review_night(**args)
    args = case()
    args['product']['intervals'][1]['start'] = args['product']['origin']
    with pytest.raises(ValueError, match='broken'):
        review_night(**args)
    args['product']['scenario_id'] = 'simulation'
    with pytest.raises(ValueError, match='baseline'):
        review_night(**args)
