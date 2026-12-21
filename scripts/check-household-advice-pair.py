"""Check advice runtime compatibility on a fixed, confirmed chain.

Run separately in each candidate environment under the read-only launcher.
Only digests and aggregate counts leave the worker. Never persist a reconstructed
receipt in the store or substitute it for a confirmed historical observation.
"""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import sys
from time import monotonic

from household import state_advice_originals as reader
from household.codec import canonical, identity, loads
from household.state_confirmation import read_confirmed_state
from household_cycle_pressure import PublicationHeadroom


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_peer(path, digest, head, count):
    with path.open('rb') as stream:
        raw = stream.read(32769)
    require(len(raw) <= 32768 and sha256(raw).hexdigest() == digest, 'peer file differs')
    peer = loads(raw)
    require(peer['schema'] == 'earthship-advice-pair/v1' and peer['head'] == head
            and len(peer['rows']) == count and peer['peer'] is None
            and peer['issued'] is False and peer['automatic_actuation'] is False,
            'original writer summary for the same chain required')
    return peer


def payload(receipt):
    return {k: v for k, v in receipt.items() if k not in ('runtime_manifest', 'evidence_id')}


def cross_read(prepared, state, peer, index, row):
    """Require exactly the bytes prepared by the other writer before replay."""
    other = peer['rows'][index]
    require(other['state'] == row['state'] and other['original'] == row['original'],
            'different original receipt')
    body = dict(payload(prepared), runtime_manifest=peer['manifest'])
    require(identity(body) == other['prepared'], 'different writer envelope')
    try:
        report = reader.replay_advice_original(dict(body, evidence_id=other['prepared']), state=state)
    except ValueError as exc:
        if str(exc) != 'original advice context/runtime differs':
            raise
        return 'runtime_refused'
    require(canonical(report) == canonical(state['advisories']), 'different peer report')
    return 'exact'


def review(store, head, count, peer=None):
    require(1 <= count <= 12 and os.statvfs(store).f_flag & os.ST_RDONLY,
            'bounded read-only run required')
    start = monotonic()
    pressure = PublicationHeadroom()

    def guard():
        pressure.check()
        require(monotonic() - start < 26, 'review time budget exceeded')

    guard()
    local = reader.runtime_manifest()
    rows, bundles = [], set()
    _, state = read_confirmed_state(store, head, guard=guard)
    for index in range(count):
        guard()
        key = state['state_id']
        original, report = reader.read_advice_original(store, key)
        require(canonical(report) == canonical(state['advisories']) and report['automatic_actuation'] is False,
                'advice differs from confirmed state')
        marker, confirmed = reader.read_confirmed_advice(store, key)
        require(marker['evidence_id'] == original['evidence_id'] and canonical(report) == canonical(confirmed),
                'advice confirmation differs')
        _, previous = read_confirmed_state(store, state['previous_state_id'], guard=guard)
        args = original['inputs']
        require(args['previous_report'] == previous['advisories'], 'predecessor differs')
        prepared = reader.prepare_advice_original(state, previous_state=previous,
            **{k: v for k, v in args.items() if k != 'previous_report'})
        require(prepared['runtime_manifest'] == local and prepared['issued'] is False
                and canonical(payload(prepared)) == canonical(payload(original)),
                'writer changed non-runtime evidence')
        row = dict(state=key, original=original['evidence_id'], prepared=prepared['evidence_id'],
                   candidates=len(args['candidate_scenarios']), capabilities=len(args['capability_registry']))
        if peer is not None:
            row['result'] = cross_read(prepared, state, peer, index, row)
        rows.append(row)
        bundles.add(report['bundle_id'])
        state = previous
    guard()
    require(local == reader.runtime_manifest(), 'reader changed')
    return dict(schema='earthship-advice-pair/v1', head=head, manifest=local, rows=rows,
                bundles=len(bundles), peer=None if peer is None else identity(peer['manifest']),
                issued=False, automatic_actuation=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, required=True)
    parser.add_argument('--head', required=True)
    parser.add_argument('--count', type=int, required=True)
    parser.add_argument('--peer', type=Path)
    parser.add_argument('--peer-sha256')
    args = parser.parse_args()
    if (args.peer is None) != (args.peer_sha256 is None):
        parser.error('supply both the peer file and its digest')
    peer = read_peer(args.peer, args.peer_sha256, args.head, args.count) if args.peer else None
    result = review(args.store, args.head, args.count, peer)
    print(canonical(result).decode())
    return 2 if any(row.get('result') == 'runtime_refused' for row in result['rows']) else 0


if __name__ == '__main__':
    sys.exit(main())
