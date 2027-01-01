"""Evaluate a separate weather-only continuation of a confirmed hallway forecast.

Run offline over read-only original stores. No calls to providers, writes to
production, fitted parameters, extended native scores, or control authority.
"""
import argparse
from bisect import bisect_left
from pathlib import Path
import os

from hallway_curves import HOUR, STEP, NativeHallway, RULE, WeatherStep, hourly, predict
from hallway_issue_examples import issue_examples
from household.codec import canonical, identity
from household.state_fields import clock, DIGEST
from thermal_model.forecast_history import _window
from thermal_model.installed_shade_origin import _forecast_forcing
from weather_learning.solar_components import _geometry as check_coverage


def require(ok, message):
    if not ok:
        raise ValueError(message)


def continue_day(coefficients, initial, start, forcings, positions, *, guard):
    """One day from a predicted state. Only complete, bracketed input is supported."""
    require(type(forcings) is tuple and len(forcings) == 288, 'one complete continuation day required')
    require(check_coverage(positions, start, start + 24 * HOUR) is not None,
            'incomplete original calendar')
    times = [clock(p['at']) for p in positions]
    features = []
    steps = []
    for n, row in enumerate(forcings, 1):
        at = start + n * STEP
        require(type(row) is WeatherStep and row.at == at, 'thermal step differs')
        require(all(type(v) in (int, float) for v in (row.outdoor_f, row.radiation_wm2)),
                'incomplete continuation weather')
        i = bisect_left(times, at)
        require(i < len(times), 'unbracketed future time')
        angle = positions[i]['elevation_degrees']
        if times[i] != at:
            # Native issue instants need not coincide with the calendar grid.
            require(i > 0 and times[i] - times[i-1] == STEP, 'unbracketed future angle')
            left = positions[i-1]['elevation_degrees']
            angle = left + (angle-left) * ((at-times[i-1]) / STEP)
        steps.append((row.outdoor_f, row.radiation_wm2, angle > 0))
        if len(steps) == 12:
            guard()
            features.append(hourly(steps))
            steps.clear()
    return tuple(predict(coefficients, *initial, features)), identity(features)


def same_sky(original, *, origin, through, available, guard):
    """Extend the same validated weather receipt, never a later selection."""
    from weather_learning.config import Site
    from weather_learning.native_forecast import _decode, _snapshot, make_native_forecast
    guard()
    require(through in (48, 72) and original['horizon_hours'] == 24
            and clock(original['origin']) == origin, 'original day required')
    snapshot = _snapshot(_decode(original['source_original']))
    full = make_native_forecast(snapshot, origin=origin, available_by=clock(original['available_by']),
                                horizon_hours=through, site=Site(**original['site']))
    keys = ('origin', 'site', 'issued_at', 'captured_at', 'available_by', 'snapshot_sha256')
    require(all(full[k] == original[k] for k in keys)
            and original['rows'] == full['rows'][:len(_window(origin, 24)[1])], 'weather parent differs')
    guard()
    return _forecast_forcing(full, origin, available, {'weather_only': True})[288:]


def baseline(capture, bundle, confirmed_at, *, guard):
    from household.common_thermal_weather import conditioned_forcings
    from household.thermal_model import _geometry
    from household.thermal_weather_conditioning import apply_conditioning
    output = capture['output']
    issue, available = clock(capture['issued_at']), clock(capture['inputs_available_at'])
    require(output['model_rule'] == RULE and output['automatic_actuation'] is False
            and issue == clock(bundle['origin']) and bundle['scenario_id'] == 'baseline',
            'confirmed weather-only baseline required')
    inputs = capture['inputs']
    fit = capture['candidate']['fit']
    start = output['initial']
    rows = _forecast_forcing(inputs['forecast'], issue, available, output['origin_actions'])
    if 'weather_parent' in capture:
        rows = conditioned_forcings(rows, capture['weather_parent']['prefix'], issue=issue,
                                    initial_outdoor_f=start['outdoor_f'])
    elif capture.get('weather_conditioning') is not None:
        rows = apply_conditioning(rows, capture['weather_conditioning'], issue=issue, available=available,
                                  initial_outdoor_f=start['outdoor_f'])
    geo = _geometry(dict(geometry=capture['geometry'], geometry_series_sha256=output['geometry_series_sha256'],
                         issue=capture['issued_at'], forcings=[dict(at=x.at.isoformat()) for x in rows]))
    model = NativeHallway(tuple(fit['coefficients']), geo, geo.sha256)
    trajectory = output['trajectory']
    require([clock(x['at']) for x in trajectory] == [issue+n*HOUR for n in range(1, 25)],
            'published elapsed hours differ')
    issued = tuple((x['air_f'], x['mass_f']) for x in trajectory)
    proof = inputs['origin_temperatures']
    checked = issue_examples(model=model, origin=issue, confirmed_at=confirmed_at,
                             valid_until=clock(bundle['valid_until']), available_at=available, proof=proof,
                             sensor_epochs=fit['sensor_epochs'], initial=(start['air_f'], start['mass_f']),
                             forcing=tuple(rows), published=issued, targets={}, cutoff=confirmed_at, guard=guard)
    return model.coefficients, issued, checked['feature_id']


def extend(*, origin, weather, available, positions, coefficients, issued, guard):
    """The supported prefix is independent of subsequent-day availability."""
    # A production headroom check can also raise ValueError. Never turn a
    # rejected admission into an ordinary unsupported weather product.
    def check():
        try:
            guard()
        except ValueError as error:
            raise RuntimeError('continuation guard refused') from error

    estimates = {3: dict(status='issued', values=issued[2])}
    parent = issued[-1]
    if positions is None:
        return estimates | {h: dict(status='no_original_calendar') for h in (48, 72)}
    for horizon in (72, 48):
        try:
            rows = same_sky(weather, origin=origin, through=horizon, available=available, guard=check)
            break
        except ValueError:
            estimates[horizon] = dict(status='no_complete_original_weather')
    else:
        return estimates
    for h in range(48, horizon+1, 24):
        check()
        if parent is None:
            estimates[h] = dict(status='unsupported_previous_day')
            continue
        try:
            start = origin+(h-24)*HOUR
            left = (h-48)*12
            path, key = continue_day(coefficients, parent, start, rows[left:left+288],
                                     positions, guard=check)
        except ValueError:
            estimates[h] = dict(status='unsupported_inputs_or_response')
            parent = None
            continue
        estimates[h] = dict(status='experimental', values=path[-1], start=parent, path=path, inputs=key)
        parent = path[-1]
    return estimates


def original_positions(store, frozen, retention, site, *, guard):
    from household.weather_originals import read_weather_inputs, original_read_guard

    # The original reader identifies the file before and after every read.
    # A resource guard checks the operation as a whole and takes no arguments.
    with original_read_guard(lambda _path: guard()):
        weather = read_weather_inputs(store, retention)
    frozen.validate_weather(weather)
    require(weather.to_dict()['native_forecast']['site'] == site, 'different forecast sites')
    return frozen.positions(weather, extended=True)


def review(store, key, guard):
    from household.state_confirmation import read_confirmed_state
    from household.forecast_originals import read_original_with_inputs
    require(DIGEST.fullmatch(key), 'original state required')
    marker, state = read_confirmed_state(store, key, guard=guard)
    bundle = state['forecast']
    require(marker['issued'] and marker['root_readback_verified'] and marker['bundle_id'] == bundle['bundle_id']
            and not state['automatic_actuation'], 'confirmed issue required')
    prepared, frozen = read_original_with_inputs(store, bundle)
    capture = prepared['thermal']['capture']
    coeff, issued, features = baseline(capture, bundle, clock(marker['confirmed_at']), guard=guard)
    data = frozen.to_dict()
    calendar = data.get('extended_geometry')
    positions = None
    source = capture['inputs']['forecast']
    if calendar is not None:
        positions = original_positions(store, frozen, data['weather_retention'], source['site'], guard=guard)
    guard()
    results = extend(origin=clock(bundle['origin']), weather=source, available=clock(capture['inputs_available_at']),
                     positions=positions, coefficients=coeff, issued=issued, guard=guard)
    return dict(schema='earthship-hallway-continuation/v1', state=key, bundle=bundle['bundle_id'],
                issue=bundle['origin'], confirmed_at=marker['confirmed_at'], original_deadline=bundle['valid_until'],
                model=capture['output']['artifact_sha256'], native_features=features, native_end=issued[-1],
                geometry=None if positions is None else calendar['source']['source_id'],
                source=source['snapshot_sha256'], available_by=source['available_by'],
                extension_weather='original_unconditioned', continuation_from_hours=24,
                rows={str(k): r for k, r in results.items()}, promotion_allowed=False,
                automatic_actuation=False, training_allowed=False)


if __name__ == '__main__':
    from household_cycle_pressure import PublicationHeadroom
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('store', type=Path)
    parser.add_argument('state')
    args = parser.parse_args()
    require(os.statvfs(args.store).f_flag & os.ST_RDONLY, 'mount store read-only')
    result = review(args.store, args.state, PublicationHeadroom().check)
    raw = canonical(dict(result, review_id=identity(result)))
    require(len(raw) <= 16384, 'oversized extension report')
    print(raw.decode())
