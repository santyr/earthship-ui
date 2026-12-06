"""Check the independently bounded packed routing index."""
from hashlib import sha256

import pytest

from household import weather_blob_pack as pack
from household.codec import canonical, identity


def write_fixture(directory, route_count):
    path = directory / 'routes.json'
    body = dict(schema=pack.CUSTODY_INDEX_SCHEMA, original_store=str(directory),
                partitions=[dict(path=str(directory / 'custody.json'), sha256='a' * 64)],
                routes={f'{number:064x}': 0 for number in range(route_count)},
                collection_authorized=False)
    body['index_id'] = identity(body)
    raw = canonical(body)
    path.write_bytes(raw)
    path.chmod(0o600)
    return path, sha256(raw).hexdigest(), len(raw)


def test_index_limit_admits_twenty_eight_day_routes(tmp_path):
    count = pack.MAX_ROUTED_BLOBS
    path, checksum, size = write_fixture(tmp_path, count)
    assert pack.MAX_FILE < size <= pack.MAX_CUSTODY_INDEX_BYTES
    index = pack.PackedWeatherBlobIndex(path, index_sha256=checksum)
    assert len(index._routes) == count
    assert index.covers(tmp_path, f'{count - 1:064x}')
    assert not index.covers(tmp_path, f'{count:064x}')
    assert not index._opened


def test_index_limit_rejects_more_routes(tmp_path):
    path, checksum, size = write_fixture(tmp_path, pack.MAX_ROUTED_BLOBS + 1)
    assert size < pack.MAX_CUSTODY_INDEX_BYTES
    with pytest.raises(ValueError, match='closed bounded private weather routing table'):
        pack.PackedWeatherBlobIndex(path, index_sha256=checksum)


def test_index_byte_limit_is_independent_and_bounded(tmp_path):
    path = tmp_path / 'oversized.json'
    with path.open('xb') as stream:
        stream.truncate(pack.MAX_CUSTODY_INDEX_BYTES + 1)
    path.chmod(0o600)
    with pytest.raises(ValueError):
        pack.PackedWeatherBlobIndex(path, index_sha256='a' * 64)
    assert pack.MAX_FILE == 16 * 1024**2
    assert pack.MAX_OPEN_PARTITIONS == 2
