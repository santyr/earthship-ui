"""Native packet restore must check its own parent even after a prior success."""
from copy import deepcopy
from datetime import timedelta
from unittest.mock import Mock, patch

import pytest

import learning_fixtures as weather
from native_solar_fixtures import SITE, T, snapshot
from weather_learning import native_forecast as native
from weather_learning import weathernext_ee
from weather_learning.provider import load_production_forecast
from weather_learning.selected_publication import load_selected_publication_forecast
from weather_learning.contracts import canonical, identity
from weather_learning.native_solar_forecast import validate_component_forecast


@pytest.fixture(params=[native.make_native_forecast, native.make_native_component_forecast])
def maker(request):
    return request.param


def build(maker, source=None, origin_hours=2):
    return maker(snapshot() if source is None else source, origin=T+timedelta(hours=origin_hours),
                 available_by=T+timedelta(hours=1), horizon_hours=1, site=SITE)


def reidentify(packet):
    packet['forecast_sha256'] = identity({k:v for k,v in packet.items() if k != 'forecast_sha256'})
    return packet


def test_packet_verifies_one_reconstruction_and_returns_the_original(maker):
    packet = build(maker)
    expected = canonical(packet)
    with patch.object(native, 'parse_collection_response', wraps=native.parse_collection_response) as parse:
        parent = native.validated_native_source(packet)
        assert parse.call_count == len(parent['source_originals']) == 2
    assert parent['snapshot_sha256'] == packet['snapshot_sha256']
    assert identity({k:v for k,v in parent.items() if k != 'snapshot_sha256'}) == packet['snapshot_sha256']
    parent['points'].clear()
    assert native.validate_native_forecast(packet) is packet
    if packet['schema'].endswith('/v2'):
        assert validate_component_forecast(packet) is packet
    assert canonical(packet) == expected and native.validated_native_source(packet)['points']


def test_unchanged_source_still_has_two_clock_checks(maker):
    packet = build(maker, snapshot(hours=28), origin_hours=24)
    assert native.validate_native_forecast(packet) is packet
    # Acquisition is valid, yet by issue time this source has expired.
    later = deepcopy(packet)
    later['origin'] = (T + timedelta(hours=24, microseconds=1)).isoformat()
    with pytest.raises(ValueError, match='prospectively available'):
        native.validate_native_forecast(reidentify(later))
    with pytest.raises(ValueError, match='prospectively available'):
        build(maker, snapshot(hours=28), origin_hours=25)
    for t in [T+timedelta(minutes=20), T+timedelta(hours=24, seconds=1)]:
        other = deepcopy(packet)
        other['available_by'] = t.isoformat()
        with pytest.raises(ValueError):
            native.validate_native_forecast(reidentify(other))


@pytest.mark.parametrize('change', ['site', 'identity', 'clock', 'row', 'historical', 'column'])
def test_outer_identity_cannot_replace_original_validation(maker, change):
    packet = build(maker)
    native.validate_native_forecast(packet)
    if change == 'site':
        packet['site']['latitude'] += 0.25
    elif change == 'identity':
        packet['snapshot_sha256'] = '0'*64
    elif change == 'clock':
        packet['captured_at'] = packet['available_by']
    elif change == 'row':
        packet['rows'][0]['tempF'] += 1
        packet['rows_sha256'] = identity(packet['rows'])
    else:
        body = native._decode(packet['source_original'])
        if change == 'historical':
            body['historical'] = True
            packet['snapshot_sha256'] = identity(native._snapshot(body))
        else:
            body['source_originals'][0]['payload']['region'][0][-1] = 'unavailable'
        packet['source_original'] = native._encode(body)
    with pytest.raises(ValueError):
        native.validate_native_forecast(reidentify(packet))


def test_external_normalized_points_still_require_original_payload(maker):
    source = snapshot()
    source['points'][0]['value'] += 1
    if 'snapshot_sha256' in source:
        source['snapshot_sha256'] = identity({k:v for k,v in source.items() if k != 'snapshot_sha256'})
    with pytest.raises(ValueError):
        build(maker, source)



def selected_case(maker):
    original = weather.full_snapshot(hours=360)
    packet = maker(original, origin=weather.T+timedelta(hours=2), available_by=weather.T+timedelta(hours=1),
                   horizon_hours=24, site=weather.SITE)
    return packet, original | {'snapshot_sha256': identity(original)}


def test_identical_near_and_extended_sources_parse_each_collection_once(maker):
    packet, original = selected_case(maker)
    before = canonical(packet)
    archive = Mock()
    archive.eligible_snapshot.return_value = deepcopy(original)
    parse = native.parse_collection_response
    with patch.object(native, 'parse_collection_response', wraps=parse) as own, \
            patch.object(weathernext_ee, 'parse_collection_response', wraps=parse) as external:
        profile = load_selected_publication_forecast(archive, native_forecast=packet).to_dict()
    assert archive.eligible_snapshot.call_count == 1
    assert archive.eligible_snapshot.call_args.args[0] == weather.T+timedelta(hours=1)
    assert own.call_count == len(original['source_originals']) == 2 and external.call_count == 0
    assert profile['near_term']['status'] == profile['extended_status'] == 'AVAILABLE'
    assert profile['source'] == profile['near_term']['source']
    assert canonical(packet) == before
    assert [len(profile['near_term']['hours']), len(profile['hours'])] == [24,336]


def test_same_claimed_parent_with_changed_data_only_withholds_extended(maker):
    packet, original = selected_case(maker)
    archive = Mock()
    archive.eligible_snapshot.return_value = original
    profile = load_selected_publication_forecast(archive, native_forecast=packet).to_dict()
    original['points'][-1]['value'] += 0.125
    again = load_selected_publication_forecast(archive, native_forecast=packet).to_dict()
    assert again['near_term'] == profile['near_term']
    assert again['extended_status'] == 'UNAVAILABLE' and again['extended_reason'] == 'INVALID_SOURCE'
    assert again['source'] is None and not again['hours']


def test_standalone_archive_still_requires_its_own_original_digest():
    archive = Mock()
    archive.eligible_snapshot.return_value = weather.full_snapshot()
    args = dict(decision_at=weather.T+timedelta(hours=2), required_horizon=timedelta(hours=24), site=weather.SITE)
    assert load_production_forecast(archive, **args).to_dict()['reason'] == 'INVALID_SOURCE'
    original = archive.eligible_snapshot.return_value
    original['snapshot_sha256'] = identity(original)
    assert load_production_forecast(archive, **args).to_dict()['status'] == 'AVAILABLE'
    original['points'][-1]['value'] += 0.125
    assert load_production_forecast(archive, **args).to_dict()['reason'] == 'INVALID_SOURCE'
