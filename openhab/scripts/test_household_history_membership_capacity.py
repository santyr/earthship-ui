from hashlib import sha256

import pytest

from household import state_history_catalog as catalog
from household.state_history import MAX_HISTORY_PROFILE_OBJECTS
from household.state_storage import MAX_OBJECTS


def test_membership_pages_use_the_explicit_storage_bound(monkeypatch, tmp_path):
    assert catalog.MAX_MEMBERSHIP_STORE_PAGES == MAX_HISTORY_PROFILE_OBJECTS > MAX_OBJECTS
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
