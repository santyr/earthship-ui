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
    'energy-current-forecast-snapshot.service': ['current-forecast-snapshot', '--shared-state-store'],
    'energy-data-quality.service': ['data-quality', '--shared-forecasts'],
    'energy-ui-publish.service': ['energy-ui-publish', '--shared-forecasts'],
    'daily-pv-score.service': 'daily_pv_monitor.py --shared-state-store --shared-score-from'.split(),
    'household-calibrated-score.service': 'household_calibrated_score.py --shared-state-store'.split(),
    'thermal-provisional-score.service': 'household_forecast_score.py --shared-state-store'.split(),
    'weathernext-evaluate.service': 'weather_forecast_monitor.py --shared-weather-store'.split(),
}
# No argument values are emitted. A new role or conflicting mode needs review.
MODES = set('''--shared-forecasts --shared-observations --shared-dispatch-observations --shared-observation-capture
--shared-common-prepare --shared-dispatch-common-prepare --shared-common-capture
--shared-compatibility-offer --shared-compatibility-reader-archive --shared-state-store
--shared-openhab-projection --shared-glazing-sha256 --publish --component-publish'''.split())
WORKERS = {word for words in selection.values() for word in words if word.endswith('.py')}


ANALYTICS_ROLES = {tokens[0] for name, tokens in selection.items() if name.startswith('energy-')}


SCORE = 'thermal-provisional-score.service'


def deferred_score(command):
    """Recognize only the paired delay entry followed by its original worker."""
    if '--defer-admission' not in command:
        return None
    prefix = '{ path=/usr/bin/python3 ; argv[]='
    argv = command.removeprefix(prefix).split(';', 1)[0].split()
    if (len(argv) not in (25, 29) or argv[:1] != ['/usr/bin/python3']
            or not argv[1].endswith('/sources/openhab/scripts/household_forecast_score.py')):
        raise ValueError('invalid deferred score entry')
    stage = argv[1].removesuffix('/sources/openhab/scripts/household_forecast_score.py')
    launcher = stage + '/sources/openhab/scripts/household_job_run.py'
    expected = ['--defer-admission', '/usr/bin/python3', launcher, '--production',
                '--minimum-mib', '256', '--preferred-mib', '768', '--tasks', '24',
                '--seconds', '120', '--']
    if (not stage.startswith('/') or argv[2:15] != expected
            or not re.fullmatch(r'/[^\s;]+/python3(?:\.\d+)?', argv[15])
            or argv[16:18] != [argv[1], '--config'] or not argv[18].startswith('/')
            or argv[19:22] != ['--stage', stage, '--deployment-sha256']
            or not re.fullmatch('[0-9a-f]{64}', argv[22])
            or argv[23:24] != ['--shared-state-store'] or not argv[24].startswith('/')
            or (len(argv) == 29 and (
                argv[25] != '--shared-archive-journal' or not argv[26].startswith('/')
                or argv[27] != '--shared-archive-intent-sha256'
                or not re.fullmatch('[0-9a-f]{64}', argv[28])))
            or command.count('argv[]=') > 1 or command.count('household_job_run.py') != 1
            or any(command.count(flag) != 1 for flag in
                   ('--defer-admission', '--config', '--stage', '--deployment-sha256'))
            or argv.count('--') != 1):
        raise ValueError('invalid deferred score launcher or worker')
    return stage, argv[22]


def verify(commands):
    if not selection.keys() <= commands.keys():
        raise ValueError('incomplete HOME service inventory')
    for name, command in commands.items():
        words = re.findall(r'(?:^|[\s/])([\w-]+\.py|--[\w-]+)(?=[\s;=]|$)', command)
        # Match the standalone CLI verb, never a lock or configuration filename.
        words.extend(token for token in command.split() if token in ANALYTICS_ROLES)
        if '--defer-admission' in command:
            if name != SCORE:
                raise ValueError('unexpected deferred score role')
            deferred_score(command)
            # Only the validated delay entry is exempt from worker counting.
            words.remove(selection[SCORE][0])
        required = selection.get(name, [])
        if any(words.count(word) != 1 for word in required):
            raise ValueError('missing or repeated selected command token: ' + name)
        if (set(words) - set(required)) & (WORKERS | ANALYTICS_ROLES):
            raise ValueError('unexpected worker: ' + name)
        if (required or '--shared-state-store' in words) and (set(words) - set(required)) & MODES:
            raise ValueError('conflicting publication mode: ' + name)
    return ISSUER


def installed():
    def query(*args):
        return subprocess.check_output(['systemctl', '--user', '--no-pager', *args], text=True, timeout=8)
    units = query('list-unit-files', '--no-legend', 'household-*.service', 'thermal-*.service',
                  'weathernext-*.service', 'daily-pv*.service', 'energy-ui*.service',
                  'energy-current-forecast*.service', 'energy-data-quality*.service')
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


def verify_release(commands, revision, expected, issuer_pin=None):
    """Verify the pinned HOME stage without returning private paths or argv."""
    from pathlib import Path

    def argument(flag):
        values = re.findall(r'(?:^|\s)' + flag + r'(?:=|\s+)([^\s;]+)', commands[CYCLE])
        if len(values) != 1:
            raise ValueError('one cycle argument required for ' + flag)
        return values[0]

    if not re.fullmatch('[0-9a-f]{64}', expected) or argument('--deployment-sha256') != expected:
        raise ValueError('different deployment selection')
    stage = Path(argument('--stage'))
    workers = (CYCLE, CAPTURE, DELIVERY)
    if issuer_pin is None:
        workers += (ISSUER,)
    files = _verify_stage(stage, expected, revision, commands, workers)
    delayed = deferred_score(commands.get(SCORE, ''))
    if delayed is not None:
        if delayed != (str(stage), expected) or not {
                'openhab/scripts/household_forecast_score.py',
                'openhab/scripts/household_job_run.py'} <= files.keys():
            raise ValueError('deferred score differs from selected deployment')
    report = dict(deployment_sha256=expected, source_files=len(files))
    if issuer_pin is not None:
        # A scheduled fit can move the model without replacing the issuer.
        suffix = '/sources/openhab/scripts/' + selection[ISSUER][0]
        paths = [arg[:-len(suffix)] for arg in commands[ISSUER].split() if arg.endswith(suffix)]
        if len(paths) != 1 or not re.fullmatch('[0-9a-f]{64}', issuer_pin):
            raise ValueError('one pinned issuer required')
        issuer_files = _verify_stage(Path(paths[0]), issuer_pin, revision, commands, (ISSUER,))
        if issuer_files != files:
            raise ValueError('issuer and selected model source manifests differ')
        report['issuer_deployment_sha256'] = issuer_pin
    return report


def _verify_stage(stage, expected, revision, commands, workers):
    from hashlib import sha256
    import json
    if not stage.is_absolute() or stage.resolve() != stage:
        raise ValueError('literal deployed stage required')
    manifest = stage / 'deployment.json'
    if manifest.is_symlink() or manifest.stat().st_size > 2**24:
        raise ValueError('invalid deployment manifest')
    raw = manifest.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError('different deployment manifest')
    doc = json.loads(raw)
    if (doc.get('code_revision') != revision or doc.get('stage') != str(stage)
            or doc.get('automatic_actuation') is not False):
        raise ValueError('unexpected selected deployment')
    files = doc.get('source_manifest')
    if not isinstance(files, dict) or not files:
        raise ValueError('deployment needs source files')
    root = stage / 'sources'
    for name in workers:
        key = 'openhab/scripts/' + selection[name][0]
        if key not in files or commands[name].split().count(str(root / key)) != 1:
            raise ValueError('different deployed worker: ' + name)
    for key, pin in files.items():
        path = root / key
        if (not path.is_relative_to(root) or path.resolve() != path or not path.is_file()):
            raise ValueError('invalid source path')
        digest = sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(131072), b''):
                digest.update(chunk)
        if digest.hexdigest() != pin:
            raise ValueError('deployment source differs')
    if manifest.read_bytes() != raw:
        raise ValueError('deployment changed during check')
    return files



def _installed_selection(revision):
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
    return verify_routes(commands, units, str(store), revision), commands


def installed_routes(revision, deployment_sha256=None, issuer_pin=None):
    if issuer_pin is not None and deployment_sha256 is None:
        raise ValueError("issuer check requires selected deployment")
    routes, commands = _installed_selection(revision)
    if deployment_sha256 is not None:
        release = verify_release(commands, revision, deployment_sha256, issuer_pin)
        after, current = _installed_selection(revision)
        if after != routes or any(current[name] != commands[name] for name in (ISSUER, CYCLE, CAPTURE, DELIVERY, SCORE)):
            raise ValueError('selected publisher changed during verification')
        routes['publisher'] = release
    return routes


if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument('--check-routes-at-revision')
    parser.add_argument('--check-deployment-sha256')
    parser.add_argument('--check-issuer-deployment-sha256',
                        help='Also verify a separately pinned issuer with identical sources after scheduled training')
    args = parser.parse_args()
    if args.check_issuer_deployment_sha256 is not None and args.check_deployment_sha256 is None:
        parser.error('issuer check requires --check-deployment-sha256')
    if args.check_deployment_sha256 is not None and args.check_routes_at_revision is None:
        parser.error('deployment check requires --check-routes-at-revision')
    report = installed()
    if args.check_routes_at_revision is not None:
        report['routes'] = installed_routes(args.check_routes_at_revision, args.check_deployment_sha256, args.check_issuer_deployment_sha256)
    print(json.dumps(report))
