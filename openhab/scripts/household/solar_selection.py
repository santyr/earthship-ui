"""One optional, read-only receiver selection for the common forecast.

The full exposure record lives in the existing preparation. Its inputs
already have immutable custody. Public products are small hourly totals.
No shade telemetry, PV gain or inferred house efficiency enters glass heat.
"""
from datetime import timedelta
from math import fsum, isclose, isfinite
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST
from .glazing import specification
from .solar_receivers import glazing_response

SCHEMA = 'earthship-solar-selection/v1'
MAX_BYTES = 96 * 1024
HOUR = timedelta(hours=1)
HEAT = ('glass_poa', 'incident_kwh', 'unshaded_heat', 'beam_kwh_th', 'sky_kwh_th',
        'ground_kwh_th', 'terrain_loss_kwh_m2', 'shade_low')
SERIES = (
    ('horizontal_irradiation', 'site', 'provider_horizontal', 'kWh_m2', 'horizontal'),
    ('array_irradiation', 'pv_array', 'array_plane', 'kWh_m2', 'array'),
    ('direct_sun_duration', 'site', 'visible_beam', 's', 'direct_seconds'),
    ('glass_irradiation', 'front_glazing', 'glass_plane', 'kWh_m2', 'glass_poa'),
    ('unshaded_heat', 'front_glazing', 'solar_heat_potential', 'kWh_th', 'unshaded_heat'),
    ('partial_heat_lower', 'front_glazing', 'estimated_opening_no_covered_gain', 'kWh_th', 'shade_low'),
)
RULE = 'site_resource_glazing_v1'


def _check(ok):
    if not ok:
        raise ValueError('original solar selection or product support differs')


def _pins(raw):
    return dict(origin=raw['origin'], end=raw['through'], forecast=raw['forecast_sha256'],
                geometry=raw['geometry_sha256'], terrain=raw['horizon_sha256'])


def _hourly(raw):
    """Split retained mean flux by elapsed time at each target boundary."""
    start = clock(raw['origin'])
    previous = start
    stop = start + 24 * HOUR
    rows = [[] for _ in range(24)]
    _check(len(raw['segments']) <= 576 and stop == clock(raw['through']))
    for part in raw['segments']:
        at, end = clock(part['start']), clock(part['end'])
        _check(previous == at and at < end <= min(at+HOUR, stop))
        while at < end:
            i = (at-start)//HOUR
            right = min(end, start+(i+1)*HOUR)
            elapsed = (right-at).total_seconds()
            rows[i].append((elapsed * part['raw_ghi_w_m2'], elapsed * part['poa_wm2'],
                            elapsed if part['dni_wm2'] > 0 else 0))
            at = right
        previous = end
    _check(previous == stop)
    return [dict(horizontal=fsum(h)/3_600_000, array=fsum(p)/3_600_000, direct_seconds=fsum(seconds))
            for h, p, seconds in (zip(*r, strict=True) for r in rows)]


def inputs(energy):
    component = energy['component']
    _check(component is not None)
    raw = component['component_window']['raw_projection']
    _check(raw['benchmark'] == 'native_with_total_only_fallback' and raw['horizon_sha256'] is not None
           and raw['forecast_sha256'] == energy['native_forecast']['forecast_sha256']
           and raw['origin'] == energy['issued_at'])
    return raw


def prepare(owner, energy, configuration, *, guard):
    """Read the existing site result. Never retry an absent PV acquisition."""
    guard()
    raw = inputs(energy)
    window = owner.selected(**_pins(raw), guard=guard)
    spec = specification(**configuration)
    receipt = glazing_response(owner, window, spec, guard=guard, reconstruction=False)
    data = dict(schema=SCHEMA, resource=window.reference(), response=receipt, configuration=configuration,
                projection_id=raw['projection_sha256'], physical_calibration_qualified=False,
                automatic_actuation=False)
    data['selection_id'] = identity(data)
    encoded = canonical(data)
    _check(len(encoded) <= MAX_BYTES)
    guard()
    return loads(encoded)


def _identified(obj, key):
    return obj[key] == identity({k:v for k, v in obj.items() if k != key})


def validated_rows(data, energy):
    """Check the original joins without invoking either physical model on reads."""
    _check(set(data) == {'schema', 'resource', 'response', 'configuration', 'projection_id',
                         'physical_calibration_qualified', 'automatic_actuation', 'selection_id'}
           and data['schema'] == SCHEMA and len(canonical(data)) <= MAX_BYTES
           and data['physical_calibration_qualified'] is False and data['automatic_actuation'] is False
           and _identified(data, 'selection_id'))
    raw = inputs(energy)
    start = clock(raw['origin'])
    resource, heat = data['resource'], data['response']
    glass = specification(**data['configuration'])
    _check(_identified(resource, 'solar_resource_id') and _identified(heat, 'response_id')
           and resource['schema'] == 'earthship-site-sunlight/v1'
           and resource['policy']['total_only'] is False and resource['automatic_actuation'] is False
           and resource['calibration_qualified'] is False
           and data['projection_id'] == raw['projection_sha256']
           and heat['schema'] == 'earthship-glass-potential/v1'
           and heat['solar_resource_id'] == resource['solar_resource_id']
           and heat['glazing_id'] == glass.configuration_id and clock(glass.effective_at) <= start
           and heat['automatic_actuation'] is False and heat['reconstruction'] is False
           and heat['shade_open_pct_assumption'] == glass.daylight_open_pct_estimate
           and heat['admitted_heat_kwh_th'] is None and heat['stored_heat_kwh_th'] is None)
    _check(resource['origin'] == resource['start'] == raw['origin'] and resource['end'] == raw['through']
           and resource['forecast_sha256'] == raw['forecast_sha256']
           and resource['geometry_sha256'] == raw['geometry_sha256']
           and resource['policy']['terrain'] == raw['horizon_sha256']
           and all(DIGEST.fullmatch(resource[k]) for k in ('forecast_sha256', 'geometry_sha256'))
           and resource['weather_selection'] == energy['native_forecast']['snapshot_sha256'])
    result = []
    for i, (original, hour) in enumerate(zip(_hourly(raw), heat['hours'], strict=True)):
        terms = hour['totals']
        _check(clock(hour['start']) == start + i*HOUR and clock(hour['end']) == start + (i+1)*HOUR
               and 0 <= hour['coverage_seconds'] <= 3600 and bool(hour['gaps']) == (terms is None))
        night, residual = hour['night_seconds'], hour['unallocated_dark_j_m2']
        _check(all(type(v) in (int, float) and isfinite(v) for v in (night, residual))
               and 0 <= night <= hour['coverage_seconds']
               and 0 <= residual <= min(2000*night, original['horizontal']*3_600_000 + 1e-6)
               and original['direct_seconds'] <= 3600-night+1e-6)
        if night == 3600:
            _check(terms is not None and all(value == 0 for value in terms.values())
                   and original['array'] == 0
                   and isclose(residual, original['horizontal']*3_600_000, abs_tol=1e-6))
        if terms is not None:
            _check(set(terms) == set(HEAT) and hour['coverage_seconds'] == 3600)
            for name in HEAT:
                _check(type(terms[name]) in (int, float) and isfinite(terms[name]) and terms[name] >= 0)
            _check(isclose(terms['unshaded_heat'], fsum(terms[k] for k in
                           ('beam_kwh_th', 'sky_kwh_th', 'ground_kwh_th')), abs_tol=1e-8)
                   and isclose(terms['glass_poa']*glass.area_m2, terms['incident_kwh'], abs_tol=1e-8)
                   and isclose(terms['unshaded_heat']*heat['shade_open_pct_assumption']/100, terms['shade_low'], abs_tol=1e-8)
                   and terms['unshaded_heat'] <= terms['incident_kwh']+1e-8)
        result.append(dict(start=hour['start'], end=hour['end'], **original, **(terms or {})))
    return result


def hourly_products(data, energy):
    hours = validated_rows(data, energy)
    for target, entity, scope, unit, name in SERIES:
        rows = []
        for hour in hours:
            if name not in hour:
                break
            rows.append(dict(start=hour['start'], end=hour['end'], value=hour[name]))
        if rows:
            yield (target, entity, scope, unit, rows)
