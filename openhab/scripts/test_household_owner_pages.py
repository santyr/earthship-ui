import os
import pytest

from household import state_archive_owner_pages as pages
from household.codec import loads
from household.state_archive_owner_inventory import capture_calibrated_owner


@pytest.fixture
def owner(tmp_path):
    root = tmp_path / 'owner'
    root.mkdir(mode=0o700)
    bucket = root / 'outcomes'
    bucket.mkdir(mode=0o700)
    for i in range(5):
        path = bucket / (f'{i:064x}' + '.multiday-outcomes-v1.json.gz')
        path.write_bytes(bytes([i]))
        path.chmod(0o600)
    return root


def capture(root):
    return pages.capture_owner_pages(root, archive_policy=pages.NAMESPACE_RECOVERY_POLICY, guard=lambda: None)


def test_matches_original_inventory_across_pages(owner, monkeypatch):
    monkeypatch.setattr(pages, 'PAGE_FILES', 2)
    reference = capture_calibrated_owner(owner, archive_policy=pages.NAMESPACE_RECOVERY_POLICY)
    manifest, encoded = capture(owner)
    assert len(encoded) == 3
    assert [r for p in encoded for r in loads(p)['objects']] == reference['objects']
    for field in ('counts', 'total_bytes', 'entries', 'directories', 'execution_authorized'):
        assert manifest[field] == reference[field]
    assert capture(owner) == (manifest, encoded)


@pytest.mark.parametrize('limit,reason', [((5, 100), 'entry'), ((10, 4), 'byte')])
def test_total_reservation_includes_directories(owner, monkeypatch, limit, reason):
    monkeypatch.setattr(pages, 'archive_limits', lambda p: limit)
    with pytest.raises(ValueError, match=reason):
        capture(owner)


def test_manifest_limit(owner, monkeypatch):
    monkeypatch.setattr(pages, 'TOTAL_METADATA', 80)
    with pytest.raises(ValueError, match='metadata'):
        capture(owner)


def test_mutation_across_pages(owner, monkeypatch):
    original = pages.original_sha256
    first = min((owner / 'outcomes').iterdir())
    last = max((owner / 'outcomes').iterdir())
    def change(path, **kwargs):
        if path == last:
            first.write_bytes(b'new')
        return original(path, **kwargs)
    monkeypatch.setattr(pages, 'PAGE_FILES', 1)
    monkeypatch.setattr(pages, 'original_sha256', change)
    with pytest.raises(ValueError, match='original changed'):
        capture(owner)


def test_no_aliases(owner):
    os.link(next((owner / 'outcomes').iterdir()), owner / 'alias')
    with pytest.raises(ValueError):
        capture(owner)


def test_unknown_policy_before_scan(owner):
    with pytest.raises(ValueError, match='explicit'):
        pages.capture_owner_pages(owner, archive_policy='other', guard=lambda: pytest.fail('scanned'))
