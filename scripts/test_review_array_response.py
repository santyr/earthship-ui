from types import SimpleNamespace
from datetime import timedelta
from copy import deepcopy
import pytest

from household.solar_planes import Incident
from household.solar_resource import SolarResource
from household_pv_components import array_projection
from household_pv_model import ASSUMPTIONS,electrical_response
from native_solar_fixtures import geometry
from review_array_response import COLUMNS,HOUR,STEP,energy,examine,powers
from test_site_sunlight import inputs,ARRAY,check
from test_component_pv_model import ORIGIN


def test_exact_overlap_including_shifted_capture():
    cut = ORIGIN+timedelta(seconds=15)
    rows = [(ORIGIN,cut,[400.]*len(COLUMNS),None),(cut,ORIGIN+2*STEP,[100.]*len(COLUMNS),'benchmark')]
    out = energy(rows,ORIGIN,ORIGIN+2*STEP,check)
    assert len(out)==2 and out[0][-1]==out[1][-1]==['benchmark']
    assert out[0][0]==pytest.approx(115.) and out[1][0]==100
    with pytest.raises(ValueError):
        energy(rows[1:],ORIGIN,ORIGIN+2*STEP,check)


def test_direct_shading_does_not_remove_indirect_light_or_change_wind():
    plane = Incident(.5,700.,150.,50.)
    sun = SimpleNamespace(horizon=10.,elevation=12.,temperature_f=41.,wind_mph=None)
    raw = electrical_response(ARRAY,ASSUMPTIONS,plane.total,41.,None)['potential_dc_w']
    results = powers(ARRAY,ASSUMPTIONS,sun,plane)
    assert results['wind_default']==pytest.approx(raw)
    assert 0<results['edge']<results['cover']<results['oblique']<raw
    sun.elevation = 45.
    assert powers(ARRAY,ASSUMPTIONS,sun,plane)['edge'] is None


def test_reuse_array_plane_and_keep_original_energy_even_with_fractional_origin():
    request = inputs(hours=24)
    request['positions'] = geometry(count=330)
    engine = SolarResource()
    window = engine.prepare(**request)
    raw = array_projection(engine,window,array=ARRAY,guard=check)
    current = deepcopy(raw)
    product = dict(temporal_kind='interval_total',unit='kWh',model_id='fixture')
    energy_at_array = [[x['end'],x['potential_pv_kwh']] for x in raw['steps']]
    captured = [[(ORIGIN+i*HOUR).isoformat(),.2] for i in range(1,25)]
    evidence = dict(native=dict(forecast_sha256=raw['forecast_sha256']), status='matched',
        products=dict(potential_pv=dict(product,values=energy_at_array),captured_pv=dict(product,values=captured)),
        calibration=dict(raw_potential_kwh=raw['potential_pv_kwh'],calibrated_potential_kwh=raw['potential_pv_kwh'],
                         calibration_mode='raw_component_fallback'))
    before = engine.counts()
    trial = examine(engine,window,raw,evidence,check)
    assert before == engine.counts() and current == raw
    assert trial['totals']['raw']==pytest.approx(raw['potential_pv_kwh'])
    assert trial['totals']['selected']==pytest.approx(raw['potential_pv_kwh'])
    assert trial['totals']['modeled_capture']==pytest.approx(4.8)
    assert len(trial['bins'])==84 and all(r[-2]==200 for r in trial['bins'])
    energy_at_array[0][0]=energy_at_array[1][0]
    with pytest.raises(ValueError,match='partition'):
        examine(engine,window,raw,evidence,check)
