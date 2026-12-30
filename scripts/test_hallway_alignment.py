"""Independently compare the frozen observation transforms with native rollout."""
from datetime import timedelta, timezone
from uuid import UUID

import pytest

from hallway_curves import INITIAL, HOUR, STEP, NativeHallway, predict, windows
from test_native_hallway import AT, geometry, inputs
from thermal_model.dataset import latent_mass_from_series
from thermal_model.temperature_history import STREAMS
from thermal_temperature_runtime import shadow_temperatures_v2

EPOCHS = {name: str(UUID(int=i)) for i, name in enumerate(STREAMS, 1)}


def proof(at=AT):
    captured = []

    def grid(stream, targets, assessed):
        assert assessed == at
        role, = [k for k, spec in STREAMS.items() if spec[0] == stream]
        return [(t, dict(receivedAt=t-timedelta(seconds=7), storedAt=t-timedelta(seconds=5),
                         validUntil=t+timedelta(seconds=113), streamEpoch=str(UUID(int=73)),
                         sensorEpoch=EPOCHS[role], receiptVersion=2,
                         temperatureF=67. + (i % 15) * .1, snapshotSha256='a'*64))
                for i, t in enumerate(targets)]

    shadow_temperatures_v2(at, grid, sensor_epochs=EPOCHS, origin_observer=captured.append)
    return captured[0]


@pytest.mark.parametrize('offset', [0, 15, 282])
def test_same_observer_as_native_receiver(offset):
    from hallway_alignment import observer
    at = AT+timedelta(seconds=offset)
    original = proof(at)
    mass = original['roles']['mass']['grid']
    series = [(t, r['temperatureF']) for t, r in mass[:-1]]
    last = mass[-1][1]
    if last['receivedAt'] > series[-1][0]:
        series.append((last['receivedAt'], last['temperatureF']))
    actual = observer(original, assessed_at=at, sensor_epochs=EPOCHS)
    assert actual == latent_mass_from_series(series)[1]
    assert actual != last['temperatureF']


@pytest.mark.parametrize('fault', ['future', 'wrong_epoch', 'stream', 'missing_grid', 'missing_current',
                                    'reordered', 'unavailable', 'identity', 'bad_shape'])
def test_no_substitute_wall_measurement_or_knowledge(fault):
    from hallway_alignment import observer
    original = proof()
    wall = original['roles']['mass']
    rows = wall['grid']
    if fault == 'future':
        rows[0][1]['storedAt'] = AT+HOUR
    if fault == 'wrong_epoch':
        rows[-1][1]['sensorEpoch'] = EPOCHS['air']
    if fault == 'stream':
        wall['identity']['stream'] = 'indoor'
    if fault == 'missing_grid':
        del rows[10]
    if fault == 'missing_current':
        rows[-1] = (AT, None)
    if fault == 'reordered':
        rows[2], rows[3] = rows[3], rows[2]
    if fault == 'unavailable':
        original['assessed_at'] = AT+STEP
    if fault == 'identity':
        wall['identity']['sensor_id'] += 1
    if fault == 'bad_shape':
        original['roles']['air']['grid'].append((AT+STEP, None))
    with pytest.raises(ValueError):
        observer(original, assessed_at=AT, sensor_epochs=EPOCHS)


def table(rows, geo):
    data = {AT: (70., 69., 1., 0., False)}
    for r in rows:
        data[r.at] = (71., 70., r.outdoor_f, r.radiation_wm2, geo.elevation_sin(r.at)>0)
    return data


@pytest.mark.parametrize('degrees', [30., 0., -1.])
def test_end_of_interval_alignment_matches_every_hour_of_native_trace(degrees):
    from hallway_alignment import end_windows
    rows = inputs()
    geo = geometry(rows, degrees=degrees)
    data = table(rows, geo)
    end = end_windows(data, guard=lambda: None)
    expected = NativeHallway(INITIAL, geo, geo.sha256).rollout(
        origin_at=AT, air_f=70., mass_f=69., forcings=rows)
    first = [(a, x, t) for at, a, x, t in end if at == AT]
    assert [len(x) for a, x, t in first] == [1,3,6,9,12,18,24]
    initial, features, target = first[-1]
    assert predict(INITIAL, *initial, features) == list(expected.states[11::12])
    assert initial == data[AT][:2] and target == data[AT+24*HOUR][:2]
    assert features[0] != windows(data)[0][2][0]
    if degrees <= 0:
        assert all(hour[1:] == (0., 0) for hour in features)


def test_keep_timing_changes_separate_from_missing_support_and_target_values():
    from hallway_alignment import end_windows
    rows = inputs()[:12]
    geo = geometry(rows)
    data = table(rows, geo)
    saved = dict(data)
    example, = end_windows(data, guard=lambda: None)
    assert data == saved
    data[AT+HOUR] = (72., 73., *data[AT+HOUR][2:])
    revised, = end_windows(data, guard=lambda: None)
    assert revised[:3] == example[:3] and revised[3] != example[3]
    del data[AT+STEP]
    assert end_windows(data, guard=lambda: None) == []


@pytest.mark.parametrize('change', ['offset', 'naive', 'unaligned', 'far', 'bad_step'])
def test_bounded_grid(change):
    from hallway_alignment import end_windows
    rows = inputs()[:12]
    data = table(rows, geometry(rows))
    if change == 'offset':
        data = {t.astimezone(timezone(timedelta(hours=2))): v for t, v in data.items()}
    elif change == 'naive':
        data = {t.replace(tzinfo=None): v for t, v in data.items()}
    elif change == 'unaligned':
        data[AT+timedelta(seconds=1)] = data[AT]
    elif change == 'far':
        data[AT+timedelta(days=71)] = data[AT]
    else:
        data[AT+STEP] = data[AT][:4]
    with pytest.raises(ValueError):
        end_windows(data, guard=lambda: None)


def test_guard_refusal_is_sticky():
    from hallway_alignment import end_windows
    def refuse():
        raise TimeoutError
    rows = inputs()
    with pytest.raises(TimeoutError):
        end_windows(table(rows, geometry(rows)), guard=refuse)


def test_original_wire_proof_and_native_gaps():
    from hallway_alignment import observer
    from household.codec import canonical, loads
    at = AT + timedelta(seconds=15)
    original = proof(at)
    rows = original['roles']['mass']['grid']
    for i in (74, 95, 96, 210):
        rows[i] = (rows[i][0], None)
    series = [(t, float('nan') if r is None else r['temperatureF']) for t, r in rows[:-1]]
    current = rows[-1][1]
    series.append((current['receivedAt'], current['temperatureF']))
    wire = loads(canonical(original))
    assert observer(wire, assessed_at=at, sensor_epochs=EPOCHS) == latent_mass_from_series(series)[1]
    wire['roles']['mass']['grid'][-1][1]['temperatureF'] = float('nan')
    with pytest.raises(ValueError):
        observer(wire, assessed_at=at, sensor_epochs=EPOCHS)


def test_next_hour_cannot_erase_targets_or_supply_leading_features():
    from hallway_alignment import end_windows
    data = table(inputs()[:48], geometry(inputs()[:48]))
    expected = end_windows(data, guard=lambda: None)
    data[AT+HOUR+STEP] = (None, None, None, None, False)
    reduced = end_windows(data, guard=lambda: None)
    assert reduced[0] == expected[0]
    assert (AT+HOUR, 1) not in [(t, len(w)) for t, _, w, _ in reduced]
    assert [r for r in reduced if r[0] >= AT + 2*HOUR] == [
        r for r in expected if r[0] >= AT + 2*HOUR]
    assert not [w for t, _, w, _ in reduced if t == AT and len(w) > 1]


def test_source_has_list_rows_and_nullable_temperature_labels():
    from hallway_alignment import end_windows
    rows = inputs()[:12]
    data = {t:list(v) for t, v in table(rows, geometry(rows)).items()}
    data[AT+STEP][:2] = [None, None]
    assert len(end_windows(data, guard=lambda: None)) == 1
    data[AT+HOUR][0] = None
    assert end_windows(data, guard=lambda: None) == []
