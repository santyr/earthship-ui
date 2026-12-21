"""Offline cross-release publication test. Only synthetic states in a fresh private directory."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def release(stage, pin):
    raw = (stage/'deployment.json').read_bytes()
    require(sha256(raw).hexdigest() == pin, 'deployment pin differs')
    data = json.loads(raw)
    scripts = stage/'sources/openhab/scripts'
    require({'openhab/scripts/household/'+name+'.py' for name in (
        'state_publication', 'state_advice_originals', 'advisories', 'state_confirmation',
        'state_policy', 'state_fields')} <= set(data['source_manifest']), 'incomplete deployment')
    for name, expected in data['source_manifest'].items():
        if name.startswith('openhab/scripts/') and name.endswith('.py'):
            path = stage/'sources'/name
            require(path.resolve(strict=True).is_relative_to(scripts)
                    and sha256(path.read_bytes()).hexdigest() == expected, 'release source differs')
    return scripts, data['code_revision']


def worker(root, scripts, revision, action, prior):
    sys.path.insert(0, str(scripts))
    from household import state_advice_originals as reader, state_publication as publication
    from household.advisories import coordinate_advice
    from household.state_confirmation import read_confirmed_state
    from household.state_fields import clock
    from household.state_policy import read_effective_advice_policy_context
    for module in (publication, reader):
        require(Path(module.__file__).is_relative_to(scripts), 'wrong deployment import')
    store = root/'store'
    now = '2026-10-31T12:01:00Z'
    previous = publication.read_current(store)
    expected = prior[-1]['state'] if prior else None
    require((previous and previous['state_id']) == expected, 'pointer moved')
    if action == 'refuse':
        try:
            reader.read_confirmed_advice(store, expected)
        except ValueError as error:
            if str(error) == 'original advice context/runtime differs':
                return
            raise
        raise ValueError('negative control unexpectedly replayed forward receipt')
    predecessor = None
    for index, row in enumerate(prior, 1):
        marker, state = read_confirmed_state(store, row['state'], guard=lambda: None)
        try:
            receipt, report = reader.read_confirmed_advice(store, row['state'])
        except ValueError as error:
            if (action == 'reject_damage' and index == 2
                    and str(error) == 'actual advice readback confirmation differs'):
                return
            raise
        original, _ = reader.read_advice_original(store, row['state'])
        require(state['previous_state_id'] == (predecessor and predecessor['state_id'])
                and state['generation_sequence'] == index and state['producer_revision'] == row['revision']
                and original['inputs']['previous_report'] == (predecessor and predecessor['advisories'])
                and report == state['advisories'] and report['automatic_actuation'] is False
                and marker['confirmation_id'] == row['root_confirmation']
                and receipt['confirmation_id'] == row['advice_confirmation']
                and original['evidence_id'] == receipt['evidence_id'] == row['evidence'],
                'confirmed history differs')
        predecessor = state
    require(action != 'reject_damage', 'altered historical confirmation accepted')
    interrupted = root/'interrupted'
    if interrupted.exists():
        key = interrupted.read_text()
        capsule, _ = reader.read_advice_original(store, key)
        require(capsule['issued'] is False and key not in {r['state'] for r in prior},
                'interrupted state became authoritative')
        for check in (lambda: reader.read_confirmed_advice(store, key),
                      lambda: read_confirmed_state(store, key, guard=lambda: None)):
            try:
                check()
            except FileNotFoundError:
                continue
            raise ValueError('unexpected confirmation of interrupted state')
    if action == 'verify':
        return

    fixture = json.loads((Path(__file__).resolve().parents[1]/
                         'tests/fixtures/shared-state-full-forecast.json').read_bytes())
    policy, context, guard = read_effective_advice_policy_context(
        root/'unset.json', thermal_preferences_path=root/'thermal.json', now=now)
    report = coordinate_advice(snapshot=fixture['snapshot'], forecast_bundle=fixture['forecast'],
        policy=policy, previous_report=previous and previous['advisories'],
        candidate_scenarios=[], capability_registry={}, now=now)
    candidate = publication.assemble_household_state(snapshot=fixture['snapshot'], forecast=fixture['forecast'],
        advisories=report, history={}, applicability={}, previous_state=previous, now=now, producer_revision=revision)

    def interrupt(state):
        # A real process exit leaves the staged files and releases the OS lock.
        if action == 'interrupt':
            (root/'interrupted').write_text(state['state_id'])
            os._exit(73)

    options = dict(store=store, expected_current_id=expected, guard=guard, advice_context=context,
                   before_pointer=interrupt, confirm_publication=True, clock_now=lambda: clock(now))
    publication.publish_household_state(candidate, **options)
    require(action == 'publish', 'interruption point was skipped')
    try:
        publication.publish_household_state(candidate, **options)
    except ValueError as error:
        if str(error) != 'state predecessor changed':
            raise
    else:
        raise ValueError('stale writer accepted')
    key = candidate['state_id']
    marker, state = read_confirmed_state(store, key, guard=guard)
    receipt, actual = reader.read_confirmed_advice(store, key)
    require(state == candidate == publication.read_current(store) and actual == report
            and marker['issued'] is receipt['issued'] is True and state['automatic_actuation'] is False,
            'publication did not confirm')
    print(json.dumps(dict(state=key, revision=revision, root_confirmation=marker['confirmation_id'],
                          advice_confirmation=receipt['confirmation_id'], evidence=receipt['evidence_id'])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    roles = ('installed', 'forward', 'withdrawal')
    for role in roles:
        parser.add_argument('--'+role, nargs=2, metavar=('STAGE', 'SHA256'), required=True)
    args = parser.parse_args()
    packages = {}
    for role in roles:
        stage, pin = getattr(args, role)
        packages[role] = release(Path(stage).resolve(strict=True), pin)
    require(len({rev for _, rev in packages.values()}) == 3, 'three distinct revisions required')
    records = []
    with tempfile.TemporaryDirectory(prefix='advice-rehearsal-') as folder:
        root = Path(folder)
        def run(role, action):
            scripts, revision = packages[role]
            code = ("import json,runpy,sys; from pathlib import Path; "
                    "runpy.run_path(sys.argv[1])['worker'](Path.cwd(),Path(sys.argv[2]),"
                    "sys.argv[3],sys.argv[4],json.load(sys.stdin))")
            result = subprocess.run([sys.executable, '-IB', '-c', code, str(Path(__file__).resolve()),
                                     str(scripts), revision, action], cwd=root, timeout=8,
                                    input=json.dumps(records), text=True, stdout=subprocess.PIPE)
            require(result.returncode == (73 if action == 'interrupt' else 0), role+' '+action+' failed')
            if action == 'interrupt':
                require((root/'interrupted').is_file(), 'missing interrupt witness')
            if action == 'publish':
                records.append(json.loads(result.stdout))

        run('installed', 'publish')
        run('forward', 'publish')
        run('installed', 'refuse')
        run('forward', 'interrupt')
        run('withdrawal', 'publish')
        run('forward', 'publish')
        run('withdrawal', 'verify')
        # A damaged historical confirmation must fail even when the current pointer is sound.
        path = root/'store/advice-originals'/(records[1]['advice_confirmation']+'.json')
        damaged = json.loads(path.read_bytes())
        damaged['issued'] = False
        path.write_text(json.dumps(damaged))
        run('withdrawal', 'reject_damage')
    print(json.dumps(dict(schema='household-advice-chain-rehearsal/v1', synthetic=True,
                          published=len(records), stale_refusals=len(records), interrupted=1,
                          legacy_refused=True, damaged_confirmation_refused=True,
                          revisions=[r['revision'] for r in records],
                          production_modified=False, automatic_actuation=False)))


if __name__ == '__main__':
    main()
