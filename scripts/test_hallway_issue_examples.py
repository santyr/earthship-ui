"""No service, journal or database access."""
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta, timezone

import pytest

from hallway_alignment import observer
from hallway_curves import INITIAL, HOUR, STEP, NativeHallway, predict
from test_hallway_alignment import EPOCHS, proof
from test_native_hallway import AT, geometry, inputs


def fixture(seconds=15):
    t = AT + timedelta(seconds=seconds)
    raw = proof(t - timedelta(seconds=5))
    start = raw['roles']['air']['grid'][-1][1]['temperatureF']
    mass = observer(raw, assessed_at=raw['assessed_at'], sensor_epochs=EPOCHS)
    rows = tuple(replace(r, at=t + i*STEP) for i, r in enumerate(inputs(), 1))
    geo = geometry(rows)
    model = NativeHallway(INITIAL, geo, geo.sha256)
    path = model.rollout(origin_at=t, air_f=start, mass_f=mass, forcings=rows)
    targets = {}
    for lead in (1, 3, 6, 9, 12, 18, 24):
        end = t + lead*HOUR
        targets[end] = {
            role: dict(raw['roles'][role]['grid'][-1][1], receivedAt=end-timedelta(seconds=7),
                       storedAt=end, validUntil=end+timedelta(seconds=113), temperatureF=value)
            for role, value in [('air', 72.), ('mass', 70.)]}
    return dict(model=model, origin=t, confirmed_at=t+timedelta(minutes=2), available_at=t,
                valid_until=t+timedelta(minutes=15),
                proof=raw, sensor_epochs=EPOCHS.copy(), initial=(start, mass), forcing=rows,
                published=tuple(path.states[11::12]), targets=targets, cutoff=t+24*HOUR,
                guard=lambda: None)


def make(**data):
    from hallway_issue_examples import issue_examples
    return issue_examples(**data)


@pytest.mark.parametrize('seconds', [0, 15, 282])
def test_endpoints_unchanged_with_real_observer_and_measured_targets(seconds):
    data = fixture(seconds)
    saved = deepcopy(data['targets'])
    result = make(**data)
    assert result['excluded'] == ()
    assert [len(row[2]) for row in result['examples']] == [1, 3, 6, 9, 12, 18, 24]
    for origin, initial, x, measured in result['examples']:
        assert origin == data['origin']
        assert initial == data['initial']
        assert initial[1] != data['proof']['roles']['mass']['grid'][-1][1]['temperatureF']
        assert predict(INITIAL, *initial, x) == list(data['published'][:len(x)])
        assert measured == (72., 70.) and measured != data['published'][len(x)-1]
    assert data['targets'] == saved
    assert not result['automatic_actuation'] and not result['promotion_allowed']


def test_point_in_time_join_censors_missing_or_future_labels_without_contaminating_features():
    data = fixture()
    t = data['origin']
    data['targets'][t+3*HOUR]['mass'] = None
    data['cutoff'] = t + 9*HOUR
    baseline = make(**data)
    assert baseline['excluded'] == ((3, 'missing_mass'), (12, 'future'), (18, 'future'), (24, 'future'))
    assert [len(e[2]) for e in baseline['examples']] == [1, 6, 9]
    data['targets'][t+HOUR]['air']['temperatureF'] = 83.
    data['targets'][t+12*HOUR]['air'] = 'future labels are never read'
    again = make(**data)
    assert baseline['feature_id'] == again['feature_id']
    assert again['examples'][0][-1] == (83., 70.)
    assert baseline['examples'][1:] == again['examples'][1:]
    assert make(**dict(data, targets={}))['examples'] == ()


@pytest.mark.parametrize('fault', ['early_label', 'late_record', 'stale', 'sensor', 'stream',
                                    'wrong_origin', 'late', 'naive', 'later_proof', 'direct',
                                    'wrong_air', 'missing', 'gap', 'changed', 'boolean',
                                    'extra', 'relabel', 'unknown', 'invalid_clock'])
def test_reject_ambiguous_origins_and_labels(fault):
    d = fixture()
    t = d['origin']
    row = d['targets'][t+HOUR]['air']
    if fault == 'early_label':
        row['receivedAt'] = t
    if fault == 'late_record':
        row['storedAt'] += STEP
    if fault == 'stale':
        row['validUntil'] = t+HOUR
    if fault == 'sensor':
        row['sensorEpoch'] = EPOCHS['mass']
    if fault == 'stream':
        row['streamEpoch'] = EPOCHS['air']
    if fault == 'wrong_origin':
        d['confirmed_at'] = t-STEP
    if fault == 'late':
        d['available_at'] = t+STEP
    if fault == 'naive':
        d['cutoff'] = t.replace(tzinfo=None)
    if fault == 'later_proof':
        d['proof'] = proof(t+timedelta(seconds=1))
    if fault == 'direct':
        d['initial'] = (d['initial'][0], d['proof']['roles']['mass']['grid'][-1][1]['temperatureF'])
    if fault == 'wrong_air':
        d['initial'] = (73., d['initial'][1])
    if fault == 'missing':
        d['forcing'] = d['forcing'][:-1]
    if fault == 'gap':
        d['forcing'] = (d['forcing'][1], *d['forcing'][1:])
    if fault == 'changed':
        d['published'] = ((75., 71.), *d['published'][1:])
    if fault == 'boolean':
        row['temperatureF'] = False
    if fault == 'extra':
        d['targets'][t+2*HOUR] = d['targets'][t+HOUR]
    if fault == 'relabel':
        d['targets'][t+HOUR] = d['published'][0]
    if fault == 'unknown':
        d['targets'][t+HOUR]['other'] = None
    if fault == 'invalid_clock':
        d['cutoff'] = t+timedelta(seconds=1)
    with pytest.raises(ValueError):
        make(**d)


def test_utc_and_guard():
    d = fixture()
    result = make(**d)
    local = timezone(-timedelta(hours=7))
    assert make(**dict(d, origin=d['origin'].astimezone(local))) == result

    def stop():
        raise TimeoutError

    with pytest.raises(TimeoutError):
        make(**dict(d, guard=stop))


def test_confirmed_after_expiry_cannot_become_original_input():
    d = fixture()
    with pytest.raises(ValueError):
        make(**dict(d, valid_until=d['confirmed_at']))
