"""Audit outputs cannot become archive mutations or collection permission."""
import stat
import pytest
from household.codec import loads
from household.state_archive_catalog import capture
from household.state_publication import publish_household_state
from household_state_archive_audit import inspect_archive,run_audit
import test_household_state_publication as publication_fixture


@pytest.fixture
def original(tmp_path):
    root=tmp_path/'archive';p=publication_fixture.Publication();a=p.state()
    publish_household_state(a,store=root,expected_current_id=None,guard=lambda:None)
    return root


def test_catalog_audit_reproduces_catalog_and_leaves_originals(original,tmp_path):
    before={str(p):p.read_bytes() for p in original.rglob('*') if p.is_file()}
    expected=capture(original);out=tmp_path/'report'
    report=run_audit(original,out,mode='catalog',maximum_store_bytes=1024**2,segment_objects=1)
    assert report['catalog_id']==expected['catalog_id'] and report['segment_count']==len(expected['objects'])
    assert loads((out/'CATALOG.json').read_bytes())==expected
    assert loads((out/'REPORT.json').read_bytes())==report
    assert stat.S_IMODE(out.stat().st_mode)==0o700
    assert all(stat.S_IMODE(p.stat().st_mode)==0o600 for p in out.iterdir())
    assert not report['archive_modified'] and not report['execution_authorized'] and not report['lifecycle_qualified']
    assert before=={str(p):p.read_bytes() for p in original.rglob('*') if p.is_file()}


def test_health_report_does_not_parse_catalog_or_invoke_models(original,tmp_path,monkeypatch):
    import household_state_archive_audit as audit
    def forbidden(*a,**kw):pytest.fail('health audit invoked catalog parsing')
    monkeypatch.setattr(audit,'begin_capture',forbidden)
    out=tmp_path/'report';report=run_audit(original,out,mode='health',maximum_store_bytes=1024**2)
    assert report['catalog_id'] is None and report['segment_count']==0 and not (out/'CATALOG.json').exists()
    assert report['health']['sample_available'] and not report['external_consumer_inventory_qualified']


@pytest.mark.parametrize('where',['root','child','parent'])
def test_output_inside_or_above_original_store_refused_before_reads(original,where,monkeypatch):
    import household_state_archive_audit as audit
    def forbidden(*a,**kw):pytest.fail('original read before output separation check')
    monkeypatch.setattr(audit,'inspect_archive',forbidden)
    out={'root':original,'child':original/'report','parent':original.parent}[where]
    with pytest.raises(ValueError,match='separate'):
        run_audit(original,out,mode='health',maximum_store_bytes=1024**2)


def test_deadline_refusal_creates_no_report(original,tmp_path,monkeypatch):
    import household_state_archive_audit as audit
    def expired(*a,**kw):raise TimeoutError('archive audit deadline')
    monkeypatch.setattr(audit,'inspect_archive',expired)
    out=tmp_path/'report'
    with pytest.raises(TimeoutError):run_audit(original,out,mode='catalog',maximum_store_bytes=1024**2)
    assert not out.exists()
    ticks=iter([0,0,61])
    with pytest.raises(TimeoutError,match='deadline'):
        inspect_archive(original,mode='health',maximum_store_bytes=1024**2,monotonic=lambda:next(ticks))


def test_concurrent_publication_refuses_partial_catalog_without_report(original,tmp_path,monkeypatch):
    import household_state_archive_audit as audit
    first=audit.capture_segment;changed=[]
    def concurrent(*a,**kw):
        value=first(*a,**kw)
        if not changed:
            p=publication_fixture.Publication();old=loads(original.joinpath('current.json').read_bytes())
            publish_household_state(p.state(old),store=original,expected_current_id=old['state_id'],guard=lambda:None)
            changed.append(True)
        return value
    monkeypatch.setattr(audit,'capture_segment',concurrent)
    out=tmp_path/'report'
    with pytest.raises(ValueError,match='changed|namespace'):
        run_audit(original,out,mode='catalog',maximum_store_bytes=1024**2,segment_objects=1)
    assert not out.exists() and changed


@pytest.mark.parametrize('options',[{'segment_objects':True},{'segment_objects':513},{'seconds':91},{'maximum_store_bytes':True}])
def test_invalid_audit_bounds_refused_before_archive_reads(original,options,monkeypatch):
    import household_state_archive_audit as audit
    def forbidden(*a,**kw):pytest.fail('archive read before audit bounds')
    monkeypatch.setattr(audit,'audit_state_archive',forbidden)
    args=dict(mode='catalog',maximum_store_bytes=1024**2);args.update(options)
    with pytest.raises(ValueError):inspect_archive(original,**args)
