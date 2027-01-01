"""Actual publication-format inventory and optimistic race/custody refusals."""
from hashlib import sha256
import os
import pytest
from household.codec import canonical,identity
from household.state_publication import publish_household_state
from household.state_archive_catalog import capture,revalidate,protected_plan
from test_household_state_publication import Publication


def write(path,raw):
    path.write_bytes(raw);path.chmod(0o600)


@pytest.fixture
def store(tmp_path):
    tmp_path.chmod(0o700);p=Publication();a=p.state();b=p.state(a)
    publish_household_state(a,store=tmp_path,expected_current_id=None,guard=lambda:None)
    publish_household_state(b,store=tmp_path,expected_current_id=a['state_id'],guard=lambda:None)
    return tmp_path,a,b


def test_actual_publications_have_closed_literal_physical_dependencies(store):
    root,a,b=store;before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    catalog=capture(root);rows={r['path']:r for r in catalog['objects']}
    assert len(rows)==4 and rows['current.json']['bytes_sha256']==rows['objects/'+b['state_id']+'.json']['bytes_sha256']
    assert rows['current.json']['id']!=rows['objects/'+b['state_id']+'.json']['id']
    newer=rows['objects/'+b['state_id']+'.json']
    assert newer['required_paths']==[]
    assert newer['historical_paths']==['objects/'+a['state_id']+'.json']
    assert newer['historical_links']==[dict(path='objects/'+a['state_id']+'.json',object_id=rows['objects/'+a['state_id']+'.json']['id'])]
    assert revalidate(catalog)
    plan=protected_plan(catalog,now=b['published_at'])
    assert plan['collection_candidates']==[] and plan['retained_bytes']==sum(map(len,before.values()))
    assert not plan['execution_authorized'] and not plan['live_root_inventory_qualified']
    assert not catalog['domain_original_replay_qualified'] and not catalog['external_consumer_inventory_qualified']
    assert before=={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}


@pytest.mark.parametrize('change',['append','same_length_rewrite','replace_inode','remove','new_entry'])
def test_post_scan_change_invalidates_original_catalog(store,change):
    root,a,b=store;catalog=capture(root);p=root/'objects'/(a['state_id']+'.json');raw=p.read_bytes()
    if change=='append':write(p,raw+b' ')
    elif change=='same_length_rewrite':write(p,raw.replace(b'none',b'xxxx',1))
    elif change=='replace_inode':p.unlink();write(p,raw)
    elif change=='remove':p.unlink()
    else:write(root/'objects'/('.interrupted-'+'a'*32),b'partial')
    with pytest.raises((ValueError,FileNotFoundError)):revalidate(catalog)


def test_historical_identity_is_preserved_without_recursive_replay_requirement(store):
    from household.state_publication import read_current
    root,a,b=store
    # Fixture-only removal demonstrates the actual reader/publication boundary.
    (root/'objects'/(a['state_id']+'.json')).unlink()
    assert read_current(root)==b
    catalog=capture(root);row=next(r for r in catalog['objects'] if r['path']=='objects/'+b['state_id']+'.json')
    assert row['historical_links']==[dict(path='objects/'+a['state_id']+'.json',object_id=None)]
    assert row['dependencies']==[]
    successor=Publication().state(b)
    publish_household_state(successor,store=root,expected_current_id=b['state_id'],guard=lambda:None)
    assert read_current(root)==successor
    plan=protected_plan(capture(root),now=successor['published_at'])
    assert plan['collection_candidates']==[] and not plan['execution_authorized']


def test_explicit_lifecycle_can_release_history_but_never_current_object(store):
    from household.state_retention import plan_retention
    root,a,b=store;catalog=capture(root);by_path={r['path']:r for r in catalog['objects']}
    # Hypothetical explicit lifetimes exercise graph closure, not live policy.
    rows=[dict(id=r['id'],bytes=r['bytes'],dependencies=r['dependencies'],
        retain_until='2000-01-01T00:00:00+00:00') for r in catalog['objects']]
    plan=plan_retention(rows,roots={'current_state':[catalog['current_id']]},now=b['published_at'])
    assert by_path['objects/'+a['state_id']+'.json']['id'] in plan['collection_candidates']
    assert by_path['objects/'+b['state_id']+'.json']['id'] in plan['retained']
    assert not plan['execution_authorized']
    # The real catalog wrapper still supplies unknown lifetimes and retains all.
    assert protected_plan(catalog,now=b['published_at'])['collection_candidates']==[]


@pytest.mark.parametrize('phase',['captured','preparing','prepared'])
def test_only_captured_checkpoint_predecessor_is_historical(phase):
    from household.forecast_opportunity import SCHEMA,_blob
    from household.state_archive_catalog import _summary
    from household.codec import loads
    value=dict(schema=SCHEMA,phase=phase,previous_checkpoint='a'*64,
        handoff_id='b'*64,input_retention=dict(schema='earthship-retained-forecast-inputs/v1',blob_sha256='c'*64),
        runtime_manifest={'source':'d'*64},recorded_at='2026-11-03T23:00:00+00:00',
        physical_state_id=None if phase=='captured' else 'e'*64,
        candidate_state_id='f'*64 if phase=='prepared' else None,
        candidate_bundle_id='1'*64 if phase=='prepared' else None,
        numerical_original='2'*64 if phase=='prepared' else None,automatic_actuation=False)
    value['checkpoint_id']=identity(value);pin,raw=_blob(value)
    deps,external,historical=_summary('weather-blobs',loads(raw),pin)
    predecessor='weather-blobs/'+'a'*64+'.json'
    assert ('weather-blobs/'+'c'*64+'.json') in deps
    assert (predecessor in deps)==(phase!='captured')
    assert historical==([predecessor] if phase=='captured' else [])
    if phase!='captured':assert 'objects/'+'e'*64+'.json' in deps
    if phase=='prepared':
        assert 'objects/'+'f'*64+'.json' in deps
        assert 'weather-blobs/'+'2'*64+'.json' in deps


@pytest.mark.parametrize('damage',['bad_pointer','noncanonical','unclassified','symlink','hardlink','public_mode','nested_directory','bad_document_identity'])
def test_incomplete_or_unqualified_real_namespace_is_refused(store,damage):
    root,a,b=store;p=root/'objects'/(a['state_id']+'.json')
    if damage=='bad_pointer':write(root/'current.json',canonical(a));p.unlink()
    elif damage=='noncanonical':write(p,p.read_bytes()+b'\n')
    elif damage=='unclassified':write(root/'objects'/'unknown.json',b'{}')
    elif damage=='symlink':p.unlink();p.symlink_to(root/'current.json')
    elif damage=='hardlink':p.unlink();os.link(root/'current.json',p)
    elif damage=='public_mode':p.chmod(0o644)
    elif damage=='nested_directory':(root/'objects'/'nested').mkdir(mode=0o700)
    else:
        v=__import__('json').loads(p.read_bytes());v['generation_sequence']=99;write(p,canonical(v))
    with pytest.raises((ValueError,FileNotFoundError)):capture(root)


def test_interrupted_evidence_is_counted_and_never_given_expiry(store):
    root,a,b=store;p=root/'objects'/('.interrupted-'+'b'*32);write(p,b'partial original bytes')
    catalog=capture(root);row=next(r for r in catalog['objects'] if r['path']==str(p.relative_to(root)))
    assert row['schema'] is None and row['retain_until'] is None
    assert row['id'] in protected_plan(catalog,now=b['published_at'])['retained']


def test_read_race_or_guard_cannot_yield_a_catalog(store):
    root,a,b=store;checks=[]
    def guard():
        checks.append(1)
        if len(checks)==4:write(root/'objects'/('.interrupted-'+'c'*32),b'concurrent writer')
    with pytest.raises(ValueError,match='changed'):capture(root,guard=guard)
    def timeout():raise TimeoutError('original resource deadline')
    with pytest.raises(TimeoutError):capture(root,guard=timeout)


def test_embedded_product_parent_stays_inside_its_original_file(tmp_path):
    from test_household_state_calendar_pv import state_at
    from household.forecast_contracts import seal_product,seal_bundle
    from household.forecast_views import remaining_local_day_intervals
    state=state_at('2026-11-02T07:00:00+00:00',24);bundle=state['forecast'];parent=bundle['products'][0]
    remaining=remaining_local_day_intervals(parent['intervals'],origin=parent['origin'],timezone='America/Denver',distribution='uniform_within_native_step')
    child=seal_product({**{k:v for k,v in parent.items() if k not in ('schema','product_id')},
        'target':'remaining_day_potential_pv','parent_ids':[parent['product_id']],'intervals':remaining,'horizon_end':remaining[-1]['end']})
    state['forecast']=seal_bundle({**{k:v for k,v in bundle.items() if k not in ('schema','bundle_id')},'products':[parent,child]})
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    tmp_path.chmod(0o700);publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None)
    row=next(r for r in capture(tmp_path)['objects'] if r['path'].startswith('objects/'))
    assert dict(kind='forecast_parent',id=parent['product_id']) not in row['external_references']
    assert all(dict(kind='forecast_parent',id=pin) in row['external_references'] for pin in parent['parent_ids'])


def test_opened_descriptor_must_match_path_snapshot_even_if_path_was_restored(store,monkeypatch):
    import household.state_archive_catalog as api
    root,a,b=store;original=api._private_file;c=Publication().state(b)
    other=root/'objects'/(c['state_id']+'.json');write(other,canonical(c))
    assert len(canonical(c))==len((root/'current.json').read_bytes())
    def replaced_then_restored(path,maximum):
        # Model an ABA replacement: the name has its initial metadata again,
        # but the descriptor actually read a different immutable object.
        if path.name=='current.json':return original(other,maximum)
        return original(path,maximum)
    monkeypatch.setattr(api,'_private_file',replaced_then_restored)
    with pytest.raises(ValueError,match='changed'):api.capture(root)


def retain_archive_fixture(store, value):
    from household.weather_blob_storage import _pack
    directory = store / 'weather-blobs'
    directory.mkdir(mode=0o700, exist_ok=True)
    data = canonical(value)
    pin = sha256(data).hexdigest()
    path = directory / (pin + '.json')
    write(path, canonical(dict(schema='earthship-weather-original-blob/v1',
                               bytes_sha256=pin, uncompressed_bytes=len(data), gzip_base64=_pack(data))))
    return path


@pytest.mark.parametrize(('schema', 'reason'), [
    ('earthship-independent-forecast-preparation/v5', 'original forecast preparation fields differ'),
    ('earthship-independent-forecast-preparation/v999', 'supported independent forecast original required'),
])
def test_unreadable_forecast_dependencies_stop_inventory(store, schema, reason):
    root, _, _ = store
    # An intact wrapper and preparation digest cannot make unknown inputs optional.
    known = retain_archive_fixture(root, dict(schema='test-weather-input/v1'))
    value = dict(schema=schema, input_retention={'blob_sha256': known.stem}, unknown_inputs=['1' * 64],
                 weather=None, source_qualification={'qualification_id': '2' * 64})
    value['preparation_id'] = identity(value)
    path = retain_archive_fixture(root, value)
    before = path.read_bytes()
    with pytest.raises(ValueError, match=f'^{reason}$'):
        capture(root)
    assert path.read_bytes() == before


def test_ordinary_weather_blob_is_still_opaque(store):
    root, _, _ = store
    path = retain_archive_fixture(root, dict(schema='private-weather-data/v1', field='opaque'))
    row, = [r for r in capture(root)['objects'] if r['path'] == 'weather-blobs/' + path.name]
    assert row['required_paths'] == []
