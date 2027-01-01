"""Fictional weather and building conditions, no calls to a live house."""
from datetime import timedelta
from types import SimpleNamespace

import pytest

from google_weather_fixtures import forecast
from hallway_curves import HOUR, STEP, INITIAL, predict
from household.state_fields import clock
from review_hallway_extension import extend, original_positions, same_sky
from test_native_hallway import AT
from weather_learning.config import Site
from weather_learning.native_forecast import _decode, _snapshot, make_native_forecast

ORIGIN = AT + timedelta(seconds=15)


def sample(n):
    raw = forecast(ORIGIN, n, radiation_wm2=200.)
    snapshot = _snapshot(_decode(raw['source_original']))
    weather = make_native_forecast(snapshot, origin=ORIGIN, available_by=clock(raw['available_by']),
                                   horizon_hours=24, site=Site(**raw['site']))
    positions = [dict(at=(AT+n*STEP).isoformat(), elevation_degrees=30., azimuth_degrees=123.)
                 for n in range(288, 866)]
    return dict(origin=ORIGIN, weather=weather, available=ORIGIN, positions=positions,
                coefficients=INITIAL, issued=((65., 67.),)*23+((72., 73.),), guard=lambda: None)


def test_one_original_all_the_way_through_hour_72():
    args = sample(72)
    out = extend(**args)
    first = predict(INITIAL, 72., 73., [(59., .2, 1.)]*24)
    second = predict(INITIAL, *first[-1], [(59., .2, 1.)]*24)
    assert out[3] == dict(status='issued', values=(65., 67.))
    assert out[48]['start'] == args['issued'][-1]
    assert out[72]['start'] == out[48]['values']
    for hour, expected in ((48, first), (72, second)):
        assert out[hour]['status'] == 'experimental'
        assert len(out[hour]['path']) == 24
        assert out[hour]['values'] == pytest.approx(expected[-1])
    early = extend(**dict(args, positions=args['positions'][:-1]))
    assert early[48] == out[48] and early[72]['status'] == 'unsupported_inputs_or_response'
    args['positions'].pop(22)
    broken = extend(**args)
    assert broken[48]['status'] == 'unsupported_inputs_or_response'
    assert broken[72] == dict(status='unsupported_previous_day')
    assert broken[3] == out[3]


def test_keep_partial_weather_support_without_extending_it():
    args = sample(48)
    out = extend(**args)
    assert out[48]['status'] == 'experimental'
    assert out[72] == dict(status='no_complete_original_weather')
    assert extend(**dict(args, positions=None))[48]['status'] == 'no_original_calendar'
    assert extend(**sample(24))[48]['status'] == 'no_complete_original_weather'


def test_different_weather_clock_or_parent_and_guard_abort():
    args = sample(72)
    def refuse():
        raise ValueError('headroom')
    with pytest.raises(RuntimeError, match='guard refused'):
        extend(**dict(args, guard=refuse))
    for field, damage in [('snapshot_sha256', 'f'*64), ('rows', []),
                          ('origin', (ORIGIN + HOUR).isoformat())]:
        changed = dict(args['weather'], **{field: damage})
        with pytest.raises(ValueError):
            same_sky(changed, origin=ORIGIN, through=48, available=ORIGIN, guard=lambda: None)


def test_check_each_calendar_read_and_propagate_resource_refusal(tmp_path, monkeypatch):
    from household import weather_originals

    # Cross the actual before/after file callbacks with a synthetic original.
    digest = 'd' * 64
    directory = tmp_path/'weather-blobs'
    directory.mkdir(mode=0o700)
    path = directory/(digest+'.json')
    path.write_bytes(b'{}')
    path.chmod(0o600)
    calls = []
    weather = SimpleNamespace(to_dict=lambda: {'native_forecast': {'site': 'fixture'}})

    def reopen(store, retention):
        assert weather_originals.read_weather_blob(store, retention, 16) == b'{}'
        return weather

    monkeypatch.setattr(weather_originals, 'read_weather_inputs', reopen)
    frozen = SimpleNamespace(validate_weather=lambda w: calls.append(w),
                             positions=lambda w, *, extended: (w, extended))

    def check():
        calls.append('checked')

    assert original_positions(tmp_path, frozen, digest, 'fixture', guard=check) == (weather, True)
    assert calls == ['checked', 'checked', weather]

    def refuse():
        raise RuntimeError('busy')

    with pytest.raises(RuntimeError, match='busy'):
        original_positions(tmp_path, frozen, digest, 'fixture', guard=refuse)
    assert calls == ['checked', 'checked', weather]
    assert weather_originals.read_weather_blob(tmp_path, digest, 16) == b'{}'
