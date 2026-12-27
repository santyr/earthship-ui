from hashlib import sha256

import pytest

from household import state_history_catalog as catalog
from household.state_history import MAX_HISTORY_PROFILE_OBJECTS
from household.state_storage import MAX_OBJECTS


def test_membership_pages_use_the_explicit_storage_bound(monkeypatch, tmp_path):
    assert catalog.MAX_MEMBERSHIP_STORE_PAGES == 4 * MAX_HISTORY_PROFILE_OBJECTS > MAX_OBJECTS
    monkeypatch.setattr(catalog, 'MAX_MEMBERSHIP_STORE_PAGES', 2)
    documents = catalog._membership_documents(['0' * 64, '1' * 64])
    catalog._publish_membership(tmp_path, documents, lambda: None)
    directory = tmp_path / 'membership'
    before = {path.name: (sha256(path.read_bytes()).hexdigest(), path.stat().st_ino)
              for path in directory.iterdir()}
    assert len(before) == 2
    catalog._publish_membership(tmp_path, documents, lambda: None)
    too_many = catalog._membership_documents(['0' * 64, '1' * 64, '2' * 64])
    with pytest.raises(ValueError, match='object-count budget exhausted'):
        catalog._publish_membership(tmp_path, too_many, lambda: None)
    assert {path.name: (sha256(path.read_bytes()).hexdigest(), path.stat().st_ino)
            for path in directory.iterdir()} == before


def test_membership_page_bytes_remain_separately_bounded(monkeypatch, tmp_path):
    monkeypatch.setattr(catalog, 'MAX_MEMBERSHIP_STORE_BYTES', 1)
    documents = catalog._membership_documents(['0' * 64])
    with pytest.raises(ValueError, match='membership budget exhausted'):
        catalog._publish_membership(tmp_path, documents, lambda: None)
    assert list((tmp_path / 'membership').iterdir()) == []


def test_segmented_membership_admits_next_prefix_but_not_unbounded_growth(tmp_path, monkeypatch):
    """Stream a full old segment without creating 32k files on every test run."""
    from household import state_storage
    from itertools import repeat
    directory = tmp_path / 'membership'
    directory.mkdir(mode=0o700)
    prior = directory / ('a' * 64 + '.json')
    prior.write_bytes(b'{}')
    old_count = MAX_HISTORY_PROFILE_OBJECTS

    def inventory(root, limit):
        assert root == directory
        if old_count > limit:
            raise ValueError('state archive object-count budget exhausted')
        return repeat(prior.name, old_count)

    monkeypatch.setattr(state_storage, '_scan_names', inventory)
    docs = catalog._membership_documents(['1' * 64])
    catalog._publish_membership(tmp_path, docs, lambda: None)
    assert catalog._membership_page(directory, '11', docs['11'][0]) == ['1' * 64]
    old_count = catalog.MAX_MEMBERSHIP_STORE_PAGES
    with pytest.raises(ValueError, match='object-count budget exhausted'):
        catalog._publish_membership(tmp_path, catalog._membership_documents(['2' * 64]), lambda: None)
    assert len(list(directory.iterdir())) == 2


def test_membership_charges_existing_packed_bytes_at_segment_boundary(tmp_path):
    class Archive:
        def read(self, *args, **kwargs):
            raise FileNotFoundError()

        def storage_bytes(self, directory, *, guard):
            guard()
            return used

    docs = catalog._membership_documents(['1' * 64])
    assert catalog.MAX_MEMBERSHIP_STORE_BYTES == 1024 * 1024**2
    used = catalog.MAX_MEMBERSHIP_STORE_BYTES - len(docs['11'][1]) + 1
    with pytest.raises(ValueError, match='membership budget exhausted'):
        catalog._publish_membership(tmp_path, docs, lambda: None, membership_pack=Archive())
    used -= 1
    catalog._publish_membership(tmp_path, docs, lambda: None, membership_pack=Archive())
    assert len(list((tmp_path / 'membership').iterdir())) == 1
