"""Trace two different issue times on an elapsed-hour grid. Offline review only."""
from datetime import datetime, timedelta, timezone
from math import fsum, isfinite

HOUR = timedelta(hours=1)
STEP = timedelta(minutes=5)


def clock(at):
    dt = datetime.fromisoformat(at)
    if dt.utcoffset() is None:
        raise ValueError('absolute clock required')
    return dt.astimezone(timezone.utc)


def totals(origin, rows, *, kind):
    """Split original interval totals proportionally. Do not interpolate points."""
    if kind not in ('mean_w', 'kwh') or not 1 <= len(rows) <= 650:
        raise ValueError('one bounded day of interval data required')
    start = clock(origin)
    bins = [[] for _ in range(24)]
    at = start
    for end, value in rows:
        right = clock(end)
        if (not at < right <= min(at + HOUR, start + 24 * HOUR)
                or type(value) not in (int, float) or not isfinite(value) or value < 0):
            raise ValueError('ordered nonnegative intervals required')
        scale = HOUR * 1000 if kind == 'mean_w' else right - at
        while at < right:
            i = (at - start) // HOUR
            stop = min(right, start + (i + 1) * HOUR)
            bins[i].append(value * ((stop - at) / scale))
            at = stop
    if at != start + 24 * HOUR:
        raise ValueError('coverage ends before 24 elapsed hours')
    return list(map(fsum, bins))


def project(issue):
    """Only the selected issue and its original physical trace. No outcomes."""
    if issue['status'] != 'reproduced' or issue['published_points_matched'] != 24:
        raise ValueError('confirmed retained trajectory required')
    start = clock(issue['issue'])
    electrical = issue['solar_context']['electrical']
    table = []
    for i, row in enumerate(issue['issued'], 1):
        a = start + (i-1)*HOUR
        if clock(row['at']) != a + HOUR:
            raise ValueError('original hallway endpoint differs')
        table.append(dict(start=a.isoformat(), end=row['at'], air_f=row['air_f'], wall_f=row['mass_f']))
    if len(table) != 24:
        raise ValueError('incomplete hourly forecast')
    if electrical['status'] != 'matched':
        return table
    for key, product in electrical['products'].items():
        if key == 'reported_soc':
            if (product['unit'], product['temporal_kind']) != ('percent', 'point'):
                raise ValueError('SoC point required')
            points = {clock(t): v for t, v in product['values']}
            if len(points) != len(product['values']):
                raise ValueError('duplicate gauge endpoint')
            for entry in table:
                entry[key] = points.get(clock(entry['end']))
        else:
            if (product['unit'], product['temporal_kind']) != ('kWh', 'interval_total'):
                raise ValueError('native energy total required')
            values = totals(issue['issue'], product['values'], kind='kwh')
            for entry, value in zip(table, values, strict=True):
                entry[key] = value
    names = electrical['segment_fields']
    for key in ('raw_ghi_w_m2', 'poa_wm2', 'potential_dc_w'):
        rows = [(v[names.index('end')], v[names.index(key)]) for v in electrical['segments']]
        if any(amount is None for _, amount in rows):
            continue
        for entry, value in zip(table, totals(issue['issue'], rows, kind='mean_w'), strict=True):
            entry[key] = value
    return table


def observed_proxy(targets, start):
    """Five-minute midpoint quadrature of a lux proxy, never a measured GHI label."""
    if len(targets) != 288:
        raise ValueError('one day of receiver targets required')
    values = []
    for i, (at, r) in enumerate(targets):
        t = clock(at)
        if t != start + (i + .5)*STEP:
            raise ValueError('wrong proxy midpoint')
        if r is not None:
            amount = r['irradianceWm2']
            if (type(amount) not in (float, int) or not isfinite(amount) or not 0 <= amount <= 1200 or
                    not clock(r['storedAt']) <= t < clock(r['validUntil'])):
                raise ValueError('invalid proxy selection')
            values.append(amount)
        else:
            values.append(None)
    result = []
    for i in range(0, len(values), 12):
        measured = [v for v in values[i:i+12] if v is not None]
        result.append(dict(points=len(measured), known_kwh_m2=fsum(measured)/12000 if measured else None))
    return result


def align(issue, storage, outcomes, meters):
    """Never backfill an absent product or extrapolate beyond its own grid."""
    if (issue['day'] != storage['day'] or storage['day'] != outcomes['day'] or
            storage['selected'] is not False or storage['automatic_actuation'] is not False):
        raise ValueError('separate issue and unselected storage candidate required')
    origin = clock(issue['issue'])
    if (clock(storage['original']) != origin + 2*HOUR or len(storage['points']) != 72
            or len(meters) != 26 or clock(issue['confirmed_at']) >= origin + HOUR):
        raise ValueError('comparison support differs')
    forecast = project(issue)
    proxy = observed_proxy(outcomes['solar'], origin)
    rows = []
    for i, meter in enumerate(meters):
        start = origin + i*HOUR
        end = start + HOUR
        actual = {}
        for role in ('air', 'mass'):
            source = outcomes[role]
            if (source['bundle'], source['state']) != (issue['bundle'], issue['state']):
                raise ValueError('receiver origin differs')
            packet = source['grid'][end.isoformat()]
            epoch = issue['original_receipts'][role]
            if (packet is not None and all(packet[k] == epoch[k] for k in ('sensorEpoch', 'streamEpoch'))
                    and clock(packet['storedAt']) <= end < clock(packet['validUntil'])):
                actual[role] = packet['temperatureF']
        candidate = storage['points'][i-2] if i >= 2 else None
        if candidate is not None and clock(candidate['end']) != end:
            raise ValueError('candidate clock differs')
        if meter is not None and (clock(meter['start']) != start or clock(meter['end']) != end):
            raise ValueError('original meter boundary differs')
        rows.append(dict(end=end.isoformat(), start=start.isoformat(), observed=actual, meters=meter,
                         issue=forecast[i] if i < 24 else None, proxy=proxy[i] if i < 24 else None,
                         candidate=candidate))
    return rows


def attach_reconstruction(case, old, new):
    """Add receiver estimates only after proving the exact original PV path.

    Neither unmeasured admission nor a later scenario belongs in the
    forecast columns. Do not extend heat onto the second issue's grid.
    """
    refs = case['refs']
    if (not old['incumbent'] or new['incumbent'] is not False
            or any(o['measurement'] is not False or o['automatic_actuation'] is not False
                   for o in (old, new))
            or any(old[key] != new[key] for key in ('confirmation', 'preparation', 'forecast_inputs'))
            or any(refs[k] != o[k] for o in (old, new) for k in ('state', 'bundle'))
            or any(clock(o['issue']) != clock(refs['issue']) for o in (old, new))):
        raise ValueError('separate solar reconstruction must match both replay origins')
    for name in ('near', 'extended'):
        if (name in old) != (name in new):
            raise ValueError('different extension support')
        if name in old and any(v != new[name][k] for k, v in old[name].items()):
            raise ValueError('changed incumbent PV replay')
    glass = new['near']['glass']
    hours = glass['hours']
    if (len(hours) != 24 or glass['reconstruction'] is not True
            or glass['solar_resource_id'] != new['solar']['near']
            or glass['admitted_heat_kwh_th'] is not None
            or glass['stored_heat_kwh_th'] is not None):
        raise ValueError('24 hours of conditional glass potential required')
    rows = list(case['rows'])
    for i, (hour, row) in enumerate(zip(hours, rows[:24], strict=True)):
        start = clock(refs['issue']) + i*HOUR
        if (clock(hour['start']) != start or clock(hour['end']) != start + HOUR
                or any(clock(row[k]) != clock(hour[k]) for k in ('start', 'end'))
                or 'exposure' in row or row['issue'] is None):
            raise ValueError('mismatched solar hour')
        if bool(hour['gaps']) != (hour['totals'] is None) or not 0 <= hour['coverage_seconds'] <= 3600:
            raise ValueError('inconsistent support')
        if hour['totals'] is not None and hour['coverage_seconds'] != 3600:
            raise ValueError('partial hour cannot count as complete')
        rows[i] = dict(row, exposure=hour['totals'], coverage=hour['coverage_seconds'], gaps=hour['gaps'])
    trace = {k: v for k, v in glass.items() if k != 'hours'}
    trace.update(selection=new['solar'], counts=new['counts'], original_pv=new['near']['raw_id'])
    return dict(case, rows=rows, refs=dict(refs, reconstruction=trace))
