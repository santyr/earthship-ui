"""Exercise the same queue keys and UTC target index as shared scoring."""
import sqlite3
from datetime import timedelta
from hashlib import sha256

import pytest
from household.codec import canonical, identity
from household.shared_weather_coverage import queued_coverage
from household.weather_score_targets import POLICY_ID, POLICY
from test_shared_production_reporting import shared, instant


@pytest.fixture
def case():
    db = sqlite3.connect(':memory:')
    db.executescript("""
        create table shared_weather_emissions(id text primary key,issue text);
        create table shared_weather_targets(id text primary key,emission text,row text,target text,kind text);
        create table shared_weather_scores(scope text,id text,body text,primary key(scope,id));
    """)
    receipt_store = {}
    scope = 'c'*64
    def add(day, *, scored=True, **changes):
        score = shared(day, **changes)
        issue, row = score['issue_sha256'], score['row_sha256']
        target = score['forecast']['target_end']
        kind = score['forecast']['kind']
        receipt = dict(schema='earthship-confirmed-shared-weather-emission/v2', issued=True,
                       production_issue_id=issue, confirmed_at=score['published_at'],
                       publication_target='household_shared_state', score_policy_id=POLICY_ID,
                       evaluation_population=POLICY['population'],
                       score_rows=[dict(kind=kind, at=target, row_sha256=row)])
        pin = identity(receipt)
        receipt_store[pin] = dict(receipt, emission_id=pin)
        key = identity(dict(issue=issue, row=row, policy=POLICY_ID))
        db.execute('insert into shared_weather_emissions values (?,?)', (pin, issue))
        db.execute('insert into shared_weather_targets values (?,?,?,?,?)', (key,pin,row,target,kind))
        score['emission_id'] = pin
        del score['score_sha256']
        score['score_sha256'] = identity(score)
        if scored:
            db.execute('insert into shared_weather_scores values (?,?,?)', (scope,key,canonical(score)))
        return score
    def run(cutoff, selected=scope):
        return queued_coverage(db, receipt_store.__getitem__, scope=selected,
                               first=shared(1)['published_at'], end=shared(12)['published_at'],
                               cutoff=cutoff.isoformat())
    yield db, add, run, receipt_store
    db.close()


def test_as_of_cutoff_excludes_later_scores_and_other_scopes(case):
    _, add, run, _ = case
    score = add(12)  # exclusive end
    assert run(instant(score['assessed_at']))['queued'] == 0
    later = instant(score['assessed_at'])
    first = add(1, assessed_at=later.isoformat())
    add(8, scored=False)
    assert run(later - timedelta(seconds=1))['counts'] == {
        'unscored_over_seven_days': 1, 'unscored_within_seven_days': 1}
    result = run(later)
    assert result['counts'] == {'matched': 1, 'unscored_within_seven_days': 1}
    assert result['score_digest'] == sha256(first['score_sha256'].encode()).hexdigest()
    assert run(later, 'd'*64)['counts']['unscored_over_seven_days'] == 1
    assert result['promotion_allowed'] is False


def test_maturity_and_fallback_are_separate(case):
    db, add, _, receipts = case
    row = add(1, local=None, production_prediction_sha256=None, model_sha256=None)
    at = instant(row['forecast']['target_end'])
    def counts(delta):
        return queued_coverage(db, receipts.__getitem__, scope='c'*64, first=row['published_at'],
                               end=at.isoformat(), cutoff=(at+timedelta(minutes=delta)).isoformat())['counts']
    assert counts(1) == {'immature': 1}
    assert counts(2) == {'unscored_within_seven_days': 1}
    assert counts(3) == {'raw_fallback': 1}


@pytest.mark.parametrize('change', ['receipt', 'queue', 'score'])
def test_binding_required(case, change):
    db, add, run, receipts = case
    one = add(1)
    two = add(2)
    if change == 'receipt':
        receipts[one['emission_id']]['issued'] = False
    elif change == 'queue':
        db.execute("update shared_weather_targets set kind='wind'")
    else:
        db.execute('update shared_weather_scores set body=?', (canonical(two),))
    with pytest.raises(ValueError):
        run(instant(shared(12)['assessed_at']))


def test_mismatched_measurement_is_never_matched(case):
    _, add, run, _ = case
    add(1, measurement_cohort_compatible=False, status='observation_cohort_mismatch')
    result = run(instant(shared(12)['assessed_at']))
    assert result['counts'] == {'cohort_mismatch': 1}
    assert result['unique_hours'] == {'temperature': {'incompatible_only': 1}}
