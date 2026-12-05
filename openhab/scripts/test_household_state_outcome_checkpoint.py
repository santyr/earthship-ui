"""Reader-first outcome checkpoint compatibility and custody tests."""
from hashlib import sha256

import pytest

from household.codec import identity, loads
from household.state_archive_catalog import _summary
from household.state_contracts import seal, validate_household_state
from household.state_outcome_checkpoint import (
    MAX_REPORTS, PAGE_SIZE, STATUS, encode_checkpoint, read_checkpoint,
)
from household.state_publication import assemble_household_state, publish_household_state, read_current
from household.weather_originals import encode_input_blob
from test_household_state_contracts import NOW, snapshot

EARLIER = '2026-10-31T11:00:00+00:00'
FUTURE = '2026-10-31T12:01:00+00:00'
AVAILABLE = {'available': True, 'reason': None}


def report(index, *, owner='shared_energy', horizon=None):
    return dict(owner=owner, horizon_hours=horizon, issued_at=EARLIER, confirmed_at=EARLIER,
                assessed_at=NOW, origin_id=f'{index:064x}', state_id='a'*64, snapshot_id='b'*64,
                score_file_sha256=sha256(str(index).encode()).hexdigest())


def write_blobs(root, checkpoint, pages):
    folder = root / 'weather-blobs'
    folder.mkdir(mode=0o700, exist_ok=True)
    originals = {**pages, sha256(checkpoint).hexdigest(): checkpoint}
    for pin, raw in originals.items():
        path = folder / f'{pin}.json'
        path.touch(mode=0o600)
        path.write_bytes(encode_input_blob(raw))
    return sha256(checkpoint).hexdigest()


def state():
    return assemble_household_state(snapshot=snapshot([]), forecast=None, advisories=None,
        history=dict(event_count=2, event_watermark='a'*64, outcome_count=0, outcome_watermark=None),
        applicability={}, previous_state=None, now=NOW, history_checkpoint=True)


def with_outcomes(legacy, *, count=1, watermark='b'*64, status=AVAILABLE):
    candidate = {key: value for key, value in legacy.items() if key != 'state_id'}
    candidate['history'] = dict(legacy['history'], outcome_count=count, outcome_watermark=watermark)
    candidate['component_status'] = dict(legacy['component_status'])
    if status is not None:
        candidate['component_status'][STATUS] = status
    return seal(candidate, 'state_id')


def test_reader_compatibility_and_closed_public_summary(tmp_path):
    legacy = state()
    assert validate_household_state(legacy, now=NOW) == legacy
    new = with_outcomes(legacy)
    assert validate_household_state(new, now=NOW) == new
    paths, _, _ = _summary('objects', new, new['state_id'])
    assert 'weather-blobs/' + 'b'*64 + '.json' in paths
    for config in (
        dict(status=None), dict(count=0), dict(count=MAX_REPORTS + 1),
        dict(count=True), dict(watermark=None), dict(watermark=37),
        dict(status={'available': False, 'reason': 'not_available'}),
    ):
        with pytest.raises(ValueError):
            validate_household_state(with_outcomes(legacy, **config), now=NOW)
    publish_household_state(legacy, store=tmp_path, expected_current_id=None, guard=lambda: None)
    successor = assemble_household_state(snapshot=legacy['snapshot'], forecast=None, advisories=None,
        history=legacy['history'], applicability={}, previous_state=legacy, now=NOW)
    with pytest.raises(ValueError, match='qualified score owner retention'):
        publish_household_state(with_outcomes(successor), store=tmp_path,
                                expected_current_id=legacy['state_id'], guard=lambda: None)
    assert read_current(tmp_path) == legacy


def test_original_pages_reopen_without_mutable_owner_indexes(tmp_path):
    reports = [report(index) for index in range(PAGE_SIZE + 1)]
    reports.append(report(PAGE_SIZE + 1, owner='shared_thermal', horizon=6))
    checkpoint, pages = encode_checkpoint(reports, captured_at=NOW)
    assert encode_checkpoint(list(reversed(reports)), captured_at=NOW) == (checkpoint, pages)
    watermark = write_blobs(tmp_path, checkpoint, pages)
    document, readback = read_checkpoint(tmp_path, watermark, count=len(reports), known_at=NOW, guard=lambda: None)
    assert readback == reports and document == loads(checkpoint)
    for pin, raw in pages.items():
        paths, external, _ = _summary('weather-blobs', loads(encode_input_blob(raw)), pin)
        assert paths == []  # Score owner controls retention of the original forecast parents.
        assert ('shared_energy_outcome_state', 'a'*64) in external
        for row in loads(raw)['reports']:
            assert (row['owner']+'_outcome_reference', identity(row)) in external
    with pytest.raises(ValueError, match='count or knowledge time'):
        read_checkpoint(tmp_path, watermark, count=len(reports) - 1, known_at=NOW, guard=lambda: None)
    with pytest.raises(ValueError, match='count or knowledge time'):
        read_checkpoint(tmp_path, watermark, count=len(reports), known_at=EARLIER, guard=lambda: None)
    page = tmp_path / 'weather-blobs' / f'{next(iter(pages))}.json'
    page.write_bytes(encode_input_blob(b'{}'))
    with pytest.raises(ValueError, match='blob differs'):
        read_checkpoint(tmp_path, watermark, count=len(reports), known_at=NOW, guard=lambda: None)


def test_future_duplicate_and_unknown_originals_are_refused():
    original = report(0)
    for invalid in (
        [original, original], [dict(original, assessed_at=FUTURE)],
        [dict(original, owner='unknown')], [dict(original, horizon_hours=True)],
        [original, dict(report(1), score_file_sha256=original['score_file_sha256'])],
        [dict(original, confirmed_at=FUTURE)], [original] * (MAX_REPORTS + 1),
    ):
        with pytest.raises(ValueError):
            encode_checkpoint(invalid, captured_at=NOW)
