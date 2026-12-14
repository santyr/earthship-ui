"""Deployment package integrity; these tests do not qualify a fitted model."""
import importlib,json,subprocess
from pathlib import Path
from hashlib import sha256
import pytest


def api():return importlib.import_module('household_cycle_deploy')
def encode(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def write(path,raw,mode=0o600):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);path.chmod(mode)


def fixture(tmp_path):
    repo=tmp_path/'repo';repo.mkdir()
    files={'openhab/scripts/provisional_thermal.py':b'original publisher\n','openhab/scripts/thermal_model/provisional_live.py':b'original runtime\n',
        'openhab/scripts/household_cycle.py':b'observer\n','openhab/scripts/household_cycle_deploy.py':b'installer\n',
        'openhab/managed-resources.json':b'{}','openhab/file-config/ownership.json':b'{}'}
    for name,raw in files.items():write(repo/name,raw,0o644)
    for args in (['init','-q'],['add','.'],['-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','fixture']):
        subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True)
    revision=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    original=tmp_path/'original';original.mkdir(mode=0o700)
    candidate=original/'candidate.json';write(candidate,encode({'runtime':{'source_manifest':{name.removeprefix('openhab/scripts/'):sha256(raw).hexdigest() for name,raw in files.items() if 'provisional_' in name}}}))
    config=original/'forecast.json';write(config,encode({'candidate_path':str(candidate)}))
    params=original/'params.json';write(params,b'{"original":"retained"}')
    cache_parent=tmp_path/'cache';cache_parent.mkdir(mode=0o700)
    unit=tmp_path/'thermal-provisional-forecast.service'
    body=f'[Service]\nExecStart=/usr/bin/python3 /original/provisional_thermal.py --config {config} --publish\n'
    body+='TimeoutStartSec=90\nCPUQuota=20%\nMemoryMax=256M\nMemorySwapMax=0\nTasksMax=24\nNice=15\nIOSchedulingClass=idle\nIOWeight=10\n'
    write(unit,body.encode(),0o644)
    return dict(repo_root=repo,stage=tmp_path/'stage',forecast_config=config,parameters=params,parameters_sha256=sha256(params.read_bytes()).hexdigest(),
        observation_cache=cache_parent/'observation.json',service_file=unit,code_revision=revision),files


def active_fixture(tmp_path):
    from test_native_household_deploy import native_fixture
    args,files,*_=native_fixture(tmp_path)
    return args,files


def baseline_metadata_stage(args):
    """Build detached historical fixture bytes; no legacy producer is invoked."""
    stage=args['stage'];stage.mkdir(mode=0o700);root=stage/'sources';root.mkdir(mode=0o700)
    sources={}
    for path in args['repo_root'].rglob('*'):
        if not path.is_file() or '.git' in path.parts:continue
        name=str(path.relative_to(args['repo_root']))
        if not (name.endswith(('.py','.java')) or name in ('openhab/managed-resources.json','openhab/file-config/ownership.json')):continue
        raw=path.read_bytes();write(root/name,raw,0o644);sources[name]=sha256(raw).hexdigest()
    settings=json.loads(args['forecast_config'].read_bytes())
    candidate=Path(settings['candidate_path']);body=json.loads(candidate.read_bytes())
    (stage/'evidence').mkdir(mode=0o700)
    cycle=dict(schema='earthship-household-cycle-config/v1',forecast_config=str(args['forecast_config']),
        retained_energy_parameters=str(args['parameters']),parameters_sha256=args['parameters_sha256'],
        evidence_directory=str(stage/'evidence'),observation_cache=str(args['observation_cache']))
    write(stage/'cycle.json',encode(cycle))
    scripts=root/'openhab/scripts'
    dropin=('[Service]\nEnvironment="PYTHONPATH='+str(scripts)+':/home/sat/Solar_PV/analytics/src"\n'
        'ExecStart=\nExecStart=/usr/bin/python3 '+str(scripts/'household_cycle.py')+' --config '+str(stage/'cycle.json')+
        ' --forecast-config '+str(args['forecast_config'])+' --code-revision '+args['code_revision']+'\n')
    write(stage/'service.conf',dropin.encode())
    inputs={str(path):sha256(path.read_bytes()).hexdigest() for path in
        (args['forecast_config'],candidate,args['parameters'],args['service_file'])}
    record=dict(schema='earthship-household-cycle-deployment/v1',code_revision=args['code_revision'],
        stage=str(stage),service_file=str(args['service_file']),original_bindings=inputs,source_manifest=sources,
        protected_runtime_sources=body['runtime']['source_manifest'],cycle_sha256=sha256((stage/'cycle.json').read_bytes()).hexdigest(),
        dropin_sha256=sha256((stage/'service.conf').read_bytes()).hexdigest(),automatic_actuation=False)
    write(stage/'deployment.json',encode(record))


def test_stage_preserves_core_and_registry_layout_with_private_configuration(tmp_path):
    args,files=active_fixture(tmp_path)
    result=api().stage_deployment(**args)
    assert result['status']=='deployment_staged'
    assert api().verify_stage(args['stage'])['code_revision']==args['code_revision']
    for name,raw in files.items():assert (args['stage']/'sources'/name).read_bytes()==raw
    assert (args['stage']/'cycle.json').stat().st_mode & 0o777==0o600
    assert (args['stage']/'evidence').stat().st_mode & 0o777==0o700
    dropin=(args['stage']/'service.conf').read_text()
    assert 'ExecStart=\nExecStart=/usr/bin/python3 ' in dropin
    assert '/sources/openhab/scripts/household_cycle.py' in dropin
    assert '--code-revision '+args['code_revision'] in dropin

def test_stage_binds_optional_source_intake_without_changing_model_configuration(tmp_path):
    from household_cycle_sources import load_cycle_settings
    args,_=active_fixture(tmp_path);original=args['forecast_config'].read_bytes()
    store=args['observation_cache'].parent/'source-handoff'
    api().stage_deployment(**args,source_handoff_store=store)
    api().verify_stage(args['stage'])
    value=load_cycle_settings(args['stage']/'cycle.json')
    assert value['schema']=='earthship-household-cycle-config/v2'
    assert value['source_handoff_store']==str(store)
    assert args['forecast_config'].read_bytes()==original
    assert not store.exists()  # Staging grants no collection/publication authority.

def test_stage_binds_source_capacity_without_changing_model_or_creating_store(tmp_path):
    from household_cycle_sources import load_cycle_settings
    args,_=active_fixture(tmp_path);original=args['forecast_config'].read_bytes();store=args['observation_cache'].parent/'source-handoff'
    policy=dict(encoding='gzip',maximum_store_bytes=1024**3)
    api().stage_deployment(**args,source_handoff_store=store,source_handoff_storage=policy)
    value=load_cycle_settings(args['stage']/'cycle.json');api().verify_stage(args['stage'])
    assert value['schema']=='earthship-household-cycle-config/v3' and value['source_handoff_storage']==policy
    assert not store.exists() and args['forecast_config'].read_bytes()==original

def test_stage_retains_production_support_but_does_not_archive_test_support(tmp_path):
    args,_=active_fixture(tmp_path);repo=args['repo_root']
    names=('native_cycle_test_support.py','local_measurement_test_support.py','production_support.py')
    originals={name:b'# synthetic staging source fixture\n' for name in names}
    for name,raw in originals.items():write(repo/'openhab/scripts'/name,raw,0o644)
    subprocess.run(['git','-C',str(repo),'add','.'],check=True,capture_output=True)
    subprocess.run(['git','-C',str(repo),'-c','user.name=Test','-c','user.email=test@example.invalid',
        'commit','-qm','source membership fixture'],check=True,capture_output=True)
    args['code_revision']=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    api().stage_deployment(**args);record=api().verify_stage(args['stage'])
    assert 'openhab/scripts/production_support.py' in record['source_manifest']
    for name in names[:2]:
        assert 'openhab/scripts/'+name not in record['source_manifest']
        assert not (args['stage']/'sources/openhab/scripts'/name).exists()
    assert all((repo/'openhab/scripts'/name).read_bytes()==raw for name,raw in originals.items())


def test_new_candidate_config_preserves_original_service_and_binds_both_configs(tmp_path):
    args,_=active_fixture(tmp_path);baseline=args['service_forecast_config'];old=json.loads(args['forecast_config'].read_bytes())
    candidate=baseline.parent/'next-candidate.json';write(candidate,Path(old['candidate_path']).read_bytes())
    config=baseline.parent/'next-forecast.json';write(config,encode({**old,'candidate_path':str(candidate)}))
    unit=args['service_file'].read_bytes();args.update(forecast_config=config,service_forecast_config=baseline)
    api().stage_deployment(**args);record=api().verify_stage(args['stage'])
    assert str(config) in record['original_bindings'] and str(baseline) in record['original_bindings']
    assert args['service_file'].read_bytes()==unit
    assert json.loads((args['stage']/'cycle.json').read_bytes())['forecast_config']==str(config)


def test_candidate_selection_cannot_change_existing_source_settings(tmp_path):
    args,_=active_fixture(tmp_path);baseline=args['service_forecast_config'];old=json.loads(args['forecast_config'].read_bytes())
    config=baseline.parent/'next-forecast.json';write(config,encode({**old,'openhab_base':'different'}))
    args.update(forecast_config=config,service_forecast_config=baseline)
    with pytest.raises(ValueError):api().stage_deployment(**args)
    assert not args['stage'].exists()

@pytest.mark.parametrize('damage',['dirty','core','parameters','weak_limits','symlink'])
def test_bad_sources_refuse_before_creating_package(damage,tmp_path):
    args,_=active_fixture(tmp_path);repo=args['repo_root']
    if damage in ('dirty','core'):
        write(repo/'openhab/scripts/thermal_model/native_operational_io.py',b'changed\n',0o644)
        if damage=='core':
            subprocess.run(['git','-C',str(repo),'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qam','changed'],check=True,capture_output=True)
            args['code_revision']=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    if damage=='parameters':args['parameters'].write_bytes(b'{}')
    if damage=='weak_limits':args['service_file'].write_text(args['service_file'].read_text().replace('MemoryMax=256M','MemoryMax=2G'))
    if damage=='symlink':
        source=repo/'openhab/scripts/household_cycle.py';source.unlink();source.symlink_to(args['parameters'])
        subprocess.run(['git','-C',str(repo),'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qam','symlink'],check=True,capture_output=True)
        args['code_revision']=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    with pytest.raises(ValueError):api().stage_deployment(**args)
    assert not args['stage'].exists()

@pytest.mark.parametrize('damage',['source','extra_source','unit','config','parameters'])
def test_changed_package_or_live_original_refuses_verification(damage,tmp_path):
    args,_=active_fixture(tmp_path);api().stage_deployment(**args)
    if damage=='source':(args['stage']/'sources/openhab/scripts/thermal_model/native_operational_io.py').write_bytes(b'changed')
    if damage=='extra_source':write(args['stage']/'sources/openhab/scripts/household/injected.py',b'pass',0o644)
    if damage=='unit':args['service_file'].write_bytes(b'changed')
    if damage=='config':args['forecast_config'].write_bytes(b'{}')
    if damage=='parameters':args['parameters'].write_bytes(b'{}')
    with pytest.raises(ValueError):api().verify_stage(args['stage'])


def apply_fixture(tmp_path,monkeypatch):
    args,_=active_fixture(tmp_path);api().stage_deployment(**args);calls=[]
    monkeypatch.setattr(api(),'_qualify',lambda stage:calls.append('qualified'),raising=False)
    def state(service):
        dropin=service.parent/(service.name+'.d')/'zzzz-household-cycle.conf'
        command=str(args['stage']/'sources/openhab/scripts/household_cycle.py') if dropin.exists() else '/original/provisional_thermal.py --config '+str(args['forecast_config'])+' --publish'
        return dict(ActiveState='inactive',MainPID='0',ExecStart=command,CPUQuotaPerSecUSec='200ms',MemoryMax='268435456',MemorySwapMax='0',TasksMax='24',Nice='15',IOSchedulingClass='3',IOWeight='10')
    monkeypatch.setattr(api(),'_service_state',state,raising=False)
    monkeypatch.setattr(api(),'_systemctl',lambda *args:calls.append(args),raising=False)
    return args,calls


def test_handoff_changes_only_override_and_reload_not_running_service(tmp_path,monkeypatch):
    args,calls=apply_fixture(tmp_path,monkeypatch)
    original=args['service_file'].read_bytes()
    result=api().apply_stage(args['stage'])
    assert result['status']=='deployment_installed'
    assert calls==['qualified',('daemon-reload',)]
    assert args['service_file'].read_bytes()==original
    target=args['service_file'].parent/(args['service_file'].name+'.d')/'zzzz-household-cycle.conf'
    assert target.read_bytes()==(args['stage']/'service.conf').read_bytes()


def test_runtime_qualification_failure_never_changes_service(tmp_path,monkeypatch):
    args,calls=apply_fixture(tmp_path,monkeypatch)
    def refused(stage):raise ValueError('runtime differs')
    monkeypatch.setattr(api(),'_qualify',refused)
    with pytest.raises(ValueError):api().apply_stage(args['stage'])
    assert calls==[]
    assert not (args['service_file'].parent/(args['service_file'].name+'.d')).exists()


def test_source_change_during_qualification_refuses_handoff(tmp_path,monkeypatch):
    args,calls=apply_fixture(tmp_path,monkeypatch)
    def drift(stage):(stage/'sources/openhab/scripts/household_cycle.py').write_bytes(b'changed')
    monkeypatch.setattr(api(),'_qualify',drift)
    with pytest.raises(ValueError):api().apply_stage(args['stage'])
    assert calls==[]
    assert not (args['service_file'].parent/(args['service_file'].name+'.d')).exists()


def test_active_original_worker_prevents_handoff(tmp_path,monkeypatch):
    args,calls=apply_fixture(tmp_path,monkeypatch)
    state=api()._service_state
    monkeypatch.setattr(api(),'_service_state',lambda service:{**state(service),'ActiveState':'activating','MainPID':'42'})
    with pytest.raises(ValueError):api().apply_stage(args['stage'])
    assert calls==[]

@pytest.mark.parametrize('valid',[True,False])
def test_runtime_probe_is_capped_and_bound_to_exact_package(valid,tmp_path,monkeypatch):
    args,_=active_fixture(tmp_path);api().stage_deployment(**args);calls=[]
    identity=sha256((args['stage']/'deployment.json').read_bytes()).hexdigest()
    def execute(command,**kw):
        calls.append(command)
        assert command[:3]==['systemd-run','--user','--scope']
        for limit in ['CPUQuota=20%','MemoryMax=256M','MemorySwapMax=0','TasksMax=24','IOWeight=10']:assert limit in command
        assert '/usr/bin/python3' in command
        assert '--verify-runtime' in command
        assert kw['timeout']<=60
        return encode({'status':'runtime_verified','deployment_sha256':identity if valid else 'a'*64,'automatic_actuation':False})
    monkeypatch.setattr(subprocess,'check_output',execute)
    if valid:api()._qualify(args['stage'])
    else:
        with pytest.raises(ValueError):api()._qualify(args['stage'])
    assert len(calls)==1


def test_runtime_probe_spends_only_the_remaining_protected_qualification_time(tmp_path, monkeypatch):
    import time

    args, _ = active_fixture(tmp_path)
    api().stage_deployment(**args)
    identity = sha256((args['stage'] / 'deployment.json').read_bytes()).hexdigest()
    current = 100
    timeouts = []

    def execute(command, *, timeout):
        nonlocal current
        timeouts.append(timeout)
        current += 6
        return encode({'status': 'runtime_verified', 'deployment_sha256': identity, 'automatic_actuation': False})

    monkeypatch.setattr(time, 'monotonic', lambda: current)
    monkeypatch.setattr(subprocess, 'check_output', execute)
    with pytest.raises(TimeoutError, match='qualified source handoff opportunity elapsed'):
        api()._qualify(args['stage'], qualification_deadline=105)
    assert timeouts == [5]
    with pytest.raises(TimeoutError, match='qualified source handoff opportunity elapsed'):
        api()._qualify(args['stage'], qualification_deadline=105)
    assert timeouts == [5]


def test_source_edit_after_cleanliness_check_cannot_masquerade_as_commit(tmp_path,monkeypatch):
    args,files=active_fixture(tmp_path);original=api()._git
    changed=args['repo_root']/'openhab/scripts/household_cycle.py'
    def git(repo,*command):
        result=original(repo,*command)
        if command[:2]==('status','--porcelain'):changed.write_bytes(b'unreviewed observer\n')
        return result
    monkeypatch.setattr(api(),'_git',git)
    try:api().stage_deployment(**args)
    except ValueError:assert not args['stage'].exists()
    else:
        assert (args['stage']/'sources/openhab/scripts/household_cycle.py').read_bytes()==files['openhab/scripts/household_cycle.py']
        assert api().verify_stage(args['stage'])['code_revision']==args['code_revision']


def test_index_edit_after_clean_check_cannot_omit_committed_entrypoint(tmp_path,monkeypatch):
    args,files=active_fixture(tmp_path);original=api()._git
    def git(repo,*command):
        result=original(repo,*command)
        if command[:2]==('status','--porcelain'):
            subprocess.run(['git','-C',str(repo),'rm','--cached','-q','openhab/scripts/household_cycle.py'],check=True,capture_output=True)
        return result
    monkeypatch.setattr(api(),'_git',git)
    try:api().stage_deployment(**args)
    except ValueError:assert not args['stage'].exists()
    else:
        target=args['stage']/'sources/openhab/scripts/household_cycle.py'
        assert target.is_file(), 'mutable index omitted the committed service entrypoint'
        assert target.read_bytes()==files['openhab/scripts/household_cycle.py']


@pytest.mark.parametrize('helper', ['regular', 'missing', 'symlink'])
def test_native_worker_stage_retains_its_exact_java_source_or_refuses(helper, tmp_path):
    args, _ = active_fixture(tmp_path); repo = args['repo_root']
    worker = repo/'openhab/scripts/astro_geometry_worker.py'
    java = repo/'scripts/java/NativeSolarGeometry.java'
    assert worker.is_file() and java.is_file()
    original = java.read_bytes()
    if helper == 'missing':java.unlink()
    if helper == 'symlink':
        java.unlink();java.symlink_to('../../openhab/scripts/household_cycle.py')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '--allow-empty', '-qm', 'native worker'], check=True, capture_output=True)
    args['code_revision'] = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
    if helper != 'regular':
        with pytest.raises(ValueError): api().stage_deployment(**args)
        assert not args['stage'].exists()
        return
    api().stage_deployment(**args); record = api().verify_stage(args['stage'])
    retained = args['stage']/'sources/scripts/java/NativeSolarGeometry.java'
    assert retained.read_bytes() == original
    assert record['source_manifest']['scripts/java/NativeSolarGeometry.java'] == sha256(original).hexdigest()
    retained.write_bytes(b'changed native calculation\n')
    with pytest.raises(ValueError): api().verify_stage(args['stage'])


def pad_committed_sources(args,count):
    m=api();repo=args['repo_root']
    names=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','--name-only','HEAD'],text=True).splitlines()
    existing=[name for name in names if name in (*m.REGISTRY,m.JAVA_SOURCE,m.LOAD_TOPOLOGY_SOURCE,m.SHADE_CONTEXT_SOURCE,*m.PV_SOURCES)
              or name.startswith('openhab/scripts/') and name.endswith('.py') and not Path(name).name.startswith('test_')]
    for i in range(count-len(existing)):write(repo/f'openhab/scripts/bounded_module_{i}.py',b'RETAINED=True\n',0o644)
    subprocess.run(['git','-C',str(repo),'add','.'],check=True,capture_output=True)
    subprocess.run(['git','-C',str(repo),'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','literal bounded sources'],check=True,capture_output=True)
    args['code_revision']=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()


def test_source_package_retains_all_original_checks_at_the_bound(tmp_path):
    args,_=active_fixture(tmp_path);pad_committed_sources(args,api().MAX_STAGED_SOURCES)
    api().stage_deployment(**args);record=api().verify_stage(args['stage'])
    assert len(record['source_manifest'])==api().MAX_STAGED_SOURCES
    path=next((args['stage']/'sources/openhab/scripts').glob('bounded_module_*.py'));path.write_bytes(b'CHANGED=True\n')
    with pytest.raises(ValueError):api().verify_stage(args['stage'])


def test_source_count_over_budget_refuses_before_staging(tmp_path):
    args,_=active_fixture(tmp_path);pad_committed_sources(args,api().MAX_STAGED_SOURCES + 1)
    with pytest.raises(ValueError,match='bounded complete committed source'):api().stage_deployment(**args)
    assert not args['stage'].exists()


def capture_closure(args,*,missing=None):
    m=api();repo=args['repo_root']
    write(repo/m.COMMON_CAPTURE_SOURCE,b'# common capture entry\n',0o644)
    for name in m.COMMON_CAPTURE_FILES:
        if name!=missing:write(repo/name,b'{}\n' if name.endswith('.json') else b'# original selected source\n',0o644)
    subprocess.run(['git','-C',str(repo),'add','.'],check=True,capture_output=True)
    subprocess.run(['git','-C',str(repo),'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','common capture closure'],check=True,capture_output=True)
    args['code_revision']=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()


def test_common_capture_stage_retains_non_python_authority_and_detects_changes(tmp_path):
    args,_=active_fixture(tmp_path);capture_closure(args)
    api().stage_deployment(**args);record=api().verify_stage(args['stage'])
    for name in api().COMMON_CAPTURE_FILES:
        path=args['stage']/'sources'/name
        assert path.read_bytes()==(args['repo_root']/name).read_bytes()
        assert record['source_manifest'][name]==sha256(path.read_bytes()).hexdigest()
    path=args['stage']/'sources'/api().COMMON_CAPTURE_FILES[0];path.write_bytes(b'changed')
    with pytest.raises(ValueError):api().verify_stage(args['stage'])


@pytest.mark.parametrize('missing',['scripts/run-household-job.py','docs/operations/weathernext3-capabilities/production-pv-policy.json'])
def test_common_capture_missing_policy_or_launcher_refuses_before_staging(tmp_path,missing):
    args,_=active_fixture(tmp_path);capture_closure(args,missing=missing)
    with pytest.raises(ValueError,match='complete committed common capture'):api().stage_deployment(**args)
    assert not args['stage'].exists()


@pytest.mark.parametrize('damage', ['none', 'permissions', 'hardlink', 'symlink', 'bytes'])
def test_serving_tree_reads_each_source_once_and_keeps_all_source_checks(tmp_path, monkeypatch, damage):
    from thermal_model import origin_capture
    from thermal_model.replay_budget import capture_source_reads

    root = tmp_path / 'sources'
    root.mkdir(mode=0o700)
    manifest = {}
    for name in ('a.py', 'b.py', 'c.py', 'd.py'):
        raw = name.encode()
        write(root / name, raw)
        manifest[name] = sha256(raw).hexdigest()
    source = root / 'a.py'
    if damage == 'permissions':
        source.chmod(0o660)
    elif damage == 'hardlink':
        (tmp_path / 'other').hardlink_to(source)
    elif damage == 'symlink':
        source.rename(tmp_path / 'other')
        source.symlink_to(tmp_path / 'other')
    elif damage == 'bytes':
        source.write_bytes(b'x.py')

    original_reader = api()._read_original
    reads = []

    def read_once(path, **options):
        assert options['serving_source'] is True
        reads.append(path)
        return original_reader(path, **options)

    def reject_duplicate_read(*args, **kwargs):
        pytest.fail('serving tree used the runtime reader in addition to the deployment reader')

    monkeypatch.setattr(api(), '_read_original', read_once)
    monkeypatch.setattr(origin_capture, '_source_bytes', reject_duplicate_read)
    if damage == 'none':
        with capture_source_reads() as inventory:
            api()._verify_staged_source_tree(tmp_path, manifest, serving=True)
        assert inventory.file_count == len(manifest)
        # Directory traversal order is filesystem-specific. Keep multiplicity.
        assert sorted(reads) == sorted(root / name for name in manifest)
    else:
        with pytest.raises(ValueError):
            api()._verify_staged_source_tree(tmp_path, manifest, serving=True)


def _nested_sources(stage):
    root=stage/'sources'
    names=['a/one','a/two','a/b/three','four']
    for name in names:
        write(root/name,name.encode())
    root.chmod(0o700)
    return root,{name:sha256(name.encode()).hexdigest() for name in names}


@pytest.mark.parametrize('damage',['extra','missing','symlink','link','content','mode','fifo','folder-link'])
def test_full_dispatch_read_rejects_changed_tree(tmp_path,damage):
    import os
    root,manifest=_nested_sources(tmp_path)
    verify=api()._verify_staged_source_tree
    verify(tmp_path,manifest,serving=True)
    leaf=root/'a/one'
    if damage=='extra':write(root/'extra',b'x')
    if damage=='missing':leaf.unlink()
    if damage=='symlink':
        leaf.rename(tmp_path/'same')
        leaf.symlink_to(tmp_path/'same')
    if damage=='link':os.link(leaf,tmp_path/'same')
    if damage=='content':leaf.write_bytes(b'x')
    if damage=='mode':leaf.chmod(0o620)
    if damage=='fifo':
        leaf.unlink()
        os.mkfifo(leaf)
    if damage=='folder-link':
        (root/'a').rename(tmp_path/'a')
        (root/'a').symlink_to(tmp_path/'a',target_is_directory=True)
    with pytest.raises(ValueError):
        verify(tmp_path,manifest,serving=True)


def test_nested_dispatch_directory_replaced_during_read(tmp_path,monkeypatch):
    root,manifest=_nested_sources(tmp_path)
    read=api()._read_original
    def changed(path,**kwargs):
        raw=read(path,**kwargs)
        if path.name=='three':
            (root/'a/b').rename(tmp_path/'previous')
            write(root/'a/b/three',raw)
        return raw
    monkeypatch.setattr(api(),'_read_original',changed)
    with pytest.raises(ValueError,match='directory changed'):
        api()._verify_staged_source_tree(tmp_path,manifest,serving=True)


def test_staged_dispatch_reads_all_originals_again(tmp_path,monkeypatch):
    import thermal_model.replay_budget as replay
    root,manifest=_nested_sources(tmp_path)
    seen=[]
    monkeypatch.setattr(replay,'observe_source_bytes',lambda path,raw:seen.append((str(path.relative_to(root)),raw)))
    for _ in range(2):
        seen.clear()
        api()._verify_staged_source_tree(tmp_path,manifest,serving=True)
        assert sorted(seen)==sorted((k,k.encode()) for k in manifest)


def test_closed_dispatch_allows_empty_retained_directories(tmp_path):
    root,manifest=_nested_sources(tmp_path)
    (root/'a/empty').mkdir()
    api()._verify_staged_source_tree(tmp_path,manifest,serving=True)
    write(root/'a/empty/unlisted',b'unlisted')
    with pytest.raises(ValueError,match='closed staged source set'):
        api()._verify_staged_source_tree(tmp_path,manifest,serving=True)
