from dataclasses import replace
from datetime import timedelta
from math import fsum

import pytest

from household.glazing import aperture_flux
from household.shade_weather import study_weather
from household.solar_resource import SolarResource
from household_pv_components import array_projection
from native_solar_fixtures import ARRAY, geometry
from review_shade_cases import glass_config
from review_shade_replay import dc_sensitivities, original_inputs
from test_site_sunlight import inputs, check


def test_partial_bins_retain_energy_and_repeated_consumers_do_no_new_sky_work():
    a = inputs(hours=24)
    a['positions'] = geometry(start=a['start']-timedelta(hours=2)+timedelta(seconds=15),
                              count=350, elevation=lambda i: 20.+i%12)
    owner = SolarResource()
    w = owner.prepare(**a)
    light = aperture_flux(owner, w, glass_config(), guard=check, reconstruction=True)
    pv = array_projection(owner, w, array=ARRAY, guard=check)
    counts = owner.counts()
    weather = study_weather(w, light, internal_kw=.15, guard=check)
    assert weather.resource_id == w.solar_resource_id
    assert len(w.intervals) > len(weather.periods) == 288
    for quantity in ('incident_w_m2','direct_w_th_m2','diffuse_w_th_m2','ground_w_th_m2'):
        source = fsum(getattr(p, quantity)*s.seconds for p, s in zip(light, w.intervals, strict=True))
        aligned = fsum(getattr(x.light, quantity)*300 for x in weather.periods)
        assert source == pytest.approx(aligned, abs=1e-6)
    outcomes = dc_sensitivities(pv, [.35]*24, charge=88., parent=w.solar_resource_id)
    assert owner.counts() == counts and counts['planes'] == 2 and counts['reconstructions'] == 25
    assert owner.prepare(**a) is w and counts == owner.counts()
    full = outcomes['nearly_full']['totals']
    empty = outcomes['depleted']['totals']
    extra = outcomes['nearly_full_plus_500wh']['totals']
    assert full['potential_kwh'] == empty['potential_kwh'] == extra['potential_kwh'] == pytest.approx(pv['potential_pv_kwh'], abs=1e-10)
    assert empty['controller_output_kwh'] > full['controller_output_kwh']
    assert full['controller_output_kwh'] < extra['controller_output_kwh']
    assert extra['ac_kwh'] == pytest.approx(full['ac_kwh']+.5)
    assert owner.counts() == counts and weather == study_weather(w, light, internal_kw=.15, guard=check)
    short = replace(w, intervals=w.intervals[:1]+w.intervals[2:])
    for output, projection in ((w, light[:-1]), (w, (None,)+light[1:]), (short,light[1:])):
        with pytest.raises(ValueError):
            study_weather(output, projection, internal_kw=.15, guard=check)


def test_verify_two_distinct_projection_ids_and_exact_shifted_load_and_temperature_inputs():
    origin = inputs(hours=24)['start']
    at = origin.isoformat()
    receipt = dict(temperatureF=68., storedAt=at, receivedAt=at, validUntil=(origin+timedelta(minutes=2)).isoformat())
    hours = [((origin+timedelta(hours=i)).isoformat(), .4) for i in range(1,25)]
    compact = dict(household_demand=dict(unit='kWh', temporal_kind='interval_total', values=[list(v) for v in hours]),
                   reported_soc=dict(unit='percent', temporal_kind='point', initial_value=90.))
    case = dict(state='a', bundle='b', issue=origin, selected_projection='selected',
        selected_raw=dict(forecast_sha256='forecast', projection_sha256='raw'),
        selected_products=dict(reported_soc=dict(initial_value=90.), household_demand=dict(
            physical_scope='inverter_ac_output', intervals=[dict(end=t, value=v) for t,v in hours])))
    power = dict(status='matched', projection=dict(projection_sha256='selected'),
                 native=dict(forecast_sha256='forecast'), products=compact)
    record = dict(issued=False, state='a', bundle='b', issue=at, status='reproduced',
                  published_points_matched=24, original_receipts=dict(air=receipt, mass=receipt),
                  initial=dict(air_f=68., mass_f=67.), solar_context=dict(electrical=power))
    initial, load, charge = original_inputs(record, case)
    assert initial.air == 20 and initial.mass != initial.air and load == [.4]*24 and charge == 90.
    for mismatch in (dict(case, selected_projection='raw'), dict(case, state='other')):
        with pytest.raises(ValueError):
            original_inputs(record, mismatch)
    with pytest.raises(ValueError):
        original_inputs(dict(record, initial=dict(air_f=66.)), case)
    compact['household_demand']['values'][0][1] = 0.
    with pytest.raises(ValueError):
        original_inputs(record, case)
