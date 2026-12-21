"""Offline writer interoperability including negative and receipt-integrity cases."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from household import state_advice_originals as reader
from household.codec import canonical, identity
from test_household_state_advice_originals import made

spec = spec_from_file_location('advice_pair', Path(__file__).resolve().parents[2] /
                               'scripts/check-household-advice-pair.py')
pair = module_from_spec(spec)
spec.loader.exec_module(pair)


def test_peer_must_match_file_and_selected_chain(tmp_path):
    path = tmp_path/'peer'
    peer = dict(schema='earthship-advice-pair/v1', head='a'*64, rows=[{}],
                peer=None, issued=False, automatic_actuation=False)
    path.write_bytes(canonical(peer))
    pin = sha256(path.read_bytes()).hexdigest()
    assert pair.read_peer(path, pin, 'a'*64, 1) == peer
    for args in [(pin,'b'*64,1), (pin,'a'*64,2), ('c'*64,'a'*64,1)]:
        with pytest.raises(ValueError):
            pair.read_peer(path, *args)


def test_replay_requires_exact_reconstructed_receipt(tmp_path):
    state, context, _, _ = made(tmp_path)
    receipt = reader.prepare_advice_original(state, policy_context=context, previous_state=None)
    row = dict(state=state['state_id'], original=receipt['evidence_id'])
    peer = dict(rows=[dict(row)], manifest=dict(receipt['runtime_manifest']))
    def check():
        peer['rows'][0]['prepared'] = identity(dict(pair.payload(receipt), runtime_manifest=peer['manifest']))
        return pair.cross_read(receipt, state, peer, 0, row)
    assert check() == 'exact'
    peer['manifest']['advisories.py'] = reader._NO_EXPLANATIONS
    assert check() == 'exact'
    peer['manifest'].pop('advice/policy.py')
    with pytest.raises(ValueError, match='different writer envelope'):
        pair.cross_read(receipt, state, peer, 0, row)
    assert check() == 'runtime_refused'
    peer['rows'][0]['original'] = '0'*64
    with pytest.raises(ValueError, match='different original'):
        check()


def test_unconfirmed_inputs_or_writable_store_refused(tmp_path):
    with pytest.raises(ValueError, match='read-only'):
        pair.review(tmp_path, 'a'*64, 1)
    with pytest.raises(ValueError, match='bounded'):
        pair.review(tmp_path, 'a'*64, 13)


def test_positive_candidate_cross_read_with_original_capability(tmp_path):
    from test_household_state_advice_originals import issued_suggestion
    state, receipt = issued_suggestion(tmp_path)
    assert state['advisories']['suggestions'] and receipt['inputs']['candidate_scenarios']
    row = dict(state=state['state_id'], original=receipt['evidence_id'])
    manifest = dict(receipt['runtime_manifest'])
    for coordinator in (reader._NO_EXPLANATIONS, reader.INCLUSIVE_ADVISORIES_SHA256):
        manifest['advisories.py'] = coordinator
        peer_id = identity(dict(pair.payload(receipt), runtime_manifest=manifest))
        peer = dict(manifest=manifest, rows=[dict(row, prepared=peer_id)])
        assert pair.cross_read(receipt, state, peer, 0, row) == 'exact'
    # Even matching envelope hashes cannot substitute different override evidence.
    receipt['inputs']['capability_registry']['fan1']['manual_override'] = True
    peer['rows'][0]['prepared'] = identity(dict(pair.payload(receipt), runtime_manifest=manifest))
    with pytest.raises(ValueError, match='replay differs'):
        pair.cross_read(receipt, state, peer, 0, row)
