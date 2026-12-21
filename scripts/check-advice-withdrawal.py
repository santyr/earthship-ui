"""Check a disclosure-only withdrawal against actual confirmed forward advice.

Each alternate is independent, with the actual predecessor and clocks. Never
issue it or write it to the store. Run with -IB under read-only admission.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from time import monotonic

rehearsal = runpy.run_path(str(Path(__file__).with_name('rehearse-household-advice-chain.py')))
require = rehearsal['require']
TRANSITIONS = {'thermal_forecast_configuration_changed', 'thermal_forecast_sensor_identity_changed'}


def worker(store, head, count, forward, withdrawal, role):
    scripts, _ = (forward, withdrawal)[role]
    sys.path.insert(0, scripts)
    from household import state_advice_originals as reader
    from household.advisories import EXPLAIN_THERMAL_TRANSITIONS, coordinate_advice
    from household.codec import canonical, identity
    from household.state_confirmation import read_confirmed_state
    from household_cycle_pressure import PublicationHeadroom

    require(Path(reader.__file__).is_relative_to(scripts)
            and EXPLAIN_THERMAL_TRANSITIONS is (role == 0), 'unexpected reader or disclosure setting')
    pressure = PublicationHeadroom()
    start = monotonic()

    def guard():
        pressure.check()
        require(monotonic() - start < 35, 'withdrawal review deadline')

    def manifest(release):
        root = Path(release[0])/'household'
        return {name: sha256((root/name).read_bytes()).hexdigest() for name in reader.RUNTIME_FILES}

    original_runtime, alternate_runtime = map(manifest, (forward, withdrawal))
    require(original_runtime != alternate_runtime and original_runtime == dict(
        alternate_runtime, **{'advisories.py': original_runtime['advisories.py']}), 'runtime pair differs')
    rows = []
    _, state = read_confirmed_state(store, head, guard=guard)
    for _ in range(count):
        guard()
        key = state['state_id']
        capsule, report = reader.read_advice_original(store, key)
        marker, confirmed = reader.read_confirmed_advice(store, key)
        require(state['producer_revision'] == forward[1] and capsule['runtime_manifest'] == original_runtime
                and marker['evidence_id'] == capsule['evidence_id']
                and canonical(confirmed) == canonical(report) == canonical(state['advisories'])
                and report['automatic_actuation'] is False, 'forward evidence differs')
        _, previous = read_confirmed_state(store, state['previous_state_id'], guard=guard)
        inputs = capsule['inputs']
        require(inputs['previous_report'] == previous['advisories']
                and previous['generation_sequence'] + 1 == state['generation_sequence'], 'predecessor differs')
        reasons = [r for r in report['reasons'] if r not in TRANSITIONS]
        expected = dict(report, reasons=reasons)
        expected.pop('advisory_id')
        expected['advisory_id'] = identity(expected)
        if reasons != report['reasons']:
            require(not any('thermal' in s['domains'] for s in report['suggestions']),
                    'thermal suggestion during transition')
        policy = reader.replay_effective_advice_policy(inputs['policy_context'])
        args = {k: v for k, v in inputs.items() if k != 'policy_context'}
        generated = coordinate_advice(snapshot=state['snapshot'], forecast_bundle=state['forecast'],
                                      policy=policy, now=report['evaluated_at'], **args)
        require(canonical(generated) == canonical((report, expected)[role]), 'unexpected writer change')

        # Build the alternate envelope independently in both processes.
        alternate = dict(state, producer_revision=withdrawal[1], advisories=expected)
        alternate.pop('state_id')
        alternate['state_id'] = identity(alternate)
        proof = dict(capsule, state_id=alternate['state_id'], runtime_manifest=alternate_runtime,
                     state_bytes_sha256=sha256(canonical(alternate)).hexdigest(),
                     advisory_id=expected['advisory_id'], producer_revision=withdrawal[1])
        proof.pop('evidence_id')
        proof['evidence_id'] = identity(proof)
        actual = reader.prepare_advice_original((state, alternate)[role], previous_state=previous,
            **{k: v for k, v in inputs.items() if k != 'previous_report'})
        require(canonical(actual) == canonical((capsule, proof)[role]), 'prepared envelope differs')
        require(canonical(reader.replay_advice_original(proof, state=alternate)) == canonical(expected),
                'alternate replay differs')
        rows.append(dict(state=key, generation=state['generation_sequence'], bundle=report['bundle_id'],
                         original=capsule['evidence_id'], alternate=proof['evidence_id'],
                         disclosures=sorted(TRANSITIONS.intersection(report['reasons'])),
                         suggestions=len(report['suggestions'])))
        state = previous
    guard()
    return dict(rows=rows, predecessor=state['state_id'], issued=False, automatic_actuation=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('forward', 'withdrawal'):
        parser.add_argument('--'+name, nargs=2, metavar=('STAGE', 'SHA256'), required=True)
    parser.add_argument('--store', type=Path, required=True)
    parser.add_argument('--head', required=True)
    parser.add_argument('--count', type=int, required=True)
    args = parser.parse_args()
    require(1 <= args.count <= 12 and os.statvfs(args.store).f_flag & os.ST_RDONLY,
            'bounded read-only run required')
    packages = []
    for stage, pin in (args.forward, args.withdrawal):
        scripts, revision = rehearsal['release'](Path(stage).resolve(strict=True), pin)
        packages.append((str(scripts), revision))
    require(packages[0][1] != packages[1][1], 'two distinct deployments required')
    results = []
    for role in (0, 1):
        code = ("import json,runpy,sys; "
                "print(json.dumps(runpy.run_path(sys.argv[1])['worker'](*json.load(sys.stdin))))")
        data = [str(args.store), args.head, args.count, *packages, role]
        result = subprocess.run([sys.executable, '-IB', '-c', code, str(Path(__file__).resolve())],
                                input=json.dumps(data), text=True, stdout=subprocess.PIPE,
                                timeout=40, check=True)
        results.append(json.loads(result.stdout))
    require(results[0] == results[1], 'cross-release receipt mismatch')
    print(json.dumps(dict(results[0], forward=args.forward[1], withdrawal=args.withdrawal[1]), sort_keys=True))


if __name__ == '__main__':
    main()
