"""Synthetic lifecycle proposals never select policy or authorize file removal."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.state_fields import clock
from household.state_publication import publish_household_state
from household.state_archive_catalog import capture,protected_plan,revalidate
from household.state_archive_lifecycle import SCHEMA,snapshot_policy,assess_lifecycle,MAX_RETENTION_SECONDS
from test_household_state_publication import Publication


def policy(at,*,markers=True):
    rules=[dict(bucket='objects',schema='earthship-household-state/v1',minimum_retention_seconds=60)]
    if markers:rules.append(dict(bucket='state-emissions',schema='earthship-confirmed-shared-state/v1',minimum_retention_seconds=60))
    value=dict(schema=SCHEMA,created_at=at,rules=rules)
    return dict(value,policy_id=identity(value))


def repin(value):
    value['policy_id']=identity({k:v for k,v in value.items() if k!='policy_id'})
    return value


@pytest.fixture
def archive(tmp_path):
    p=Publication();a=p.state();b=p.state(a);confirmed=clock(a['published_at'])+timedelta(seconds=1)
    for state,previous in [(a,None),(b,a['state_id'])]:
        publish_household_state(state,store=tmp_path,expected_current_id=previous,guard=lambda:None,
            confirm_publication=True,clock_now=lambda:confirmed)
    catalog=capture(tmp_path)
    paths={row['path']:row['id'] for row in catalog['objects']}
    old={paths['objects/'+a['state_id']+'.json'],paths['state-emissions/'+a['state_id']+'.json']}
    current={paths['objects/'+b['state_id']+'.json'],paths['state-emissions/'+b['state_id']+'.json']}
    return tmp_path,catalog,a,b,confirmed,old,current


def test_no_policy_and_explicit_empty_policy_keep_every_original(archive):
    root,catalog,a,b,at,old,current=archive;now=(at+timedelta(days=30)).isoformat()
    empty=policy(a['published_at']);empty['rules']=[];repin(empty)
    before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    for configured in (None,empty):
        plan=protected_plan(catalog,now=now,lifecycle_policy=configured)
        assert plan['collection_candidates']==[] and not plan['execution_authorized']
    result=assess_lifecycle(catalog,policy=empty,now=now)
    assert result['assignments']==[] and result['unknown_lifecycle_objects']==len(catalog['objects'])
    assert not result['lifecycle_qualified'] and not result['policy_operationally_selected']
    assert before=={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_original_clocks_and_confirmation_pair_control_exact_expiry(archive):
    root,catalog,a,b,confirmed,old,current=archive
    configured=policy(a['published_at']);before=canonical(catalog)
    now=(clock(a['published_at'])+timedelta(seconds=60)).isoformat()
    first=protected_plan(catalog,now=now,lifecycle_policy=configured)
    # The marker's actual later confirmation clock still protects its state.
    assert first['collection_candidates']==[]
    now=(confirmed+timedelta(seconds=60)).isoformat()
    final=protected_plan(catalog,now=now,lifecycle_policy=configured)
    assert set(final['collection_candidates'])==old and current<=set(final['retained'])
    assert len(final['confirmation_custody_pairs'])==2
    assert final['candidate_bytes']==sum(r['bytes'] for r in catalog['objects'] if r['id'] in old)
    assert not final['lifecycle_qualified'] and not final['lifecycle_policy_operationally_selected']
    assert not final['execution_authorized'] and not final['live_root_inventory_qualified']
    assert canonical(catalog)==before
    assessment=assess_lifecycle(catalog,policy=configured,now=now)
    assert {r['anchor_field'] for r in assessment['assignments']}=={'published_at','confirmed_at'}
    assert final['lifecycle_assessment_id']==assessment['assessment_id']


def test_unknown_confirmation_lifetime_protects_expired_state(archive):
    root,catalog,a,b,at,old,current=archive
    plan=protected_plan(catalog,now=(at+timedelta(days=30)).isoformat(),lifecycle_policy=policy(a['published_at'],markers=False))
    assert plan['collection_candidates']==[]


@pytest.mark.parametrize('kind',['fit','score','rollback','explanation','feature_store'])
def test_retained_consumer_of_state_also_preserves_its_confirmation(archive,kind):
    root,catalog,a,b,at,old,current=archive
    state=next(r['id'] for r in catalog['objects'] if r['path']=='objects/'+a['state_id']+'.json')
    plan=protected_plan(catalog,now=(at+timedelta(days=30)).isoformat(),
        lifecycle_policy=policy(a['published_at']),consumer_roots={kind:[state]})
    assert old|current<=set(plan['retained']) and plan['collection_candidates']==[]


@pytest.mark.parametrize('damage',['identity','future','duplicate','bucket','anchor','bool','zero','negative','float','large'])
def test_invalid_policy_refused_before_callbacks(archive,damage):
    root,catalog,a,b,at,old,current=archive;configured=policy(a['published_at'])
    if damage=='future':configured['created_at']=(at+timedelta(days=2)).isoformat()
    elif damage=='duplicate':configured['rules'][1]=deepcopy(configured['rules'][0])
    elif damage=='bucket':configured['rules'][0]['bucket']='weather-blobs'
    elif damage=='anchor':configured['rules'][0]['anchor']='valid_until'
    elif damage in ('bool','zero','negative','float','large'):
        configured['rules'][0]['minimum_retention_seconds']={'bool':True,'zero':0,'negative':-1,'float':60.0,'large':MAX_RETENTION_SECONDS+1}[damage]
    repin(configured)
    if damage=='identity':configured['policy_id']='a'*64
    def forbidden():pytest.fail('guard called before policy validation')
    with pytest.raises(ValueError):protected_plan(catalog,now=at.isoformat(),lifecycle_policy=configured,guard=forbidden)


def test_guard_cannot_rewrite_supplied_catalog_roots_or_policy(archive):
    root,catalog,a,b,at,old,current=archive;now=(at+timedelta(days=30)).isoformat()
    configured=policy(a['published_at']);state=next(r['id'] for r in catalog['objects'] if r['path']=='objects/'+a['state_id']+'.json')
    roots={'fit':[state]};expected=protected_plan(catalog,now=now,lifecycle_policy=configured,consumer_roots=roots)
    def mutate():
        catalog['objects']=[];catalog['catalog_id']='b'*64
        roots['fit'].clear();configured['rules'].clear()
    actual=protected_plan(catalog,now=now,lifecycle_policy=configured,consumer_roots=roots,guard=mutate)
    assert actual==expected


def test_changed_original_during_lifecycle_read_cannot_return_plan(archive,monkeypatch):
    import household_observation
    root,catalog,a,b,at,old,current=archive;read=household_observation._private_file;changed=[]
    target=root/'objects'/(a['state_id']+'.json')
    def rewrite(path,*args,**kwargs):
        result=read(path,*args,**kwargs)
        if path==target and not changed:target.write_bytes(result[0]+b' ');changed.append(True)
        return result
    monkeypatch.setattr(household_observation,'_private_file',rewrite)
    with pytest.raises(ValueError,match='byte-bound|changed'):
        protected_plan(catalog,now=(at+timedelta(days=30)).isoformat(),lifecycle_policy=policy(a['published_at']))


def test_revalidation_uses_original_snapshot_during_callback(archive):
    root,catalog,a,b,at,old,current=archive
    def mutate():catalog['objects']=[];catalog['directories']={};catalog['catalog_id']='a'*64
    with pytest.raises(ValueError,match='metadata changed'):revalidate(catalog,guard=mutate)
    with pytest.raises(ValueError,match='catalog differs'):revalidate(catalog)
