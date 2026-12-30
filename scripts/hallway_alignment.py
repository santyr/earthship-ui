"""Offline hallway parity checks on previously validated receiver and weather records.

No production imports this module. Measured future forcings describe physical
response after the fact. They are never available as weather forecasts at issue.
"""
from datetime import datetime, timedelta

from hallway_curves import STEP, windows
from household.codec import canonical
from native_hallway_training import MAX_SPAN
from thermal_model.dataset import latent_mass_from_series
from thermal_model.graduation_policy import _utc
from thermal_model.temperature_history import STREAMS
from thermal_temperature_runtime import shadow_temperatures_v2


def observer(proof, *, assessed_at, sensor_epochs):
    """Reopen the complete native history of one origin, without a database read."""
    at = _utc(assessed_at)
    names = {stream: role for role, (stream, _, _) in STREAMS.items()}

    def grid(stream, targets, observed):
        rows = proof['roles'][names[stream]]['grid']
        if type(rows) is not list or len(rows) != len(targets) or observed != at:
            raise ValueError('complete receiver grid required')
        return rows

    # Use the live validator for every role, including missing historical rows,
    # epoch bindings and the separate, possibly off-grid current receipt.
    saved = []
    try:
        if _utc(proof['assessed_at']) != at:
            raise ValueError('wrong origin clock')
        chosen = shadow_temperatures_v2(at, grid, sensor_epochs=sensor_epochs,
                                        origin_observer=saved.append)
        if canonical({**proof, 'assessed_at': at}) != canonical(saved[0]):
            raise ValueError('original role or sensor identity differs')
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError('invalid origin evidence') from exc

    mass = chosen['mass']
    history = list(mass['history'])
    current = mass['current']
    if not history or current['at'] > history[-1][0]:
        history.append((current['at'], current['value']))
    latent = latent_mass_from_series(history)
    return current['value'] if latent is None else latent[1]


def end_windows(table, *, guard):
    """Pair complete (t, t+h] weather with untouched origins and measured targets.

    Only move weather features. Never replace an hourly target with an estimated
    starting state. Supply a grid from native_hallway_training.collect or an
    equivalent replay. No fit, parameter selection or action input occurs here.
    """
    guard()
    if type(table) is not dict or len(table) > MAX_SPAN // STEP + 1:
        raise ValueError('bounded native table required')
    aligned = {}
    for t, row in table.items():
        if (not isinstance(t, datetime) or t.utcoffset() != timedelta()
                or t.minute % 5 or t.second or t.microsecond
                or type(row) not in (tuple, list) or len(row) != 5):
            raise ValueError('five-minute UTC grid required')
        if not t.minute:
            # Leave every endpoint available as a target even if the next
            # hour is incomplete. An endpoint alone cannot define a window.
            aligned[t] = tuple(row)
    if table and max(table) - min(table) > MAX_SPAN:
        raise ValueError('bounded native interval required')
    for t in tuple(aligned):
        guard()
        steps = [table.get(t + n * STEP) for n in range(1, 13)]
        if any(row is None or None in row[2:] for row in steps):
            continue
        for i, row in enumerate(steps):
            key = t + i * STEP
            aligned[key] = (*table[key][:2], *row[2:])
    guard()
    result = windows(aligned)
    guard()
    return result
