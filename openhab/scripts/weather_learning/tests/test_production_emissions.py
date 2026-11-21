"""Only confirmed production writes create new as-issued identities."""
from datetime import timedelta
import copy
import pytest
from test_production_forecast import serving,prepare,NOW
from weather_learning.contracts import identity
from weather_learning.shadow import ShadowStore
from weather_learning.production_publish import production_states,publish_cycle


def published(serving):
 product=prepare(serving);provider=serving['provider'];states=production_states(provider,now=NOW,production=product);store={}
 publication=publish_cycle(provider,now=NOW,production=product,put_state=lambda k,v:store.__setitem__(k,v),read_state=store.__getitem__,authorize=lambda p:True)
 attempt=dict(started_at=NOW.isoformat(),provider=provider.to_dict(),states=states,states_sha256=identity(states))
 attempt['attempt_sha256']=identity(attempt)
 result=dict(attempt_sha256=attempt['attempt_sha256'],status='PUBLISHED',completed_at=(NOW+timedelta(seconds=5)).isoformat(),publication=publication)
 result['result_sha256']=identity(result)
 return product,attempt,result


def test_prepared_original_has_no_issued_receipt_and_confirmed_write_retains_exact_prediction(serving,tmp_path):
 from weather_learning.production_emissions import retain_prepared,confirm_publication,read_emission
 product,attempt,result=published(serving);state=ShadowStore(tmp_path/'private')
 ref=retain_prepared(state,product,provider=serving['provider'],now=NOW)
 assert ref==product.to_dict()['issue_sha256'] and not list((state.root/'production-emissions').glob('*.json'))
 emission=confirm_publication(state,product,provider=serving['provider'],attempt=attempt,result=result)
 assert emission['issued'] is True and emission['issue_sha256']==ref and emission['parallel_shadow_required'] is False
 assert read_emission(state,emission['emission_sha256'])==emission
 assert product.to_dict()['issued'] is False
 assert len(emission['score_rows'])<=48 and len(emission['published_rows'])>len(emission['score_rows'])
 assert all(row['kind'] in ('temperature','wind') for row in emission['published_rows'])
 assert emission['publication_original']==result
 before={p:p.read_bytes() for name in ('production-issues','production-emissions') for p in (state.root/name).glob('*.json')}
 assert confirm_publication(state,product,provider=serving['provider'],attempt=attempt,result=result)==emission
 assert all(path.read_bytes()==raw for path,raw in before.items())


@pytest.mark.parametrize('change',['failed','unconfirmed','wrong_states','late','different_issue'])
def test_failed_mismatched_or_late_publication_cannot_become_an_issued_prediction(serving,tmp_path,change):
 from weather_learning.production_emissions import retain_prepared,confirm_publication
 product,attempt,result=published(serving);state=ShadowStore(tmp_path/'state');retain_prepared(state,product,provider=serving['provider'],now=NOW)
 result=copy.deepcopy(result)
 if change=='failed':result['status']='FAILED'
 elif change=='unconfirmed':result['publication']['verified_items'].pop()
 elif change=='wrong_states':result['publication']['states_sha256']='f'*64
 elif change=='late':result['completed_at']=(NOW+timedelta(seconds=86)).isoformat()
 elif change=='different_issue':result['publication']['production_issue_sha256']='f'*64
 result['result_sha256']=identity({k:v for k,v in result.items() if k!='result_sha256'})
 with pytest.raises(ValueError):confirm_publication(state,product,provider=serving['provider'],attempt=attempt,result=result)
 assert not list((state.root/'production-emissions').glob('*.json'))


def test_emission_requires_the_original_persisted_issue_before_any_publication_claim(serving,tmp_path):
 from weather_learning.production_emissions import confirm_publication
 product,attempt,result=published(serving);state=ShadowStore(tmp_path/'state')
 with pytest.raises((ValueError,FileNotFoundError)):confirm_publication(state,product,provider=serving['provider'],attempt=attempt,result=result)


def test_retention_compresses_repeated_original_fields_losslessly_with_a_bounded_reader(serving,tmp_path):
 from weather_learning.production_emissions import retain_prepared,read_issue
 from weather_learning.contracts import canonical
 product=prepare(serving);state=ShadowStore(tmp_path/'bounded')
 pin=retain_prepared(state,product,provider=serving['provider'],now=NOW)
 path=state.root/'production-issues'/(pin+'.json')
 assert path.stat().st_size<len(canonical(product.to_dict()))/2
 assert read_issue(state,pin).to_dict()==product.to_dict()


def test_compressed_original_cannot_expand_beyond_the_existing_object_bound(serving,tmp_path):
 import base64,gzip,json
 from weather_learning.production_emissions import retain_prepared,read_issue
 from weather_learning.contracts import canonical
 product=prepare(serving);state=ShadowStore(tmp_path/'expansion');pin=retain_prepared(state,product,provider=serving['provider'],now=NOW)
 path=state.root/'production-issues'/(pin+'.json');capsule=json.loads(path.read_bytes())
 capsule['uncompressed_bytes']=16*1024**2
 capsule['gzip_base64']=base64.b64encode(gzip.compress(b'x'*(16*1024**2+1),mtime=0)).decode()
 capsule['capsule_sha256']=identity({k:v for k,v in capsule.items() if k!='capsule_sha256'});path.write_bytes(canonical(capsule))
 with pytest.raises(ValueError,match='bounded'):read_issue(state,pin)


def test_original_emission_reader_does_not_regenerate_forecasts_with_a_later_publisher(serving,tmp_path,monkeypatch):
 import weather_learning.production_emissions as emissions
 product,attempt,result=published(serving);state=ShadowStore(tmp_path/'later-reader')
 emissions.retain_prepared(state,product,provider=serving['provider'],now=NOW)
 emission=emissions.confirm_publication(state,product,provider=serving['provider'],attempt=attempt,result=result)
 monkeypatch.setattr(emissions,'production_states',lambda *args,**kwargs:pytest.fail('original reader reran a later publisher'))
 assert emissions.read_emission(state,emission['emission_sha256'])==emission


def test_compact_issue_preserves_full_emission_and_uses_only_selected_blob_store(serving,tmp_path):
 from household.weather_blob_storage import encode_production_issue,decode
 from weather_learning.production_emissions import retain_prepared,confirm_publication,read_emission,read_issue
 import json
 product,attempt,result=published(serving)
 store=tmp_path/'shared'
 state=ShadowStore(tmp_path/'owner',production_issue_blob_store=store)
 pin=retain_prepared(state,product,provider=serving['provider'],now=NOW)
 emission=confirm_publication(state,product,provider=serving['provider'],attempt=attempt,result=result)
 path=state.root/'production-issues'/(pin+'.json')
 legacy=path.read_bytes()
 descriptor,blobs=encode_production_issue(product.to_dict())
 directory=store/'weather-blobs'
 directory.mkdir(mode=0o700,parents=True)
 for key,raw in blobs.items():
  blob=directory/(key+'.json')
  blob.write_bytes(raw)
  blob.chmod(0o600)
 path.write_bytes(descriptor)
 assert read_issue(state,pin).to_dict()==product.to_dict()
 assert read_emission(state,emission['emission_sha256'])==emission
 with pytest.raises(ValueError,match='explicit'):
  read_issue(ShadowStore(state.root),pin)
 with pytest.raises(ValueError):
  decode(json.loads(descriptor),blobs.__getitem__)
 key,other=list(blobs)[:2]
 parent=directory/(key+'.json')
 parent.unlink()
 with pytest.raises(FileNotFoundError):
  read_issue(state,pin)
 parent.write_bytes(blobs[other])
 parent.chmod(0o600)
 with pytest.raises(ValueError,match='weather storage blob differs'):
  read_issue(state,pin)
 path.write_bytes(legacy)
 assert read_issue(ShadowStore(state.root),pin).to_dict()==product.to_dict()


def test_compact_preparation_reuses_verified_blobs_and_encodes_only_absent_parents(serving,monkeypatch):
 import household.weather_blob_storage as storage
 issue=prepare(serving).to_dict()
 expected,originals=storage.encode_production_issue(issue)
 absent=next(iter(originals))
 packed=[]
 pack=storage._pack
 def instrument(raw):
  packed.append(len(raw))
  return pack(raw)
 monkeypatch.setattr(storage,'_pack',instrument)
 def selected(pin):
  if pin==absent:raise FileNotFoundError(pin)
  return originals[pin]
 descriptor,new=storage.encode_production_issue(issue,read_existing_blob=selected)
 assert descriptor==expected and new=={absent:originals[absent]}
 assert len(packed)==2  # One absent parent and the residual issue.
 descriptor,new=storage.encode_production_issue(issue,read_existing_blob=originals.__getitem__)
 assert descriptor==expected and new=={} and len(packed)==3
 with pytest.raises(ValueError):
  storage.encode_production_issue(issue,read_existing_blob=lambda pin:b'{}')
 def inaccessible(pin):raise PermissionError(pin)
 with pytest.raises(PermissionError):
  storage.encode_production_issue(issue,read_existing_blob=inaccessible)


def test_shared_quota_counts_all_publisher_archive_buckets(tmp_path, monkeypatch):
    from household import weather_originals as archive
    from household.state_storage import OPPORTUNITY_FILES
    from weather_learning.production_issue_writer import archive_size

    expected = {}
    for name in OPPORTUNITY_FILES:
        path = tmp_path / name
        path.write_bytes(b'{}')
        path.chmod(0o600)
        expected[path] = 2
    for name in ('objects', 'weather-originals', 'weather-emissions', 'weather-blobs',
                 'advice-originals', 'state-emissions', 'observation-originals'):
        folder = tmp_path / name
        folder.mkdir(mode=0o700)
        path = folder / '.interrupted-example'
        path.write_bytes(b'payload')
        path.chmod(0o600)
        expected[path] = 7
    monkeypatch.setattr(archive, 'MAX_OBJECTS', len(expected) + 1)
    assert dict(archive.archive_inventory(tmp_path)) == expected
    assert archive_size(tmp_path, reserve=1) == sum(expected.values())
    with pytest.raises(ValueError, match='object-count'):
        archive_size(tmp_path, reserve=2)
