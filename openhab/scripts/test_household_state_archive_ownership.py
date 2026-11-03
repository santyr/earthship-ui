from pathlib import Path
from hashlib import sha256
import os
import pytest
from household.codec import identity
from household.state_archive_catalog import signature
from household.state_archive_ownership import classify_archive_ownership
from household.state_retention_partitions import compose_custody_partitions


def write(path,raw=b'original'):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700);path.write_bytes(raw);path.chmod(0o600);return path


@pytest.fixture
def owned(tmp_path):
    shared=tmp_path/'shared';shared.mkdir(mode=0o700);cal=tmp_path/'calibrated';cal.mkdir(mode=0o700)
    for p in (shared/'publication.lock',cal/'worker.lock',cal/'outcomes/worker.lock'):write(p,b'')
    paths=[write(shared/'objects'/('a'*64+'.json')),write(cal/'forecasts'/('b'*64+'.component-energy-v2.json')),
        write(cal/'outcomes'/('c'*64+'.calibrated-score-v1.json.gz')),write(cal/'packages'/('d'*64+'.source-package.json')),
        write(cal/'owners'/('e'*64+'.profile.json')),write(shared/'current.json'),write(cal/'outcomes/index.json'),
        write(cal/'outcomes/.model-request-interrupted.json'),write(tmp_path/'runtime.py')]
    rows=[dict(id=identity(dict(path=str(p),bytes_sha256=sha256(p.read_bytes()).hexdigest())),path=str(p),bytes=p.stat().st_size,bytes_sha256=sha256(p.read_bytes()).hexdigest(),signature=signature(p),dependencies=[],retain_until=None) for p in paths]
    artifact=dict(schema='synthetic-custody/v1',objects=rows,roots={});c=compose_custody_partitions([dict(authority='fixture',artifact=artifact,artifact_sha256=identity(artifact))])
    return dict(shared=shared,cal=cal,paths=paths,composition=c)


def run(v,**kw):return classify_archive_ownership(v['composition'],shared_store=v['shared'],calibrated_store=v['cal'],**kw)


def test_immutable_buckets_and_owner_controls_stay_distinct(owned):
    r=run(owned);assert r['counts']==dict(recognized_immutable_archive=5,protected_owner_control_or_unknown=3,protected_external=1)
    assert len(r['required_locks']['calibrated_energy'])==2 and len(r['required_locks']['shared_state'])==1
    assert r['lock_order']==sorted(r['lock_order']) and r['original_file_signatures_verified']
    assert not r['execution_authorized'] and not r['lifecycle_qualified'] and not r['filesystem_collection_authority_qualified']


@pytest.mark.parametrize('damage',['alias','hardlink','file_mode','file_bytes','lock_mode','lock_missing','root_overlap'])
def test_changed_or_ambiguous_owner_scope_is_refused(owned,damage):
    v=owned;path=v['paths'][0]
    if damage=='alias':old=path.with_name('original.json');path.rename(old);path.symlink_to(old.name)
    elif damage=='hardlink':os.link(path,path.with_name('alias.json'))
    elif damage=='file_mode':path.chmod(0o644)
    elif damage=='file_bytes':path.write_bytes(b'changed')
    elif damage=='lock_mode':(v['cal']/'worker.lock').chmod(0o644)
    elif damage=='lock_missing':(v['shared']/'publication.lock').unlink()
    else:v['cal']=v['shared']
    with pytest.raises((ValueError,FileNotFoundError)):run(v)


def test_new_unrelated_publication_is_not_claimed_as_complete_inventory(owned):
    v=owned;checks=[]
    def guard():
        checks.append(1)
        if len(checks)==8:write(v['shared']/'objects'/('f'*64+'.json'),b'new publication')
    r=run(v,guard=guard);assert not r['namespace_inventory_complete'] and r['counts']['recognized_immutable_archive']==5


@pytest.mark.parametrize('name,expected',[
    ('a'*64+'.shared-energy-outcome-v1.json.gz','recognized_immutable_archive'),
    ('shared-index.json','protected_owner_control_or_unknown'),
    ('a'*64+'.shared-thermal-outcome-v1.json.gz','protected_owner_control_or_unknown'),
    ('not-a-digest.shared-energy-outcome-v1.json.gz','protected_owner_control_or_unknown'),
])
def test_shared_energy_score_namespace_does_not_grant_control_or_thermal_ownership(owned,name,expected):
    path=write(owned['cal']/'outcomes'/name)
    pin=sha256(path.read_bytes()).hexdigest()
    row=dict(id=identity(dict(path=str(path),bytes_sha256=pin)),path=str(path),
        bytes=path.stat().st_size,bytes_sha256=pin,signature=signature(path),dependencies=[],retain_until=None)
    artifact=dict(schema='synthetic-custody/v1',objects=[row],roots={})
    owned['composition']=compose_custody_partitions([dict(authority='fixture',artifact=artifact,artifact_sha256=identity(artifact))])
    result=run(owned)
    assert result['classifications'][row['id']]['classification']==expected
    assert not result['execution_authorized'] and not result['lifecycle_qualified']
    assert not result['global_consumer_roots_qualified']


def test_thermal_owner_recognizes_only_scores_and_preserves_query_and_control_files(owned,tmp_path):
    thermal=tmp_path/'thermal';thermal.mkdir(mode=0o700)
    lock=write(tmp_path/'thermal.lock',b'')
    names=['shared-thermal-outcomes/'+'a'*64+'.shared-thermal-outcome-v1.json.gz',
        'shared-thermal-outcomes/index.json','scores-20261103/'+'b'*64+'.native-temperature-sources-v2.json.gz']
    paths=[write(thermal/n) for n in names];rows=[]
    for p in paths:
        pin=sha256(p.read_bytes()).hexdigest()
        rows.append(dict(id=identity(dict(path=str(p),bytes_sha256=pin)),path=str(p),
            bytes=p.stat().st_size,bytes_sha256=pin,signature=signature(p),dependencies=[],retain_until=None))
    artifact=dict(schema='synthetic-custody/v1',objects=rows,roots={})
    composition=compose_custody_partitions([dict(authority='fixture',artifact=artifact,artifact_sha256=identity(artifact))])
    result=classify_archive_ownership(composition,shared_store=owned['shared'],calibrated_store=owned['cal'],thermal_store=thermal,thermal_lock=lock)
    assert result['counts']==dict(recognized_immutable_archive=1,protected_owner_control_or_unknown=2)
    assert all(r['owner']=='thermal' for r in result['classifications'].values())
    assert result['required_locks']['thermal'][0]['path']==str(lock)
    assert not result['execution_authorized'] and not result['lifecycle_qualified']
    with pytest.raises(ValueError,match='paired existing thermal'):
        classify_archive_ownership(composition,shared_store=owned['shared'],calibrated_store=owned['cal'],thermal_store=thermal)
    with pytest.raises(ValueError,match='disjoint'):
        classify_archive_ownership(composition,shared_store=owned['shared'],calibrated_store=owned['cal'],thermal_store=owned['shared'],thermal_lock=lock)
