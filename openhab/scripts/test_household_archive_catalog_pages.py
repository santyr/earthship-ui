"""Catalog pages preserve original custody and never grant collection rights."""
from copy import deepcopy
from hashlib import sha256
import pytest
from household.codec import canonical,loads,identity
from household.state_archive_catalog import capture,revalidate,protected_plan
from household.state_archive_scan import begin_capture,capture_segment
from household.state_publication import publish_household_state
from household.state_fields import clock
import test_household_state_publication as publication_fixture
from household.state_archive_catalog_pages import write_catalog,open_catalog,finish_capture,MAX_FILE


@pytest.fixture
def original(tmp_path):
    store=tmp_path/'archive';p=publication_fixture.Publication();a=p.state();b=p.state(a)
    for state,previous in [(a,None),(b,a['state_id'])]:
        publish_household_state(state,store=store,expected_current_id=previous,guard=lambda:None,
            confirm_publication=True,clock_now=lambda:clock(b['published_at']))
    return capture(store),tmp_path/'pages'


def test_exact_logical_identity_rows_and_protected_plan(original):
    flat,path=original;before=canonical(flat)
    pages=write_catalog(flat,directory=path,page_rows=1)
    assert pages['catalog_id']==flat['catalog_id']
    assert list(pages['objects'])==flat['objects'] and canonical(flat)==before
    assert revalidate(pages) and open_catalog(path)['catalog_id']==flat['catalog_id']
    assert protected_plan(pages,now='2026-11-04T00:00:00Z')==protected_plan(flat,now='2026-11-04T00:00:00Z')
    assert all(p.stat().st_size<=MAX_FILE for p in path.iterdir())


def test_segmented_assembly_gives_exact_flat_identity(original):
    flat,path=original;index=begin_capture(flat['store']);refs=[];raw={}
    for start in range(0,len(index['files']),2):
        stop=min(start+2,len(index['files']));part=capture_segment(index,start=start,stop=stop)
        wire=canonical(part);raw[start]=wire;refs.append(dict(start=start,stop=stop,bytes_sha256=sha256(wire).hexdigest()))
    view=finish_capture(index,segments=refs,segment_reader=lambda ref:raw[ref['start']],directory=path,page_rows=1)
    assert view['catalog_id']==flat['catalog_id'] and list(view['objects'])==flat['objects']


@pytest.mark.parametrize('damage',['missing','bytes','same_bytes_rewrite','extra','manifest'])
def test_changed_or_missing_page_refuses_existing_view(original,damage):
    flat,path=original;view=write_catalog(flat,directory=path,page_rows=1)
    target=path/'page-0000.json';raw=target.read_bytes()
    if damage=='missing':target.unlink()
    elif damage=='bytes':target.write_bytes(raw+b' ')
    elif damage=='same_bytes_rewrite':target.write_bytes(raw)
    elif damage=='extra':(path/'extra.json').write_bytes(b'{}')
    else:(path/'CATALOG.json').write_bytes((path/'CATALOG.json').read_bytes()+b' ')
    with pytest.raises((ValueError,OSError)):revalidate(view)


@pytest.mark.parametrize('damage',['order','count','pin','dependency','state_pin','duplicate'])
def test_reidentified_but_inconsistent_page_set_cannot_open(original,damage):
    flat,path=original;write_catalog(flat,directory=path,page_rows=1)
    manifest=loads((path/'CATALOG.json').read_bytes())
    if damage=='order':manifest['pages'].reverse()
    elif damage=='count':manifest['object_count']+=1
    elif damage=='pin':manifest['pages'][0]['bytes_sha256']='f'*64
    else:
        target=path/'page-0000.json';page=loads(target.read_bytes());row=page['objects'][0]
        if damage=='dependency':row['dependencies']=['f'*64]
        elif damage=='state_pin':row['state_bytes_sha256']='f'*64
        else:page['objects'].append(deepcopy(row));manifest['pages'][0]['objects']+=1
        page['page_id']=identity({k:v for k,v in page.items() if k!='page_id'})
        wire=canonical(page);target.write_bytes(wire)
        manifest['pages'][0].update(bytes=len(wire),bytes_sha256=sha256(wire).hexdigest())
    manifest['manifest_id']=identity({k:v for k,v in manifest.items() if k!='manifest_id'})
    (path/'CATALOG.json').write_bytes(canonical(manifest))
    with pytest.raises(ValueError):open_catalog(path)


def test_interrupted_export_never_publishes_manifest(original):
    flat,path=original
    def stop():
        if path.exists():raise TimeoutError('original deadline')
    with pytest.raises(TimeoutError):write_catalog(flat,directory=path,guard=stop)
    assert not (path/'CATALOG.json').exists()
    with pytest.raises((OSError,ValueError)):open_catalog(path)


def test_changed_archive_original_and_namespace_refuse(original):
    flat,path=original;view=write_catalog(flat,directory=path)
    from pathlib import Path
    target=Path(flat['store'])/'current.json';target.write_bytes(target.read_bytes())
    with pytest.raises(ValueError,match='changed'):protected_plan(view,now='2026-11-04T00:00:00Z')


def test_export_detaches_supplied_metadata_before_guard(original):
    flat,path=original;expected=flat['catalog_id']
    def mutate():flat['objects'].clear();flat['catalog_id']='f'*64
    view=write_catalog(flat,directory=path,guard=mutate)
    assert view['catalog_id']==expected and list(view['objects'])


def test_aggregate_metadata_can_exceed_document_bound_without_raising_it(original,monkeypatch):
    import household.state_archive_catalog_pages as api
    flat,path=original
    assert len(canonical(flat))>4096
    monkeypatch.setattr(api,'MAX_FILE',4096)
    view=write_catalog(flat,directory=path,page_rows=1)
    assert view['catalog_id']==flat['catalog_id'] and list(view['objects'])==flat['objects']
    assert all(p.stat().st_size<=4096 for p in path.iterdir())


@pytest.mark.parametrize('size',[0,True,257])
def test_invalid_page_size_refuses_before_io(original,size):
    flat,path=original
    with pytest.raises(ValueError):write_catalog(flat,directory=path,page_rows=size)
    assert not path.exists()


def test_final_namespace_race_is_not_a_complete_inventory(original,monkeypatch):
    from pathlib import Path
    from household import state_archive_catalog as legacy
    flat,path=original;view=write_catalog(flat,directory=path)
    target=Path(flat['store'])/flat['objects'][-1]['path'];signature=legacy.signature;hits=[]
    def change(path):
        result=signature(path)
        if path==target:
            hits.append(True)
            if len(hits)==2:
                extra=Path(flat['store'])/('.state-'+'b'*32);extra.write_bytes(b'partial');extra.chmod(0o600)
        return result
    monkeypatch.setattr(legacy,'signature',change)
    with pytest.raises(ValueError,match='changed'):view.revalidate()


def test_refusal_after_all_pages_exist_leaves_only_pending_manifest(original):
    flat,path=original
    def stop():
        if (path/'CATALOG.pending.json').exists():raise TimeoutError('original final deadline')
    with pytest.raises(TimeoutError):write_catalog(flat,directory=path,guard=stop)
    assert (path/'CATALOG.pending.json').exists() and not (path/'CATALOG.json').exists()


@pytest.mark.parametrize('damage',['missing','pin','reordered','count'])
def test_incomplete_or_changed_segment_inputs_never_publish_root(original,damage):
    flat,path=original;index=begin_capture(flat['store']);refs=[];raw={}
    for start in range(0,len(index['files']),2):
        stop=min(start+2,len(index['files']));wire=canonical(capture_segment(index,start=start,stop=stop))
        raw[start]=wire;refs.append(dict(start=start,stop=stop,bytes_sha256=sha256(wire).hexdigest()))
    if damage=='missing':refs.pop()
    elif damage=='pin':refs[0]['bytes_sha256']='f'*64
    elif damage=='reordered':refs.reverse()
    else:refs[-1]['stop']-=1
    with pytest.raises(ValueError):finish_capture(index,segments=refs,segment_reader=lambda ref:raw[ref['start']],directory=path)
    assert not (path/'CATALOG.json').exists()


@pytest.mark.parametrize('paths',[iter(['current.json']),['current.json']*16385,[False]])
def test_lookup_bounds_refuse_before_io(original,paths):
    flat,path=original;view=write_catalog(flat,directory=path)
    def forbidden():pytest.fail('metadata read before lookup bounds')
    with pytest.raises(ValueError,match='bounded explicit'):view.lookup(paths,guard=forbidden)
