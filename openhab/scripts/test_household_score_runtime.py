"""Reader identity is distinct from the numerical runtime of an issued forecast."""
from hashlib import sha256
from pathlib import Path

import pytest


@pytest.mark.parametrize('domain', ['energy', 'thermal'])
def test_confirmation_and_input_changes_are_visible_to_both_scorers(domain, monkeypatch):
    from household import shared_energy_outcomes, shared_thermal_outcomes

    owner = shared_energy_outcomes if domain == 'energy' else shared_thermal_outcomes
    base = Path(owner.__file__).resolve().parent
    files = ('state_pointer', 'preparation_contract', 'frozen_thermal', 'frozen_weather',
             'weather_selection', 'solar_selection', 'glazing', 'state_cycle')
    before = owner.runtime_manifest()
    assert 1 <= len(before) <= 128
    changed = {base / (name + '.py') for name in files}
    pins = {'openhab/scripts/household/' + path.name: sha256(path.read_bytes()).hexdigest()
            for path in changed}
    assert pins.items() <= before.items()
    read_bytes = Path.read_bytes

    def modified(path):
        original = read_bytes(path)
        return original + b'\n# different reader' if path in changed else original

    with monkeypatch.context() as patch:
        patch.setattr(Path, 'read_bytes', modified)
        after = owner.runtime_manifest()
        assert before.keys() == after.keys()
        assert {k for k in before if after[k] != before[k]} == set(pins)
    assert owner.runtime_manifest() == before
