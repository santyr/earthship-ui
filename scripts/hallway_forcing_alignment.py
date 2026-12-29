"""Offline timing sensitivity of measured hallway forcing, never a forecast."""
from datetime import timedelta
from statistics import mean

from hallway_curves import STEP, HOUR, hourly, predict
from native_hallway_training import MAX_SPAN


def compare(table, coefficients, *, start, end):
    """Compare complete hours on an already verified UTC native history grid.

    Both variants start from the same measured room and wall values. Only
    the forcing timestamps move. This uses later observations deliberately
    and cannot establish predictive skill or supply operational features.
    """
    if (not timedelta() < end - start <= MAX_SPAN
            or any(t.utcoffset() != timedelta() or t.minute or t.second or t.microsecond
                   for t in (start, end))):
        raise ValueError('bounded complete UTC hours required')
    rows = []
    at = start
    while at < end:
        points = [table.get(at + i * STEP) for i in range(13)]
        row = dict(origin=at.isoformat(), end=(at + HOUR).isoformat())
        if any(p is None or None in p[2:] for p in points):
            row['excluded'] = 'incomplete_forcing'
        elif None in points[0][:2] or None in points[-1][:2]:
            row['excluded'] = 'missing_temperature_endpoint'
        else:
            air, wall = points[0][:2]
            target = points[-1][0]
            for name, window in (('start', points[:-1]), ('end', points[1:])):
                forcing = hourly([p[2:] for p in window])
                estimate, = predict(coefficients, air, wall, [forcing])
                row[name] = dict(outdoor_f=forcing[0], solar_kw_m2=forcing[1],
                                 lit_fraction=forcing[2], air_error_f=estimate[0] - target)
        rows.append(row)
        at += HOUR
    paired = [r for r in rows if 'excluded' not in r]
    result = dict(schema='hallway-forcing-alignment/v1', classification='retrospective_physical_analysis',
                  automatic_actuation=False, promotion_allowed=False, hours=rows, matched=len(paired))
    result['mae_f'] = {key: mean(abs(r[key]['air_error_f']) for r in paired) if paired else None
                       for key in ('start', 'end')}
    return result
