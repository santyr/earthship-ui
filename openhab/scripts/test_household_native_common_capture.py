from pathlib import Path
from hashlib import sha256
import json
import pytest
from test_household_cycle_deploy import write,encode
from test_household_native_family import shared_fixture
from household.state_storage import MAX_ARCHIVE_BYTES
from household_native_common_capture import read_config,SCHEMA,CLOCK


def capture_configuration(tmp_path):
    value=dict(schema=SCHEMA,profile_sha256='a'*64,maximum_store_bytes=2*1024**3,extended_pv=True)
    from household_native_common_capture import PATHS
    value.update({k:str(tmp_path/k) for k in PATHS})
    path=tmp_path/'capture.json';write(path,encode(value));return path,sha256(path.read_bytes()).hexdigest(),value


@pytest.mark.parametrize('maximum',[2*1024**3,4*1024**3,8*1024**3,48*1024**3,80*1024**3,MAX_ARCHIVE_BYTES])
def test_closed_configuration_rejects_mutation_and_unbounded_storage(tmp_path,maximum):
    path,pin,value=capture_configuration(tmp_path)
    value['maximum_store_bytes']=maximum;write(path,encode(value));pin=sha256(path.read_bytes()).hexdigest()
    assert read_config(path,pin)[0]==value
    value['maximum_store_bytes']=MAX_ARCHIVE_BYTES+1;write(path,encode(value))
    with pytest.raises(ValueError):read_config(path,sha256(path.read_bytes()).hexdigest())
    with pytest.raises(ValueError):read_config(path,pin)


def configured_family(tmp_path,monkeypatch):
    m,args,libraries,out,pin=shared_fixture(tmp_path,monkeypatch)
    scripts=args['stage']/'sources/openhab/scripts'
    write(scripts/'household_cycle.py',b"# '--shared-common-capture-config' metadata fixture\n",0o644)
    write(scripts/'household_native_common_capture.py',b'# metadata fixture\n',0o644)
    path,config_pin,value=capture_configuration(tmp_path)
    record = m._stage_record(args['stage'], pin)
    name, digest = next(iter(record['source_manifest'].items()))
    write(Path(value['weather_config']), encode(dict(runtime_manifest={name: digest})))
    m.prepare(args['stage'],libraries,out,guard=lambda:None,deployment_sha256=pin,shared_state_store=Path(value['shared_state_store']),
        common_capture=dict(path=str(path),sha256=config_pin))
    return m,args,libraries,out,pin,value


def test_capture_family_owns_earlier_clock_and_successor_selection(tmp_path,monkeypatch):
    from household_native_training import prepare_successor_family
    m,args,libraries,out,pin,value=configured_family(tmp_path,monkeypatch)
    family=m.verify(out,guard=lambda:None)
    assert family['forecast_capture_clock']==CLOCK and family['original_forecast_warm_clock']=='*-*-* *:04/5:45 UTC'
    assert family['schedule']['forecast_warm_offset_seconds']==258
    assert (out/'forecast-timer.conf').read_text()=='[Timer]\nOnCalendar=\nOnCalendar='+CLOCK+'\n'
    assert '--shared-common-capture-config '+str(tmp_path/'capture.json') in (out/'forecast.conf').read_text()
    successor=tmp_path/'successor'
    prepare_successor_family(args['stage'],libraries,successor,previous=dict(stage=str(args['stage']),deployment_sha256=pin),deployment_sha256=pin,guard=lambda:None)
    assert m.verify(successor,guard=lambda:None)['common_capture']==family['common_capture']
    assert (successor/'forecast.conf').read_bytes()==(out/'forecast.conf').read_bytes()
    write(tmp_path/'capture.json',b'{}')
    with pytest.raises(ValueError):m.verify(out,guard=lambda:None)


@pytest.mark.parametrize('change', ['different_revision', 'missing_source', 'empty_manifest'])
def test_candidate_family_rejects_incompatible_weather_reader_before_writing_units(tmp_path, monkeypatch, change):
    m, args, libraries, _, pin, value = configured_family(tmp_path, monkeypatch)
    weather = Path(value['weather_config'])
    manifest = json.loads(weather.read_bytes())['runtime_manifest']
    if change == 'different_revision':
        manifest[next(iter(manifest))] = '0' * 64
    elif change == 'missing_source':
        manifest['missing_weather_source.py'] = '0' * 64
    else:
        manifest.clear()
    write(weather, encode(dict(runtime_manifest=manifest)))
    capture = tmp_path / 'capture.json'
    output = tmp_path / 'refused-family'
    with pytest.raises(ValueError, match='selected weather'):
        m.prepare(args['stage'], libraries, output, guard=lambda: None, deployment_sha256=pin,
                  shared_state_store=Path(value['shared_state_store']),
                  common_capture=dict(path=str(capture), sha256=sha256(capture.read_bytes()).hexdigest()))
    assert not output.exists()


@pytest.mark.parametrize('bound', [False, True])
@pytest.mark.parametrize('refused', [None, 'weather', 'component'])
def test_staged_forecast_profile_qualification_checks_both_real_targets(tmp_path, monkeypatch, refused, bound):
    import household_native_family as family
    import household.cycle_weather as weather
    import weather_learning.production_pv_runtime as pv
    from household_native_common_capture import verify_forecast_profiles
    path, pin, settings = capture_configuration(tmp_path)
    ref = dict(path=str(path), sha256=pin)
    monkeypatch.setattr(family, 'selected_common_capture', lambda *a, **kw: ref)
    calls = []
    def owner(kind, source, **options):
        field = 'weather_config' if kind == 'weather' else 'profile_path'
        assert source == Path(settings[field])
        if kind == 'component':
            assert options['expected_sha256'] == settings['profile_sha256']
        class ReadOnlyOwner:
            def verify(self):
                options['guard']()
                calls.append(kind)
                if kind == refused:
                    raise ValueError(kind + ' refused')
        return ReadOnlyOwner()
    monkeypatch.setattr(weather, 'CycleWeather', lambda source, **kw: owner('weather', source, **kw))
    monkeypatch.setattr(pv, 'ComponentOwner', lambda source, **kw: owner('component', source, **kw))
    options = dict(deployment_sha256='1'*64, guard=lambda: None, clock=lambda: None)
    if bound:
        stage=tmp_path/'final'
        family_path=tmp_path/'family/family.json'
        raw=encode(dict(stage=str(stage),deployment_sha256=options['deployment_sha256'],common_capture=ref))
        write(family_path,raw)
        from hashlib import sha256
        options['qualified_family_sha256']=sha256(raw).hexdigest()
        monkeypatch.setattr(family, 'selected_common_capture', lambda *a, **kw: pytest.fail('repeated family verification'))
        tmp_path=stage
    if refused:
        with pytest.raises(ValueError, match=refused + ' refused'):
            verify_forecast_profiles(tmp_path, **options)
    else:
        verify_forecast_profiles(tmp_path, **options)
        assert calls == ['weather', 'component']


@pytest.mark.parametrize('change', ['digest','stage','deployment'])
def test_bound_forecast_qualification_rejects_changed_family(tmp_path,change):
    from hashlib import sha256
    from household_native_common_capture import verify_forecast_profiles
    stage=tmp_path/'final'
    body=dict(stage=str(stage),deployment_sha256='1'*64,common_capture=None)
    if change=='stage':body['stage']=str(tmp_path/'other')
    if change=='deployment':body['deployment_sha256']='2'*64
    raw=encode(body)
    write(tmp_path/'family/family.json',raw)
    pin='0'*64 if change=='digest' else sha256(raw).hexdigest()
    with pytest.raises(ValueError,match='staged forecast family'):
        verify_forecast_profiles(stage,deployment_sha256='1'*64,qualified_family_sha256=pin,
                                 guard=lambda:None,clock=lambda:None)


@pytest.mark.parametrize('change', [None,'before','during'])
@pytest.mark.parametrize('source_handoff', [False, True])
def test_parent_passes_only_verified_family_and_checks_for_replacement(tmp_path,monkeypatch,change,source_handoff):
    from hashlib import sha256
    import household_cycle_deploy as deploy
    import household_native_family as family
    stage=tmp_path/'final'
    source=stage/'sources/openhab/scripts/household_cycle_deploy.py'
    write(source,b"parser.add_argument('--qualified-family-sha256')\nmodes.add_argument('--run-cold-source-handoff')",0o644)
    write(stage/'deployment.json',b'{}')
    deployment=sha256(b'{}').hexdigest()
    interpreter=dict(path='/test/interpreter')
    body=dict(stage=str(stage),deployment_sha256=deployment,interpreter=interpreter)
    path=tmp_path/'family/family.json';raw=encode(body);write(path,raw)
    calls=[]
    def verify(folder,*,guard):
        guard()
        if change=='before':write(path,raw+b' ')
        return body
    def child(command,**options):
        assert command[-4:]==['--qualified-family-sha256',sha256(raw).hexdigest(),'--deployment-sha256',deployment]
        assert ('--run-cold-source-handoff' in command) is source_handoff
        assert ('--verify-runtime' in command) is not source_handoff
        calls.append('started')
        if change=='during':write(path,raw+b' ')
        return encode(dict(status='runtime_verified',deployment_sha256=deployment,automatic_actuation=False))
    monkeypatch.setattr(deploy,'verify_stage',lambda *a,**kw: {})
    monkeypatch.setattr(family,'_interpreter_reference',lambda v:v)
    monkeypatch.setattr(family,'verify',verify)
    monkeypatch.setattr(deploy.subprocess,'check_output',child)
    if change:
        with pytest.raises(ValueError,match='staged forecast family changed'):
            deploy._qualify(stage,deployment_sha256=deployment,interpreter=interpreter,source_handoff=source_handoff)
    else:
        deploy._qualify(stage,deployment_sha256=deployment,interpreter=interpreter,source_handoff=source_handoff)
    assert calls==([] if change=='before' else ['started'])


@pytest.mark.parametrize('effective', ['300ms', '200ms'])
def test_cold_source_handoff_sets_quota_before_releasing_admitted_process(tmp_path, monkeypatch, effective):
    import os
    import sys
    from types import SimpleNamespace

    import household_cycle_deploy as deploy
    import household_job_launch as launcher
    import household_native_family as family
    from household_job_pool import POOL_NAME

    stage = tmp_path/'final'
    stage.mkdir(mode=0o700)
    entry = stage/'sources/openhab/scripts/household_cycle_deploy.py'
    write(entry, b'# staged entry fixture', 0o644)
    monkeypatch.setattr(deploy, '__file__', str(entry))
    deployment = 'a'*64
    raw = encode(dict(stage=str(stage), deployment_sha256=deployment,
                      interpreter=dict(path=sys.executable)))
    write(stage.parent/'family/family.json', raw)
    monkeypatch.setattr(family, '_interpreter_reference', lambda value: value)
    unit = 'earthship-job-' + 'b'*32 + '.scope'
    calls = []

    def systemctl(*args):
        calls.append(args)
        if args[0:2] == ('show', POOL_NAME):
            uid = os.getuid()
            return f'/user.slice/user-{uid}.slice/user@{uid}.service/earthship.slice/{POOL_NAME}'
        if args[0:2] == ('show', unit):
            return effective

    monkeypatch.setattr(deploy, '_systemctl', systemctl)
    permission = SimpleNamespace(authorize=lambda pid: calls.append(('authorized', pid)))
    monkeypatch.setattr(launcher, 'start_scope', lambda *args, **kw:
                        SimpleNamespace(process=SimpleNamespace(pid=1), permission=permission))

    def launch(command, *, spawn, **options):
        assert options['minimum_bytes'] == options['preferred_bytes'] == 256 * 1024**2
        assert options['collection'] and options['production'] and options['tasks'] == 24
        assert options['seconds'] == 45
        assert command[0] == sys.executable and command[5] == '--verify-runtime'
        spawn(command, unit=unit, memory_bytes=options['minimum_bytes'], production=True,
              tasks=24, seconds=45, collection=True).authorize()
        return 0

    monkeypatch.setattr(launcher, 'launch_job', launch)
    args = dict(deployment_sha256=deployment, qualified_family_sha256=sha256(raw).hexdigest())
    if effective == '300ms':
        assert deploy._run_cold_source_handoff(stage, **args) == 0
        assert calls[-1] == ('authorized', 1)
    else:
        with pytest.raises(ValueError, match='CPU quota differs'):
            deploy._run_cold_source_handoff(stage, **args)
        assert ('authorized', 1) not in calls
    assert ('set-property', '--runtime', unit, 'CPUQuota=30%') in calls


def test_removed_owned_timer_can_be_rolled_back_and_concurrent_replacement_survives(tmp_path):
    import household_native_install as install
    folder=tmp_path/'timer.d';folder.mkdir(mode=0o700);target=folder/'capture.conf';old=b'[Timer]\nOnCalendar=old\n'
    assert install._undo([('forecast_timer',target,old,None)])==[]
    assert target.read_bytes()==old
    target.write_bytes(b'concurrent')
    assert install._undo([('forecast_timer',target,old,None)])==['forecast_timer']
    assert target.read_bytes()==b'concurrent'


def test_capture_entry_delegates_only_acquisition_and_rechecks_configuration(tmp_path,monkeypatch):
    import household_native_common_capture as entry
    import household.native_selection_reader as selections
    import component_household_worker as component
    path,config_pin,value=capture_configuration(tmp_path)
    stage=tmp_path/'stage';source='openhab/scripts/household_native_common_capture.py'
    own=stage/'sources'/source;write(own,b'# selected adapter fixture\n',0o644)
    monkeypatch.setattr(entry,'__file__',str(own))
    monkeypatch.setattr(entry,'wait_for_capture_window',lambda **kw:kw['guard']())
    cycle=stage/'cycle.json';forecast=tmp_path/'native.json';write(cycle,encode(dict(forecast_config=str(forecast))))
    deployment=stage/'deployment.json';revision='b'*40
    write(deployment,encode(dict(source_manifest={source:sha256(own.read_bytes()).hexdigest()},code_revision=revision,cycle_sha256=sha256(cycle.read_bytes()).hexdigest())))
    pin=sha256(deployment.read_bytes()).hexdigest()
    selection=dict(stage=str(stage),deployment_sha256=pin)
    reads=[];closed=[]
    class Reader:
        def __init__(self,*,expected):assert expected==selection
        def __enter__(self):return self
        def __exit__(self,*args):closed.append(True)
        def __call__(self):reads.append(True);return dict(selection)
    monkeypatch.setattr(selections,'NativeSelectionReader',Reader)
    calls=[]
    def capture(**kwargs):
        calls.append(kwargs);kwargs['guard']()
        assert kwargs['shared_common_capture'] is True and kwargs['shared_independent_capture'] is True
        assert 'shared_independent_prepare' not in kwargs and 'shared_openhab_projection' not in kwargs
        return dict(status='common_forecast_inputs_captured',models_executed=False)
    monkeypatch.setattr(component,'run',capture)
    args=dict(stage=stage,deployment_sha256=pin,cycle_config=cycle,forecast_config=forecast,code_revision=revision)
    assert entry.run(path,config_pin,**args)['models_executed'] is False
    assert len(calls)==1 and calls[0]['shared_state_store']==Path(value['shared_state_store'])
    assert len(reads)>=4 and closed==[True]
    def replaced(**kwargs):
        selection['deployment_sha256']='c'*64
        kwargs['guard']()
    monkeypatch.setattr(component,'run',replaced)
    with pytest.raises(ValueError,match='stage differs'):entry.run(path,config_pin,**args)
    assert closed==[True,True]
    selection['deployment_sha256']=pin
    def changed(**kwargs):write(path,b'{}');kwargs['guard']()
    monkeypatch.setattr(component,'run',changed)
    with pytest.raises(ValueError,match='configuration differs'):entry.run(path,config_pin,**args)


def test_handoff_and_install_create_owned_capture_timer(tmp_path,monkeypatch):
    """Exercise actual file reconciliation with a declared metadata-only family."""
    from test_household_native_handoff import fixture
    import household_native_family as family_api
    import household_native_install as install
    handoff,args,previous,family,out,base=fixture(tmp_path,monkeypatch)
    selected=family_api.verify(family,guard=lambda:None)
    capture, pin, settings = capture_configuration(tmp_path)
    selected.update(common_capture=dict(path=str(capture),sha256=pin),forecast_capture_clock=CLOCK)
    previous_state=install.deploy._service_state
    def state(path):
        if path.name=='household-calibrated-energy.service':
            return dict(ExecStart='argv[]=python --shared-common-prepare --shared-independent-capture --shared-state-revision '+args['code_revision']+' --shared-weather-config '+settings['weather_config']+' ;')
        return previous_state(path)
    monkeypatch.setattr(install.deploy,'_service_state',state)
    timer=family/'forecast-timer.conf';write(timer,('[Timer]\nOnCalendar=\nOnCalendar='+CLOCK+'\n').encode())
    monkeypatch.setattr(family_api,'verify',lambda *a,**kw:selected)
    handoff.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=out,guard=lambda:None)
    record=handoff.verify(out,guard=lambda:None)
    assert record['changes']['forecast_timer']['previous'] is None
    target=base/'thermal-provisional-forecast.timer.d/zzzz-household-native-forecast-timer.conf'
    assert record['changes']['forecast_timer']['target']==str(target)
    result=install._install_files(out,guard=lambda:None)
    assert result['file_count']==6 and target.read_bytes()==timer.read_bytes()
    # Simulate a verified return-to-legacy file plan; the immutable family and
    # live-manager contract have independent roundtrip tests.
    for row in record['changes'].values():
        p=Path(row['target']);row['previous']=dict(path=str(p),sha256=sha256(p.read_bytes()).hexdigest())
    record['changes']['forecast_timer']['desired']=None
    monkeypatch.setattr(handoff,'verify',lambda *a,**kw:record)
    undo=[];assert install._install_files(out,guard=lambda:None,_undo_log=undo)['file_count']==6
    assert not target.exists()
    assert install._undo(undo)==[] and target.read_bytes()==timer.read_bytes()


def test_native_cli_selects_capture_without_legacy_forecast_and_refuses_mixed_mode(tmp_path,monkeypatch,capsys):
    import household_cycle as cycle
    import household_native_common_capture as entry
    monkeypatch.setattr(cycle,'run_cycle',lambda *a,**kw:pytest.fail('legacy forecast invoked'))
    calls=[]
    def capture(*a,**kw):calls.append((a,kw));return dict(status='common_forecast_inputs_captured',models_executed=False)
    monkeypatch.setattr(entry,'run',capture)
    args=['--config',str(tmp_path/'cycle.json'),'--forecast-config',str(tmp_path/'native.json'),
        '--code-revision','a'*40,'--stage',str(tmp_path/'stage'),'--deployment-sha256','b'*64,
        '--shared-common-capture-config',str(tmp_path/'capture.json'),'--shared-common-capture-sha256','c'*64]
    assert cycle.main(args)==0 and len(calls)==1
    assert cycle.main(args[:-2])==1 and len(calls)==1
    assert cycle.main(args+['--source-points',str(tmp_path/'points')])==1 and len(calls)==1
    capsys.readouterr()

    def capture_expired(*args, **kwargs):
        raise cycle.ObservationDeadline('private acquisition detail')

    monkeypatch.setattr(entry, 'run', capture_expired)
    assert cycle.main(args) == 1
    captured = capsys.readouterr()
    assert captured.out == ''
    diagnostic = json.loads(captured.err)
    assert diagnostic['status'] == 'cycle_refused'
    assert diagnostic['reason'] == 'deadline'
    assert diagnostic['exception_class'] == 'ObservationDeadline'
    assert diagnostic['failure_phase'] == 'cycle_admission'
    assert diagnostic['delivery_verified'] is diagnostic['automatic_actuation'] is False
    assert 'private acquisition detail' not in captured.err


def test_capture_wait_uses_actual_issue_window_and_checks_selection():
    from datetime import datetime,timezone,timedelta
    from household_native_common_capture import wait_for_capture_window
    start=datetime(2026,11,3,17,4,18,tzinfo=timezone.utc);elapsed=[0.];checks=[]
    def sleep(seconds):elapsed[0]+=seconds
    wait_for_capture_window(guard=lambda:checks.append(elapsed[0]),clock=lambda:start+timedelta(seconds=elapsed[0]),
        sleep=sleep,monotonic=lambda:elapsed[0])
    assert 4.999<=elapsed[0]<=5.001 and len(checks)>40
    elapsed[0]=0
    def changed():
        if elapsed[0]>=1:raise ValueError('selection changed')
    with pytest.raises(ValueError,match='selection changed'):
        wait_for_capture_window(guard=changed,clock=lambda:start+timedelta(seconds=elapsed[0]),sleep=sleep,monotonic=lambda:elapsed[0])


@pytest.mark.parametrize('second',[17,30])
def test_capture_wait_rejects_outside_owned_warm_window(second):
    from datetime import datetime,timezone
    from household_native_common_capture import wait_for_capture_window
    with pytest.raises(ValueError,match='bounded common capture warm window'):
        wait_for_capture_window(guard=lambda:None,clock=lambda:datetime(2026,11,3,17,4,second,tzinfo=timezone.utc),
            sleep=lambda _:pytest.fail('wait outside window'))


@pytest.mark.parametrize('upgraded', [True, False])
@pytest.mark.parametrize('score_upgrade', [True, False])
def test_collector_memory_is_stage_specific(tmp_path, monkeypatch, upgraded, score_upgrade):
    import household_native_family as family
    monkeypatch.setattr(family, '_shared_job_pool', lambda stage: True)
    original_fixture = shared_fixture
    def staged(*args):
        result = original_fixture(*args)
        if score_upgrade:
            scorer = result[1]['stage']/'sources/openhab/scripts/household_forecast_score.py'
            write(scorer, scorer.read_bytes()+b'SCORE_MEMORY_MIB = (256, 768)\n', 0o644)
        if upgraded:
            write(result[1]['stage']/'sources/openhab/scripts/household/source_handoff.py',
                  b'CAPTURE_MEMORY_MIB = (640, 768)\n', 0o644)
        return result
    monkeypatch.setitem(configured_family.__globals__, 'shared_fixture', staged)
    _, _, _, out, _, _ = configured_family(tmp_path, monkeypatch)
    for name in ('forecast.conf', 'score.conf', 'thermal-native-geometry-prepare.service'):
        limits = '640 --preferred-mib 768' if upgraded and name == 'forecast.conf' else '256 --preferred-mib 512'
        if name == 'score.conf' and score_upgrade:
            limits = '256 --preferred-mib 768'
        assert '--minimum-mib ' + limits + ' --tasks 24' in (out / name).read_text()


@pytest.mark.parametrize('reference', [
    'profile_path','weather_config','conditioning_selection','state','view',
    'observation_path','shared_state_store','source_handoff_store',
    'packed_archive.journal','history_catalog.path','history_catalog.legacy_ledger',
    'calibrated_receipt_selection.path','history_membership_archive.directory',
])
def test_capture_guard_rechecks_each_configured_path(tmp_path,reference):
    import household_native_common_capture as entry
    path,_,value=capture_configuration(tmp_path)
    value.update(schema=entry.MEMBERSHIP_SCHEMA,
        packed_archive=dict(journal=str(tmp_path/'journal'),intent_sha256='b'*64),
        history_catalog=dict(path=str(tmp_path/'catalog'),max_segments=10,legacy_ledger=str(tmp_path/'ledger')),
        calibrated_receipt_selection=dict(path=str(tmp_path/'receipt'),sha256='c'*64),
        history_membership_archive=dict(directory=str(tmp_path/'membership'),sha256='d'*64))
    parent=tmp_path/'shared'
    container=value
    parts=reference.split('.')
    for part in parts[:-1]:container=container[part]
    container[parts[-1]]=str(parent/'future')
    write(path,encode(value))
    pin=sha256(path.read_bytes()).hexdigest()
    guard=entry._configuration_guard(path,pin,*read_config(path,pin))
    guard()
    parent.mkdir()
    guard()
    parent.rename(tmp_path/'saved')
    parent.symlink_to(tmp_path/'saved',target_is_directory=True)
    for check in (guard,lambda:read_config(path,pin)):
        with pytest.raises(ValueError,match='resolved deployment'):check()


@pytest.mark.parametrize('change',['permission','content','memory','link'])
def test_repeated_configuration_guard_checks_file_and_settings(tmp_path,change):
    import household_native_common_capture as entry
    path,pin,_=capture_configuration(tmp_path)
    settings,raw=read_config(path,pin)
    guard=entry._configuration_guard(path,pin,settings,raw)
    guard()
    if change=='permission':path.chmod(0o644)
    if change=='content':write(path,raw+b' ')
    if change=='memory':settings['extended_pv']=False
    if change=='link':(tmp_path/'alias').hardlink_to(path)
    with pytest.raises(ValueError):guard()


def test_relative_config_reference_rechecks_working_directory(tmp_path,monkeypatch):
    import household_native_common_capture as entry
    monkeypatch.chdir(tmp_path)
    path,_,value=capture_configuration(tmp_path)
    value['state']='relative'
    write(path,encode(value))
    pin=sha256(path.read_bytes()).hexdigest()
    guard=entry._configuration_guard(path,pin,*read_config(path,pin))
    guard()
    (tmp_path/'relative').symlink_to(tmp_path/'alternate')
    with pytest.raises(ValueError,match='resolved deployment'):guard()
