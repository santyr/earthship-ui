"""Full original preparation validation; fixtures do not qualify live models."""
from hashlib import sha256
from pathlib import Path
import pytest
from household.codec import canonical,loads,identity
from household.state_archive_catalog import capture,signature
from household.state_archive_snapshot import capture_snapshot
from test_household_forecast_preparation import energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake
from test_household_thermal_preparation import case,source_context,originals,prepared,numeric_calls


def copied(root,value,tmp_path):
    destination=tmp_path/'dated'
    capture_snapshot(root,destination=destination,maximum_store_bytes=16*1024**2)
    catalog=capture(destination/'archive');path=destination/'SNAPSHOT.json'
    pin=sha256(canonical(value)).hexdigest()
    object_id=next(r['id'] for r in catalog['objects'] if r['path']=='weather-blobs/'+pin+'.json')
    return catalog,path,sha256(path.read_bytes()).hexdigest(),object_id


@pytest.fixture
def retained(energy_case,monkeypatch,tmp_path):
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch,publish_forecast=True)
    return c,copied(c.c.store,c.session.prepared,tmp_path)


def binding(retained,**changes):
    from household.state_original_parent_custody import OriginalParentCustody
    c,(catalog,path,pin,object_id)=retained
    return OriginalParentCustody(catalog,**(dict(snapshot_path=path,snapshot_sha256=pin)|changes)),object_id


def test_full_preparation_uses_original_parents_without_inference(retained,monkeypatch):
    c,_=retained
    import household.forecast_originals as originals
    validate=originals.validate_original;validations=[]
    def counted(*a,**kw):validations.append(True);return validate(*a,**kw)
    monkeypatch.setattr(originals,'validate_original',counted)
    def forbidden(*a,**kw):pytest.fail('forecast inference during custody validation')
    monkeypatch.setattr(c.owner,'project',forbidden)
    monkeypatch.setattr('household_ac_load_model.project_load',forbidden)
    context,object_id=binding(retained)
    original_before={p:signature(p) for p in c.c.store.rglob('*') if p.is_file()}
    result=context.validate_preparation(object_id)
    assert len(validations)==1
    assert result['prepared_at']==c.session.prepared['prepared_at']
    assert result['preparation_id']==c.session.prepared['preparation_id']
    assert result['original_clock_qualified'] and result['original_read_paths']
    assert 'weather-blobs/'+sha256(canonical(c.session.prepared)).hexdigest()+'.json' in result['original_read_paths']
    assert not result['numerical_inference_executed'] and not result['original_signatures_substituted']
    assert not result['collection_authorized'] and not result['lifecycle_assigned']
    assert original_before=={p:signature(p) for p in c.c.store.rglob('*') if p.is_file()}


@pytest.mark.parametrize('side',['original','copy'])
@pytest.mark.parametrize('same_bytes',[False,True])
def test_changed_parent_or_same_byte_rewrite_refused(retained,side,same_bytes):
    context,object_id=binding(retained);name=context.ids[object_id]
    path=(context.live if side=='original' else context.copied)/name
    path.write_bytes(path.read_bytes()+(b'' if same_bytes else b' '))
    with pytest.raises(ValueError):context.validate_preparation(object_id)


def test_wrong_snapshot_pin_refused(retained):
    with pytest.raises(ValueError,match='pinned archive snapshot'):binding(retained,snapshot_sha256='0'*64)


def test_snapshot_change_after_binding_refused(retained):
    context,object_id=binding(retained);context.path.write_bytes(context.path.read_bytes())
    with pytest.raises(ValueError,match='snapshot changed'):context.validate_preparation(object_id)


def test_unrelated_new_original_does_not_renew_or_invalidate_parents(retained):
    context,object_id=binding(retained);first=context.validate_preparation(object_id)
    path=context.live/'unrelated-new-original';path.write_bytes(b'new');path.chmod(0o600)
    assert context.validate_preparation(object_id)==first


def test_domain_read_cannot_escape_declared_closure(retained,monkeypatch):
    context,object_id=binding(retained);path=context.live/'unrelated';path.write_bytes(b'new');path.chmod(0o600)
    from household import weather_originals as storage
    def escaped(*a,**kw):return storage._private_file(path,16)
    monkeypatch.setattr('household.forecast_originals.read_preparation_original',escaped)
    with pytest.raises(ValueError,match='outside declared'):context.validate_preparation(object_id)


def test_terminal_parent_check_catches_callback_mutation(retained):
    context,object_id=binding(retained);original=context._verify
    def changed():
        original();path=context.live/context.ids[object_id];path.write_bytes(path.read_bytes())
    context._verify=changed
    with pytest.raises(ValueError,match='boundary'):context.validate_preparation(object_id)


def test_scoped_original_read_checks_reset_after_exception(tmp_path):
    from household import weather_originals as storage
    path=tmp_path/'original';path.write_bytes(b'original');path.chmod(0o600);seen=[]
    def outer(p):seen.append(p)
    def reject(p):raise ValueError('inner refusal')
    with storage.original_read_guard(outer):
        with pytest.raises(ValueError,match='inner refusal'):
            with storage.original_read_guard(reject):storage._private_file(path,16)
        assert storage._private_file(path,16)[0]==b'original'
    assert len(seen)==3
    seen.clear();assert storage._private_file(path,16)[0]==b'original';assert seen==[]


def test_full_thermal_result_is_reported_without_another_kernel(case,tmp_path):
    from household.state_original_parent_custody import OriginalParentCustody
    with numeric_calls() as calls:
        session,q,frozen,value,physical=prepared(case)
        session.publish(physical_state=physical,store=case[1].store,maximum_store_bytes=16*1024**2)
        catalog,path,pin,object_id=copied(case[1].store,value,tmp_path)
        result=OriginalParentCustody(catalog,snapshot_path=path,snapshot_sha256=pin).validate_preparation(object_id)
        assert calls['numeric']==1
    assert result['thermal_result']['computed_at']==value['thermal']['computed_at']
    assert result['thermal_result']['payload_schema']=='earthship-thermal-result-original/v1'
    assert result['thermal_result']['object_id'] in result['parent_object_ids']


def test_default_scan_index_still_requires_its_own_literal_namespace(retained,tmp_path):
    from household.state_archive_scan import _index
    _,(_,path,_,_)=retained;index=loads(path.read_bytes())['source_index']
    foreign=tmp_path/'foreign';foreign.mkdir()
    index['parser_root']=str(foreign);index['index_id']=identity({k:v for k,v in index.items() if k!='index_id'})
    with pytest.raises(ValueError,match='archive scan index'):_index(index)


def test_resealed_incomplete_capture_source_pins_are_refused(retained):
    _,(_,path,_,_)=retained;value=loads(path.read_bytes())
    for name in ('source_index','archive_index'):
        value[name]['parser_sources'].pop(next(iter(value[name]['parser_sources'])))
        value[name]['index_id']=identity({k:v for k,v in value[name].items() if k!='index_id'})
    value['snapshot_id']=identity({k:v for k,v in value.items() if k!='snapshot_id'})
    raw=canonical(value);path.write_bytes(raw)
    with pytest.raises(ValueError,match='sources changed'):binding(retained,snapshot_sha256=sha256(raw).hexdigest())
