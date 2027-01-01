"""A reader rollback must preserve both kinds of numerical original."""
import pytest

from household import preparation_contract as versions
from household.codec import identity
from household.forecast_originals import encode_original, read_preparation_original
from household.solar_selection import RULE
from household.state_archive_catalog import capture, revalidate
from household.state_confirmation import read_confirmed_state
from household.state_publication import read_current
from test_independent_extended_pv import case, future, retained_weather, selected, serving

# The indirect fixture is the actual common worker with synthetic admission.
__all__ = ['case', 'future', 'retained_weather', 'selected', 'serving']


@pytest.mark.parametrize('case', ['multiday_sunlight'], indirect=True)
def test_previous_shape_and_sunlight_can_share_original_input_custody(case):
    store = case['c'].store
    root = read_current(store)
    issued = root['forecast']
    current = issued['selection_id']
    before = (store / 'current.json').read_bytes()
    marker, confirmed = read_confirmed_state(store, root['state_id'], guard=lambda: None)
    assert marker['issued'] and confirmed == root
    assert case['value']['schema'] == versions.SUNLIGHT
    assert issued['component_status']['site_sunlight']['available']

    # Derive an unselected v4 fixture, retaining the very same file
    # references and times. Never alter or reissue the active original.
    older = {k: v for k, v in case['value'].items() if k not in ('sunlight', 'preparation_id')}
    older['schema'] = versions.FORCING
    older['preparation_id'] = identity(older)
    other, payload = encode_original(older, case['frozen'], store=store)
    assert other != current
    path = store / 'weather-blobs' / (other + '.json')
    with path.open('xb') as stream:
        stream.write(payload)
    path.chmod(0o600)

    mixed = capture(store)
    paths = {row['path']: row for row in mixed['objects']}
    for pin in (other, current):
        row = paths['weather-blobs/' + pin + '.json']
        assert 'weather-blobs/' + older['input_retention']['blob_sha256'] + '.json' in row['required_paths']
    previous, _, previous_bundle = read_preparation_original(store, other)
    active, _, active_bundle = read_preparation_original(store, current)
    assert previous == older and active == case['value']
    assert active_bundle == issued and previous_bundle['selection_id'] == other
    for field in ('input_snapshot_id', 'origin', 'available_at', 'valid_until', 'scenario_id'):
        assert previous_bundle[field] == active_bundle[field]
    assert previous_bundle['products'] == [p for p in issued['products'] if p['model_id'] != RULE]
    revalidate(mixed)

    # A missing sibling must invalidate the inventory and that read. The
    # selected publication still resolves to its literal confirmed bytes.
    detached = path.rename(store.parent / 'detached.fixture')
    try:
        with pytest.raises((FileNotFoundError, ValueError)):
            revalidate(mixed)
        with pytest.raises((FileNotFoundError, ValueError)):
            read_preparation_original(store, other)
        assert read_current(store) == root
    finally:
        detached.rename(path)
    assert read_confirmed_state(store, root['state_id'], guard=lambda: None) == (marker, root)
    assert path.read_bytes() == payload
    assert (store / 'current.json').read_bytes() == before
    revalidate(capture(store))
