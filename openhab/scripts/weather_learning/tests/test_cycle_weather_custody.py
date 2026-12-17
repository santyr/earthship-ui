"""Real fitted originals, common-store custody, readback and cold replay."""
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
import pytest
from test_production_forecast import serving,NOW
from test_selected_production_weather_view import selected
from household.codec import canonical,identity
from household.cycle_weather import cycle_weather_runtime
from household.weather_blob_storage import encode as encode_storage
from household.weather_originals import encode_weather_original,read_weather_original,replay_weather_original,confirm_weather_publication
from household.state_fields import build_household_snapshot,clock
from household.state_publication import assemble_household_state,publish_household_state,read_current
from household.forecast_contracts import seal_bundle
from weather_learning.production_worker import runtime_manifest


@pytest.fixture
def custody(selected,serving):
    view,provider,product,native=selected
    snap=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'synthetic'},operating_context={},
        as_of=NOW.isoformat(),known_at=NOW.isoformat(),temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64).to_dict()
    view=deepcopy(view);view['input_snapshot_id']=snap['snapshot_id'];view['weather_id']=identity({k:v for k,v in view.items() if k!='weather_id'})
    models=product.to_dict()['model_originals'];admissions=product.to_dict()['admissions'];runtime=runtime_manifest()
    # Synthetic configuration ownership; fitted parameters, sources and
    # admissions are genuine fixture products, not invented numerical output.
    profile=dict(schema='earthship-selected-weather-production-profile/v1',runtime_sha256=identity(runtime),models=[
        dict(bundle_sha256=p,model_sha256=admissions[p]['model_sha256'],admission_sha256=admissions[p]['admission_sha256'],artifact_sha256='c'*64) for p in models])
    release=dict(schema='earthship-weather-reviewed-release/v2',selected_profile_sha256=sha256(canonical(profile)).hexdigest())
    config=dict(schema='earthship-weather-production-config/v2',selected_profile_path='/synthetic/profile',release_path='/synthetic/release',
        selected_profile_sha256=sha256(canonical(profile)).hexdigest(),release_sha256=sha256(canonical(release)).hexdigest(),runtime_manifest=runtime)
    originals={'/synthetic/config':canonical(config).decode(),'/synthetic/profile':canonical(profile).decode(),'/synthetic/release':canonical(release).decode()}
    evidence=dict(schema='earthship-cycle-weather-original/v1',weather_id=view['weather_id'],input_snapshot_id=view['input_snapshot_id'],
        plan_receipt_sha256='d'*64,native_forecast=native,provider=provider.to_dict(),production=product.to_dict(),production_available_by=NOW.isoformat(),
        configuration_originals=originals,configuration_sha256s={n:sha256(s.encode()).hexdigest() for n,s in originals.items()},
        numerical_policy=serving['policy'],runtime_manifest=cycle_weather_runtime(),automatic_actuation=False)
    evidence['evidence_id']=identity(evidence)
    bundle=seal_bundle(dict(input_snapshot_id=snap['snapshot_id'],selection_id='e'*64,scenario_id='baseline',origin=view['origin'],
        computed_at=view['computed_at'],available_at=view['available_at'],valid_until=view['valid_until'],weather=view,products=[],component_status={}))
    state=assemble_household_state(snapshot=snap,forecast=bundle,advisories=None,history={},applicability={},previous_state=None,now=(NOW+timedelta(seconds=3)).isoformat())
    return state,evidence


def test_real_originals_roundtrip_and_cold_numerical_replay_without_issue_claim(tmp_path,custody):
    state,evidence=custody;weather=state['forecast']['weather'];raw=encode_weather_original(evidence,weather)
    assert len(raw)<len(canonical(evidence))
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    restored=read_weather_original(tmp_path,weather);assert restored==evidence
    assert replay_weather_original(restored,weather).to_dict()==evidence['production']
    assert restored['production']['issued'] is False
    assert not list((tmp_path/'weather-emissions').glob('*'))


def test_actual_state_readback_has_separate_issued_receipt_and_original_expiry(tmp_path,custody):
    state,evidence=custody
    with pytest.raises(ValueError,match='readback'):
        confirm_weather_publication(state,store=tmp_path,now=state['published_at'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    receipt=confirm_weather_publication(state,store=tmp_path,now=(NOW+timedelta(seconds=4)).isoformat(),guard=lambda:None,maximum_store_bytes=16*1024**2)
    assert receipt['issued'] is True and receipt['publication_target']=='household_shared_state'
    assert receipt['evidence_id']==evidence['evidence_id'] and receipt['state_bytes_sha256']==sha256(canonical(state)).hexdigest()
    assert not receipt['local_coverage_qualified'] and not receipt['probability_claim']
    assert read_current(tmp_path)==state and state['forecast']['weather']['valid_until']!=receipt['confirmed_at']
    used=sum(p.stat().st_size for name in ('objects','weather-originals','weather-emissions','weather-blobs') for p in (tmp_path/name).iterdir())
    assert confirm_weather_publication(state,store=tmp_path,now=receipt['confirmed_at'],guard=lambda:None,maximum_store_bytes=used)==receipt
    with pytest.raises(ValueError,match='clock'):
        confirm_weather_publication(state,store=tmp_path,now=state['forecast']['weather']['valid_until'],guard=lambda:None,maximum_store_bytes=16*1024**2)


def test_custody_and_state_share_one_existing_archive_quota(tmp_path,custody):
    state,evidence=custody;capsule,blobs=encode_storage(evidence)
    total=len(canonical(state))+len(capsule)+sum(map(len,blobs.values()))
    with pytest.raises(ValueError,match='retention budget'):
        publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence,maximum_store_bytes=total-1)
    assert read_current(tmp_path) is None and not list((tmp_path/'weather-originals').glob('*'))
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence,maximum_store_bytes=total)
    with pytest.raises(ValueError,match='retention budget'):
        confirm_weather_publication(state,store=tmp_path,now=state['published_at'],guard=lambda:None,maximum_store_bytes=total)
    assert read_current(tmp_path)==state  # Confirmation failure cannot erase real publication.


def test_originals_before_pointer_do_not_become_an_emission_after_failed_commit(tmp_path,custody):
    state,evidence=custody;calls=[]
    def guard():
        calls.append(True)
        if list((tmp_path/'weather-originals').glob('*.json')):raise OSError('synthetic failure after retaining originals')
    with pytest.raises(OSError):publish_household_state(state,store=tmp_path,expected_current_id=None,guard=guard,weather_evidence=evidence)
    assert read_current(tmp_path) is None
    assert read_weather_original(tmp_path,state['forecast']['weather'])==evidence
    with pytest.raises(ValueError,match='readback'):
        confirm_weather_publication(state,store=tmp_path,now=state['published_at'],guard=lambda:None,maximum_store_bytes=16*1024**2)


def test_reidentified_wrong_projection_and_changed_compressed_original_are_refused(tmp_path,custody):
    state,evidence=custody;bad=deepcopy(evidence)
    bad['production']['rows'][0]['raw_presentation_value']+=1
    bad['production']['issue_sha256']=identity({k:v for k,v in bad['production'].items() if k!='issue_sha256'})
    bad['evidence_id']=identity({k:v for k,v in bad.items() if k!='evidence_id'})
    with pytest.raises(ValueError):publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=bad)
    assert read_current(tmp_path) is None
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    path=tmp_path/'weather-originals'/(state['forecast']['weather']['weather_id']+'.json')
    path.write_bytes(path.read_bytes().replace(b'"original_bytes_sha256":"',b'"original_bytes_sha256":"0'))
    with pytest.raises(ValueError):read_weather_original(tmp_path,state['forecast']['weather'])
    assert read_current(tmp_path)==state


def test_existing_v1_custody_is_preserved_byte_for_byte(tmp_path,custody):
    state,evidence=custody;weather=state['forecast']['weather']
    folder=tmp_path/'weather-originals';folder.mkdir(mode=0o700)
    path=folder/(weather['weather_id']+'.json');raw=encode_weather_original(evidence,weather)
    path.write_bytes(raw);path.chmod(0o600)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    assert path.read_bytes()==raw and read_weather_original(tmp_path,weather)==evidence
    assert not (tmp_path/'weather-blobs').exists()


def test_missing_blob_withholds_custody_without_erasing_published_state(tmp_path,custody):
    state,evidence=custody
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    blob=next((tmp_path/'weather-blobs').glob('*.json'));blob.unlink()
    with pytest.raises(FileNotFoundError):read_weather_original(tmp_path,state['forecast']['weather'])
    assert read_current(tmp_path)==state
    with pytest.raises(FileNotFoundError):
        confirm_weather_publication(state,store=tmp_path,now=state['published_at'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    assert not list((tmp_path/'weather-emissions').glob('*.json'))



def test_shared_emission_predeclares_only_actual_future_hourly_targets(tmp_path,custody):
    from household.weather_score_targets import declare_shared_weather_targets,POLICY_ID
    state,evidence=custody;weather=state['forecast']['weather']
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    receipt=confirm_weather_publication(state,store=tmp_path,now=state['published_at'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    assert receipt['schema']=='earthship-confirmed-shared-weather-emission/v2'
    assert receipt['score_policy_id']==POLICY_ID and 0<len(receipt['score_rows'])<=48
    assert len(receipt['published_rows'])>=len(receipt['score_rows'])
    assert {r['row_sha256'] for r in receipt['score_rows']}<={r['row_sha256'] for r in receipt['published_rows']}
    for ref in receipt['score_rows']:
        assert clock(ref['at'])>clock(receipt['confirmed_at'])
    changed=deepcopy(weather);changed['detail']['days'][0]['hours'][0]['tempF']+=1
    with pytest.raises(ValueError,match='differs'):declare_shared_weather_targets(evidence,changed,confirmed_at=state['published_at'])



def test_shared_emission_reader_checks_original_state_and_declared_membership(tmp_path,custody):
    from household.shared_weather_emissions import read_shared_weather_emission
    state,evidence=custody
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    receipt=confirm_weather_publication(state,store=tmp_path,now=state['published_at'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    assert read_shared_weather_emission(tmp_path,receipt['emission_id'])==(receipt,state,evidence)
    bad=deepcopy(receipt);bad['score_rows']=[];bad['emission_id']=identity({k:v for k,v in bad.items() if k!='emission_id'})
    p=tmp_path/'weather-emissions'/(bad['emission_id']+'.json');p.write_bytes(canonical(bad));p.chmod(0o600)
    with pytest.raises(ValueError,match='declaration'):read_shared_weather_emission(tmp_path,bad['emission_id'])



def test_shared_scoring_uses_predeclared_original_and_mature_observation(tmp_path,custody,monkeypatch):
    from household.shared_weather_scoring import score_shared_weather
    from weather_learning.marginal_outcomes import temperature_observation
    from learning_fixtures import receipt as temperature_receipt,EPOCH
    state,evidence=custody
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    emission=confirm_weather_publication(state,store=tmp_path,now=state['published_at'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    target=next(r for r in emission['score_rows'] if r['kind']=='temperature');at=clock(target['at'])
    observation=temperature_observation(temperature_receipt(at,celsius=12),target=at,acquired_at=at+timedelta(minutes=3),sensor_epoch=EPOCH,observation_policy_sha256='c'*64)
    args=dict(emission_id=emission['emission_id'],row_sha256=target['row_sha256'],observation=observation)
    def inference_forbidden(*a,**k):raise AssertionError('scoring must not run forecast inference')
    monkeypatch.setattr('weather_learning.production_forecast.prepare_production_forecast',inference_forbidden)
    scored=score_shared_weather(tmp_path,**args,assessed_at=(at+timedelta(minutes=3)).isoformat())
    assert scored['status']=='scored' and scored['publication_target']=='household_shared_state'
    assert scored['raw']['absolute_error']==2 and scored['local'] is not None
    assert not scored['model_retrained'] and scored['issued_prediction_used']
    with pytest.raises(ValueError,match='mature'):score_shared_weather(tmp_path,**args,assessed_at=(at+timedelta(minutes=2)).isoformat())
    with pytest.raises(ValueError,match='predeclared'):score_shared_weather(tmp_path,**{**args,'row_sha256':'f'*64},assessed_at=(at+timedelta(minutes=3)).isoformat())

    changed_epoch='00000000-0000-4000-8000-000000000009'
    changed_observation=temperature_observation(temperature_receipt(at,celsius=12,epoch=changed_epoch),target=at,acquired_at=at+timedelta(minutes=3),sensor_epoch=changed_epoch,observation_policy_sha256='c'*64)
    changed=score_shared_weather(tmp_path,**{**args,'observation':changed_observation},assessed_at=(at+timedelta(minutes=3)).isoformat())
    assert changed['status']=='observation_cohort_mismatch' and changed['raw'] is None and changed['local'] is None
    legacy={k:v for k,v in emission.items() if k not in ('score_policy_id','evaluation_population','published_rows','score_rows','emission_id')}
    legacy['schema']='earthship-confirmed-shared-weather-emission/v1';legacy['emission_id']=identity(legacy)
    path=tmp_path/'weather-emissions'/(legacy['emission_id']+'.json');path.write_bytes(canonical(legacy));path.chmod(0o600)
    with pytest.raises(ValueError,match='not predeclared'):score_shared_weather(tmp_path,**{**args,'emission_id':legacy['emission_id']},assessed_at=(at+timedelta(minutes=3)).isoformat())



def test_shared_score_population_is_fixed_to_one_issue_per_hour(custody):
    from household.weather_score_targets import declare_shared_weather_targets,POLICY
    state,evidence=custody
    assert POLICY['issue_origin_utc_minute']==30
    original=declare_shared_weather_targets(evidence,state['forecast']['weather'],confirmed_at=state['published_at'])
    assert original['score_rows']
    shifted=deepcopy(evidence)
    shifted['production']['decision_at']=(NOW+timedelta(minutes=5)).isoformat()
    # Pure policy-unit check; original identity validation belongs to custody.
    other=declare_shared_weather_targets(shifted,state['forecast']['weather'],confirmed_at=(NOW+timedelta(minutes=5,seconds=3)).isoformat())
    assert other['score_rows']==[] and other['published_rows']==original['published_rows']
