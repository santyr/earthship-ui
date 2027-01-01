"""Both original readers must score a single confirmed thermal, PV and sunlight issue.

Use the common worker and genuine kernels. Only the historical input clocks,
sensor observations and model admission fixtures are synthetic.
"""
import pytest

from household.codec import canonical, loads
from household.forecast_originals import read_original
from household.preparation_contract import SUNLIGHT
from household.shared_energy_origin import read_shared_energy_origin
from household.shared_energy_outcomes import replay_shared_outcomes, seal_shared_outcomes
from household.shared_thermal_outcomes import replay_shared_thermal_outcome, seal_shared_thermal_outcome
from household.state_confirmation import read_confirmed_state
from household.state_fields import clock
from household.state_publication import read_current
from household.state_views import openhab_projection
from household.weather_originals import retained_input_reads
from test_household_shared_energy_outcomes import observations
from test_household_thermal_preparation import numeric_calls, originals
from test_independent_extended_pv import case, future, retained_weather, selected, serving

__all__ = ['case', 'future', 'originals', 'retained_weather', 'selected', 'serving']


@pytest.fixture(autouse=True)
def colocated_sources(tmp_path, originals, monkeypatch):
    """Give the two accepted fixture families the same sensor before either fit."""
    import learning_fixtures as learning
    import test_independent_extended_pv as pv
    import test_independent_weather_custody as weather
    import test_native_serving_forecast as thermal_fixture
    import test_production_selection as selection
    from household import frozen_thermal
    from test_installed_shade_inputs import EPOCHS

    outdoor = EPOCHS['outdoor']
    receipt = learning.receipt
    for module in (learning, selection, weather):
        monkeypatch.setattr(module, 'EPOCH', outdoor)
    monkeypatch.setattr(learning, 'receipt', lambda target, celsius=12, epoch=outdoor:
                        receipt(target, celsius, epoch))
    # File metadata in the test's temporary store lives on the machine clock.
    signature = frozen_thermal.source_signature
    monkeypatch.setattr(frozen_thermal, 'source_signature', lambda p: signature(p)[:3] + [0, 0])
    intake = pv.intake

    def combined(path, patch, *, native: dict, **sources):
        root = tmp_path / 'native-origin'
        root.mkdir(mode=0o700)
        origin = clock(native['origin'])
        patch.setattr(thermal_fixture, 'ISSUE', origin)
        _, _, _, model, inputs, kwargs, _ = thermal_fixture.context(root, originals, patch)
        inputs['forecast'] = native
        evidence = loads(model._selection._encoded)
        owner = {k: evidence[k] for k in ('stage', 'deployment_sha256')}
        context = intake(path, patch, native=native, producer=owner, **sources)
        context.now[0] = origin
        context.args.update(thermal_sources=dict(model=model, inputs=inputs,
                            geometry=kwargs['geometry'], inputs_available_by=origin,
                            source_profile='compressed-v2', monitoring_report=None,
                            weather_conditioning=None))
        return context

    monkeypatch.setattr(pv, 'intake', combined)


@pytest.mark.parametrize('case', ['multiday_sunlight'], indirect=True)
def test_both_scorers_read_one_confirmed_sunlight_issue(case, tmp_path, record_property):
    import test_native_thermal_score_sources as temperatures

    store = case['c'].store
    state = read_current(store)
    state_id = state['state_id']
    marker, retained = read_confirmed_state(store, state_id, guard=lambda: None)
    assert retained == state and marker['issued']
    bundle = state['forecast']
    saved = read_original(store, bundle)
    assert saved == case['value'] and saved['schema'] == SUNLIGHT
    assert saved['thermal_status']['available'] and saved['weather_status']['available']
    products = {row['target']: row for row in bundle['products']}
    assert {'potential_pv', 'household_demand', 'captured_pv', 'reported_soc', 'air_temperature',
            'mass_temperature', 'horizontal_irradiation', 'glass_irradiation', 'array_irradiation',
            'unshaded_heat', 'partial_heat_lower'} <= products.keys()
    shared = saved['sunlight']['resource']['solar_resource_id']
    assert all(products[k]['feature_set_id'] == shared
               for k in ('horizontal_irradiation', 'glass_irradiation', 'array_irradiation', 'unshaded_heat'))
    counts = case['owner'].solar.counts()
    assert counts['planes'] == 2
    projection = openhab_projection(state, now=marker['confirmed_at'], version=2)
    assert projection['state_id'] == state_id
    assert len(canonical(state)) <= 512 * 1024

    # Reuse the issued capture for the test query builder. It must not create
    # a second thermal forecast for a different origin.
    root = tmp_path / 'queries'
    root.mkdir(mode=0o700)
    capture = saved['thermal']['capture']
    assert capture['issued_at'] == bundle['origin']
    args = temperatures.temperature_queries(
        root, issue=clock(capture['issued_at']), epoch=capture['candidate']['fit']['sensor_epochs']['air'])
    ref = dict(store=store, guard=lambda: None)
    # One confirmed origin, one bounded read scope. Each access still
    # verifies the bytes and timestamps of the retained source.
    with retained_input_reads(), numeric_calls() as calls:
        origin = read_shared_energy_origin(state_id=state_id, **ref)
        assert origin['origin']['issued_at'] == bundle['origin']
        electrical = seal_shared_outcomes(state_id=state_id, **ref, **observations(origin))
        thermal = seal_shared_thermal_outcome(state_id=state_id, **ref, **args)
        assert replay_shared_outcomes(electrical, **ref) == electrical
        assert replay_shared_thermal_outcome(thermal, **ref) == thermal
        assert calls['numeric'] == 0
    first = electrical['output']['by_horizon']['1']
    assert first['soc']['status'] == first['load']['status'] == 'scored'
    assert thermal['output']['actual_air_f'] == 75
    assert not thermal['output']['automatic_actuation'] and not electrical['output']['automatic_actuation']
    assert case['owner'].solar.counts() == counts
    assert read_confirmed_state(store, state_id, guard=lambda: None) == (marker, retained)
    assert read_current(store) == state
    record_property('closed_paths', dict(targets=sorted(products), counts=counts,
                    state_bytes=len(canonical(state)), projection_bytes=len(canonical(projection)),
                    thermal_score_bytes=len(canonical(thermal)), energy_score_bytes=len(canonical(electrical))))
