from copy import deepcopy
from math import fsum

import pytest
from native_solar_fixtures import ARRAY, geometry
from test_household_glazing import load
from test_site_sunlight import inputs, check
from household.codec import canonical, identity
from household.solar_resource import SolarResource
from household.solar_selection import hourly_products, validated_rows, prepare
from household_pv_components import project_window_components


def fixture(*, elevation=30.):
    owner = SolarResource()
    cfg, inventory = load()
    args = inputs(hours=24)
    args['positions'] = geometry(count=330, elevation=elevation)
    cfg.update(confirmed_on='2020-01-01', effective_at='2020-01-02T00:00:00+00:00')
    projection = project_window_components(**args, array=ARRAY, solar=owner)
    energy = dict(issued_at=projection['origin'], native_forecast=args['forecast'],
                  component=dict(component_window=dict(raw_projection=projection)))
    return owner, energy, dict(config=cfg, inventory=inventory)


def test_site_served_by_reference_and_hourly_conservation():
    owner, energy, cfg = fixture()
    first = owner.counts()
    data = prepare(owner, energy, cfg, guard=check)
    count = owner.counts()
    assert len(canonical(data)) < 96*1024
    assert first['reconstructions'] == count['reconstructions'] == 25
    assert count['transpositions'] == 2*first['transpositions']
    rows = validated_rows(data, energy)
    by_target = {t: s for t, _, _, _, s in hourly_products(data, energy)}
    assert len(by_target) == 6 and all(len(r) == 24 for r in by_target.values())
    assert fsum(r['horizontal'] for r in rows) == pytest.approx(
        energy['component']['component_window']['raw_projection']['forecast_horizontal_irradiation_kwh_m2'])
    assert all(r['direct_seconds'] == 3600 for r in rows)
    assert owner.counts() == count
    cold, energy2, cfg2 = fixture()
    assert prepare(cold, energy2, cfg2, guard=check) == data
    with pytest.raises(ValueError, match='unique original'):
        prepare(SolarResource(), energy, cfg, guard=check)


@pytest.mark.parametrize('fault', ['resource', 'response', 'future', 'origin', 'short', 'other weather', 'dark', 'residual'])
def test_solar_selection_is_not_independently_renewable(fault):
    owner, energy, cfg = fixture()
    prior = deepcopy(energy)
    ref = prepare(owner, energy, cfg, guard=check)
    if fault == 'resource':
        ref['resource']['forecast_sha256'] = 'a'*64
    if fault == 'response':
        ref['response']['hours'][0]['totals']['unshaded_heat'] += 2
    if fault == 'future':
        ref['configuration']['config']['effective_at'] = '2032-04-01T00:00:00+00:00'
    if fault == 'origin':
        prior['issued_at'] = ref['resource']['end']
    if fault == 'short':
        ref['response']['hours'].pop()
    if fault == 'dark':
        ref['response']['hours'][0]['night_seconds'] = 3600
    if fault == 'residual':
        ref['response']['hours'][0]['unallocated_dark_j_m2'] = .1
    if fault == 'other weather':
        prior['native_forecast']['snapshot_sha256'] = '0'*64
    for obj, key in [(ref['resource'], 'solar_resource_id'), (ref['response'], 'response_id'), (ref, 'selection_id')]:
        obj.pop(key)
        obj[key] = identity(obj)
    with pytest.raises(ValueError):
        validated_rows(ref, prior)
    assert all(r['unshaded_heat'] > 0 for r in validated_rows(prepare(owner, energy, cfg, guard=check), energy))


def test_positive_radiation_in_darkness_is_audited_but_never_heats_or_delays_daylight():
    owner, energy, cfg = fixture(elevation=lambda i: -1. if 0 < i <= 72 else 30.)
    ref = prepare(owner, energy, cfg, guard=check)
    hours = ref['response']['hours']
    rows = validated_rows(ref, energy)
    night = [i for i, h in enumerate(hours) if h['night_seconds'] == 3600]
    assert 0 < len(night) < 24 and night[0] == 0
    for i in night:
        assert rows[i]['horizontal'] > 0
        assert hours[i]['unallocated_dark_j_m2'] == pytest.approx(3_600_000*rows[i]['horizontal'])
        assert hours[i]['coverage_seconds'] == 3600 and hours[i]['gaps'] == []
        assert rows[i]['array'] == rows[i]['glass_poa'] == rows[i]['unshaded_heat'] == 0
    assert any(0 < h['night_seconds'] < 3600 for h in hours)
    assert rows[-1]['unshaded_heat'] > 0
    assert all(len(values) == 24 for *_, values in hourly_products(ref, energy))
