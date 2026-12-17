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


def test_writer_reuses_packed_pages_and_charges_bytes_before_adding_loose_pages(tmp_path, monkeypatch):
    from household import state_history_catalog as history

    catalog, archive, manifest, pages = create_archive(tmp_path)
    reader = open_archive(archive, catalog, manifest)
    directory = catalog / 'membership'
    member, _, _ = next(iter(pages.values()))
    old = canonical({'ids': [member]})
    paid_bytes = reader.storage_bytes(directory, guard=lambda: None)
    actual = sum(path.stat().st_size for path in archive.rglob('*') if path.is_file())
    assert paid_bytes == actual

    newer = canonical({'ids': ['ee' * 32]})
    new_pin = sha256(newer).hexdigest()
    documents = {member[:2]: (sha256(old).hexdigest(), old), 'ee': (new_pin, newer)}
    monkeypatch.setattr(history, 'MAX_MEMBERSHIP_STORE_BYTES', paid_bytes + len(newer) - 1)
    with pytest.raises(ValueError, match='membership budget exhausted'):
        history._publish_membership(catalog, documents, lambda: None, membership_pack=reader)
    assert list(directory.iterdir()) == []

    monkeypatch.setattr(history, 'MAX_MEMBERSHIP_STORE_BYTES', paid_bytes + len(newer))
    history._publish_membership(catalog, documents, lambda: None, membership_pack=reader)
    (one_page,) = directory.iterdir()
    assert one_page.name == new_pin + '.json'
    assert one_page.read_bytes() == newer


def test_packed_writer_recovers_if_checkpoint_commit_is_interrupted(tmp_path, monkeypatch):
    from household import state_history_catalog as history
    from household.state_history import HistoryStore
    from household.state_history_retention import capture_history_retention
    from test_household_state_history import fact

    catalog = tmp_path / 'catalog'
    catalog.mkdir(mode=0o700)
    older = HistoryStore(tmp_path / 'older')
    older.append_fact(fact())
    active = HistoryStore(tmp_path / 'active')
    options = dict(max_segments=3, guard=lambda: None)
    first = history.publish_history_catalog(
        catalog, active=older.directory, expected=None, previous_history=None, **options,
    )
    history.publish_history_catalog(
        catalog, active=active.directory, expected=first, previous_history=older.references(), **options,
    )
    with history.catalog_history_writer(catalog, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:01:00Z')], guard=options['guard'])
        old_checkpoint = writer.references()['event_watermark']
    loose = catalog / 'membership'
    (previous_page,) = loose.iterdir()
    previous_bytes = previous_page.read_bytes()
    archive = tmp_path / 'archive'
    archive.mkdir(mode=0o700)
    encoded = tmp_path / previous_page.name
    wrapped = encode_input_blob(previous_bytes)
    _write_new(encoded, wrapped)
    result = write_pack([dict(path=str(encoded), bytes_sha256=sha256(wrapped).hexdigest())],
                        directory=archive / 'pack-000')
    manifest = dict(schema=SCHEMA, catalog=str(catalog), collection_authorized=False, packs=[
        dict(directory='pack-000', objects=1, first=previous_page.stem, last=previous_page.stem,
             manifest_sha256=result['manifest_sha256']),
    ])
    reader = open_archive(archive, catalog, manifest)
    standby = tmp_path / 'standby-membership'
    loose.rename(standby)
    loose.mkdir(mode=0o700)
    options['membership_pack'] = reader
    actual_replace = history._replace

    def interrupt_checkpoint(path, *args, **kwargs):
        if path.parent == catalog / 'checkpoints':
            raise OSError('checkpoint commit interrupted')
        return actual_replace(path, *args, **kwargs)

    with monkeypatch.context() as injected:
        injected.setattr(history, '_replace', interrupt_checkpoint)
        with history.catalog_history_writer(catalog, **options) as writer:
            writer.append_facts([fact(at='2026-10-31T10:02:00Z')], guard=options['guard'])
            with pytest.raises(OSError, match='checkpoint commit interrupted'):
                writer.references()
    assert {p.stem for p in (catalog / 'checkpoints').glob('*.json')} == {old_checkpoint}
    (recovered_page,) = loose.iterdir()
    original_stat = recovered_page.stat()
    with history.catalog_history_writer(catalog, **options) as writer:
        new_checkpoint = writer.references()['event_watermark']
        assert writer.references()['event_watermark'] == new_checkpoint
    assert recovered_page.stat() == original_stat
    assert (standby / previous_page.name).read_bytes() == previous_bytes
    audit = capture_history_retention(catalog, watermarks={old_checkpoint, new_checkpoint}, **options)
    assert set(audit['checkpoints']) == {old_checkpoint, new_checkpoint}


def test_archive_preparation_preserves_checkpoint_and_never_seals_over_budget(tmp_path, monkeypatch):
    from household import state_history_catalog as history
    from household.state_history import HistoryStore
    from household.state_history_membership_pack import write_membership_archive
    from test_household_state_history import fact

    catalog = tmp_path / 'catalog'
    catalog.mkdir(mode=0o700)
    older = HistoryStore(tmp_path / 'older')
    older.append_fact(fact())
    active = HistoryStore(tmp_path / 'active')
    options = dict(max_segments=3, guard=lambda: None)
    original = history.publish_history_catalog(
        catalog, active=older.directory, expected=None, previous_history=None, **options,
    )
    history.publish_history_catalog(
        catalog, active=active.directory, expected=original, previous_history=older.references(), **options,
    )
    with history.catalog_history_writer(catalog, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:01:00Z')], guard=options['guard'])
        mark = writer.references()['event_watermark']
    page, = (catalog / 'membership').iterdir()
    raw = page.read_bytes()
    checkpoint = catalog / 'checkpoints' / (mark + '.json')
    archive = tmp_path / 'complete'
    result = write_membership_archive(catalog, output=archive, guard=options['guard'])
    assert result['pages'] == result['checkpoints'] == result['packs'] == 1
    assert result['collection_authorized'] is False
    assert (archive / 'checkpoints' / checkpoint.name).read_bytes() == checkpoint.read_bytes()
    reader = HistoryMembershipPack(archive, catalog=catalog, manifest_sha256=result['manifest_sha256'])
    assert reader.read(catalog / 'membership', page.stem) == raw
    assert page.read_bytes() == raw

    unsealed = tmp_path / 'budget-refusal'
    monkeypatch.setattr(history, 'MAX_MEMBERSHIP_STORE_BYTES', len(raw)-1)
    with pytest.raises(ValueError, match='archive byte budget exhausted'):
        write_membership_archive(catalog, output=unsealed, guard=options['guard'])
    assert not (unsealed / MANIFEST).exists()
    assert page.read_bytes() == raw
