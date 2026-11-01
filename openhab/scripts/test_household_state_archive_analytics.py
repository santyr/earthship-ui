from copy import deepcopy
from datetime import datetime,timedelta
from hashlib import sha256
from pathlib import Path
import os
import pytest
from household.codec import canonical,identity,loads
from household.state_analytics import analytics_projection
from household.state_publication import publish_household_state
from household.state_archive_catalog import capture
from household.state_archive_analytics import bind_analytics_consumers,protected_analytics_plan
from household.state_retention import plan_retention


def write(path,raw):path.write_bytes(raw);path.chmod(0o600)


@pytest.fixture
def evidence(tmp_path):
    tmp_path.chmod(0o700);store=tmp_path/'shared';out=tmp_path/'snapshot';out.mkdir(mode=0o700);(out/'originals').mkdir(mode=0o700)
    s=loads((Path(__file__).resolve().parents[2]/'tests/fixtures/shared-state-full-forecast.json').read_bytes());s['advisories']=None
    s['state_id']=identity({k:v for k,v in s.items() if k!='state_id'})
    publish_household_state(s,store=store,expected_current_id=None,guard=lambda:None)
    original=store/'objects'/(s['state_id']+'.json');raw=original.read_bytes();pin=sha256(raw).hexdigest();copy=out/'originals'/(pin+'.json');write(copy,raw)
    p=analytics_projection(s);wire=canonical(p).decode();published=s['published_at'];at=(datetime.fromisoformat(published)+timedelta(hours=2)).isoformat()
    row=dict(database_locator=dict(table='energy_analytics.forecast_snapshots',snapshot_id=7,source='household_shared_state_projection_v1',metric='household.shared_state.publication'),
        published_at=published,marker_target_at=published,captured_at=published,projection_id=p['projection_id'],projection_wire_sha256=sha256(wire.encode()).hexdigest(),projection=wire,
        state_id=p['state_id'],snapshot_id=p['snapshot_id'],bundle_id=p['bundle_id'],scenario_id=p['scenario_id'],original_path=str(original),original_sha256=pin,retained_copy=str(copy),retention_status='protected_actual_database_consumer_lifecycle_not_assigned')
    snapshot=dict(schema='earthship-analytics-database-root-snapshot/v1',snapshot_at=at,read_only_repeatable_read=True,rows=1,roots=[row],complete_source_metric_at_snapshot=True,forecast_models_executed=False,original_bytes_preserved=True,collection_authorized=False,future_consumer_inventory_complete=False)
    path=out/'ROOTS.json';write(path,canonical(snapshot));return store,snapshot,path


def bind(evidence,*,ids=None):
    store,snapshot,path=evidence
    return bind_analytics_consumers(capture(store),snapshot_path=path,snapshot_sha256=sha256(path.read_bytes()).hexdigest(),row_ids=ids)


def test_original_database_publication_protects_exact_catalog_state_without_model_calls(evidence,monkeypatch):
    import household.forecast_graph as graph
    monkeypatch.setattr(graph,'evaluate_forecast_products',lambda **kw:pytest.fail('model call'))
    store,snapshot,path=evidence;catalog=capture(store);before={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()}
    binding=bind(evidence);state=next(r for r in catalog['objects'] if r['path']==Path(snapshot['roots'][0]['original_path']).relative_to(store).as_posix())
    assert binding['roots']=={'analytics_publication':[state['id']]}
    plan=protected_analytics_plan(catalog,binding,now=snapshot['snapshot_at'])
    assert state['id'] in plan['retained'] and not plan['collection_candidates']
    assert plan['execution_authorized'] is False and plan['live_database_inventory_qualified'] is False
    assert binding['snapshot_claims_complete'] and binding['selected_rows']==[7]
    assert before=={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()}


@pytest.mark.parametrize('change',[
    lambda r:r['database_locator'].update(source='legacy'),
    lambda r:r['database_locator'].update(snapshot_id=True),
    lambda r:r.update(state_id='f'*64),
    lambda r:r.update(projection_wire_sha256='f'*64),
    lambda r:r.update(original_sha256='f'*64),
    lambda r:r.update(published_at='2099-01-01T00:00:00Z'),
    lambda r:r.update(marker_target_at='2099-01-01T00:00:00Z'),
    lambda r:r.update(captured_at='2099-01-01T00:00:00Z'),
    lambda r:r.update(retained_copy=r['original_path']),
    lambda r:r.update(original_path=r['original_path'].replace('/objects/','/other/')),
    lambda r:r.update(retention_status='expired'),
])
def test_changed_or_relabelled_snapshot_parents_refused(evidence,change):
    _,snapshot,path=evidence;change(snapshot['roots'][0]);write(path,canonical(snapshot))
    with pytest.raises((ValueError,FileNotFoundError)):bind(evidence)


@pytest.mark.parametrize('change',[
    lambda s:s.update(rows=True),lambda s:s.update(rows=257),lambda s:s.update(collection_authorized=True),
    lambda s:s.update(read_only_repeatable_read=False),lambda s:s.update(future_consumer_inventory_complete=True),
    lambda s:s.update(roots=[*s['roots'],s['roots'][0]],rows=2),
])
def test_snapshot_membership_and_scope_are_closed(evidence,change):
    _,snapshot,path=evidence;change(snapshot);write(path,canonical(snapshot))
    with pytest.raises(ValueError):bind(evidence)


@pytest.mark.parametrize('damage',['copy_rewrite','copy_hardlink','copy_symlink','copy_public','snapshot_change','detached_roots','catalog_change','catalog_node_id'])
def test_later_drift_and_detached_root_metadata_cannot_plan(evidence,damage):
    store,snapshot,path=evidence;catalog=capture(store);binding=bind(evidence);copy=Path(snapshot['roots'][0]['retained_copy'])
    if damage=='copy_rewrite':write(copy,b'{}')
    elif damage=='copy_hardlink':copy.unlink();os.link(snapshot['roots'][0]['original_path'],copy)
    elif damage=='copy_symlink':copy.unlink();copy.symlink_to(snapshot['roots'][0]['original_path'])
    elif damage=='copy_public':copy.chmod(0o644)
    elif damage=='snapshot_change':write(path,path.read_bytes()+b' ')
    elif damage=='catalog_change':write(store/'objects'/('.interrupted-'+'a'*32),b'partial')
    elif damage=='catalog_node_id':
        row=next(r for r in catalog['objects'] if r['path'].startswith('objects/'))
        row['id']='e'*64;catalog['catalog_id']=identity({k:v for k,v in catalog.items() if k!='catalog_id'})
    else:
        binding['roots']['analytics_publication']=[catalog['current_id']]
        binding['binding_id']=identity({k:v for k,v in binding.items() if k!='binding_id'})
    with pytest.raises((ValueError,FileNotFoundError)):protected_analytics_plan(catalog,binding,now=snapshot['snapshot_at'])


def test_explicit_batch_does_not_claim_other_rows_resolved(evidence):
    _,snapshot,path=evidence;snapshot['roots'].append(deepcopy(snapshot['roots'][0]));snapshot['roots'][1]['database_locator']['snapshot_id']=8;snapshot['rows']=2;write(path,canonical(snapshot))
    binding=bind(evidence,ids=[7]);assert binding['selected_rows']==[7] and binding['snapshot_claims_complete'] is False
    for ids in ([9],[7,7],[True],[]):
        with pytest.raises(ValueError):bind(evidence,ids=ids)


def test_publication_expiry_does_not_assign_retention_lifetime(evidence):
    binding=bind(evidence);assert all(f['retain_until'] is None for f in binding['files'])
    rows=[dict(id='1'*64,bytes=10,dependencies=[],retain_until='2026-01-01T00:00:00Z'),dict(id='2'*64,bytes=10,dependencies=['1'*64],retain_until='2026-01-01T00:00:00Z'),dict(id='3'*64,bytes=10,dependencies=[],retain_until='2026-01-01T00:00:00Z')]
    plan=plan_retention(rows,roots={'analytics_publication':['2'*64]},now='2026-11-01T00:00:00Z')
    assert plan['retained']==['1'*64,'2'*64] and plan['collection_candidates']==['3'*64]
