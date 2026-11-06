"""Aggregate inventory can grow without enlarging a local retention plan."""
from hashlib import sha256
import pytest
from household.codec import canonical
from household.state_archive_catalog import capture, protected_plan
from household.state_archive_scan import begin_capture, capture_segment, MAX_SEGMENT_OBJECTS
from household.state_archive_catalog_pages import finish_capture, open_catalog
from household.state_publication import publish_household_state
from household.state_storage import MAX_OBJECTS
from test_household_state_publication import Publication
from test_household_archive_catalog_pages import original


def test_large_segmented_catalog_preserves_unknown_originals_and_local_plan_bound(tmp_path):
    store=tmp_path/'archive';state=Publication().state()
    publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None)
    folders=[store/'weather-blobs',store/'advice-originals']
    for folder in folders:folder.mkdir(mode=0o700,exist_ok=True)
    # Real private interrupted evidence, not fabricated valid replay records.
    # The catalog must retain its unknown semantics and literal bytes.
    for index in range(16384):
        path=folders[index%2]/('.interrupted-'+f'{index:032x}')
        path.write_bytes(b'?');path.chmod(0o600)
    sample=folders[0]/('.interrupted-'+32*'0');before=sample.stat()
    with pytest.raises(ValueError,match='catalog budget'):capture(store)
    index=begin_capture(store)
    assert len(index['files'])>MAX_OBJECTS==16384
    segments={};refs=[]
    for start in range(0,len(index['files']),MAX_SEGMENT_OBJECTS):
        stop=min(start+MAX_SEGMENT_OBJECTS,len(index['files']))
        raw=canonical(capture_segment(index,start=start,stop=stop))
        segments[start]=raw;refs.append(dict(start=start,stop=stop,bytes_sha256=sha256(raw).hexdigest()))
    view=finish_capture(index,segments=refs,segment_reader=lambda ref:segments[ref['start']],directory=tmp_path/'pages')
    reopened=open_catalog(tmp_path/'pages')
    assert reopened['catalog_id']==view['catalog_id'] and len(view['objects'])==len(index['files'])
    unknown=[r for r in view['objects'] if r['schema'] is None and '.interrupted-' in r['path']]
    assert len(unknown)==16384 and all(r['retain_until'] is None and not r['dependencies'] for r in unknown)
    assert not view['execution_authorized'] and not view['external_consumer_inventory_qualified']
    with pytest.raises(ValueError,match='bounded'):protected_plan(view,now=state['published_at'])
    assert sample.read_bytes()==b'?' and sample.stat().st_mtime_ns==before.st_mtime_ns


def test_segmented_aggregate_limit_still_refuses_complete_namespace(original,monkeypatch):
    import household.state_archive_scan as scanner
    flat,directory=original
    monkeypatch.setattr(scanner,'MAX_CATALOG_OBJECTS',len(flat['objects'])-1)
    with pytest.raises(ValueError,match='catalog budget'):scanner.begin_capture(flat['store'])
    assert capture(flat['store'])==flat and not directory.exists()


def test_paged_aggregate_limit_refuses_before_exposing_root(original,monkeypatch):
    import household.state_archive_catalog_pages as pages
    flat,directory=original
    monkeypatch.setattr(pages,'MAX_CATALOG_OBJECTS',len(flat['objects'])-1)
    with pytest.raises(ValueError,match='object bound'):pages.write_catalog(flat,directory=directory)
    assert not (directory/'CATALOG.json').exists()
    assert capture(flat['store'])==flat


def test_directory_bound_remains_independent_of_aggregate_inventory(original,monkeypatch):
    import household.state_storage as storage
    flat,directory=original
    monkeypatch.setattr(storage,'MAX_OBJECTS',1)
    with pytest.raises(ValueError,match='object-count budget'):begin_capture(flat['store'])
    assert not directory.exists()
