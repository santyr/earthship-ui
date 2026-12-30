"""Verify a retained HOME issue in the producer's offline, admitted runtime.

Point PYTHONPATH at the selected release, not a different checkout. The
optional directory contains the original HTTP reads and their SHA-256s.
Print private evidence to stdout. Never write to or recover the live store.
"""
from datetime import datetime
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import re
import sys
from time import monotonic

VIEWS = {
    'pv': 'energy-forecast', 'storage': 'storage-forecast', 'daily': 'forecast-daily',
    'hourly': 'forecast-hourly', 'thermal': 'thermal-model', 'energy': 'energy-analytics',
}


def require(ok, description):
    if not ok:
        raise ValueError(description)


def instant(value):
    result = datetime.fromisoformat(value)
    require(result.utcoffset() is not None, 'offset required')
    return result


def read(folder, name, limit, checks=None):
    with (folder / (name + '.json')).open('rb') as stream:
        raw = stream.read(limit + 1)
    require(0 < len(raw) <= limit, 'bounded recorded response required')
    if checks is not None:
        ref = checks[name]
        require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha'],
                'recorded bytes differ')
        require(instant(ref['start']) <= instant(ref['end']), 'read interval')
    return raw


def check_view(view, *, state, scope, receipt):
    """Do not infer what a browser displayed from the mere existence of a root."""
    forecast = state['forecast']
    p = view['provenance']
    require(view['schema'] == 'earthship-presentation/v1' and view['scope'] == scope
            and view['status'] == 'available' and p['stateId'] == state['state_id']
            and p['bundleId'] == forecast['bundle_id']
            and instant(p['issuedAt']) == instant(forecast['origin']), 'view identity or support')
    expiry = p['forecastValidUntil' if scope == 'energy-analytics' else 'sourceValidUntil']
    require(instant(expiry) == instant(forecast['valid_until'])
            and instant(state['published_at']) <= instant(receipt['start'])
            <= instant(receipt['end']) < min(instant(expiry), instant(view['validUntil'])),
            'original view clocks')
    require(receipt['path'] == 'api/presentation/v1/' + scope, 'scope path')


def delivery(folder, state):
    from household.codec import canonical, loads
    from household.state_views import openhab_projection
    from household.state_projection_reader import read_openhab_projection

    checks = loads(read(folder, 'receipts', 16384))
    root = read(folder, 'state', 524288, checks)
    require(loads(root) == state, 'HTTP and confirmed state differ')
    item = read(folder, 'item', 32768, checks)
    at = loads(item)['evaluated_at']
    require(item == canonical(openhab_projection(state, now=at, version=2)), 'OpenHAB projection differs')
    read_openhab_projection(item, now=at)
    accounting = read(folder, 'original', 65536, checks)
    require(accounting == read(folder, 'end', 65536, checks), 'accounting changed during read')
    for name, scope in VIEWS.items():
        view = loads(read(folder, name, 1048576, checks))
        check_view(view, state=state, scope=scope, receipt=checks[name])
        if name == 'energy':
            require(view['provenance']['reportSha256'] == sha256(accounting).hexdigest(),
                    'accounting source differs')
    return dict(root_bytes=len(root), openhab_bytes=len(item), openhab_at=at,
                views=list(VIEWS.values()), report_digest=sha256(accounting).hexdigest(),
                http_receipts_sha256=sha256((folder / 'receipts.json').read_bytes()).hexdigest(),
                browser_display_verified=False)


def review(store, key, *, guard, capture=None, cold=False, phase=lambda name: None):
    from household.codec import canonical
    from household.state_confirmation import read_confirmed_state
    from household.state_advice_originals import read_advice_original, read_confirmed_advice
    from household.forecast_originals import read_original_with_inputs, replay_original
    from household.weather_originals import read_weather_original
    require(isinstance(key, str) and re.fullmatch('[0-9a-f]{64}', key), 'exact state digest')
    marker, state = read_confirmed_state(store, key, guard=guard)
    bundle = state['forecast']
    require(marker['issued'] and marker['root_readback_verified'] and not state['automatic_actuation']
            and bundle and key == state['state_id'] and marker['bundle_id'] == bundle['bundle_id']
            and marker['state_bytes_sha256'] == sha256(canonical(state)).hexdigest()
            and instant(marker['confirmed_at']) < instant(bundle['valid_until']),
            'confirmed issued forecast required')
    proof = dict(schema='earthship-private-issue-check/v1', state=key,
                 generation=state['generation_sequence'], confirmation=marker['confirmation_id'],
                 producer=state['producer_revision'], as_of=state['snapshot']['as_of'],
                 known_at=state['snapshot']['known_at'], issue=bundle['origin'],
                 forecast_inputs=bundle['input_snapshot_id'], current_inputs=state['snapshot']['snapshot_id'],
                 selection=bundle['selection_id'], bundle=bundle['bundle_id'], scenario=bundle['scenario_id'],
                 computed_at=bundle['computed_at'], available_at=bundle['available_at'],
                 published_at=state['published_at'], confirmed_at=marker['confirmed_at'],
                 valid_until=bundle['valid_until'], automatic_actuation=False, cold_replay=None,
                 delivery=None, advice=None)
    phase('confirmed')
    if capture is not None:
        proof['delivery'] = delivery(capture, state)
    guard()
    phase('delivery')
    if state['advisories'] is not None:
        confirmation, original = read_confirmed_advice(store, key)
        value, again = read_advice_original(store, key)
        require(original == state['advisories'] == again
                and confirmation['evidence_id'] == value['evidence_id']
                and not original['automatic_actuation'], 'confirmed advice')
        inputs = value['inputs']
        proof['advice'] = dict(identity=original['advisory_id'], policy=original['policy_id'],
                               candidates=len(inputs['candidate_scenarios']),
                               capabilities=len(inputs['capability_registry']),
                               reasons=original['reasons'], deadline=original['valid_until'])
    guard()
    phase('advice')
    original, frozen = read_original_with_inputs(store, bundle)
    proof['preparation'] = original['preparation_id']
    proof['products'] = [dict(id=x['product_id'], target=x['target'], model=x['model_id'],
                              scope=x['physical_scope'], unit=x['unit'], intervals=len(x['intervals']))
                         for x in bundle['products']]
    guard()
    phase('archived')
    if cold:
        weather = None if original['weather'] is None else read_weather_original(store, original['weather'])
        phase('weather')
        proof['cold_replay'] = replay_original(original, frozen, weather_evidence=weather,
                                                store=store, guard=guard)
    guard()
    return proof


def main():
    from household_cycle import CycleGuard
    from household_cycle_pressure import PublicationHeadroom
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('store', type=Path)
    parser.add_argument('state_id')
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--cold', action='store_true')
    parser.add_argument('--seconds', type=int, choices=range(5, 76), default=37, metavar='5..75')
    args = parser.parse_args()
    require(os.statvfs(args.store).f_flag & os.ST_RDONLY, 'mount original store read-only')
    start = monotonic()
    from household.weather_originals import retained_input_reads

    calls = 0
    checked = 0.
    pressure = PublicationHeadroom()

    def phase(name):
        print(f"{name} elapsed_s={monotonic()-start:.3f} checks={calls} guard_s={checked:.3f}",
              file=sys.stderr, flush=True)

    def check():
        nonlocal calls, checked
        before = monotonic()
        pressure.check()
        checked += monotonic()-before
        calls += 1
        if calls % 1000 == 0:
            phase('replay')

    guard = CycleGuard(check, deadline=start + args.seconds)

    with retained_input_reads():
        result = review(args.store, args.state_id, guard=guard,
                        capture=args.capture, cold=args.cold, phase=phase)
    phase('verified')
    result['elapsed_s'] = monotonic() - start
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
