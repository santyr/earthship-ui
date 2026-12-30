"""Relate an issued PV trajectory to the original weather runs behind it.

Offline only. Supply an admitted read-only archive and its matching readers.
This comparison performs no provider requests, model inference or publication.
"""
from collections import defaultdict
from datetime import timedelta
from math import fsum, isclose, isfinite
from re import fullmatch
from zoneinfo import ZoneInfo

from household.state_fields import clock

HOUR = timedelta(hours=1)
NEAR = 'nearTerm'
LONG = 'extended'
# The native source allows 336 elapsed hours, with both bounding hour marks.
MAX_MARKS = 338
MAX_INTERVALS = 576


def _number(value):
    if type(value) not in (int, float) or value < 0 or not isfinite(value):
        raise ValueError('finite nonnegative measurement required')
    return value


def _index_run(origin, profile, displayed, guard):
    source = displayed['source']
    digest = profile['snapshot_sha256']
    issued, captured, available = (clock(profile[k]) for k in
                                    ('issued_at', 'captured_at', 'available_by'))
    if (clock(profile['origin']) != origin or not issued <= captured <= available <= origin
            or displayed['status'] != 'AVAILABLE' or not fullmatch('[0-9a-f]{64}', digest)
            or source['snapshot_sha256'] != digest
            or clock(source['initialized_at']) != issued
            or clock(source['ingestion_completed_at']) != captured):
        raise ValueError('weather run identity or issue clocks differ')
    if not 1 <= len(profile['rows']) <= MAX_MARKS:
        raise ValueError('bounded native forecast required')
    watts = {}
    for i, row in enumerate(profile['rows']):
        if i % 48 == 0:
            guard()
        end = clock(row['at'])
        sun = row['solar']
        value = _number(row['radiationWm2'])
        if (end in watts or end.minute or end.second or end.microsecond
                or clock(sun['end']) != end or clock(sun['start']) != end - HOUR
                or not isclose(_number(sun['total_j_m2']) / 3600, value,
                               rel_tol=1e-12, abs_tol=1e-8)):
            raise ValueError('unique native hour and corresponding mean required')
        watts[end] = value
    return watts, {k: profile[k] for k in ('snapshot_sha256', 'issued_at', 'captured_at', 'available_by')}


def _display(detail):
    rows = {}
    if len(detail['days']) > MAX_MARKS:
        raise ValueError('bounded weather days required')
    for day in detail['days']:
        if len(rows) + len(day['hours']) > MAX_MARKS:
            raise ValueError('bounded display fields required')
        for row in day['hours']:
            at = clock(row['at'])
            name = row.get('forecastProfile', LONG)
            value, cloud, lit = row.get('radiationWm2'), row.get('cloudPct'), row.get('isDay')
            if (at in rows or name not in (NEAR, LONG) or at.minute or at.second or at.microsecond
                    or (cloud is not None and _number(cloud) > 100)
                    or (lit is not None and type(lit) is not bool)):
                raise ValueError('unique weather field and valid cloud and day labels required')
            rows[at] = name, None if value is None else _number(value), cloud, lit
    return rows


def _hourly_energy(intervals, origin, guard):
    """Sum exact native interval totals on each side of the 24-hour boundary."""
    if not 1 <= len(intervals) <= MAX_INTERVALS:
        raise ValueError('bounded PV forecast required')
    cursor = origin
    handoff = origin + 24 * HOUR
    groups = defaultdict(lambda: defaultdict(list))
    for i, row in enumerate(intervals):
        if i % 48 == 0:
            guard()
        start, end = clock(row['start']), clock(row['end'])
        mark = start.replace(minute=0, second=0, microsecond=0) + HOUR
        if cursor != start or not start < end <= mark or start < handoff < end:
            raise ValueError('gap, overlap or unsplit energy interval')
        groups[mark][NEAR if start < handoff else LONG].append(_number(row['value']))
        cursor = end
    if cursor != mark or not handoff < cursor <= origin + 336 * HOUR:
        raise ValueError('extended forecast through a complete final hour required')
    return groups


def _daily(date, hours):
    clouds = [h['cloud_pct'] for h in hours if h['is_day'] and h['cloud_pct'] is not None]
    return dict(date=date, duration_hours=fsum(h['duration_hours'] for h in hours),
                potential_kwh=fsum(h['potential_kwh'] for h in hours),
                irradiation_kwh_m2=fsum(h['irradiation_wh_m2'] for h in hours) / 1000,
                daylight_cloud_count=len(clouds),
                mean_daylight_cloud_pct=fsum(clouds) / len(clouds) if clouds else None)


def reconcile_irradiance(*, origin, profiles, intervals, detail, guard=lambda: None):
    """Compare validated weather and energy records, preserving gaps in the display."""
    guard()
    try:
        zone = ZoneInfo(detail['timezone'])
        start = clock(origin)
        runs, clocks = {}, {}
        for name in (NEAR, LONG):
            runs[name], clocks[name] = _index_run(start, profiles[name], detail['profiles'][name], guard)
        display = _display(detail)
        energy = _hourly_energy(intervals, start, guard)
        split = start + 24 * HOUR
        hours, days = [], defaultdict(list)
        counts = dict(matched=0, different=0, missing=0)
        totals = {NEAR: [], LONG: []}
        for end, parts in energy.items():
            guard()
            left = max(start, end - HOUR)
            local_start, local_end = left.astimezone(zone), end.astimezone(zone)
            if local_start.utcoffset() % HOUR or local_end.utcoffset() % HOUR:
                raise ValueError('local day boundaries must align with the native hourly grid')
            # An hour can use two PV inputs and still have one displayed value.
            name, value, cloud, lit = display.get(end, (None,) * 4)
            source = None if name is None else runs[name][end]
            status = 'missing' if value is None else 'matched' if value == source else 'different'
            counts[status] += 1
            exposure = []
            for profile, steps in parts.items():
                duration = min(split, end) - left if profile == NEAR else end - max(split, left)
                exposure.append(runs[profile][end] * (duration / HOUR))
                totals[profile].extend(steps)
            hour = dict(start=local_start.isoformat(), end=local_end.isoformat(),
                        duration_hours=(end - left) / HOUR, profiles=list(parts),
                        irradiation_wh_m2=fsum(exposure),
                        potential_kwh=fsum(v for steps in parts.values() for v in steps),
                        display_profile=name, display_w_m2=value, source_w_m2=source,
                        comparison=status, cloud_pct=cloud, is_day=lit)
            hours.append(hour)
            days[local_start.date().isoformat()].append(hour)
        guard()
        return dict(origin=origin, timezone=detail['timezone'], profiles=clocks, hours=hours,
                    days=[_daily(day, rows) for day, rows in days.items()],
                    near_24_kwh=fsum(totals[NEAR]), extended_kwh=fsum(totals[LONG]), **counts)
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError('incomplete weather or energy comparison') from exc


def compare_issued_weather(store, state_id, *, guard):
    """Reopen one confirmed independent issue, retaining each source's own clock."""
    from household.forecast_originals import read_original_with_inputs
    from household.independent_extended_pv import context
    from household.state_confirmation import read_confirmed_state
    from household.weather_originals import read_weather_inputs
    from weather_learning.native_solar_forecast import validate_component_forecast

    guard()
    marker, state = read_confirmed_state(store, state_id, guard=guard)
    if not marker['issued'] or not marker['root_readback_verified'] or state['automatic_actuation']:
        raise ValueError('confirmed, read-only, issued forecast required')
    bundle = state['forecast']
    if bundle['bundle_id'] != marker['bundle_id']:
        raise ValueError('forecast receipt differs')
    original, frozen = read_original_with_inputs(store, bundle)
    guard()
    energy, extension = original['energy'], original.get('extended_pv')
    if not extension or not energy['component_status']['pv']['available']:
        raise ValueError('both PV originals required')
    projection = energy['component']['component_window']['projection']
    near = validate_component_forecast(energy['native_forecast'])
    if near['forecast_sha256'] != projection['forecast_sha256']:
        raise ValueError('near-term forcing differs')
    guard()
    weather = read_weather_inputs(store, frozen.to_dict()['weather_retention'])
    frozen.validate_weather(weather)
    guard()
    long = context(frozen, weather, assessed_at=extension['inputs']['assessed_at'])
    product, = (p for p in bundle['products'] if p['target'] == 'potential_pv')
    steps = projection['steps']
    intervals = product['intervals']
    view = bundle['weather']
    if (product['unit'] != 'kWh' or product['temporal_kind'] != 'interval_total'
            or product['input_snapshot_id'] != bundle['input_snapshot_id']
            or not view['origin'] == product['origin'] == bundle['origin']
            or not steps or clock(steps[-1]['end']) != long['start']
            or clock(intervals[-1]['end']) != long['end']
            or intervals[len(steps):] != extension['output']['intervals']
            or any((p['start'], p['end'], p['value']) != (s['start'], s['end'], s['potential_pv_kwh'])
                   for p, s in zip(intervals[:len(steps)], steps, strict=True))):
        raise ValueError('issued product differs from original PV trajectory')
    result = reconcile_irradiance(origin=bundle['origin'], profiles={NEAR: near, LONG: long['forecast']},
                                  intervals=intervals, detail=view['detail'], guard=guard)
    return dict(schema='earthship-issued-solar-weather-review/v1', state_id=state_id,
                bundle_id=bundle['bundle_id'], producer_revision=state['producer_revision'],
                confirmed_at=marker['confirmed_at'], weather_id=view['weather_id'],
                potential_product_id=product['product_id'], automatic_actuation=False, **result)
