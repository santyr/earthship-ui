from copy import deepcopy
from datetime import timedelta, timezone
import pytest

from hallway_curves import HOUR
from household.codec import canonical, identity, loads
from score_hallway_extension import evaluate
from test_hallway_issue_examples import fixture


def example():
    d = fixture()
    t = d['origin']
    pair = {role: dict(v['grid'][-1][1]) for role, v in d['proof']['roles'].items() if role in ('air', 'mass')}
    common = dict(state='a'*64, bundle='b'*64, issue=t.isoformat(), confirmed_at=d['confirmed_at'].isoformat())
    original = dict(common, issued=[dict(air_f=x, mass_f=y) for x, y in d['published']],
                    published_points_matched=24, original_receipts=pair, epochs=d['sensor_epochs'])
    projected = dict(schema='earthship-hallway-continuation/v1', original_deadline=d['valid_until'].isoformat(),
                     automatic_actuation=False, promotion_allowed=False, training_allowed=False, **common,
                     rows={'3': dict(status='issued', values=d['published'][2]),
                           '48': dict(status='experimental', values=[75., 72.]),
                           '72': dict(status='no_complete_original_weather')})
    projected['review_id'] = identity(projected)
    return original, projected, t


def test_exclusions_and_reference_coverage_for_mature_additional_targets():
    original, projected, t = example()
    expected = deepcopy(projected)
    reads = set()

    def get(role, when, as_of):
        assert when < as_of
        assert (when < t) == (as_of == t)
        reads.add((role, when))
        if role == 'air' and when == t+3*HOUR:
            return None
        r = dict(original['original_receipts'][role], receivedAt=when-timedelta(seconds=5),
                 storedAt=when, validUntil=when+timedelta(seconds=90), temperatureF=70.)
        if role == 'mass' and when == t+48*HOUR:
            r['sensorEpoch'] = '00000000-0000-0000-0000-000000000000'
        return r

    def run(at):
        return evaluate(original, projected, assessed_at=at, read=get, guard=lambda: None)['observations']

    assert run(t+3*HOUR)['air']['3']['status'] == 'pending' and not reads
    rows = run(t+73*HOUR)
    assert rows['air']['3']['status'] == 'absent'
    assert rows['mass']['3']['measured'] == 70.
    assert rows['air']['48']['errors']['forecast'] == 5.
    assert rows['air']['48']['recent']['qualified_cycles'] == 7
    assert rows['mass']['48']['status'] == 'sensor_epoch_change'
    assert rows['mass']['72']['errors']['forecast'] is None
    assert rows['mass']['72']['recent']['status'] == 'beyond_policy'
    assert projected == expected
    projected['bundle'] = 'f'*64
    with pytest.raises(ValueError):
        run(t+73*HOUR)


def test_json_replay_preserves_the_seven_as_known_cycles_and_measurement_ids():
    original, projected, t = example()
    history = {}

    def capture(role, when, as_of):
        assert when < as_of
        local = when.astimezone(timezone(timedelta(hours=-7)))
        receipt = dict(original['original_receipts'][role], receivedAt=local-timedelta(seconds=3),
                       storedAt=local, validUntil=local+timedelta(seconds=90),
                       temperatureF=65.0 + local.hour / 4)
        history[role, when, as_of] = loads(canonical(receipt))
        return receipt

    def assess(reader):
        return evaluate(original, projected, assessed_at=t+73*HOUR, read=reader, guard=lambda: None)

    expected = assess(capture)
    before = deepcopy(history)
    replay = assess(lambda *key: history[key])
    assert canonical(replay) == canonical(expected)
    assert history == before
    for role in ('air', 'mass'):
        for lead in ('3', '48'):
            assert replay['observations'][role][lead]['recent']['qualified_cycles'] == 7

    damaged = next(value for (_, _, cutoff), value in history.items() if cutoff == t)
    damaged['storedAt'] = t.replace(tzinfo=None).isoformat()
    with pytest.raises(ValueError, match='aware'):
        assess(lambda *key: history[key])
