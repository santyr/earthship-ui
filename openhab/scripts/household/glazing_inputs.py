"""Bind one explicitly requested glazing specification to the staged worker.

Pure heat and shade calculations stay independent of files and deployment.
Only the two known, uncommissioned declarations are eligible. Forecast
preparation retains their exact values even if a later release replaces them.
"""
from pathlib import Path
from .codec import canonical, loads
from .glazing import specification
from .state_fields import DIGEST


def read_assumptions():
    from household_snapshot import _read
    folder = Path(__file__).resolve().parents[2]
    data = dict(config=loads(_read(folder/'household-glazing.json', 16384)),
                inventory=loads(_read(folder/'shade-observation-inventory.json', 16384)))
    if len(canonical(data)) > 32768:
        raise ValueError('bounded glazing assumptions required')
    return data


def selected(expected):
    """A missing optional receiver must never cancel the required products."""
    if expected is None:
        return None, None
    if not isinstance(expected, str) or not DIGEST.fullmatch(expected):
        raise ValueError('explicit staged glazing identity required')
    try:
        data = read_assumptions()
        if specification(**data).configuration_id == expected:
            return data, dict(status='bound', configuration_id=expected)
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError, RecursionError):
        pass
    return None, dict(status='unavailable', reason='glazing_selection_unverified')
