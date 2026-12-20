"""Lossless packed custody without modifying loose forecast originals."""
from hashlib import sha256
from pathlib import Path

import pytest

from household.calibrated_multiday_pack import MANIFEST, read_receipt_pack, write_receipt_pack
from household.codec import loads
from test_household_state_archive_multiday import bind, evidence
from test_household_multiday_schedule import scheduled


def _pack(evidence, destination):
    owner, marker_path, marker = evidence
    original = Path(marker['receipt_path'])
    expected = original.read_bytes()
    marker_pin = sha256(marker_path.read_bytes()).hexdigest()
    result = write_receipt_pack(owner_store=owner, directory=destination,
                                markers=[{'path': str(marker_path), 'bytes_sha256': marker_pin}])
    assert result['receipts'] == 1 and result['original_bytes'] == len(expected)
    assert original.read_bytes() == expected
    return original, expected, result['manifest_sha256']


def test_restores_exact_receipt_bytes_without_the_loose_original(evidence, tmp_path):
    tmp_path.chmod(0o700)
    destination = tmp_path / 'packed'
    original, expected, manifest = _pack(evidence, destination)
    original_binding = bind(evidence)
    packed = loads((destination / MANIFEST).read_bytes())
    assert packed['objects'][original.name]['original_binding'] == original_binding
    # The scratch copy exercises recovery by logical path without touching live storage.
    original.rename(original.with_suffix('.saved.original'))
    assert read_receipt_pack(directory=destination, manifest_sha256=manifest, original_path=original) == expected
    assert not original.exists()
    with pytest.raises(ValueError, match='literal original'):
        read_receipt_pack(directory=destination, manifest_sha256=manifest,
                          original_path=tmp_path/'forecasts'/original.name)


def test_refuses_changed_pack_member_and_unpinned_manifest(evidence, tmp_path):
    tmp_path.chmod(0o700)
    destination = tmp_path / 'packed'
    original, _, manifest = _pack(evidence, destination)
    with pytest.raises(ValueError, match='pinned'):
        read_receipt_pack(directory=destination, manifest_sha256='a'*64, original_path=original)
    payload = destination / 'data' / 'originals.pack'
    raw = payload.read_bytes()
    payload.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
    with pytest.raises(ValueError, match='member bytes differ'):
        read_receipt_pack(directory=destination, manifest_sha256=manifest, original_path=original)


def test_refuses_a_destination_inside_the_original_owner(evidence):
    owner, marker_path, _ = evidence
    with pytest.raises(ValueError, match='outside the live owner'):
        write_receipt_pack(owner_store=owner, directory=owner/'packed',
                           markers=[{'path': str(marker_path), 'bytes_sha256': 'a'*64}])
    assert not (owner/'packed'/MANIFEST).exists()


def test_packed_candidate_replays_exactly_with_original_runtime_and_bindings(evidence, tmp_path):
    import sys
    from household.calibrated_multiday_pack import replay_packed_candidate
    from household.multiday_replay import replay_retained_candidate

    tmp_path.chmod(0o700)
    owner, marker_path, _ = evidence
    scratch = tmp_path / 'scratch'
    scratch.mkdir(mode=0o700)
    destination = tmp_path / 'packed'
    original, _, manifest = _pack(evidence, destination)
    expected = replay_retained_candidate(owner_store=owner, marker_path=marker_path,
        marker_sha256=sha256(marker_path.read_bytes()).hexdigest(), scratch=scratch,
        interpreter=sys.executable)
    original.rename(original.with_suffix('.saved.original'))
    actual = replay_packed_candidate(directory=destination, manifest_sha256=manifest,
        original_path=original, scratch=scratch, interpreter=sys.executable)
    assert actual == expected and not original.exists()
    assert list(scratch.iterdir()) == []


def test_packed_score_cold_replay_uses_retained_sources_and_no_loose_receipt(scheduled, tmp_path):
    from household.calibrated_multiday_pack import replay_packed_score
    from household.multiday_schedule import run

    args, _, _ = scheduled
    result = run(**args)
    owner = args['owner_store']
    pointer = loads((owner/'outcomes'/'multiday-index.json').read_bytes())['origins'][result['retention_id']]
    marker_file = Path(pointer['marker_path'])
    marker = loads(marker_file.read_bytes())
    tmp_path.chmod(0o700)
    destination = tmp_path / 'packed'
    original, _, manifest = _pack((owner, marker_file, marker), destination)
    original.rename(original.with_suffix('.saved.original'))
    replay = replay_packed_score(directory=destination, manifest_sha256=manifest, original_path=original,
        report_path=Path(pointer['report_path']), report_sha256=pointer['report_sha256'],
        scratch=args['scratch'], interpreter=args['interpreter'])
    assert replay['report_id'] == result['report_id']
    assert replay['original_clocks_and_bytes_equal'] and replay['scratch_cleaned']
    assert not original.exists()


def test_scheduler_uses_only_the_explicit_receipt_route(scheduled, tmp_path):
    from household.calibrated_receipt_selection import ReceiptSelection, write_receipt_selection
    from household.multiday_schedule import run

    args, _, calls = scheduled
    owner = args['owner_store']
    marker_file, = (owner/'forecasts').glob('*.multiday-retention-v2.json')
    marker = loads(marker_file.read_bytes())
    tmp_path.chmod(0o700)
    destination = tmp_path/'packed'
    original, _, manifest = _pack((owner, marker_file, marker), destination)
    selection_file = tmp_path/'selection.json'
    info = write_receipt_selection(owner_store=owner, path=selection_file,
        packs=[{'directory': str(destination), 'manifest_sha256': manifest}])
    receipt_selection = ReceiptSelection(selection_file,manifest_sha256=info['manifest_sha256'],owner_store=owner)

    saved = original.with_suffix('.saved.original')
    original.rename(saved)
    result = run(**args, receipt_selection=receipt_selection)
    assert result['status'] == 'candidate_outcome_retained' and result['horizon_hours'] == 1
    assert result['receipt_selection_id'] == info['selection_id']
    assert calls == [('soc', 1)] and not original.exists()
    saved.rename(original)

    index = owner/'outcomes'/'multiday-index.json'
    original_index = index.read_bytes()
    payload = destination/'data'/'originals.pack'
    raw = payload.read_bytes()
    payload.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
    with pytest.raises(ValueError, match='member bytes differ'):
        run(**args, receipt_selection=receipt_selection)
    assert calls == [('soc', 1)] and index.read_bytes() == original_index
    # With the selection removed, the same original index still works.
    assert run(**args)['horizon_hours'] == 6


def test_selection_refuses_a_duplicate_pack(evidence, tmp_path):
    from household.calibrated_receipt_selection import write_receipt_selection

    tmp_path.chmod(0o700)
    destination = tmp_path/'packed'
    _, _, manifest = _pack(evidence, destination)
    ref = {'directory': str(destination), 'manifest_sha256': manifest}
    with pytest.raises(ValueError, match='unique external'):
        write_receipt_selection(owner_store=evidence[0], packs=[ref, ref],path=tmp_path/'selection.json')
    assert not (tmp_path/'selection.json').exists()


def test_shared_busy_cycle_reuses_packets_with_selected_receipt(scheduled, tmp_path, monkeypatch):
    import time
    import component_household_worker
    import household_calibrated_score as scorer
    import household_capture
    from household.calibrated_receipt_selection import write_receipt_selection
    from household.multiday_schedule import run
    from household import shared_energy_schedule

    args, data, calls = scheduled
    owner = args['owner_store']
    first = run(**args)
    assert first['horizon_hours'] == 1
    marker_file, = (owner/'forecasts').glob('*.multiday-retention-v2.json')
    marker = loads(marker_file.read_bytes())
    tmp_path.chmod(0o700)
    destination = tmp_path/'packed'
    original, _, manifest = _pack((owner, marker_file, marker), destination)
    path = tmp_path/'selection.json'
    info = write_receipt_selection(owner_store=owner, path=path,
        packs=[{'directory': str(destination), 'manifest_sha256': manifest}])
    original.rename(original.with_suffix('.saved.original'))
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(component_household_worker, 'capacity', lambda *a, **kw: None)
    monkeypatch.setattr(household_capture, '_connection', lambda *a, **kw: pytest.fail('live reader configured'))
    monkeypatch.setattr(shared_energy_schedule, 'retained_source_packets',
                        lambda **kw: (data['hour_sources']['6'], data['endpoint_sources']['6']))

    outcome = scorer._candidate_work(state=owner, clock=args['clock_now'], guard=lambda: None,
        deadline=time.monotonic()+60, source_reads=2,shared_store=tmp_path/'shared',
        receipt_selection=(path,info['manifest_sha256']))
    assert outcome['status']=='candidate_outcome_retained' and outcome['horizon_hours']==6
    assert outcome['source_packets_reused']==2 and outcome['source_queries']==0
    assert outcome['receipt_selection_id']==info['selection_id']
    assert calls==[('soc', 1)] and not original.exists()


def test_candidate_validation_is_reused_only_within_scope_and_reopens_custody(evidence, tmp_path, monkeypatch):
    from household import calibrated_multiday_pack as pack_api
    from household.calibrated_receipt_selection import ReceiptSelection, write_receipt_selection

    owner, marker_path, marker = evidence
    marker_pin = sha256(marker_path.read_bytes()).hexdigest()
    directory = tmp_path / 'pack'
    packed = write_receipt_pack(owner_store=owner,
        markers=[dict(path=str(marker_path), bytes_sha256=marker_pin)], directory=directory)
    selection_path = tmp_path / 'selected.json'
    selected = write_receipt_selection(owner_store=owner, path=selection_path,
        packs=[dict(directory=str(directory), manifest_sha256=packed['manifest_sha256'])])
    reader = ReceiptSelection(selection_path, manifest_sha256=selected['manifest_sha256'], owner_store=owner)
    original = pack_api.validate_retention
    calls = []

    def validate(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(pack_api, 'validate_retention', validate)
    with pack_api.retained_candidate_validations():
        first = reader.read_candidate(owner, marker_path, marker_pin, lambda: None)
        second = reader.read_candidate(owner, marker_path, marker_pin, lambda: None)
        assert first[:2] == second[:2]
        assert len(calls) == 1
    with pack_api.retained_candidate_validations():
        reader.read_candidate(owner, marker_path, marker_pin, lambda: None)
        assert len(calls) == 2
        package = Path(marker['runtime_source_path'])
        package.write_bytes(package.read_bytes() + b'\n')
        with pytest.raises(ValueError, match='retained replay companion changed'):
            reader.read_candidate(owner, marker_path, marker_pin, lambda: None)
        assert len(calls) == 2
