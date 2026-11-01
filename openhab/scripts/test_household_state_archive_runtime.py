"""Runtime file-custody protocols; fixtures do not execute native code or fit."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
import json
import pytest
from household.codec import canonical,identity
import household.state_archive_runtime as api


def write(path,raw,mode=0o600):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True);path.write_bytes(raw if isinstance(raw,bytes) else canonical(raw));path.chmod(mode);return path


def pin(path):return sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def runtime(tmp_path,monkeypatch):
    stage=tmp_path/'stage'/'final';stage.mkdir(mode=0o700,parents=True);sources={}
    for i in range(70):
        name='openhab/scripts/source'+str(i)+'.py';p=write(stage/'sources'/name,b'# synthetic immutable source\n');sources[name]=pin(p)
    originals={}
    for role in api.LIMITS:
        p=write(tmp_path/'originals'/(role+'.json'),dict(synthetic_role=role));originals[role]=dict(path=str(p),sha256=pin(p))
    cycle=write(stage/'cycle.json',dict(synthetic=True));contract=write(stage/'service.conf',b'# retained source-only contract\n')
    service=write(tmp_path/'service.service',b'# existing owner\n',0o644);dispatch=write(tmp_path/'dispatch.json',dict(schema='synthetic-dispatch/v1'))
    receipt=write(tmp_path/'model-receipt.json',dict(synthetic=True));helper=stage/'sources'/next(iter(sources))
    record=dict(schema='earthship-household-cycle-deployment/v3',stage=str(stage),source_manifest=sources,original_bindings={str(service):pin(service)},
        service_file=str(service),native_originals=originals,cycle_sha256=pin(cycle),dropin_sha256=pin(contract),model_verification=dict(receipt=dict(path=str(receipt),sha256=pin(receipt)),helper=dict(path=str(helper),sha256=pin(helper))),
        score_dispatch=dict(path=str(dispatch),sha256=pin(dispatch)),artifact_sha256='a'*64,runtime_sha256='b'*64)
    manifest=write(stage/'deployment.json',record);deployment=pin(manifest)
    binary=write(tmp_path/'bin'/'python3.12',b'synthetic pinned interpreter',0o755)
    from astro_geometry_worker import ROLES
    jars={role:write(tmp_path/'libs'/(role+'.jar'),('synthetic '+role).encode(),0o644) for role in ROLES}
    libraries=write(tmp_path/'libraries.json',dict(schema='earthship-native-geometry-libraries/v1',library_paths={k:str(p) for k,p in jars.items()}))
    family_path=stage.parent/'family';family_files={}
    for i in range(5):
        p=write(family_path/(str(i)+'.service'),b'# retained family contract');family_files[p.name]=pin(p)
    family=dict(stage=str(stage),deployment_sha256=deployment,file_sha256=family_files,libraries_path=str(libraries),libraries_sha256=pin(libraries),
        native_library_runtime=dict(libraries={k:pin(p) for k,p in jars.items()}),interpreter=dict(path=str(binary),sha256=pin(binary)))
    write(family_path/'family.json',family)
    def verify_stage(path,*,expected_deployment_sha256):
        p=Path(path)/'deployment.json'
        if pin(p)!=expected_deployment_sha256:raise ValueError('synthetic manifest pin differs')
        return json.loads(p.read_bytes())
    def verify_family(path,*,expected_deployment_sha256,guard):
        guard();v=json.loads((Path(path)/'family.json').read_bytes())
        if v['deployment_sha256']!=expected_deployment_sha256:raise ValueError('synthetic family pin differs')
        return v
    monkeypatch.setattr(api,'verify_stage',verify_stage);monkeypatch.setattr(api,'verify_retained_serving_family',verify_family)
    producer=dict(schema='earthship-retained-native-scenario-producer/v2',stage=str(stage),deployment_sha256=deployment,python_path=str(binary),python_sha256=pin(binary))
    env=dict(python='synthetic',numpy='synthetic',scipy='synthetic',binary_sha256s={binary.name:pin(binary)})
    claims=[dict(kind='native_producer',reference=producer),dict(kind='numerical_environment',environment=env,binary_files={str(binary):pin(binary)})]
    custody=dict(schema='synthetic-custody/v1',source_frontier=claims);custody['custody_id']=identity(custody)
    return dict(custody=custody,stage=stage,binary=binary,originals=originals,jars=jars,family_path=family_path)


def test_declared_runtime_files_and_binaries_form_bounded_detached_graph(runtime):
    r=api.resolve_runtime_roots(runtime['custody']);assert len(r['roots'])==2 and len(r['stages'])==1
    assert r['stages'][0]['source_files']==70 and r['declared_runtime_frontier_resolved']
    assert len([g for g in r['groups'] if g['kind']=='staged_source_group'])==3
    assert all(len(v['dependencies'])<=64 for v in [*r['objects'],*r['groups']])
    assert all(v['retain_until'] is None for v in [*r['objects'],*r['groups']])
    assert not r['global_consumer_roots_qualified'] and not r['execution_authorized'] and not r['numerical_original_replay_qualified']
    before=canonical(r);runtime['custody']['source_frontier'][0]['reference']['stage']='changed later';assert canonical(r)==before


@pytest.mark.parametrize('damage',['source','dataset','binary','jar','mode','manifest','interpreter','family_extra'])
def test_original_runtime_drift_is_not_repaired_or_substituted(runtime,damage):
    c=deepcopy(runtime['custody']);stage=runtime['stage']
    if damage=='source':write(stage/'sources/openhab/scripts/source0.py',b'changed source')
    elif damage=='dataset':Path(runtime['originals']['dataset']['path']).unlink()
    elif damage=='binary':write(runtime['binary'],b'changed binary',0o755)
    elif damage=='jar':write(next(iter(runtime['jars'].values())),b'changed jar',0o644)
    elif damage=='mode':(stage/'sources/openhab/scripts/source0.py').chmod(0o666)
    elif damage=='manifest':c['source_frontier'][0]['reference']['deployment_sha256']='f'*64
    elif damage=='interpreter':c['source_frontier'][0]['reference']['python_sha256']='f'*64
    else:
        checks=[]
        def guard():
            checks.append(1)
            if len(checks)==180:write(stage/'sources/openhab/scripts/new.py',b'new source after directory capture')
        with pytest.raises(ValueError,match='directory changed'):api.resolve_runtime_roots(c,guard=guard)
        return
    c.pop('custody_id');c['custody_id']=identity(c)
    with pytest.raises((ValueError,FileNotFoundError)):api.resolve_runtime_roots(c)


def test_runtime_graph_preserves_explicit_interpreter_alias(runtime):
    c=deepcopy(runtime['custody']);alias=runtime['binary'].parent/'python';alias.symlink_to(runtime['binary'].name)
    family=json.loads((runtime['family_path']/'family.json').read_bytes());family['interpreter']['path']=str(alias);write(runtime['family_path']/'family.json',family)
    c['source_frontier'][0]['reference']['python_path']=str(alias);c.pop('custody_id');c['custody_id']=identity(c)
    r=api.resolve_runtime_roots(c);assert len(r['interpreter_aliases'])==1
    assert r['interpreter_aliases'][0]['resolved']==str(runtime['binary'])


def test_conflicting_cached_pin_and_graph_fanout_are_refused(runtime):
    reader=api.RuntimeFiles(lambda:None);reader.add(runtime['binary'],pin(runtime['binary']),role='binary',maximum=api.BINARY_LIMIT)
    with pytest.raises(ValueError):reader.add(runtime['binary'],'f'*64,role='wrong original',maximum=api.BINARY_LIMIT)
    with pytest.raises(ValueError):reader.group('invalid','too many',[str(i) for i in range(65)])


def test_cached_file_cannot_bypass_stricter_private_or_owner_policy(tmp_path):
    import os
    original=write(tmp_path/'original.json',dict(synthetic=True));os.link(original,tmp_path/'alias.json')
    reader=api.RuntimeFiles(lambda:None);reader.add(original,pin(original),role='public',maximum=8192)
    with pytest.raises(ValueError):reader.add(original,pin(original),role='private',maximum=8192,private=True)
    with pytest.raises(ValueError):reader.add(original,pin(original),role='other owner',maximum=8192,owners=(os.getuid()+1,))


def test_repeated_alias_capture_cannot_replace_original_identity(runtime):
    alias=runtime['binary'].parent/'python';alias.symlink_to(runtime['binary'].name)
    reader=api.RuntimeFiles(lambda:None);reader.add(alias,pin(runtime['binary']),role='interpreter',maximum=api.BINARY_LIMIT)
    alias.unlink();alias.symlink_to(str(runtime['binary']))
    with pytest.raises(ValueError,match='alias changed after capture'):reader.add(alias,pin(runtime['binary']),role='interpreter',maximum=api.BINARY_LIMIT)


def test_legacy_copy_keeps_declared_files_without_inventing_interpreter(runtime):
    c=deepcopy(runtime['custody']);old=c['source_frontier'][0]['reference']
    c['source_frontier'][0]=dict(kind='retained_native_copy',reference={k:old[k] for k in ('stage','deployment_sha256')},original_producer_path_qualified=False)
    family=json.loads((runtime['family_path']/'family.json').read_bytes())
    family.pop('interpreter');family['schema']='earthship-native-thermal-service-family/v2';write(runtime['family_path']/'family.json',family)
    c.pop('custody_id');c['custody_id']=identity(c)
    r=api.resolve_runtime_roots(c)
    assert r['declared_files_custody_resolved'] and not r['declared_runtime_frontier_resolved']
    assert r['unresolved_runtime_dependencies'][0]['kind']=='historical_interpreter_binding_unrecorded'
    assert not r['stages'][0]['original_producer_path_qualified'] and not r['stages'][0]['interpreter_declared']
    assert any(g['kind']=='retained_native_copy' for g in r['groups'])
    c['source_frontier'][0]['original_producer_path_qualified']=True;c.pop('custody_id');c['custody_id']=identity(c)
    with pytest.raises(ValueError,match='cannot assert'):api.resolve_runtime_roots(c)


def test_producer_cannot_infer_missing_interpreter_from_numerical_environment(runtime):
    family=json.loads((runtime['family_path']/'family.json').read_bytes());family.pop('interpreter');write(runtime['family_path']/'family.json',family)
    with pytest.raises(ValueError,match='interpreter binding required'):api.resolve_runtime_roots(runtime['custody'])


@pytest.mark.parametrize('role',['helper','receipt'])
def test_verification_source_and_private_receipt_keep_distinct_modes(runtime,role):
    record=json.loads((runtime['stage']/'deployment.json').read_bytes());path=Path(record['model_verification'][role]['path']);path.chmod(0o644)
    if role=='helper':assert api.resolve_runtime_roots(runtime['custody'])['declared_runtime_frontier_resolved']
    else:
        with pytest.raises(ValueError):api.resolve_runtime_roots(runtime['custody'])
