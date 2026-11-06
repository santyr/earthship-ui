"""Original weather confirmation clocks can support explicit policy proposals."""
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.state_fields import clock
from household.state_publication import publish_household_state
from household.weather_originals import confirm_weather_publication
from household.state_archive_catalog import capture,protected_plan
from household.state_archive_lifecycle import SCHEMA,assess_lifecycle,snapshot_policy
from household.shared_weather_emissions import DECLARED
from test_cycle_weather_custody import custody,selected,serving,NOW


@pytest.fixture
def emitted(tmp_path,custody,request):
    state,evidence=custody;store=tmp_path/'shared-retention'
    publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    receipt=confirm_weather_publication(state,store=store,now=(NOW+timedelta(seconds=4)).isoformat(),guard=lambda:None,maximum_store_bytes=16*1024**2)
    if getattr(request,'param',2)==1:
        receipt={k:v for k,v in receipt.items() if k not in DECLARED|{'emission_id'}}
        receipt['schema']='earthship-confirmed-shared-weather-emission/v1';receipt['emission_id']=identity(receipt)
        path=store/'weather-emissions'/(receipt['emission_id']+'.json');path.write_bytes(canonical(receipt));path.chmod(0o600)
    body=dict(schema=SCHEMA,created_at=state['published_at'],rules=[dict(bucket='weather-emissions',schema=receipt['schema'],minimum_retention_seconds=60)])
    return store,state,receipt,dict(body,policy_id=identity(body))


@pytest.mark.parametrize('emitted',[1,2],indirect=True)
def test_weather_lifetime_uses_actual_confirmation_not_publication_or_expiry(emitted,monkeypatch):
    import household.weather_originals as originals
    store,state,receipt,policy=emitted;catalog=capture(store)
    before={p:p.read_bytes() for p in store.rglob('*') if p.is_file()}
    def forbidden(*a,**kw):pytest.fail('lifecycle assessment invoked numerical replay')
    monkeypatch.setattr(originals,'replay_weather_original',forbidden)
    now=(clock(receipt['confirmed_at'])+timedelta(seconds=60)).isoformat()
    result=assess_lifecycle(catalog,policy=policy,now=now)
    assert len(result['assignments'])==1
    assignment=result['assignments'][0]
    assert assignment['anchor_field']=='confirmed_at' and assignment['anchor_at']==receipt['confirmed_at']
    assert assignment['retain_until']==now and receipt['confirmed_at']!=state['published_at']
    plan=protected_plan(catalog,now=now,lifecycle_policy=policy)
    assert plan['collection_candidates']==[assignment['object_id']]
    assert not result['execution_authorized'] and not result['policy_operationally_selected']
    assert not plan['lifecycle_qualified'] and not plan['lifecycle_policy_operationally_selected']
    assert before=={p:p.read_bytes() for p in store.rglob('*') if p.is_file()}


def test_weather_receipt_remains_until_deadline_or_while_score_needs_it(emitted):
    store,state,receipt,policy=emitted;catalog=capture(store)
    row=next(r for r in catalog['objects'] if r['path']=='weather-emissions/'+receipt['emission_id']+'.json')
    deadline=clock(receipt['confirmed_at'])+timedelta(seconds=60)
    early=protected_plan(catalog,now=(deadline-timedelta(microseconds=1)).isoformat(),lifecycle_policy=policy)
    assert not early['collection_candidates']
    for partition_rows in (None,2):
        held=protected_plan(catalog,now=deadline.isoformat(),lifecycle_policy=policy,
            consumer_roots={'score':[row['id']]},partition_rows=partition_rows)
        assert not held['collection_candidates']
        assert set(row['dependencies'])<=set(held['retained']) and row['id'] in held['retained']


@pytest.mark.parametrize('damage',['before-publication','at-expiry','declaration'])
def test_resealed_receipt_still_requires_original_clocks_and_score_declaration(emitted,damage):
    store,state,receipt,policy=emitted
    path=store/'weather-emissions'/(receipt['emission_id']+'.json');path.unlink()
    if damage=='before-publication':receipt['confirmed_at']=(clock(state['published_at'])-timedelta(microseconds=1)).isoformat()
    elif damage=='at-expiry':receipt['confirmed_at']=state['forecast']['weather']['valid_until']
    else:receipt['score_rows']=[]
    receipt['emission_id']=identity({k:v for k,v in receipt.items() if k!='emission_id'})
    path=store/'weather-emissions'/(receipt['emission_id']+'.json');path.write_bytes(canonical(receipt));path.chmod(0o600)
    catalog=capture(store)
    with pytest.raises(ValueError,match='lineage or clocks|scoring declaration'):
        assess_lifecycle(catalog,policy=policy,now=(NOW+timedelta(days=1)).isoformat())


@pytest.mark.parametrize('damage',['wrong-bucket','future-schema'])
def test_new_rules_never_grant_generic_bucket_or_schema_lifetimes(emitted,damage):
    store,state,receipt,policy=emitted
    if damage=='wrong-bucket':policy['rules'][0]['bucket']='weather-originals'
    else:policy['rules'][0]['schema']='earthship-confirmed-shared-weather-emission/v3'
    policy['policy_id']=identity({k:v for k,v in policy.items() if k!='policy_id'})
    with pytest.raises(ValueError,match='registered lifecycle rule'):
        snapshot_policy(policy,now=(NOW+timedelta(days=1)).isoformat())


def test_original_weather_lineage_is_read_and_required(emitted,monkeypatch):
    import household.shared_weather_emissions as emissions
    store,state,receipt,policy=emitted;catalog=capture(store);calls=[]
    original=emissions.read_shared_weather_emission
    def refused(root,pin):
        calls.append((root,pin))
        original(root,pin)
        raise ValueError('retained original unavailable')
    monkeypatch.setattr(emissions,'read_shared_weather_emission',refused)
    with pytest.raises(ValueError,match='retained original unavailable'):
        assess_lifecycle(catalog,policy=policy,now=(NOW+timedelta(days=1)).isoformat())
    assert calls==[(store,receipt['emission_id'])]
