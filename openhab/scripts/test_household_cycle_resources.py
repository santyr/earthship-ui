"""Publication cap checks retain idle IO without a subprocess per source access."""
from pathlib import Path
import pytest
from household_cycle_resources import publication_resource_preflight


def fixture(tmp_path):
    leaf=tmp_path/'leaf';leaf.mkdir()
    for name,value in {'cpu.max':'20000 100000','memory.max':'268435456','memory.swap.max':'0','pids.max':'24'}.items():(leaf/name).write_text(value)
    memory=tmp_path/'meminfo';memory.write_text('MemAvailable: 1572864 kB\n')
    pressure=tmp_path/'pressure';pressure.write_text('some avg10=0.00 avg60=0.00 avg300=0.00 total=1\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=1\n')
    calls=[]
    def ioprio():calls.append(True);return 3<<13
    args={'leaf':leaf,'meminfo':memory,'pressure':pressure,'get_nice':lambda:15,'get_ioprio':ioprio,'environ':{'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}}
    return args,calls


def test_idle_kernel_priority_qualifies_missing_io_controller_without_process_spawn(tmp_path):
    args,calls=fixture(tmp_path);publication_resource_preflight(**args)
    assert calls==[True]


def test_explicit_io_controller_retains_weight_check_without_idle_fallback(tmp_path):
    args,calls=fixture(tmp_path);(args['leaf']/'io.weight').write_text('default 10\n')
    publication_resource_preflight(**args);assert calls==[]


@pytest.mark.parametrize('name,value',[('cpu.max','100001 100000'),('cpu.max','max 100000'),('cpu.max','0 100000'),('memory.max','268435457'),('memory.max','max'),('memory.swap.max','1'),('pids.max','25'),('pids.max','0'),('io.weight','default 11'),('io.weight','default 0'),('io.weight','default 10\n8:0 10')])
def test_relaxed_or_unknown_kernel_caps_refuse(name,value,tmp_path):
    args,_=fixture(tmp_path);(args['leaf']/name).write_text(value)
    with pytest.raises(ValueError):publication_resource_preflight(**args)


@pytest.mark.parametrize('value',[0,2<<13,-1,True,None,1<<13])
def test_non_idle_or_unknown_kernel_priority_refuses(value,tmp_path):
    args,_=fixture(tmp_path);args['get_ioprio']=lambda:value
    with pytest.raises(ValueError):publication_resource_preflight(**args)


@pytest.mark.parametrize('damage',['ram','ram_unknown','nice','thread','some_pressure','full_pressure','unknown_pressure','nan_pressure'])
def test_original_ram_pressure_nice_and_single_thread_policy_remains_required(damage,tmp_path):
    args,_=fixture(tmp_path)
    if damage=='ram':args['meminfo'].write_text('MemAvailable: 1572863 kB\n')
    elif damage=='ram_unknown':args['meminfo'].write_text('MemAvailable: unknown kB\n')
    elif damage=='nice':args['get_nice']=lambda:14
    elif damage=='thread':args['environ']['OMP_NUM_THREADS']='2'
    else:
        args['pressure'].write_text({'some_pressure':'some avg10=0.51\nfull avg10=0.0\n','full_pressure':'some avg10=0.0\nfull avg10=0.51\n','unknown_pressure':'some avg10=0.0\n','nan_pressure':'some avg10=NaN\nfull avg10=0.0\n'}[damage])
    with pytest.raises(ValueError):publication_resource_preflight(**args)


def test_native_priority_read_matches_the_original_main_process_target(monkeypatch):
    import household_cycle_resources as api
    from types import SimpleNamespace
    calls=[]
    def syscall(*args):calls.append([arg.value for arg in args]);return 3<<13
    monkeypatch.setattr(api.ctypes,'CDLL',lambda *args,**kwargs:SimpleNamespace(syscall=syscall))
    monkeypatch.setattr(api.os,'uname',lambda:SimpleNamespace(sysname='Linux',machine='x86_64'))
    assert api.current_ioprio()==3<<13
    assert calls==[[252,1,api.os.getpid()]]


@pytest.mark.parametrize('platform,value',[('aarch64',3<<13),('x86_64',-1)])
def test_unknown_abi_or_failed_kernel_read_refuses(platform,value,monkeypatch):
    import household_cycle_resources as api
    from types import SimpleNamespace
    monkeypatch.setattr(api.ctypes,'CDLL',lambda *args,**kwargs:SimpleNamespace(syscall=lambda *args:value))
    monkeypatch.setattr(api.os,'uname',lambda:SimpleNamespace(sysname='Linux',machine=platform))
    with pytest.raises(ValueError):api.current_ioprio()


@pytest.mark.parametrize('pointer,long',[ (4,4), (4,8), (8,4) ])
def test_kernel_x86_64_requires_native_lp64_process_before_loading_syscall(pointer,long,monkeypatch):
    import household_cycle_resources as api
    from types import SimpleNamespace
    monkeypatch.setattr(api.os,'uname',lambda:SimpleNamespace(sysname='Linux',machine='x86_64'))
    monkeypatch.setattr(api.ctypes,'sizeof',lambda kind:pointer if kind is api.ctypes.c_void_p else long)
    def forbidden(*args,**kwargs):pytest.fail('unsupported ABI loaded libc')
    monkeypatch.setattr(api.ctypes,'CDLL',forbidden)
    with pytest.raises(ValueError):api.current_ioprio()


def leaf_fixture(tmp_path,monkeypatch):
    import household_cycle_resources as api
    root=tmp_path/'cgroups';root.mkdir();(root/'a').mkdir();(root/'b').mkdir()
    membership=tmp_path/'membership';membership.write_text('0::/a\n')
    original=api._small_text
    monkeypatch.setattr(api,'_small_text',lambda path:original(membership if str(path)=='/proc/self/cgroup' else path))
    monkeypatch.setattr(api,'Path',lambda value:root if str(value)=='/sys/fs/cgroup' else Path(value))
    monkeypatch.setattr(api,'_parsed_leaf',None,raising=False)
    return api,root,membership


def test_resource_leaf_reuses_syntax_but_reads_current_membership(tmp_path,monkeypatch):
    api,root,membership=leaf_fixture(tmp_path,monkeypatch);calls=[];resolve=Path.resolve
    def tracked(path,*args,**kwargs):calls.append(str(path));return resolve(path,*args,**kwargs)
    monkeypatch.setattr(Path,'resolve',tracked)
    assert api._leaf()==root/'a';assert calls
    calls.clear();assert api._leaf()==root/'a';assert calls==[]
    membership.write_text('0::/b\n');assert api._leaf()==root/'b';assert calls


@pytest.mark.parametrize('part',['root','leaf'])
def test_resource_leaf_cache_refuses_new_symlink_components(tmp_path,monkeypatch,part):
    api,root,_=leaf_fixture(tmp_path,monkeypatch);api._leaf()
    path=root if part=='root' else root/'a';saved=path.with_name(path.name+'-saved')
    path.rename(saved);path.symlink_to(saved,target_is_directory=True)
    with pytest.raises(ValueError):api._leaf()


def test_resource_root_alias_is_resolved_again(tmp_path,monkeypatch):
    api,root,_=leaf_fixture(tmp_path,monkeypatch);alias=tmp_path/'alias';alias.symlink_to(root,target_is_directory=True)
    monkeypatch.setattr(api,'Path',lambda value:alias if str(value)=='/sys/fs/cgroup' else Path(value))
    assert api._leaf()==root/'a';calls=[];resolve=Path.resolve
    def tracked(path,*args,**kwargs):calls.append(str(path));return resolve(path,*args,**kwargs)
    monkeypatch.setattr(Path,'resolve',tracked);assert api._leaf()==root/'a';assert str(alias) in calls
    other=tmp_path/'other';other.mkdir();(other/'a').mkdir();alias.unlink();alias.symlink_to(other,target_is_directory=True)
    assert api._leaf()==other/'a'


@pytest.mark.parametrize('name,value',[('cpu.max','100001 100000'),('memory.max','268435457'),('memory.swap.max','1'),('pids.max','25'),('io.weight','default 11')])
def test_resource_paths_reused_without_caching_current_caps(tmp_path,name,value):
    args,_=fixture(tmp_path);publication_resource_preflight(**args)
    (args['leaf']/name).write_text(value)
    with pytest.raises(ValueError):publication_resource_preflight(**args)


@pytest.mark.parametrize('raw',[b'x'*4097,b'\xff'])
def test_resource_reader_retains_ascii_and_size_bounds(tmp_path,raw):
    args,_=fixture(tmp_path);(args['leaf']/'cpu.max').write_bytes(raw)
    with pytest.raises(ValueError):publication_resource_preflight(**args)


def shared_fixture(tmp_path,monkeypatch):
    import os
    import household_cycle_resources as api
    args,_=fixture(tmp_path)
    root=tmp_path/'cgroup';uid=os.getuid()
    pool=root/f'user.slice/user-{uid}.slice/user@{uid}.service/earthship.slice/earthship-work.slice'
    leaf=pool/('earthship-job-'+'a'*32+'.scope');leaf.mkdir(parents=True)
    for name,value in {'cpu.max':'800000 100000','memory.max':str(6*1024**3),
            'memory.high':str(5*1024**3),'memory.swap.max':'0','pids.max':'256'}.items():
        (pool/name).write_text(value)
    for name,value in {'cpu.max':'max 100000','memory.max':str(512*1024**2),
            'memory.swap.max':'0','pids.max':'24','io.weight':'default 100'}.items():
        (leaf/name).write_text(value)
    monkeypatch.setattr(api,'SHARED_CGROUP_ROOT',root,raising=False)
    args['leaf']=leaf
    return args,pool


def test_shared_worker_uses_verified_parent_budget_and_current_pressure_policy(tmp_path,monkeypatch):
    args,_=shared_fixture(tmp_path,monkeypatch)
    args['pressure'].write_text('some avg10=2.0 avg60=0.0 avg300=0.0 total=1\nfull avg10=0.8 avg60=0.0 avg300=0.0 total=1\n')
    publication_resource_preflight(**args)


@pytest.mark.parametrize('target,name,value',[
    ('pool','cpu.max','max 100000'),('pool','cpu.max','800001 100000'),
    ('pool','memory.max',str(6*1024**3+1)),('pool','memory.high','0'),
    ('pool','memory.swap.max','1'),('pool','pids.max','257'),
    ('leaf','memory.max','max'),('leaf','memory.max',str(6*1024**3+1)),
    ('leaf','cpu.max','900000 100000'),('leaf','memory.swap.max','1'),
    ('leaf','pids.max','129'),('leaf','io.weight','default 101')])
def test_shared_worker_rechecks_finite_parent_and_leaf_caps(tmp_path,monkeypatch,target,name,value):
    args,pool=shared_fixture(tmp_path,monkeypatch)
    publication_resource_preflight(**args)
    ((pool if target=='pool' else args['leaf'])/name).write_text(value)
    with pytest.raises(ValueError):publication_resource_preflight(**args)


@pytest.mark.parametrize('damage',['foreign_parent','alias','some_pressure','full_pressure','ram'])
def test_shared_worker_requires_owned_ancestry_and_host_headroom(tmp_path,monkeypatch,damage):
    args,pool=shared_fixture(tmp_path,monkeypatch)
    publication_resource_preflight(**args)
    if damage=='foreign_parent':
        moved=pool.with_name('other.slice');pool.rename(moved);args['leaf']=moved/args['leaf'].name
    elif damage=='alias':
        saved=pool.with_name('saved.slice');pool.rename(saved);pool.symlink_to(saved,target_is_directory=True)
    elif damage=='ram':args['meminfo'].write_text('MemAvailable: 1 kB\n')
    else:
        some,full=('5.01','0') if damage=='some_pressure' else ('0','1.01')
        args['pressure'].write_text(f'some avg10={some}\nfull avg10={full}\n')
    with pytest.raises(ValueError):publication_resource_preflight(**args)


@pytest.mark.parametrize('fails',[False,True])
def test_geometry_policy_restores_original_guard_after_success_or_failure(monkeypatch,fails):
    import household_cycle_resources as resources
    import astro_geometry_worker as worker
    calls=[];old=worker._resource_preflight
    monkeypatch.setattr(resources,'publication_resource_preflight',lambda:calls.append('current'))
    with pytest.raises(RuntimeError) if fails else __import__('contextlib').nullcontext():
        with resources.publication_geometry_policy():
            worker._resource_preflight()
            assert calls==['current','current']
            if fails:raise RuntimeError('geometry failed')
    assert worker._resource_preflight is old


def test_current_native_context_bypasses_only_retired_admission_and_restores_it(monkeypatch):
    import household_cycle_resources as resources
    import native_thermal_live as native
    old=native._resource_preflight;calls=[]
    monkeypatch.setattr(resources,'publication_resource_preflight',lambda:calls.append('current'))
    with resources.publication_native_policy():
        native._resource_preflight()
    assert calls==['current','current'] and native._resource_preflight is old


@pytest.mark.parametrize('check, mutate', [
    ('worker_limits', lambda args: (args['leaf']/'cpu.max').write_text('0 100000')),
    ('resource_metadata', lambda args: (args['leaf']/'cpu.max').unlink()),
    ('memory_headroom', lambda args: args['meminfo'].write_text('MemAvailable: 1 kB\n')),
    ('memory_pressure', lambda args: args['pressure'].write_text('some avg10=0.51\nfull avg10=0.0\n')),
    ('thread_limits', lambda args: args['environ'].update(OMP_NUM_THREADS='2')),
])
def test_serving_diagnostic_identifies_the_refused_check_without_raw_metadata(tmp_path,check,mutate):
    from household_forecast_score import serving_failure
    args,_=fixture(tmp_path)
    mutate(args)
    with pytest.raises(ValueError,match='^verified publication resources required$') as refused:
        publication_resource_preflight(**args)
    diagnostic=serving_failure(refused.value,phase='cycle_admission')
    assert diagnostic['reason']=='resource_admission'
    assert diagnostic['exception_class']=='ValueError'
    assert diagnostic['resource_check']==check
    assert diagnostic['resource_check_site']['source']=='household_cycle_resources.py'
    assert diagnostic['resource_check_site']['line'] < diagnostic['failure_site']['line']
    assert str(tmp_path) not in repr(diagnostic)
    assert 'MemAvailable:' not in repr(diagnostic)


def test_serving_resource_detail_omits_foreign_exception_context():
    from household_forecast_score import serving_failure
    try:
        try:
            raise ValueError('private original input')
        except ValueError:
            raise ValueError('verified publication resources required') from None
    except ValueError as refused:
        diagnostic=serving_failure(refused,phase='cycle_admission')
    assert diagnostic['reason']=='resource_admission'
    assert 'resource_check' not in diagnostic
    assert 'private original input' not in repr(diagnostic)


@pytest.mark.parametrize('shared,kind,limit', [
    (False,'some',0.5), (False,'full',0.5), (True,'some',5.), (True,'full',1.),
])
def test_original_pressure_check_survives_later_recovery(tmp_path,monkeypatch,shared,kind,limit):
    from household_forecast_score import serving_failure
    import household_cycle_resources as resources
    import json
    args,_=fixture(tmp_path)
    monkeypatch.setattr(resources,'_shared_pool_limit',lambda leaf: 512*1024**2 if shared else None)

    def write(value):
        args['pressure'].write_text(''.join(
            f'{key} avg10={value if key==kind else 0} total=4791983\n'
            for key in ('some','full')))

    write(limit)
    publication_resource_preflight(**args)
    write(limit+0.01)
    with pytest.raises(ValueError,match='^verified publication resources required$') as refused:
        publication_resource_preflight(**args)
    write(0)
    diagnostic=serving_failure(refused.value,phase='cycle_admission')
    assert diagnostic['resource_check']=='memory_pressure'
    assert diagnostic['memory_psi']==dict(category=kind,avg10_pct=limit+0.01,limit_pct=limit)
    report=json.dumps(diagnostic,allow_nan=False)
    assert '4791983' not in report and str(tmp_path) not in report


@pytest.mark.parametrize('raw',['nan','inf','-1','101','private-metadata'])
def test_invalid_pressure_never_prints_a_measurement(tmp_path,raw):
    from household_forecast_score import serving_failure
    import json
    args,_=fixture(tmp_path)
    args['pressure'].write_text(f'some avg10={raw}\nfull avg10=0\n')
    with pytest.raises(ValueError,match='^verified publication resources required$') as refused:
        publication_resource_preflight(**args)
    result=serving_failure(refused.value,phase='cycle_admission')
    assert result['reason']=='resource_admission'
    assert 'memory_psi' not in result
    assert 'private-metadata' not in json.dumps(result,allow_nan=False)


def test_separately_loaded_policy_pressure(tmp_path,monkeypatch):
    import household_forecast_score as score
    import importlib.util
    import household_cycle_resources as resources
    spec=importlib.util.spec_from_file_location('_test_policy',resources.__file__)
    policy=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    monkeypatch.setattr(score,'_production_policy',policy)
    args,_=fixture(tmp_path)
    args['pressure'].write_text('some avg10=0\nfull avg10=2.15\n')
    with pytest.raises(ValueError) as exc:
        policy.publication_resource_preflight(**args)
    assert score.serving_failure(exc.value,phase='cycle_admission')['memory_psi']==dict(
        category='full',avg10_pct=2.15,limit_pct=0.5)


def test_unrelated_frame_cannot_supply_pressure():
    from household_forecast_score import _pressure_measurement
    cells=['full']
    threshold,average=1.,10.
    try:
        raise ValueError('publication memory pressure unavailable')
    except ValueError as exc:
        assert _pressure_measurement(exc) is None
