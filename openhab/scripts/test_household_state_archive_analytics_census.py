from copy import deepcopy
from hashlib import sha256
import pytest
from household.codec import canonical, identity, loads
from household.state_archive_catalog import capture
from household.state_archive_analytics_census import bind_page, protected_page_plan
from test_household_state_archive_analytics import evidence, write


@pytest.fixture
def census(evidence):
    store, snapshot, path = evidence
    original = snapshot['roots'][0]
    rows = []
    for key in range(1, 18):
        row = {k:deepcopy(original[k]) for k in ('database_locator','published_at','marker_target_at','captured_at','projection','projection_wire_sha256','state_id','projection_id')}
        row['database_locator']['snapshot_id'] = key; rows.append(row)
    pins = []
    for i, batch in enumerate((rows[:16], rows[16:])):
        page = dict(schema='earthship-analytics-database-census-page/v1',snapshot_at=snapshot['snapshot_at'],page=i,rows=batch)
        raw = canonical(page); write(path.parent/('page-%04d.json'%i), raw); pins.append(sha256(raw).hexdigest())
    manifest = dict(schema='earthship-analytics-database-census/v1',snapshot_at=snapshot['snapshot_at'],
        source=original['database_locator']['source'], metric=original['database_locator']['metric'],rows=17,page_sha256=pins,
        read_only_repeatable_read=True,complete_source_metric_at_snapshot=True,future_consumer_inventory_complete=False,collection_authorized=False)
    manifest['census_id'] = identity(manifest); path = path.parent/'CENSUS.json'; write(path,canonical(manifest))
    return capture(store), path, manifest


def bind(census, index=0):
    catalog,path,_ = census
    return bind_page(catalog,census_path=path,census_sha256=sha256(path.read_bytes()).hexdigest(),page_index=index)


def test_page_roots_protect_original_without_claiming_other_pages(census):
    catalog,path,m = census; first = bind(census); last = bind(census,1)
    assert len(first['resolved']) == 16 and len(last['resolved']) == 1
    assert first['roots'] == last['roots'] and not first['census_pages_complete']
    plan = protected_page_plan(catalog,last,now=m['snapshot_at'])
    assert not plan['collection_candidates'] and not plan['execution_authorized']
    assert set(first['roots']['analytics_publication']) <= set(plan['retained'])


@pytest.mark.parametrize('damage',['page_pin','count','future','detached','state','clock','locator','node'])
def test_detached_or_incomplete_census_refused(census,damage):
    catalog,path,m = census
    if damage == 'detached':
        binding=bind(census);binding['roots']['analytics_publication']=[]
        binding['binding_id']=identity({k:v for k,v in binding.items() if k!='binding_id'})
        with pytest.raises(ValueError):protected_page_plan(catalog,binding,now=m['snapshot_at'])
        return
    if damage == 'page_pin': m['page_sha256'][0]='f'*64
    elif damage == 'count': m['rows']=16
    elif damage == 'future': m['future_consumer_inventory_complete']=True
    elif damage == 'node':
        row=next(r for r in catalog['objects'] if r['path'].startswith('objects/'))
        row['id']='a'*64;catalog['catalog_id']=identity({k:v for k,v in catalog.items() if k!='catalog_id'})
    else:
        p=path.parent/'page-0000.json';page=loads(p.read_bytes());row=page['rows'][0]
        if damage == 'state': row['state_id']='f'*64
        elif damage == 'clock': row['captured_at']='2099-01-01T00:00:00Z'
        else: row['database_locator']['snapshot_id']=True
        raw=canonical(page);write(p,raw);m['page_sha256'][0]=sha256(raw).hexdigest()
    m['census_id']=identity({k:v for k,v in m.items() if k!='census_id'});write(path,canonical(m))
    with pytest.raises(ValueError):bind(census)


@pytest.mark.parametrize('index',[-1,True,2,None])
def test_page_selection_is_explicit_and_bounded(census,index):
    with pytest.raises(ValueError):bind(census,index)


from household.state_archive_analytics_census import bind_census_roots, protected_census_plan


def all_roots(census):
    catalog,path,_=census
    return bind_census_roots(catalog,census_path=path,census_sha256=sha256(path.read_bytes()).hexdigest())


def repin_page(census,index,change):
    _,path,m=census;p=path.parent/('page-%04d.json'%index)
    page=loads(p.read_bytes());change(page);raw=canonical(page);write(p,raw)
    m['page_sha256'][index]=sha256(raw).hexdigest()
    m['census_id']=identity({k:v for k,v in m.items() if k!='census_id'});write(path,canonical(m))


def test_complete_reference_binding_and_plan_do_not_execute_projection_replay(census,monkeypatch):
    import household.state_archive_analytics_census as module
    monkeypatch.setattr(module,'analytics_projection',lambda *a:pytest.fail('numerical projection replay'))
    b=all_roots(census)
    assert b['census_rows']==17 and len(b['page_bindings'])==2 and b['census_pages_complete']
    assert not b['original_projection_replay_qualified'] and not b['live_database_inventory_qualified']
    plan=protected_census_plan(census[0],b,now=census[2]['snapshot_at'])
    assert not plan['collection_candidates'] and not plan['original_projection_replay_qualified']
    assert plan['analytics_census_binding_id']==b['binding_id']
    b['roots']['analytics_publication']=[];b['binding_id']=identity({k:v for k,v in b.items() if k!='binding_id'})
    with pytest.raises(ValueError):protected_census_plan(census[0],b,now=census[2]['snapshot_at'])


def test_duplicate_key_across_pages_cannot_claim_complete_census(census):
    repin_page(census,1,lambda p:p['rows'][0]['database_locator'].update(snapshot_id=1))
    with pytest.raises(ValueError,match='across pages'):all_roots(census)


def test_numerical_disagreement_still_protects_referenced_original_but_fails_replay(census):
    def change(page):
        row=page['rows'][0];p=loads(row['projection']);p['storage']['minimum']+=0.01
        p['projection_id']=identity({k:v for k,v in p.items() if k!='projection_id'})
        row.update(projection=canonical(p).decode(),projection_id=p['projection_id'],projection_wire_sha256=sha256(canonical(p)).hexdigest())
    repin_page(census,0,change)
    binding=all_roots(census)
    assert binding['roots']['analytics_publication'] and not binding['original_projection_replay_qualified']
    with pytest.raises(ValueError,match='projection differs'):bind(census)
