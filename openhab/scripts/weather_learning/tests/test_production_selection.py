"""A reviewed profile, not a permissive callback, owns selected production models."""
from dataclasses import replace
from datetime import timedelta
import json
from pathlib import Path
import pytest
from test_production_forecast import serving,NOW
from test_probabilistic import POLICY,pairs
from learning_fixtures import T,SITE,EPOCH,receipt
from daily_temperature_runtime import SOURCE_POLICY
from weather_learning.contracts import canonical,identity
from weather_learning.production_training import fit_production,retain_production
from weather_learning.production_model_admission import prepare_admission
from weather_learning.shadow import ShadowStore


def private(path,value):
 path.write_bytes(canonical(value));path.chmod(0o600);return path


@pytest.fixture
def selected(serving,tmp_path):
 from weather_learning.production_worker import runtime_manifest
 state=ShadowStore(tmp_path/'selected');(state.root/'production-admissions').mkdir(mode=0o700)
 auth=json.loads(Path('docs/operations/weathernext3-capabilities/deployment-policy.json').read_bytes());registered=[]
 for old,_ in serving['models']:
  body=old.to_dict();ctx=body['training_context'];kind=body['kind'];family='temperature_normal' if kind=='temperature' else 'nonnegative'
  rows=[replace(p,forecast=replace(p.forecast,grid_sha256=ctx['grid_sha256'],cohort_sha256=body['training_cohort_sha256'])) for p in pairs(kind)]
  fitted=fit_production(rows,family=family,training_context=ctx,cutoff=T+timedelta(days=15),completed_at=T+timedelta(days=15,minutes=1),policy=POLICY,population_sha256='a'*64,authorization=auth,authorization_sha256=identity(auth))
  ref=retain_production(state,fitted,policy=POLICY);body=fitted.bundle.to_dict();model=body['models'][family]
  admission=prepare_admission(fitted.bundle,family=family,expected_model_sha256=model['model_sha256'],policy=POLICY,authorization=auth,authorization_sha256=identity(auth),admitted_at=T+timedelta(days=15,minutes=2))
  private(state.root/'production-admissions'/(admission['admission_sha256']+'.json'),admission)
  registered.append(dict(bundle_sha256=body['bundle_sha256'],artifact_sha256=ref['artifact_sha256'],model_sha256=model['model_sha256'],admission_sha256=admission['admission_sha256']))
 policy=private(tmp_path/'temperature-policy.json',dict(version=2,streams={'outdoor':dict(SOURCE_POLICY,sensor_epoch=EPOCH)}))
 db=private(tmp_path/'db.json',dict(host='127.0.0.1',port=5432,dbname='openhab',user='weather_temperature_reader',password='synthetic-only'))
 profile=dict(schema='earthship-selected-weather-production-profile/v1',archive=str(serving['read_source'].__self__.root),state=str(state.root),site=SITE.__dict__,models=registered,
  temperature_policy=str(policy),temperature_db_config=str(db),runtime_sha256=identity(runtime_manifest()),authorization_policy_sha256=identity(auth),parallel_shadow_required=False,automatic_actuation=False)
 path=private(tmp_path/'selected-profile.json',profile)
 return path,profile,state


def load(serving,selected,**kwargs):
 from weather_learning.production_selection import from_profile
 from hashlib import sha256
 path,profile,state=selected
 return from_profile(path,expected_sha256=sha256(path.read_bytes()).hexdigest(),archive=serving['read_source'].__self__,site=SITE,clock=lambda:NOW,guard=lambda:None,**kwargs)


def test_reviewed_profile_preflight_is_readonly_and_serves_only_its_registered_models(serving,selected):
 runtime=load(serving,selected);path,profile,state=selected
 before={p:p.read_bytes() for p in state.root.rglob('*') if p.is_file()}
 runtime.capture_contexts(temperature_reader=lambda at,policy,epoch:receipt(at,epoch=epoch))
 product=runtime.prepare(NOW,serving['provider'])
 assert runtime.verify(product) is True
 assert len(runtime.models)==2 and sum(r['prediction'] is not None for r in product.to_dict()['rows'])>40
 assert all(p.read_bytes()==raw for p,raw in before.items())
 assert not (state.root/'production-current.json').exists() and not (state.root/'production-issues').exists()


def test_changed_profile_or_model_capsule_is_refused_before_transport(serving,selected):
 runtime=load(serving,selected);path,profile,state=selected
 runtime.capture_contexts(temperature_reader=lambda at,policy,epoch:receipt(at,epoch=epoch));product=runtime.prepare(NOW,serving['provider'])
 old=path.read_bytes();path.write_bytes(old+b'\n')
 with pytest.raises(ValueError,match='selection|profile'):runtime.verify(product)
 path.write_bytes(old)
 artifact=next((state.root/'production-models').glob('*.json'));artifact.write_bytes(artifact.read_bytes()+b'\n')
 with pytest.raises(ValueError,match='artifact|model'):runtime.verify(product)


def test_unavailable_current_temperature_metadata_keeps_valid_wind_and_names_raw_temperature(serving,selected):
 runtime=load(serving,selected);runtime.capture_contexts(temperature_reader=lambda *args:None)
 product=runtime.prepare(NOW,serving['provider']);body=product.to_dict()
 assert runtime.verify(product) is True
 assert any(r['kind']=='wind' and r['prediction'] is not None for r in body['rows'])
 assert all(r['prediction'] is None and r['reason']=='origin_measurement_context_unavailable' for r in body['rows'] if r['kind']=='temperature')


def test_unreviewed_profile_wrong_archive_and_shadow_mode_are_refused(serving,selected):
 from weather_learning.production_selection import from_profile
 from hashlib import sha256
 path,profile,state=selected
 with pytest.raises(ValueError):from_profile(path,expected_sha256='f'*64,archive=serving['read_source'].__self__,site=SITE,clock=lambda:NOW,guard=lambda:None)
 for change in [dict(parallel_shadow_required=True),dict(archive=str(state.root)),dict(authorization_policy_sha256='f'*64)]:
  private(path,profile|change)
  with pytest.raises(ValueError):load(serving,selected)


def test_expired_models_keep_original_clocks_and_use_named_raw_fallback(serving,selected):
 from weather_learning.production_selection import from_profile
 from weather_learning.provider import load_production_forecast
 from test_production_forecast import original
 from hashlib import sha256
 path,profile,state=selected;future=T+timedelta(days=31,hours=9,minutes=30);archive=serving['read_source'].__self__
 archive.store_snapshot(original(init=T+timedelta(days=31)))
 before={p:p.read_bytes() for p in (state.root/'production-models').glob('*.json')}
 runtime=from_profile(path,expected_sha256=sha256(path.read_bytes()).hexdigest(),archive=archive,site=SITE,clock=lambda:future,guard=lambda:None)
 runtime.capture_contexts(temperature_reader=lambda at,policy,epoch:receipt(at,epoch=epoch))
 provider=load_production_forecast(archive,decision_at=future,required_horizon=timedelta(hours=48),site=SITE)
 product=runtime.prepare(future,provider)
 assert product.to_dict()['rows'] and all(r['prediction'] is None for r in product.to_dict()['rows'])
 assert any(r['reason']=='registered_model_invalid_expired_or_missing_statistics' for r in product.to_dict()['rows'])
 assert runtime.verify(product) is True and all(p.read_bytes()==raw for p,raw in before.items())


def test_common_cycle_can_supply_original_context_without_another_acquisition(serving,selected,monkeypatch):
 from weather_learning.probabilistic_issue import temperature_context
 import weather_temperature_history
 runtime=load(serving,selected)
 def forbidden(*args,**kwargs):pytest.fail('second temperature acquisition')
 monkeypatch.setattr(weather_temperature_history,'fetch_temperature_grid_v2',forbidden)
 contexts={'temperature':temperature_context(receipt(NOW),sampled_at=NOW,acquired_at=NOW,sensor_epoch=EPOCH)}
 product=runtime.prepare(NOW,serving['provider'],origin_contexts=contexts)
 assert any(r['kind']=='temperature' and r['prediction'] is not None for r in product.to_dict()['rows'])
 assert product.to_dict()['origin_contexts']['temperature']==contexts['temperature'].to_dict()
 assert runtime.contexts=={} and runtime.verify(product)
 product=runtime.prepare(NOW,serving['provider'],origin_contexts={})
 assert all(r['prediction'] is None for r in product.to_dict()['rows'] if r['kind']=='temperature')
 with pytest.raises(ValueError,match='original cycle'):
  runtime.prepare(NOW,serving['provider'],origin_contexts={'temperature':contexts['temperature'].to_dict()})


def test_reviewed_compact_profile_through_confirmed_publication(serving,selected,tmp_path):
 from household.state_publication import publish_household_state
 from test_household_state_publication import Publication
 from weather_learning.production_emissions import read_issue,read_emission
 from weather_learning.production_publish import production_states,publish_cycle
 from weather_learning.production_queue import ProductionQueue
 from weather_learning.production_selection import SHARED_SCHEMA
 path,profile,state=selected
 store=tmp_path/'shared'
 store.mkdir(mode=0o700)
 publish_household_state(Publication().state(),store=store,expected_current_id=None,guard=lambda:None)
 compact=profile|dict(schema=SHARED_SCHEMA,production_issue_blob_store=str(store),shared_store_maximum_bytes=16*1024**2)
 for invalid in (compact|dict(schema=profile['schema']),compact|dict(shared_store_maximum_bytes=True),
                 compact|dict(production_issue_blob_store=str(state.root)),compact|dict(shared_store_maximum_bytes=0)):
  private(path,invalid)
  with pytest.raises(ValueError):load(serving,selected)
 private(path,compact)
 runtime=load(serving,selected)
 runtime.capture_contexts(temperature_reader=lambda at,policy,epoch:receipt(at,epoch=epoch))
 provider=serving['provider']
 product=runtime.prepare(NOW,provider)
 states=production_states(provider,now=NOW,production=product)
 attempt=dict(started_at=NOW.isoformat(),provider=provider.to_dict(),states=states,states_sha256=identity(states))
 attempt['attempt_sha256']=identity(attempt)
 pin=runtime.retain(product,provider,attempt,None)
 descriptor=json.loads((state.root/'production-issues'/(pin+'.json')).read_bytes())
 assert descriptor['schema']=='earthship-production-issue-shared-capsule/v1'
 transport={}
 publication=publish_cycle(provider,now=NOW,production=product,put_state=transport.__setitem__,read_state=transport.__getitem__,authorize=lambda candidate:candidate is provider and runtime.verify(product))
 result=dict(attempt_sha256=attempt['attempt_sha256'],status='PUBLISHED',completed_at=(NOW+timedelta(seconds=5)).isoformat(),publication=publication)
 result['result_sha256']=identity(result)
 emission=runtime.retain(product,provider,attempt,result)
 reopened=ShadowStore(state.root,production_issue_blob_store=store)
 assert read_issue(reopened,pin).to_dict()==product.to_dict()
 assert read_emission(reopened,emission['emission_sha256'])==emission
 with ProductionQueue(reopened).connect() as db:
  assert db.execute('SELECT COUNT(*) FROM targets').fetchone()[0]==len(emission['score_rows'])>0
 assert (state.root/'production-forecast.json').is_file()

 # Switching back to inline writes must preserve access to the issued compact original.
 from weather_learning.production_selection import INLINE_WITH_SHARED_READER
 rollback=profile|dict(schema=INLINE_WITH_SHARED_READER,production_issue_blob_store=str(store))
 private(path,rollback|dict(shared_store_maximum_bytes=1024))
 with pytest.raises(ValueError):load(serving,selected)
 private(path,rollback)
 restored=load(serving,selected)
 restored.capture_contexts(temperature_reader=lambda at,policy,epoch:receipt(at,epoch=epoch))
 replay=restored.prepare(NOW,provider)
 assert restored.issue_store==store and restored.issue_budget is None
 issue_path=state.root/'production-issues'/(pin+'.json')
 before=issue_path.read_bytes()
 assert restored.retain(replay,provider,attempt,None)==pin
 assert issue_path.read_bytes()==before
 assert restored.retain(replay,provider,attempt,result)==emission
 # A distinct private owner proves the same profile writes a new inline file.
 import shutil
 other=tmp_path/'restored'
 other.mkdir(mode=0o700)
 for name in ('production-models','production-admissions'):
  shutil.copytree(state.root/name,other/name)
 private(path,rollback|dict(state=str(other)))
 writer=load(serving,selected)
 writer.capture_contexts(temperature_reader=lambda at,policy,epoch:receipt(at,epoch=epoch))
 replay=writer.prepare(NOW,provider)
 assert writer.retain(replay,provider,attempt,None)==pin
 assert json.loads((other/'production-issues'/issue_path.name).read_bytes())['schema']=='earthship-production-issue-lossless-capsule/v1'
