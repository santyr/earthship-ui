"""Byte identities for the original readers shared by the two scheduled scorers.

These pins belong to the scorer that interprets a *confirmed* forecast. The
forecast and its own historical numerical runtime stay in the original. No
source discovery, policy lookup or forecast re-evaluation occurs here.
"""
from hashlib import sha256
from pathlib import Path

# Keep the matching read contracts here when a validator moves out of a
# coordinator. In particular, state_publication is no longer the reader.
_READERS = (
    "outcome_runtime", "state_confirmation", "state_pointer", "state_storage",
    "state_contracts", "forecast_originals", "preparation_contract",
    "forecast_contracts", "forecast_views", "state_cycle", "source_handoff",
    "energy_configuration", "energy_source_snapshot", "independent_extended_pv",
    "thermal_inputs", "frozen_thermal", "weather_originals", "frozen_weather",
    "weather_selection", "solar_selection", "glazing", "codec", "state_fields",
)
_ROOT = Path(__file__).resolve().parents[1]


def reader_manifest(extra_files):
    """Hash current code on both seal and replay. Do not cache across checks."""
    names = tuple(f"household/{name}.py" for name in _READERS) + extra_files
    return {"openhab/scripts/" + name: sha256((_ROOT / name).read_bytes()).hexdigest()
            for name in names}
