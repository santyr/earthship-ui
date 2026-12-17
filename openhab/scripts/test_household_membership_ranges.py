"""Membership archiving must cover every page accepted by the operating writer."""
from hashlib import sha256

import pytest

from household import state_history_catalog as history
from household import state_history_membership_pack as membership
from household import state_history_membership_rollover as exchange
from household import weather_blob_pack as weather
from household.codec import canonical
from household.state_history import MAX_HISTORY_PROFILE_OBJECTS
from household.state_storage import _write_new, MAX_DIRECTORY_OBJECTS


def make_source(tmp_path, count):
    catalog = tmp_path / 'catalog'
    catalog.mkdir(mode=0o700)
    for name in ('checkpoints', 'membership'):
        (catalog / name).mkdir(mode=0o700)
    pages = history._membership_documents([f'{i:02x}' + 'b'*62 for i in range(count)])
    history._publish_membership(catalog, pages, lambda: None)
    raw = canonical(dict(schema=history.CHECKPOINT_SCHEMA, catalog_sha256='c'*64,
                         active_history=dict(event_count=count, event_watermark='e'*64,
                                             outcome_count=0, outcome_watermark=None),
                         pages={prefix:pin for prefix,(pin,_) in pages.items()}))
    _write_new(catalog / 'checkpoints' / (sha256(raw).hexdigest()+'.json'), raw)
    return catalog, pages


def test_writer_output_reopens_above_the_weather_pack_limit(tmp_path, monkeypatch):
    # Use small data blocks for the physical round trip. Do not replace the
    # history archive reader, manifest/payload verification, or membership lookup.
    sufficient = weather.MAX_CUSTODY_PACKS + 1
    catalog, pages = make_source(tmp_path, sufficient)
    monkeypatch.setattr(membership, 'MAX_OBJECTS_PER_PACK', 1)
    dest = tmp_path / 'archive'
    guard = lambda: None
    result = membership.write_membership_archive(catalog, output=dest, guard=guard)
    assert result['packs'] == sufficient
    reader = membership.HistoryMembershipPack(dest, catalog=catalog, manifest_sha256=result['manifest_sha256'])
    reader.verify(guard=guard)
    assert reader.membership_identities(guard=guard) == {pin for pin, _ in pages.values()}
    for pin, raw in pages.values():
        assert reader.read(catalog/'membership', pin) == raw
    assert len(reader._opened) == membership.MAX_OPEN_PACKS == 2
    assert reader.retained == ()
    assert weather.MAX_CUSTODY_PACKS == 64


def manifest_for(catalog, n):
    return canonical(dict(schema=membership.SCHEMA, catalog=str(catalog), collection_authorized=False,
        packs=[dict(directory=f'pack-{k:03d}', manifest_sha256='8'*64,
                    first=f'{k:04x}'+'0'*60, last=f'{k:04x}'+'f'*60, objects=weather.MAX_OBJECTS_PER_PACK)
               for k in range(n)]))


@pytest.mark.parametrize('extra', [0,1])
def test_manifest_bound_matches_full_ledger_allowance(tmp_path, extra):
    catalog, _ = make_source(tmp_path, 1)
    expected = 3 * MAX_HISTORY_PROFILE_OBJECTS
    assert history.MAX_MEMBERSHIP_STORE_PAGES == expected <= MAX_DIRECTORY_OBJECTS
    dest = tmp_path / 'archive'
    dest.mkdir(mode=0o700)
    raw = manifest_for(catalog, expected // weather.MAX_OBJECTS_PER_PACK + extra)
    _write_new(dest / membership.MANIFEST, raw)
    params = dict(catalog=catalog, manifest_sha256=sha256(raw).hexdigest())
    if extra:
        with pytest.raises(ValueError,match='archive'):
            membership.HistoryMembershipPack(dest, **params)
    else:
        # Metadata alone is sufficient to test manifest parsing. This is not a
        # verified payload. The actual packed file round trip is covered above.
        reader = membership.HistoryMembershipPack(dest, **params)
        assert sum(r['objects'] for r in reader._rows) == expected
        with pytest.raises(FileNotFoundError):
            reader.verify(guard=lambda: None)


def test_writer_refuses_unreadable_seal_before_encoding(tmp_path, monkeypatch):
    catalog,_=make_source(tmp_path, 3)
    monkeypatch.setattr(membership, 'MAX_OBJECTS_PER_PACK', 1)
    monkeypatch.setattr(membership, 'MAX_MEMBERSHIP_PACKS', 2)
    output=tmp_path/'bad'
    with pytest.raises(ValueError,match='pack count'):
        membership.write_membership_archive(catalog, output=output, guard=lambda:None)
    assert not (output/membership.MANIFEST).exists()
    assert not (output/'pack-000').exists()


def test_rollover_intent_can_hold_two_inventory_maps():
    # A saved intent holds a map of original files and a map of the tail.
    entry=len(canonical({'a'*64:history.MAX_MEMBERSHIP_PAGE_BYTES}))-1
    assert 2 * entry * history.MAX_MEMBERSHIP_STORE_PAGES + 65536 <= exchange.MAX_JOURNAL_BYTES
    assert exchange.MAX_JOURNAL_BYTES <= 16*1024**2



def test_pack_count_cannot_override_a_smaller_catalog_budget(tmp_path, monkeypatch):
    catalog, _ = make_source(tmp_path, 1)
    output = tmp_path / 'archive'
    output.mkdir(mode=0o700)
    raw = manifest_for(catalog, 2)
    _write_new(output / membership.MANIFEST, raw)
    monkeypatch.setattr(history, 'MAX_MEMBERSHIP_STORE_PAGES', 2 * weather.MAX_OBJECTS_PER_PACK - 1)
    with pytest.raises(ValueError, match='bounded history membership archive required'):
        membership.HistoryMembershipPack(output, catalog=catalog, manifest_sha256=sha256(raw).hexdigest())


def test_successor_rotates_and_returns_above_the_weather_range_limit(tmp_path, monkeypatch):
    catalog, pages = make_source(tmp_path, weather.MAX_CUSTODY_PACKS + 1)
    guard = lambda: None

    def reader(role, result):
        return membership.HistoryMembershipPack(tmp_path / role, catalog=catalog,
                                                 manifest_sha256=result['manifest_sha256'])

    old = reader('old', membership.write_membership_archive(catalog, output=tmp_path / 'old', guard=guard))
    # Split only the new output into tiny packs. Return reopens the
    # original 65-page predecessor against the normal page limit.
    with monkeypatch.context() as writer:
        writer.setattr(membership, 'MAX_OBJECTS_PER_PACK', 1)
        new = reader('new', membership.write_membership_archive(
            catalog, output=tmp_path / 'new', previous=old, guard=guard))
    assert len(old._rows) == 1 and len(new._rows) == 65
    new.require_handoff_from(old, guard=guard)
    new.verify(guard=guard)
    result = membership.write_membership_return(new, output=tmp_path / 'back', guard=guard)
    back = reader('back', result)
    back.require_handoff_from(new, guard=guard)
    back.verify(guard=guard)
    assert back.custody_head.manifest_sha256 == new.manifest_sha256
    assert back.membership_identities(guard=guard) == old.membership_identities(guard=guard)
    loose = catalog / 'membership'
    for pin, original in pages.values():
        assert back.read(loose, pin) == new.read(loose, pin) == original
    assert result['charged_bytes'] == (
        back.storage_bytes(loose, guard=guard) + exchange.membership_directory_bytes(loose, guard=guard))
    new.require_handoff_from(back, guard=guard)

def test_disposable_encodings_do_not_need_a_durable_write_per_page(tmp_path, monkeypatch):
    """The authoritative files still go through the fully synced writer."""
    import os
    from pathlib import Path

    catalog, pages = make_source(tmp_path, 16)
    saved = os.fdatasync
    synced = []

    def record(fd):
        path = Path(os.readlink(f'/proc/self/fd/{fd}'))
        synced.append(path)
        return saved(fd)

    monkeypatch.setattr(os, 'fdatasync', record)
    output = tmp_path / 'out'
    report = membership.write_membership_archive(catalog, output=output, guard=lambda: None)
    assert report['pages'] == len(pages)
    assert output / membership.MANIFEST in synced
    assert output / 'pack-000' / weather.MANIFEST in synced
    assert output / 'pack-000' / weather.DATA in synced
    assert any(p.parent.name == 'checkpoints' for p in synced)
    assert not any(p.parent.name.startswith('.encoding-') for p in synced)
    assert not list(output.glob('.encoding-*'))
    pack = membership.HistoryMembershipPack(output, catalog=catalog,
                                             manifest_sha256=report['manifest_sha256'])
    for pin, raw in pages.values():
        assert pack.read(catalog / 'membership', pin) == raw


def test_temp_corruption_can_never_seal_a_membership_manifest(tmp_path, monkeypatch):
    catalog, _ = make_source(tmp_path, 2)
    output = tmp_path / 'out'
    original = membership.write_pack

    def disturb(entries, **kwargs):
        from pathlib import Path
        sample = Path(entries[0]['path'])
        assert sample.stat().st_mode & 0o777 == 0o600
        assert sample.parent.stat().st_mode & 0o777 == 0o700
        value = sample.read_bytes()
        sample.write_bytes(bytes([value[0] ^ 1]) + value[1:])
        return original(entries, **kwargs)

    monkeypatch.setattr(membership, 'write_pack', disturb)
    with pytest.raises(ValueError, match='same retained weather blob bytes'):
        membership.write_membership_archive(catalog, output=output, guard=lambda: None)
    assert not list(output.glob('.encoding-*'))
    assert not (output / membership.MANIFEST).exists()
