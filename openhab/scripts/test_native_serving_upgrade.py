"""An owned receipt-family upgrade preserves schedules and retained queues."""
from hashlib import sha256
import json
from pathlib import Path
import pytest
from test_native_serving_handoff import fixture as initial
from test_household_cycle_deploy import write,encode

FILES={'forecast':'forecast.conf','score':'score.conf','score_timer':'score-timer.conf',
       'preparer_service':'thermal-native-geometry-prepare.service','preparer_timer':'thermal-native-geometry-prepare.timer'}


def fixture(tmp_path,monkeypatch,*,cycle_options=None,previous_cycle_options=None,intake_disabled=False):
    deploy,handoff,args,legacy,old_family,_,old_pin,*_=initial(tmp_path,monkeypatch,cycle_options=previous_cycle_options)
    import household_native_family as family
    root=args['service_file'].parent
    targets={'forecast':root/'thermal-provisional-forecast.service.d/zzzz-household-cycle.conf',
             'score':root/'thermal-provisional-score.service.d/zzzz-household-score.conf',
             'score_timer':root/'thermal-provisional-score.timer.d/zzzz-household-native-timer.conf',
             'preparer_service':root/'thermal-native-geometry-prepare.service',
             'preparer_timer':root/'thermal-native-geometry-prepare.timer'}
    for role,target in targets.items():
        target.parent.mkdir(mode=0o700,exist_ok=True);write(target,(old_family/FILES[role]).read_bytes())
    old_stage=args['stage'];dispatch=json.loads(args['score_dispatch_path'].read_bytes())
    dispatch['historical'].append(dict(stage=str(old_stage),deployment_sha256=old_pin))
    dispatch_path=tmp_path/'new-dispatch.json';write(dispatch_path,encode(dispatch))
    new_args={**args,'stage':tmp_path/'new-stage','score_dispatch_path':dispatch_path,'score_dispatch_sha256':sha256(dispatch_path.read_bytes()).hexdigest()}
    if intake_disabled:
        assert cycle_options is None
        new_args.pop('source_handoff_store',None);new_args.pop('source_handoff_storage',None)
    if cycle_options is not None:
        cache=Path(json.loads((old_stage/'cycle.json').read_bytes())['observation_cache'])
        new_args.update(source_handoff_store=cache.parent/'source-handoff',**cycle_options)
    deploy.stage_deployment(**new_args);pin=sha256((new_args['stage']/'deployment.json').read_bytes()).hexdigest()
    libraries=Path(json.loads((old_family/'family.json').read_bytes())['libraries_path'])
    new_family=tmp_path/'new-family';family.prepare(new_args['stage'],libraries,new_family,guard=lambda:None,deployment_sha256=pin)
    def state(path):
        role='forecast' if path.name=='thermal-provisional-forecast.service' else ('score' if path.name=='thermal-provisional-score.service' else 'preparer_service')
        raw=targets[role].read_text();command=[line[10:] for line in raw.splitlines() if line.startswith('ExecStart=') and line!='ExecStart='][0]
        return dict(deploy.EFFECTIVE_LIMITS,ExecStart=command,ActiveState='inactive',MainPID='0',
            CPUQuotaPerSecUSec='1s' if role in ('forecast','score') and 'CPUQuota=100%\n' in raw else '200ms')
    monkeypatch.setattr(deploy,'_service_state',state)
    kwargs=dict(previous_forecast_stage=old_stage,previous_score_stage=old_stage,previous_family=old_family,
                previous_deployment_sha256=old_pin,output=tmp_path/'upgrade-handoff',guard=lambda:None)
    return deploy,handoff,new_family,kwargs,targets,old_family


@pytest.mark.parametrize('transition',['enable','disable'])
def test_intake_toggle_preserves_model_history_and_five_file_transaction(tmp_path,monkeypatch,transition):
    storage=dict(source_handoff_storage=dict(encoding='gzip',maximum_store_bytes=1024**3))
    options=dict(cycle_options=storage) if transition=='enable' else dict(previous_cycle_options=storage,intake_disabled=True)
    deploy,handoff,family,kwargs,targets,old_family=fixture(tmp_path,monkeypatch,**options)
    original={path:path.read_bytes() for path in targets.values()}
    handoff.prepare(family,**kwargs,intake_transition=transition)
    record=handoff.verify(kwargs['output'],guard=lambda:None)
    assert record['schema']=='earthship-native-thermal-handoff/v4' and record['intake_transition']==transition
    assert all(path.read_bytes()==raw for path,raw in original.items())
    import household_native_install as install
    assert install._install_files(kwargs['output'],guard=lambda:None)['file_count']==5
    assert all(path.read_bytes()==(family/FILES[role]).read_bytes() for role,path in targets.items())


def test_intake_disabling_is_not_an_implicit_source_upgrade(tmp_path,monkeypatch):
    storage=dict(source_handoff_storage=dict(encoding='gzip',maximum_store_bytes=1024**3))
    deploy,handoff,family,kwargs,targets,old_family=fixture(tmp_path,monkeypatch,previous_cycle_options=storage,intake_disabled=True)
    original={path:path.read_bytes() for path in targets.values()}
    with pytest.raises(ValueError):handoff.prepare(family,**kwargs)
    assert not kwargs['output'].exists() and all(path.read_bytes()==raw for path,raw in original.items())


@pytest.mark.parametrize('storage',[None,dict(encoding='gzip',maximum_store_bytes=1024**3)])
def test_owned_upgrade_can_opt_in_to_same_owner_source_intake(tmp_path,monkeypatch,storage):
    options={} if storage is None else {'source_handoff_storage':storage}
    deploy,handoff,family,kwargs,targets,old_family=fixture(tmp_path,monkeypatch,cycle_options=options)
    original={path:path.read_bytes() for path in targets.values()}
    handoff.prepare(family,**kwargs)
    record=handoff.verify(kwargs['output'],guard=lambda:None)
    assert record['schema']=='earthship-native-thermal-handoff/v3'
    assert all(path.read_bytes()==raw for path,raw in original.items())
    selected=json.loads((family/'family.json').read_bytes())
    cycle=json.loads((Path(selected['stage'])/'cycle.json').read_bytes())
    assert cycle['schema']=='earthship-household-cycle-config/'+('v2' if storage is None else 'v3')
    assert not Path(cycle['source_handoff_store']).exists()


@pytest.mark.parametrize('damage',['unowned','cache','parameters','digest','store','policy','remove','schema','extra'])
def test_intake_transition_preserves_existing_cycle_inputs(damage):
    from household_native_handoff import _cycle_inputs_match
    previous=dict(schema='earthship-household-cycle-config/v2',forecast_config='/private/old.json',
        retained_energy_parameters='/private/parameters.json',parameters_sha256='a'*64,
        evidence_directory='/private/old-evidence',observation_cache='/private/observation.json',
        source_handoff_store='/private/source-handoff')
    selected=dict(previous,schema='earthship-household-cycle-config/v3',forecast_config='/private/new.json',
        evidence_directory='/private/new-evidence',source_handoff_storage=dict(encoding='gzip',maximum_store_bytes=1024**3))
    assert _cycle_inputs_match(selected,previous,upgrade=True)
    if damage=='cache':selected['observation_cache']='/private/other.json'
    elif damage=='parameters':selected['retained_energy_parameters']='/private/other-parameters.json'
    elif damage=='digest':selected['parameters_sha256']='b'*64
    elif damage=='store':selected['source_handoff_store']='/private/other-store'
    elif damage=='policy':
        previous=dict(selected);selected=dict(selected,source_handoff_storage=dict(encoding='plain',maximum_store_bytes=1024**3))
    elif damage=='remove':selected.pop('source_handoff_store')
    elif damage=='schema':selected['schema']='earthship-household-cycle-config/v4'
    elif damage=='extra':selected['unrelated']='changed'
    assert not _cycle_inputs_match(selected,previous,upgrade=damage!='unowned')


def test_upgrade_binds_previous_effective_pin_and_all_five_owned_files(tmp_path,monkeypatch):
    deploy,handoff,family,kwargs,targets,old_family=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kwargs);record=handoff.verify(kwargs['output'],guard=lambda:None)
    assert record['schema']=='earthship-native-thermal-handoff/v3'
    assert record['previous_family']['path']==str(old_family/'family.json')
    assert all(row['previous'] is not None for row in record['changes'].values())
    import household_native_install as install
    assert install._install_files(kwargs['output'],guard=lambda:None)['file_count']==5
    assert all(path.read_bytes()==(family/FILES[role]).read_bytes() for role,path in targets.items())


@pytest.mark.parametrize('transition',[None,'disable'])
@pytest.mark.parametrize('damage',['pin','override','missing_history'])
def test_upgrade_refuses_changed_previous_selection(tmp_path,monkeypatch,damage,transition):
    options={} if transition is None else dict(previous_cycle_options=dict(source_handoff_storage=dict(encoding='gzip',maximum_store_bytes=1024**3)),intake_disabled=True)
    deploy,handoff,family,kwargs,targets,old_family=fixture(tmp_path,monkeypatch,**options)
    if transition is not None:kwargs['intake_transition']=transition
    if damage=='pin':kwargs['previous_deployment_sha256']='f'*64
    elif damage=='override':targets['preparer_service'].write_bytes(b'unowned replacement')
    else:
        # A valid new package that omits the previous backlog is not an upgrade.
        import household_forecast_score as scorer
        original=scorer.read_score_dispatch
        def dispatch(stage,**kw):
            value=original(stage,**kw)
            if str(stage)!=str(kwargs['previous_forecast_stage']):value['historical']=[]
            return value
        monkeypatch.setattr(scorer,'read_score_dispatch',dispatch)
    with pytest.raises(ValueError):handoff.prepare(family,**kwargs)
    assert not kwargs['output'].exists()


def test_upgrade_late_failure_restores_all_existing_files(tmp_path,monkeypatch):
    deploy,handoff,family,kwargs,targets,old_family=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kwargs)
    import household_native_install as install
    original={path:path.read_bytes() for path in targets.values()}
    def guard():
        if targets['preparer_service'].read_bytes()!=original[targets['preparer_service']]:
            raise ValueError('late upgrade refusal')
    with pytest.raises(ValueError,match='late upgrade refusal'):install._install_files(kwargs['output'],guard=guard)
    assert all(path.read_bytes()==raw for path,raw in original.items())


@pytest.mark.parametrize('transition',[None,'disable'])
@pytest.mark.parametrize('failure',[False,True])
def test_upgrade_activation_preserves_existing_preparer_schedule_and_enable_link(tmp_path,monkeypatch,failure,transition):
    options={} if transition is None else dict(previous_cycle_options=dict(source_handoff_storage=dict(encoding='gzip',maximum_store_bytes=1024**3)),intake_disabled=True)
    deploy,handoff,family,kwargs,targets,old_family=fixture(tmp_path,monkeypatch,**options)
    if transition is not None:kwargs['intake_transition']=transition
    handoff.prepare(family,**kwargs)
    import household_native_install as install
    root=targets['preparer_service'].parent
    parent=root/'timers.target.wants';parent.mkdir(mode=0o700)
    link=parent/install.PREPARER_TIMER;link.symlink_to(root/install.PREPARER_TIMER)
    identity=install._enable_link_identity(link)
    timers=(*install.TIMERS,install.PREPARER_TIMER);current={unit:'active' for unit in timers};calls=[]
    monkeypatch.setattr(install,'_timer_state',lambda unit:{'ActiveState':current[unit]})
    monkeypatch.setattr(install,'_services_inactive',lambda root:None)
    def systemctl(*args):
        calls.append(args)
        if args[0] in ('start','stop'):current[args[1]]='active' if args[0]=='start' else 'inactive'
        return ''
    monkeypatch.setattr(deploy,'_systemctl',systemctl)
    monkeypatch.setattr(install,'_enable_preparer',lambda *a,**kw:pytest.fail('existing timer must not be enabled again'))
    original={path:path.read_bytes() for path in targets.values()}
    def verify(family,guard):
        assert all(value=='inactive' for value in current.values())
        if failure:raise ValueError('new effective definition refused')
        return {'status':'native_effective_family_verified'}
    monkeypatch.setattr(install,'_verify_effective_family',verify)
    if failure:
        with pytest.raises(ValueError,match='new effective definition refused'):install._activate_handoff(kwargs['output'],guard=lambda:None)
        assert all(path.read_bytes()==raw for path,raw in original.items())
    else:
        result=install._activate_handoff(kwargs['output'],guard=lambda:None)
        assert result['new_preparer_timer_enabled'] is False
        assert result['existing_preparer_timer_preserved'] is True
    assert all(value=='active' for value in current.values())
    assert install._enable_link_identity(link)==identity
    assert ('stop',install.PREPARER_TIMER) in calls and ('start',install.PREPARER_TIMER) in calls


def test_upgrade_from_one_core_forecast_preserves_declared_previous_limits(tmp_path, monkeypatch):
    import household_native_family as family_api
    monkeypatch.setattr(family_api, '_forecast_cpu_quota', lambda stage: '100%')
    deploy, handoff, family, kwargs, targets, old_family = fixture(tmp_path, monkeypatch)
    assert b'CPUQuota=100%\n' in targets['forecast'].read_bytes()
    handoff.prepare(family, **kwargs)
    assert handoff.verify(kwargs['output'], guard=lambda: None)['schema'] == 'earthship-native-thermal-handoff/v3'


@pytest.mark.parametrize('unit,quota', [('thermal-provisional-forecast.service', '200ms'),
    ('thermal-provisional-score.service', '1s'), ('thermal-native-geometry-prepare.service', '1s')])
def test_upgrade_rejects_effective_quota_different_from_previous_role(tmp_path, monkeypatch, unit, quota):
    import household_native_family as family_api
    monkeypatch.setattr(family_api, '_forecast_cpu_quota', lambda stage: '100%')
    deploy, handoff, family, kwargs, targets, old_family = fixture(tmp_path, monkeypatch)
    original = deploy._service_state
    def state(path):
        result = original(path)
        if path.name == unit: result['CPUQuotaPerSecUSec'] = quota
        return result
    monkeypatch.setattr(deploy, '_service_state', state)
    with pytest.raises(ValueError, match='resource limits'):
        handoff.prepare(family, **kwargs)


def test_upgrade_preserves_one_core_score_policy(tmp_path,monkeypatch):
    import household_native_family as family_api
    monkeypatch.setattr(family_api,'_score_cpu_quota',lambda stage:'100%')
    deploy,handoff,family,kwargs,targets,old_family=fixture(tmp_path,monkeypatch)
    assert b'CPUQuota=100%\n' in targets['score'].read_bytes()
    handoff.prepare(family,**kwargs)
    assert handoff.verify(kwargs['output'],guard=lambda:None)['schema']=='earthship-native-thermal-handoff/v3'


def test_same_model_upgrade_does_not_replace_byte_identical_timer(tmp_path, monkeypatch):
    _, handoff, family, options, targets, _ = fixture(tmp_path, monkeypatch)
    timer = targets['score_timer']
    before = timer.stat()
    assert timer.read_bytes() == (family/'score-timer.conf').read_bytes()
    handoff.prepare(family, **options)

    import household_native_install as install

    assert install._install_files(options['output'], guard=lambda: None)['file_count'] == 5
    after = timer.stat()
    assert (after.st_ino, after.st_mtime_ns, after.st_ctime_ns) == (
        before.st_ino, before.st_mtime_ns, before.st_ctime_ns)
