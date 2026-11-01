from pathlib import Path
from hashlib import sha256
import sys
import pytest
from household.codec import identity,canonical
from household.state_archive_score_sources import resolve_score_sources,bind_score_source_graph,Candidates,VERSION,PYTHON


def write(path,raw):path.write_bytes(raw);path.chmod(0o600);return str(path)
def ref(manifest,consumer='a'*64):return dict(manifest_id=identity(manifest),manifest=manifest,consumers=[consumer])


def test_exact_copies_group_consumers_without_execution_path_claim(tmp_path):
    raw=b'original source bytes';pin=sha256(raw).hexdigest();name='openhab/scripts/original.py'
    wrong=write(tmp_path/'wrong.py',b'newer source');original=write(tmp_path/'old.py',raw)
    refs=[ref({name:pin})];r=resolve_score_sources(refs,candidates={name:[wrong,original]})
    assert r['declared_manifest_custody_complete'] and not r['unresolved'] and r['candidate_files_read']==2
    assert len(r['objects'])==1 and r['objects'][0]['path']==original
    assert r['consumer_bindings']['a'*64]==r['resolved'][refs[0]['manifest_id']]['root']
    assert all(v['retain_until'] is None for v in [*r['objects'],*r['groups']])
    assert not r['original_execution_paths_qualified'] and not r['numerical_original_replay_qualified'] and not r['execution_authorized']
    before=canonical(r);refs[0]['manifest'][name]='b'*64;assert canonical(r)==before


def test_missing_bytes_do_not_become_newer_source_or_zero_dependency(tmp_path):
    name='openhab/scripts/old.py';r=resolve_score_sources([ref({name:'a'*64})],candidates={name:[write(tmp_path/'new.py',b'new')]})
    assert not r['declared_manifest_custody_complete'] and r['unresolved'] and not r['objects']


def test_python_descriptor_requires_exact_executing_binary():
    binary=Path(sys.executable).resolve();manifest={PYTHON:sha256(binary.read_bytes()).hexdigest(),VERSION:identity(dict(version=sys.version))}
    r=resolve_score_sources([ref(manifest)],candidates={PYTHON:[str(binary)]})
    assert r['declared_manifest_custody_complete'] and len(r['descriptors'])==1
    manifest[VERSION]='f'*64;r=resolve_score_sources([ref(manifest)],candidates={PYTHON:[str(binary)]})
    assert not r['declared_manifest_custody_complete'] and r['unresolved']


@pytest.mark.parametrize('damage',['mode','alias','manifest','consumer','logical_path','candidate_budget'])
def test_invalid_or_changed_source_authority_is_refused(tmp_path,damage):
    path=tmp_path/'source.py';name='openhab/scripts/source.py';p=write(path,b'original');manifest={name:sha256(path.read_bytes()).hexdigest()};refs=[ref(manifest)];candidates={name:[p]}
    if damage=='mode':path.chmod(0o666)
    elif damage=='alias':alias=tmp_path/'alias.py';alias.symlink_to(path.name);candidates[name]=[str(alias)]
    elif damage=='manifest':refs[0]['manifest_id']='f'*64
    elif damage=='consumer':refs.append(ref(manifest))
    elif damage=='logical_path':refs=[ref({'openhab/../outside.py':'a'*64})]
    else:candidates[name]=[str(tmp_path/str(i)) for i in range(65)]
    with pytest.raises(ValueError):resolve_score_sources(refs,candidates=candidates)


def test_changed_cached_candidate_is_not_reused(tmp_path):
    path=tmp_path/'source.py';write(path,b'old');reader=Candidates(lambda:None);reader.read(path,8192);write(path,b'new')
    with pytest.raises(ValueError,match='changed'):reader.read(path,8192)


def graph(tmp_path):
    source=write(tmp_path/'source.py',b'original');name='openhab/scripts/source.py';manifest={name:sha256(Path(source).read_bytes()).hexdigest()}
    score_id='a'*64;score=dict(schema='earthship-calibrated-score-history-batch-union/v1',objects=[dict(id=score_id,path='/original/score.calibrated-score-v1.json.gz',bytes=20,dependencies=[],retain_until=None)],groups=[],roots={'score':[score_id]},source_frontier=[dict(kind='score_runtime',score_id=score_id,runtime_manifest=manifest),dict(kind='retained_native_copy',reference=dict(synthetic=True))])
    return score,resolve_score_sources([ref(manifest)],candidates={name:[source]})


def test_score_root_transitively_protects_its_source_bytes(tmp_path):
    from household.state_retention import plan_retention
    score,source=graph(tmp_path);before=canonical(score);r=bind_score_source_graph(score,source,expected_score_document_sha256=identity(score))
    assert canonical(score)==before and r['declared_score_manifest_sources_bound']
    assert len(r['source_frontier'])==1 and r['source_frontier'][0]['kind']=='retained_native_copy'
    rows=[{k:v[k] for k in ('id','bytes','dependencies','retain_until')} for v in [*r['objects'],*r['groups']]]
    # Expire every node to prove the score root, rather than unknown TTL, retains them.
    for row in rows:row['retain_until']='2026-10-01T00:00:00+00:00'
    p=plan_retention(rows,roots=r['roots'],now='2026-11-01T00:00:00+00:00');assert not p['collection_candidates']


@pytest.mark.parametrize('damage',['score_pin','source_pin','consumer','missing_dependency','source_bytes','disconnected_source'])
def test_graph_binding_refuses_mixed_custody_or_missing_dependencies(tmp_path,damage):
    score,source=graph(tmp_path);pin=identity(score)
    if damage=='score_pin':pin='f'*64
    elif damage=='source_pin':source['custody_id']='f'*64
    elif damage=='consumer':source['consumer_bindings']={};source['custody_id']=identity({k:v for k,v in source.items() if k!='custody_id'})
    elif damage in ('source_bytes','disconnected_source'):
        if damage=='source_bytes':source['objects'][0]['bytes_sha256']='f'*64
        else:
            for row in source['groups']:row['dependencies']=[]
        source['custody_id']=identity({k:v for k,v in source.items() if k!='custody_id'})
    else:score['objects'][0]['dependencies']=['f'*64];pin=identity(score)
    with pytest.raises(ValueError):bind_score_source_graph(score,source,expected_score_document_sha256=pin)
