"""Private audit copies are dated evidence, never live collection leases."""
from datetime import datetime,timezone
from pathlib import Path
from hashlib import sha256
import fcntl,os,stat
import pytest
from household.codec import canonical,loads
from household.state_archive_catalog import capture,signature
from household.state_publication import publish_household_state,read_current
import test_household_state_publication as publication_fixture
from household.state_archive_snapshot import capture_snapshot,verify_snapshot


@pytest.fixture
def original(tmp_path):
    root=tmp_path/'original';p=publication_fixture.Publication();a=p.state()
    publish_household_state(a,store=root,expected_current_id=None,guard=lambda:None,
        confirm_publication=True,clock_now=lambda:datetime(2026,10,31,12,0,1,tzinfo=timezone.utc))
    return root


def originals(root):
    return {p.relative_to(root).as_posix():(p.read_bytes(),signature(p)) for p in root.rglob('*') if p.is_file()}


def test_snapshot_exact_bytes_and_metadata_preservation(original,tmp_path):
    before=originals(original);destination=tmp_path/'evidence'
    result=capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)
    assert result==verify_snapshot(destination)
    assert originals(original)==before
    assert result['source_lease_active'] is False and result['collection_authorized'] is False
    assert result['source_archive_modified'] is False and result['live_consumer_inventory_qualified'] is False
    archive=destination/'archive'
    assert set(before)==set(result['file_sha256'])
    for name,(raw,meta) in before.items():
        copied=archive/name
        assert copied.read_bytes()==raw and result['file_sha256'][name]==sha256(raw).hexdigest()
        assert copied.stat().st_nlink==1 and copied.stat().st_ino!=meta[1]
        assert stat.S_IMODE(copied.stat().st_mode)==0o600
    assert all(stat.S_IMODE(p.stat().st_mode)==0o700 for p in [destination,archive,*[p for p in archive.iterdir() if p.is_dir()]])


def test_cache_release_and_sync_apply_only_to_private_audit_files(original,tmp_path,monkeypatch):
    destination=tmp_path/'evidence';before=originals(original);advised=[];synced=[]
    advise=os.posix_fadvise;sync=os.fdatasync
    def release(fd,start,length,advice):
        path=Path(os.readlink('/proc/self/fd/'+str(fd)))
        assert path.is_relative_to(destination) and not path.is_relative_to(original)
        assert (start,length,advice)==(0,0,os.POSIX_FADV_DONTNEED)
        advised.append(path);return advise(fd,start,length,advice)
    def durable(fd):
        path=Path(os.readlink('/proc/self/fd/'+str(fd)));assert path.is_relative_to(destination)
        synced.append(path);return sync(fd)
    monkeypatch.setattr(os,'posix_fadvise',release);monkeypatch.setattr(os,'fdatasync',durable)
    result=capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)
    assert advised and synced and originals(original)==before
    expected={destination/'archive'/name for name in result['file_sha256']}
    assert expected<=set(advised) and expected<=set(synced)
    assert verify_snapshot(destination)==result


def test_later_publication_cannot_change_dated_snapshot(original,tmp_path):
    destination=tmp_path/'evidence';result=capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)
    archive=destination/'archive';before=originals(archive);old=read_current(original)
    publish_household_state(publication_fixture.Publication().state(old),store=original,expected_current_id=old['state_id'],guard=lambda:None)
    assert verify_snapshot(destination)==result and originals(archive)==before
    assert read_current(archive)==old and read_current(original)!=old


def test_private_catalog_preserves_literal_custody_edges(original,tmp_path):
    destination=tmp_path/'evidence';expected=capture(original)
    capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)
    actual=capture(destination/'archive')
    compare=lambda c:{r['path']:{k:r[k] for k in ['id','bytes','bytes_sha256','schema','required_paths','dependencies','historical_paths','historical_links','state_bytes_sha256']} for r in c['objects']}
    assert compare(expected)==compare(actual) and expected['current_id']==actual['current_id']
    assert not actual['execution_authorized']


def test_busy_writer_refuses_before_output_creation(original,tmp_path):
    destination=tmp_path/'evidence';before=originals(original)
    with (original/'publication.lock').open('rb') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)
    assert not destination.exists() and originals(original)==before


def test_source_lock_released_before_private_inventory(original,tmp_path,monkeypatch):
    import household.state_archive_snapshot as api
    begin=api.begin_capture;observed=[];destination=tmp_path/'evidence'
    def inspect(path,**options):
        if Path(path)==destination/'archive':
            with (original/'publication.lock').open('rb') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);observed.append(True)
        return begin(path,**options)
    monkeypatch.setattr(api,'begin_capture',inspect)
    capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)
    assert observed


@pytest.mark.parametrize('damage',['bytes','same_bytes_rewrite','missing','extra','manifest'])
def test_changed_or_incomplete_private_evidence_refused(original,tmp_path,damage):
    destination=tmp_path/'evidence';capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)
    target=destination/'archive/current.json';raw=target.read_bytes()
    if damage=='bytes':target.write_bytes(raw+b' ')
    elif damage=='same_bytes_rewrite':target.write_bytes(raw)
    elif damage=='missing':target.unlink()
    elif damage=='extra':(destination/'archive'/('.state-'+'a'*32)).write_bytes(raw)
    else:(destination/'SNAPSHOT.json').unlink()
    with pytest.raises((ValueError,OSError)):verify_snapshot(destination)


@pytest.mark.parametrize('where',['root','child','parent','existing'])
def test_invalid_destination_refused_before_source_capture(original,tmp_path,where,monkeypatch):
    import household.state_archive_snapshot as api
    def forbidden(*a,**kw):pytest.fail('source inventory before destination check')
    monkeypatch.setattr(api,'begin_capture',forbidden)
    destination={'root':original,'child':original/'evidence','parent':original.parent,'existing':tmp_path/'existing'}[where]
    if where=='existing':destination.mkdir()
    with pytest.raises(ValueError):capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)


def test_cancelled_copy_has_no_completed_manifest_and_releases_lock(original,tmp_path):
    destination=tmp_path/'evidence';before=originals(original)
    def stop():
        if destination.exists():raise TimeoutError('existing job deadline')
    with pytest.raises(TimeoutError):capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2,guard=stop)
    assert not (destination/'SNAPSHOT.json').exists() and originals(original)==before
    with (original/'publication.lock').open('rb') as lock:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)


def test_source_mutation_never_yields_completed_snapshot(original,tmp_path):
    destination=tmp_path/'evidence';changed=[]
    def mutate():
        if destination.exists() and not changed:
            path=original/'current.json';path.write_bytes(path.read_bytes()+b' ');changed.append(True)
    with pytest.raises(ValueError,match='changed'):capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2,guard=mutate)
    assert changed and not (destination/'SNAPSHOT.json').exists()


@pytest.mark.parametrize('budget',[True,0,4*1024**3+1])
def test_invalid_budget_refused_before_output(original,tmp_path,budget):
    with pytest.raises(ValueError):capture_snapshot(original,destination=tmp_path/'evidence',maximum_store_bytes=budget)
    assert not (tmp_path/'evidence').exists()


def test_insufficient_disk_or_explicit_budget_refuses_without_output(original,tmp_path,monkeypatch):
    import household.state_archive_snapshot as api
    from types import SimpleNamespace
    destination=tmp_path/'evidence'
    with pytest.raises(ValueError,match='budget'):capture_snapshot(original,destination=destination,maximum_store_bytes=1)
    monkeypatch.setattr(api.shutil,'disk_usage',lambda p:SimpleNamespace(free=1))
    with pytest.raises(ValueError,match='reserve'):capture_snapshot(original,destination=destination,maximum_store_bytes=1024**2)
    assert not destination.exists()
