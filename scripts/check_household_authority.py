"""Read-only HOME command inventory. Complements, never replaces, paired selection and CAS."""
import re
import subprocess

ISSUER = 'household-calibrated-energy.service'
CAPTURE = 'household-observation-capture.service'
DELIVERY = 'household-observation-delivery.service'
WEATHER = 'weathernext-publish.service'
CYCLE = 'thermal-provisional-forecast.service'
COMMON = 'component_household_worker.py --publish --shared-state-store --shared-state-revision --shared-openhab-projection --shared-baseline-advice '
selection = {
    ISSUER: (COMMON + '--shared-common-prepare --shared-dispatch-common-prepare --shared-weather-config --shared-extended-pv --source-handoff-store').split(),
    CAPTURE: (COMMON + '--shared-observations --shared-observation-capture').split(),
    DELIVERY: (COMMON + '--shared-observations --shared-dispatch-observations').split(),
    CYCLE: 'household_cycle.py --stage --shared-common-capture-config --shared-common-capture-sha256'.split(),
    WEATHER: 'weather_publish.py --publish --shared-compatibility-reader-archive --shared-compatibility-reader-sha256'.split(),
    'daily-pv-potential.service': 'daily_pv_worker.py --component-publish --geometry-owner'.split(),
    'energy-ui-publish.service': ['--shared-forecasts'],
    'daily-pv-score.service': 'daily_pv_monitor.py --shared-state-store --shared-score-from'.split(),
    'household-calibrated-score.service': 'household_calibrated_score.py --shared-state-store'.split(),
    'thermal-provisional-score.service': 'household_forecast_score.py --shared-state-store'.split(),
    'weathernext-evaluate.service': 'weather_forecast_monitor.py --shared-weather-store'.split(),
}
# No argument values are emitted. A new role or conflicting mode needs review.
MODES = set('''--shared-observations --shared-dispatch-observations --shared-observation-capture
--shared-common-prepare --shared-dispatch-common-prepare --shared-common-capture
--shared-compatibility-offer --shared-compatibility-reader-archive --shared-state-store
--shared-openhab-projection --publish --component-publish'''.split())
WORKERS = {word for words in selection.values() for word in words if word.endswith('.py')}


def verify(commands):
    if not selection.keys() <= commands.keys():
        raise ValueError('incomplete HOME service inventory')
    for name, command in commands.items():
        words = re.findall(r'(?:^|[\s/])([\w-]+\.py|--[\w-]+)(?=[\s;=]|$)', command)
        required = selection.get(name, [])
        if any(words.count(word) != 1 for word in required):
            raise ValueError('missing or repeated selected command token: ' + name)
        if (set(words) - set(required)) & WORKERS:
            raise ValueError('unexpected worker: ' + name)
        if (required or '--shared-state-store' in words) and (set(words) - set(required)) & MODES:
            raise ValueError('conflicting publication mode: ' + name)
    return ISSUER


def installed():
    def query(*args):
        return subprocess.check_output(['systemctl', '--user', '--no-pager', *args], text=True, timeout=8)
    units = query('list-unit-files', '--no-legend', 'household-*.service', 'thermal-*.service',
                  'weathernext-*.service', 'daily-pv*.service', 'energy-ui*.service')
    names = [row.split()[0] for row in units.splitlines() if row.strip()]
    commands = {name: query('show', name, '-p', 'ExecStart', '--value')
                for name in names if not name.endswith('@.service')}
    return {'forecast_issuer': verify(commands), 'concrete_units': len(commands),
            'scope': 'named HOME service families, effective ExecStart only'}


def trigger_for(service):
    return service.removesuffix('.service') + ('.path' if service in (ISSUER, DELIVERY) else '.timer')


def verify_routes(commands, units, store, revision):
    """Check the HOME common-cycle configuration. Never authorizes a switch."""
    verify(commands)
    if not re.fullmatch('[0-9a-f]{40}', revision) or not store.startswith('/'):
        raise ValueError('explicit HOME store and revision required')
    active, parked = {}, {}
    for name, required in selection.items():
        trigger = trigger_for(name)
        service, route = units.get(name, {}), units.get(trigger, {})
        dormant = name in (CAPTURE, DELIVERY)
        for key, record in ((name, service), (trigger, route)):
            if (record.get('Id') != key or record.get('LoadState') != 'loaded'
                    or record.get('Result') != 'success'):
                raise ValueError('unit absent or unhealthy: ' + key)
        # HOME omits the reverse link for disabled, inactive path and timer units.
        reverse = (trigger, '') if dormant else (trigger,)
        if (route.get('Triggers') != name or service.get('TriggeredBy') not in reverse
                or service.get('UnitFileState') != 'static'):
            raise ValueError('unexpected trigger relationship: ' + name)
        if dormant:
            if (route.get('ActiveState') != 'inactive' or route.get('UnitFileState') != 'disabled'
                    or service.get('ActiveState') != 'inactive'):
                raise ValueError('observation route not parked: ' + name)
            parked[trigger] = name
        else:
            if (route.get('ActiveState') != 'active' or route.get('UnitFileState') != 'enabled'
                    or service.get('ActiveState') not in ('inactive','activating','active','deactivating')):
                raise ValueError('unexpected active route state: ' + name)
            active[trigger] = name
        for flag, expected in (('--shared-state-store',store), ('--shared-weather-store',store),
                               ('--shared-state-revision',revision)):
            values = re.findall(r'(?:^|\s)' + flag + r'(?:=|\s+)([^\s;]+)', commands[name])
            if values != ([expected] if flag in required else []):
                raise ValueError('different selection for ' + flag + ': ' + name)
    return dict(schema='earthship-home-trigger-review/v1', forecast_issuer=ISSUER,
                active=active, parked=parked, revision=revision, store_agreement=True,
                automatic_actuation=False)


def installed_routes(revision):
    from pathlib import Path
    names = sorted(set(selection) | {trigger_for(name) for name in selection})
    properties = ('Id','LoadState','UnitFileState','ActiveState','Result','Triggers','TriggeredBy','ExecStart')
    raw = subprocess.check_output(['systemctl', '--user', '--no-pager', 'show',
                                  '--property='+','.join(properties), *names], text=True, timeout=8)
    units, commands = {}, {}
    for block in raw.strip().split('\n\n'):
        record = dict(line.split('=',1) for line in block.splitlines() if '=' in line)
        name = record.get('Id')
        if name not in names or name in units:
            raise ValueError('unexpected effective unit set')
        command = record.pop('ExecStart', '')
        if name in selection:
            commands[name] = command
        units[name] = record
    store = Path.home()/'.local/state/household-intel/shared-state'
    return verify_routes(commands, units, str(store), revision)


if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument('--check-routes-at-revision')
    args = parser.parse_args()
    report = installed()
    if args.check_routes_at_revision is not None:
        report['routes'] = installed_routes(args.check_routes_at_revision)
    print(json.dumps(report))
