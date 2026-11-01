"""Lossless weather custody and original-view checks, with no numerical replay."""
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
import pytest
from household.codec import canonical,loads,identity
from household.state_archive_catalog import capture
from household.state_archive_weather import resolve_weather_evidence
from household.state_publication import publish_household_state
from household.weather_originals import encode_weather_original
from household.weather_blob_storage import encode as encode_storage
from test_cycle_weather_custody import custody,selected,serving,NOW


def write(path,raw):
    path.write_bytes(raw);path.chmod(0o600)


@pytest.mark.parametrize('version',[1,2])
def test_both_weather_storage_versions_resolve_literal_embedded_original_and_public_view(tmp_path,custody,version):
    state,evidence=custody;store=tmp_path/'shared';publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    path=store/'weather-originals'/(evidence['weather_id']+'.json')
    if version==1:write(path,encode_weather_original(evidence,state['forecast']['weather']))
    before={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()};catalog=capture(store);result=resolve_weather_evidence(catalog)
    assert result['unresolved']==[] and result['unvalidated_public_views']==[]
    assert evidence['evidence_id'] in result['resolved'] and result['originals'][0]['public_view_validated']
    assert not result['numerical_original_replay_qualified'] and not result['execution_authorized']
    assert result['originals'][0]['original_bytes_sha256']==sha256(canonical(evidence)).hexdigest()
    assert before=={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage',['changed_blob','missing_blob','changed_state','changed_capsule'])
def test_cataloged_weather_original_cannot_be_replaced_or_repaired(tmp_path,custody,damage):
    state,evidence=custody;store=tmp_path/'shared';publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence);catalog=capture(store)
    if damage in ('changed_blob','missing_blob'):
        p=next((store/'weather-blobs').iterdir())
        if damage=='missing_blob':p.unlink()
        else:write(p,p.read_bytes()+b' ')
    elif damage=='changed_state':
        p=store/'objects'/(state['state_id']+'.json');write(p,p.read_bytes()+b' ')
    else:
        p=store/'weather-originals'/(evidence['weather_id']+'.json');write(p,p.read_bytes()+b' ')
    with pytest.raises((ValueError,FileNotFoundError)):resolve_weather_evidence(catalog)


def test_resealed_capsule_cannot_hide_changed_original_evidence_identity(tmp_path,custody):
    state,evidence=custody;store=tmp_path/'shared';publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    altered=deepcopy(evidence);altered['production_available_by']='2026-01-01T00:00:00Z'
    raw,blobs=encode_storage(altered)
    for pin,blob in blobs.items():write(store/'weather-blobs'/(pin+'.json'),blob)
    write(store/'weather-originals'/(evidence['weather_id']+'.json'),raw)
    with pytest.raises(ValueError,match='identity'):resolve_weather_evidence(capture(store))


@pytest.mark.parametrize('selection',[[],['f'*64],['not-a-digest'],['a'*64,'a'*64],True])
def test_explicit_batch_cannot_claim_unrequested_or_unknown_evidence(tmp_path,custody,selection):
    state,evidence=custody;store=tmp_path/'shared';publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence);catalog=capture(store)
    if selection==[]:
        r=resolve_weather_evidence(catalog,evidence_ids=[])
        assert r['resolved']=={} and r['not_requested']==[evidence['evidence_id']] and not r['catalog_claims_complete']
        assert r['bytes_read']==0 and r['expanded_bytes']==0
    else:
        with pytest.raises(ValueError,match='subset'):resolve_weather_evidence(catalog,evidence_ids=selection)


def test_explicit_complete_batch_binds_same_original_as_full_scan(tmp_path,custody):
    state,evidence=custody;store=tmp_path/'shared';publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence);catalog=capture(store)
    a=resolve_weather_evidence(catalog);b=resolve_weather_evidence(catalog,evidence_ids=[evidence['evidence_id']])
    assert a['resolved']==b['resolved'] and a['originals']==b['originals']
    assert a['current_inventory_revalidated'] and not b['current_inventory_revalidated']
    assert b['catalog_claims_complete'] and b['not_requested']==[] and b['validation_inputs']


def test_immutable_batch_survives_new_publication_without_claiming_current_inventory(tmp_path,custody):
    state,evidence=custody;store=tmp_path/'shared';publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence);catalog=capture(store)
    # An unrelated current-pointer update cannot renew old clocks or prevent a
    # bounded proof over the already captured immutable material.
    newer=deepcopy(state);newer['previous_state_id']=state['state_id'];newer['generation_sequence']+=1
    newer['state_id']=identity({k:v for k,v in newer.items() if k!='state_id'})
    publish_household_state(newer,store=store,expected_current_id=state['state_id'],guard=lambda:None,weather_evidence=evidence)
    result=resolve_weather_evidence(catalog,evidence_ids=[evidence['evidence_id']])
    assert not result['current_inventory_revalidated'] and result['originals'][0]['public_view_validated']
    assert all(r['path']!='current.json' for r in result['validation_inputs'])
    with pytest.raises(ValueError):resolve_weather_evidence(catalog)


def test_returned_weather_proof_is_detached_from_catalog_metadata(tmp_path,custody):
    state,evidence=custody;store=tmp_path/'shared';publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence);catalog=capture(store)
    result=resolve_weather_evidence(catalog,evidence_ids=[evidence['evidence_id']]);before=canonical(result)
    for row in catalog['objects']:row['signature'][0]=-1
    assert canonical(result)==before
