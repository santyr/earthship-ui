"""Thermal score membership survives the temporary inventory's lifetime."""
import gzip
from hashlib import sha256
from pathlib import Path

import pytest
from household import shared_thermal_retention as audit
from household.codec import canonical,identity


def guard():
    pass


def test_deterministic_pages_cross_old_limit_and_deduplicate():
    record=dict(bytes_sha256='a'*64,signature=[0]*8)
    def build(order):
        with audit._scratch() as queries:
            for i in order:
                assert queries.add('/data/'+str(i),record)
            assert not queries.add('/data/0',record)
            with pytest.raises(ValueError,match='dependency changed'):
                queries.add('/data/0',dict(record,bytes_sha256='b'*64))
            return queries.manifest(guard)
    first=build(range(10001))
    assert first==build(reversed(range(10001)))
    assert first['query_count']==10001
    assert [p['count'] for p in first['pages']]==[256]*39+[17]


def test_interrupted_cleanup(tmp_path,monkeypatch):
    import tempfile
    monkeypatch.setattr(tempfile,'tempdir',str(tmp_path))
    with pytest.raises(TimeoutError):
        with audit._scratch() as queries:
            queries.add('/data/a',{})
            def stop():
                raise TimeoutError
            queries.manifest(stop)
    assert not list(tmp_path.iterdir())


def put(path,data):
    path.write_bytes(data)
    path.chmod(0o600)
    return sha256(data).hexdigest()


@pytest.fixture
def captured(tmp_path,monkeypatch):
    # Use the actual score-file transport and query reader. Only the unrelated
    # state catalog and earlier forecast arithmetic admission are outside scope.
    monkeypatch.setattr(audit,'revalidate_catalog',lambda *args,**kwargs:None)
    owner=tmp_path/'owner'
    folder=owner/'shared-thermal-outcomes'
    owner.mkdir(mode=0o700)
    folder.mkdir(mode=0o700)
    root=tmp_path/'queries'
    root.mkdir(mode=0o700)
    config=tmp_path/'config'
    lock=tmp_path/'lock'
    for p in config,lock:put(p,b'')
    files={}
    with audit._scratch() as pages:
        for n in range(5):
            refs=[]
            for i in range(60):
                p=root/str(60*n+i)
                refs.append(dict(path=str(p),sha256=put(p,b'original')))
            audit._record_queries(pages,refs,guard)
            raw=gzip.compress(canonical(dict(inputs=dict(query_sources=refs))))
            path=folder/(sha256(raw).hexdigest()+audit.SUFFIX)
            files[path.name]=dict(bytes_sha256=put(path,raw),signature=audit.signature(path))
        manifest=pages.manifest(guard)
    catalog=dict(store=str(tmp_path),catalog_id='a'*64)
    proof=dict(schema=audit.PAGED_SCHEMA,catalog_id=catalog['catalog_id'],shared_store=str(tmp_path),
        config_path=str(config),config_signature=audit.signature(config),shared_lock=str(lock),
        lock_signature=audit.signature(lock),owner_store=str(owner),index_present=False,
        directory_signature=audit.signature(folder),files=files,external_query_pages=manifest)
    proof['proof_id']=identity(proof)
    return proof,catalog,root,folder


def test_replay_without_original_scratch(captured):
    proof,catalog,root,folder=captured
    assert audit.query_count(proof)==300
    assert audit.revalidate(proof,catalog=catalog,report=root.parent/'isolated')
    for path in (root,root.parent,root/'child'):
        with pytest.raises(ValueError,match='isolated'):
            audit.revalidate(proof,catalog=catalog,report=path)


@pytest.mark.parametrize('damage',['content','signature','manifest','score','query','count'])
def test_new_or_missing_original_refused(captured,damage):
    proof,catalog,root,folder=captured
    if damage=='content':put(root/'299',b'changed!')
    if damage=='signature':put(root/'1',b'original')
    if damage=='score':next(folder.iterdir()).unlink()
    if damage=='query':(root/'56').unlink()
    if damage=='manifest':proof['external_query_pages']['pages'].pop()
    if damage=='count':proof['external_query_pages']['query_count']-=1
    del proof['proof_id']
    proof['proof_id']=identity(proof)
    with pytest.raises((ValueError,FileNotFoundError)):
        audit.revalidate(proof,catalog=catalog)


def test_scratch_bounds(monkeypatch):
    monkeypatch.setattr(audit,'ROWS',1)
    monkeypatch.setattr(audit,'MAX_PAGES',1)
    with audit._scratch() as queries:
        queries.add('/data/file',{})
        with pytest.raises(ValueError,match='page inventory'):
            queries.add('/data/extra',{})
        monkeypatch.setattr(audit,'PAGE_BYTES',2)
        with pytest.raises(ValueError,match='page byte'):
            queries.manifest(guard)


def test_change_during_last_catalog_check(captured,monkeypatch):
    proof,catalog,root,folder=captured
    monkeypatch.setattr(audit,'revalidate_catalog',lambda *args,**kwargs:put(root/'0',b'changed!'))
    with pytest.raises(ValueError,match='query original changed'):
        audit.revalidate(proof,catalog=catalog)


@pytest.mark.parametrize('n,schema',[(256,audit.SCHEMA),(257,audit.PAGED_SCHEMA)])
def test_automatic_transition_preserves_unindexed_score_roots(tmp_path,monkeypatch,n,schema):
    # Exercise the actual capture, lock and replay path, stub only unrelated
    # forecast arithmetic and the external state catalog.
    folder=tmp_path/'shared-thermal-outcomes'
    folder.mkdir(mode=0o700)
    config=tmp_path/'native.json'
    lock=tmp_path/'native.lock'
    put(lock,b'')
    put(config,canonical(dict(schema='earthship-weathernext-thermal-live-config/v2',
                              evidence_directory=str(tmp_path),shared_lock=str(lock))))
    now='2026-10-30T11:05:00+00:00'
    origin=dict(state_id='a'*64,origin_id='b'*64,origin=dict(cohort_id='c'*64,
        issued_at='2026-10-30T10:00:00+00:00',by_horizon={'1':dict(target_at='2026-10-30T11:00:00+00:00')}))
    objects=[dict(id=bucket,path=bucket+'/'+origin['state_id']+'.json')
             for bucket in ('objects','state-emissions')]
    catalog=dict(objects=objects,store=str(tmp_path),catalog_id='d'*64)
    monkeypatch.setattr(audit,'revalidate_catalog',lambda *args,**kwargs:None)
    monkeypatch.setattr(audit,'read_shared_thermal_origin',lambda *args,**kwargs:origin)
    monkeypatch.setattr(audit,'reference_from_score',lambda *args, horizon_hours:args[2])
    scores={}
    monkeypatch.setattr(audit,'read_score',lambda directory,row,h:scores[row['horizons'][str(h)]['score_file_sha256']])
    refs=[]
    for i in range(n):
        p=tmp_path/str(i)
        refs.append(dict(path=str(p),sha256=put(p,b'query')))
    for i in range(0,n,64):
        inputs=dict(forecast_origin=origin,assessed_at=now,horizon_hours=1,query_sources=refs[i:i+64])
        score=dict(schema=audit.SCORE_SCHEMA,inputs=inputs,query_binding={},runtime_manifest={},output={})
        score['receipt_sha256']=identity(score)
        raw=gzip.compress(canonical(score))
        pin=sha256(raw).hexdigest()
        put(folder/(pin+audit.SUFFIX),raw)
        scores[pin]=score
    proof=audit.capture(config,catalog=catalog,now=now)
    assert audit.query_count(proof)==n and proof['schema']==schema
    assert proof['roots']==dict(score=['objects','state-emissions'],pending_outcome=[])
    assert proof['indexed_origins']==0 and proof['retained_score_revisions']==len(scores)
    assert not proof['execution_authorized'] and not proof['automatic_actuation']
    assert audit.revalidate(audit.loads(canonical(proof)),catalog=catalog)
