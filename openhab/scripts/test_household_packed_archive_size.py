import pytest

from household import weather_originals
from household.packed_archive_rollover import BUCKETS


class StorageInventory:
    def __init__(self, paths):
        self.paths = paths

    def storage_inventory(self, store, *, guard):
        guard()
        return [(path, path.stat().st_size) for path in self.paths]


@pytest.fixture
def packed(tmp_path):
    store = tmp_path / 'archive'
    store.mkdir(mode=0o700)
    directories = ('objects', *BUCKETS)
    for directory in directories:
        (store / directory).mkdir(mode=0o700)
    ordinary = store / 'objects' / ('1' * 64 + '.json')
    original = store / BUCKETS[1] / ('2' * 64 + '.json')
    packed_file = tmp_path / 'pack'
    for file, value in ((ordinary, b'original state'), (original, b'original standby'),
                        (packed_file, b'original pack')):
        file.write_bytes(value)
        file.chmod(0o600)
    token = weather_originals._PACKED_ARCHIVE_ACCOUNTING.set(
        (store, StorageInventory([packed_file]), lambda: None, lambda: None))
    try:
        yield store, original, packed_file
    finally:
        weather_originals._PACKED_ARCHIVE_ACCOUNTING.reset(token)


def test_scalar_charge_matches_validated_inventory_and_reserve(packed, monkeypatch):
    store, _, _ = packed
    inventory = weather_originals.archive_inventory(store, reserve=2)
    assert len(inventory) == 3
    assert weather_originals.archive_size(store, reserve=2) == sum(size for _, size in inventory)
    monkeypatch.setattr(weather_originals, 'MAX_OBJECTS', 4)
    for read in (weather_originals.archive_size, weather_originals.archive_inventory):
        with pytest.raises(ValueError, match='object-count budget exhausted'):
            read(store, reserve=2)


def test_scalar_charge_validates_standby_member_metadata(packed):
    store, original, packed_file = packed
    original.unlink()
    original.symlink_to(packed_file)
    for read in (weather_originals.archive_size, weather_originals.archive_inventory):
        with pytest.raises(ValueError, match='private weather bucket original'):
            read(store)
