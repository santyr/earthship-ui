"""Offline fixtures for the effective HOME issuer and trigger inventory."""
import json
from pathlib import Path
import pytest
import check_household_authority as audit

REVISION = 'a' * 40
STORE = '/shared'


def selection():
    commands, units = {}, {}
    values = {'--shared-state-revision': REVISION, '--shared-state-store': STORE,
              '--shared-weather-store': STORE}
    for name, tokens in audit.selection.items():
        commands[name] = ' '.join(t + ' ' + values.get(t, '') for t in tokens)
        key = audit.trigger_for(name)
        parked = name in (audit.CAPTURE, audit.DELIVERY)
        units[name] = dict(Id=name, LoadState='loaded', Result='success', UnitFileState='static',
                           ActiveState='inactive', TriggeredBy='' if parked else key)
        units[key] = dict(Id=key, LoadState='loaded', Result='success', Triggers=name,
                          UnitFileState='disabled' if parked else 'enabled',
                          ActiveState='inactive' if parked else 'active')
    return commands, units


def test_inventory_and_selected_issuer():
    record = json.loads((Path(__file__).resolve().parents[1] /
                         'docs/operations/household-state-consumers-20261220.json').read_bytes())
    result = audit.verify_routes(*selection(), STORE, REVISION)
    assert result['forecast_issuer'] == record['forecast_issuer'] == audit.ISSUER
    assert set(result['parked'].values()) == {audit.CAPTURE, audit.DELIVERY}
    assert len(result['active']) == 9
    assert not record['automatic_actuation'] and not record['retirement_actions_performed']
    assert len({entry['surface'] for entry in record['entries']}) == 8
    for entry in record['entries']:
        assert all(entry[key] for key in ('consumers', 'writer', 'replacement', 'gate', 'rollback'))


@pytest.mark.parametrize('damage', ['extra', 'mixed', 'withdrawn', 'double', 'legacy',
                                    'different_store', 'different_revision', 'parked_active'])
def test_mixed_or_withdrawn_selection_rejected(damage):
    commands, units = selection()
    if damage == 'extra':
        commands['household-other.service'] = commands[audit.ISSUER]
    if damage == 'mixed':
        commands[audit.ISSUER] += ' --shared-observations'
    if damage == 'withdrawn':
        del commands[audit.ISSUER]
    if damage == 'double':
        commands[audit.ISSUER] += ' --publish'
    if damage == 'legacy':
        commands[audit.WEATHER] = 'weather_publish.py --publish'
    if damage == 'different_store':
        commands[audit.ISSUER] = commands[audit.ISSUER].replace(STORE, '/other')
    if damage == 'different_revision':
        commands[audit.ISSUER] = commands[audit.ISSUER].replace(REVISION, 'b'*40)
    if damage == 'parked_active':
        units[audit.trigger_for(audit.DELIVERY)]['ActiveState'] = 'active'
    with pytest.raises(ValueError):
        audit.verify_routes(commands, units, STORE, REVISION)
