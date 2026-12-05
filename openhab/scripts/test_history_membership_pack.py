from hashlib import sha256

import pytest

from household.codec import canonical
from household.state_history_catalog import _membership_page
from household.state_history_membership_pack import HistoryMembershipPack, MANIFEST, SCHEMA
from household.state_storage import _write_new
from household.weather_blob_pack import write_pack
from household.weather_originals import encode_input_blob


def create_archive(tmp_path):
    catalog = tmp_path / 'catalog'
    catalog.mkdir(mode=0o700)
    members = catalog / 'membership'
    members.mkdir(mode=0o700)
    archive = tmp_path / 'archive'
    archive.mkdir(mode=0o700)
    originals = tmp_path / 'originals'
    originals.mkdir(mode=0o700)
    pages = {}
    for member in ('11' * 32, '22' * 32, '33' * 32):
        source = canonical({'ids': [member]})
        pin = sha256(source).hexdigest()
        wrapped = encode_input_blob(source)
        path = originals / (pin + '.json')
        _write_new(path, wrapped)
        pages[pin] = (member, path, sha256(wrapped).hexdigest())
    manifest = dict(schema=SCHEMA, catalog=str(catalog), packs=[], collection_authorized=False)
    for ordinal, (pin, (_, path, wrapper_pin)) in enumerate(sorted(pages.items())):
        pack_name = f'pack-{ordinal:03d}'
        pack = write_pack([dict(path=str(path), bytes_sha256=wrapper_pin)],
                          directory=archive / pack_name)
        manifest['packs'].append(dict(directory=pack_name, objects=1, first=pin, last=pin,
                                      manifest_sha256=pack['manifest_sha256']))
    return catalog, archive, manifest, pages


def open_archive(archive, catalog, manifest):
    raw = canonical(manifest)
    _write_new(archive / MANIFEST, raw)
    return HistoryMembershipPack(archive, catalog=catalog, manifest_sha256=sha256(raw).hexdigest())


def test_packed_membership_restores_only_missing_loose_bytes(tmp_path):
    catalog, archive, manifest, pages = create_archive(tmp_path)
    reader = open_archive(archive, catalog, manifest)
    for pin, (member, _, _) in sorted(pages.items()):
        assert _membership_page(catalog / 'membership', member[:2], pin, membership_pack=reader) == [member]
    assert len(reader._opened) == 2
    assert not list((catalog / 'membership').iterdir())
    with pytest.raises(ValueError, match='differs from its identity'):
        _membership_page(catalog / 'membership', '00', pin, membership_pack=reader)
    _write_new(catalog / 'membership' / (pin + '.json'), canonical({'ids': ['00' * 32]}))
    with pytest.raises(ValueError, match='differs from its identity'):
        _membership_page(catalog / 'membership', member[:2], pin, membership_pack=reader)


def test_overlap_or_changed_range_cannot_route_to_the_wrong_pack(tmp_path):
    catalog, archive, manifest, _ = create_archive(tmp_path)
    first, second, _ = manifest['packs']
    second['first'] = first['first']
    with pytest.raises(ValueError, match='ordered disjoint'):
        open_archive(archive, catalog, manifest)
