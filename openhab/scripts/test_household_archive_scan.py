"""Bounded segments preserve the exact existing catalog and optimistic races."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.state_fields import clock
from household.state_publication import publish_household_state
from household.state_archive_catalog import capture
from household.state_archive_scan import begin_capture,capture_segment,finish_capture
from test_household_state_publication import Publication


@pytest.fixture
def original(tmp_path):
    p=Publication();a=p.state();b=p.state(a)
    for state,previous in [(a,None),(b,a['state_id'])]:
        publish_household_state(state,store=tmp_path,expected_current_id=previous,guard=lambda:None,
            confirm_publication=True,clock_now=lambda:clock(state['published_at'])+timedelta(seconds=1))
    index=begin_capture(tmp_path)
    parts=[capture_segment(index,start=n,stop=min(n+2,len(index['files']))) for n in range(0,len(index['files']),2)]
    return tmp_path,index,parts,a,b


def test_segmented_capture_equals_literal_monolithic_catalog(original):
    root,index,parts,a,b=original;before=canonical(dict(index=index,parts=parts))
    expected=capture(root)
    assert finish_capture(index,list(reversed(parts)))==expected
    assert canonical(dict(index=index,parts=parts))==before
    assert not expected['execution_authorized'] and not expected['external_consumer_inventory_qualified']


@pytest.mark.parametrize('phase',['before_segment','before_assembly'])
@pytest.mark.parametrize('damage',['rewrite','same_bytes_rewrite','new_entry','remove','replace'])
def test_changed_namespace_or_original_invalidates_whole_index(original,phase,damage):
    root,index,parts,a,b=original;target=root/'objects'/(a['state_id']+'.json');raw=target.read_bytes()
    if damage=='rewrite':target.write_bytes(raw+b' ')
    elif damage=='same_bytes_rewrite':target.write_bytes(raw)
    elif damage=='new_entry':(root/'objects'/('c'*64+'.json')).write_bytes(raw)
    elif damage=='remove':target.unlink()
    else:
        target.unlink();target.write_bytes(raw)
    with pytest.raises((ValueError,FileNotFoundError),match='changed|No such file'):
        if phase=='before_segment':capture_segment(index,start=0,stop=1)
        else:finish_capture(index,parts)


@pytest.mark.parametrize('damage',['missing','duplicate','wrong_index','wrong_size','wrong_path','identity'])
def test_incomplete_or_changed_segments_refuse_assembly(original,damage):
    root,index,parts,a,b=original;parts=deepcopy(parts)
    if damage=='missing':parts.pop()
    elif damage=='duplicate':parts.append(deepcopy(parts[0]))
    else:
        part=parts[0]
        if damage=='wrong_index':part['index_id']='a'*64
        elif damage=='wrong_size':part['objects'][0]['bytes']+=1
        elif damage=='wrong_path':part['objects'][0]['path']='../outside'
        elif damage=='identity':part['objects'][0]['id']='b'*64
        part['segment_id']=identity({k:v for k,v in part.items() if k!='segment_id'})
    with pytest.raises(ValueError):finish_capture(index,parts)


@pytest.mark.parametrize('start,stop',[(-1,1),(True,2),(0,0),(0,99999),(0,1.5)])
def test_invalid_segment_bounds_refused_before_io(original,start,stop):
    root,index,parts,a,b=original
    def forbidden():pytest.fail('IO guard before bounds validation')
    with pytest.raises(ValueError):capture_segment(index,start=start,stop=stop,guard=forbidden)


def test_parser_changes_invalidate_existing_segments(original,monkeypatch):
    import household.state_archive_scan as scanner
    root,index,parts,a,b=original
    monkeypatch.setattr(scanner,'_sources',lambda guard:{'changed':{}})
    with pytest.raises(ValueError,match='parser sources changed'):finish_capture(index,parts)


def test_segment_row_limit_remains_explicit(original,monkeypatch):
    import household.state_archive_scan as scanner
    root,index,parts,a,b=original
    monkeypatch.setattr(scanner,'MAX_SEGMENT_OBJECTS',1)
    with pytest.raises(ValueError,match='bounded explicit'):capture_segment(index,start=0,stop=2)
    with pytest.raises(ValueError,match='complete segments'):finish_capture(index,parts)


def test_callbacks_cannot_change_already_supplied_index_or_segments(original):
    root,index,parts,a,b=original;expected=capture(root)
    def mutate():index['files'].clear();parts.clear()
    assert finish_capture(index,parts,guard=mutate)==expected


def test_explicit_guard_refusal_keeps_archive_originals(original):
    root,index,parts,a,b=original;before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    def stop():raise TimeoutError('original job deadline')
    with pytest.raises(TimeoutError):capture_segment(index,start=0,stop=1,guard=stop)
    assert before=={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage',['file','bucket','empty_directory','pointer'])
def test_index_must_describe_complete_literal_namespace(original,damage):
    root,index,parts,a,b=original;index=deepcopy(index)
    if damage=='pointer':
        next(r for r in index['files'] if r['path']=='current.json')['bucket']='root'
    elif damage=='empty_directory':
        # Record a real empty directory, then omit it from the proposed index.
        directory=root/'advice-originals';directory.mkdir(mode=0o700)
        index=begin_capture(root);del index['directories']['advice-originals']
    else:
        removed=[r for r in index['files'] if r['bucket']=='state-emissions']
        index['files']=[r for r in index['files'] if r not in removed]
        index['total_bytes']-=sum(r['signature'][5] for r in removed)
        if damage=='bucket':del index['directories']['state-emissions']
    index['index_id']=identity({k:v for k,v in index.items() if k!='index_id'})
    with pytest.raises(ValueError,match='namespace|indexed archive path'):
        capture_segment(index,start=0,stop=1)
