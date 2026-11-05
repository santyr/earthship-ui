"""Observation files share native installation/undo, without live manager calls."""
from pathlib import Path
from hashlib import sha256
import json
import pytest
import household_native_family as family_api
import household_native_install as install
from test_native_serving_handoff import fixture as initial
from test_native_serving_upgrade import fixture as upgrade_fixture


def schedule(tmp_path,monkeypatch,family,*,name='schedule'):
    root=tmp_path/name;root.mkdir(mode=0o700)
    manifest=dict(family_path=str(family),install_authorized=False)
    (root/'observation-schedule.json').write_text(json.dumps(manifest));(root/'observation-schedule.json').chmod(0o600)
    for file in family_api.OBSERVATION_FILES.values():
        (root/file).write_text('[Unit]\nDescription='+name+' '+file+'\n');(root/file).chmod(0o600)
    # This suite isolates file reconciliation from renderer qualification. The
    # real renderer/family reconstruction has its own direct and closed suites.
    monkeypatch.setattr(family_api,'verify_observation_schedule',lambda path,**kw:json.loads((Path(path)/'observation-schedule.json').read_bytes()))
    return root


def fixture(tmp_path,monkeypatch):
    deploy,handoff,args,previous,family,out,*_=initial(tmp_path,monkeypatch)
    root=args['service_file'].parent
    monkeypatch.setattr(install,'_effective_state',lambda name:dict(LoadState='not-found',ActiveState='inactive',MainPID='0',DropInPaths=''))
    selected=schedule(tmp_path,monkeypatch,family)
    kwargs=dict(previous_forecast_stage=previous,previous_score_stage=previous,output=out,
        observation_schedule=selected,guard=lambda:None)
    return deploy,handoff,family,kwargs,root,selected


def files(root):return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_v5_binds_four_additional_files_and_installs_without_manager_actions(tmp_path,monkeypatch):
    _,handoff,family,kw,root,selected=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kw);record=handoff.verify(kw['output'],guard=lambda:None)
    assert record['schema']=='earthship-native-thermal-handoff/v5' and len(record['changes'])==9
    assert record['observation_schedules']['previous'] is None
    monkeypatch.setattr(install.deploy,'_systemctl',lambda *a:pytest.fail('file transaction called manager'))
    result=install._install_files(kw['output'],guard=lambda:None)
    assert result['file_count']==9 and result['unit_manager_reloaded'] is False
    for name in family_api.OBSERVATION_FILES.values():assert (root/name).read_bytes()==(selected/name).read_bytes()
    assert not (root/'timers.target.wants').exists() and not (root/'default.target.wants').exists()


def test_timer_and_path_have_no_main_pid_property_in_the_real_manager_shape(tmp_path,monkeypatch):
    _,handoff,family,kw,_,_=fixture(tmp_path,monkeypatch)
    def state(name):
        value=dict(LoadState='not-found',ActiveState='inactive',DropInPaths='',FragmentPath='')
        if name.endswith('.service'):value['MainPID']='0'
        return value
    monkeypatch.setattr(install,'_effective_state',state)
    handoff.prepare(family,**kw)
    assert handoff.verify(kw['output'],guard=lambda:None)['schema']=='earthship-native-thermal-handoff/v5'


@pytest.mark.parametrize('kind',['unit','broken_unit','enablement','broken_enablement'])
def test_ordinary_handoff_cannot_ignore_existing_observation_scheduling(tmp_path,monkeypatch,kind):
    _,handoff,family,kw,root,_=fixture(tmp_path,monkeypatch)
    kw.pop('observation_schedule')
    target=root/'household-observation-capture.service'
    if 'enablement' in kind:
        parent=root/'timers.target.wants';parent.mkdir(mode=0o700)
        target=parent/'household-observation-capture.timer'
    if kind.startswith('broken') or 'enablement' in kind:target.symlink_to(root/'missing')
    else:target.write_bytes(b'known observation namespace')
    # Resolving a symlink may update its access time. Custody is its identity,
    # ownership, link payload and modification/change times, not read atime.
    def signature():
        info=target.lstat()
        return tuple(getattr(info,key) for key in ('st_dev','st_ino','st_mode','st_uid','st_gid','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))
    original=signature()
    with pytest.raises(ValueError,match='explicit paired transition'):handoff.prepare(family,**kw)
    assert not kw['output'].exists() and signature()==original


@pytest.mark.parametrize('failure',['middle','final','active_actor','enablement'])
def test_failure_restores_all_native_and_observation_files(tmp_path,monkeypatch,failure):
    _,handoff,family,kw,root,_=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kw);before=files(root);create=install._create;active=[]
    def mutate(path,raw,base):
        if failure=='middle' and path.name=='household-observation-capture.timer':raise OSError('middle refused')
        create(path,raw,base)
        if path.name=='household-observation-capture.timer':
            if failure=='active_actor':active.append(True)
            elif failure=='enablement':
                folder=root/'timers.target.wants';folder.mkdir(mode=0o700);(folder/path.name).symlink_to(path)
    monkeypatch.setattr(install,'_create',mutate)
    original=install._effective_state
    if failure=='active_actor':monkeypatch.setattr(install,'_effective_state',lambda name:dict(LoadState='loaded',ActiveState='active',MainPID='99',DropInPaths='',FragmentPath=str(root/name)) if active else original(name))
    def final():
        if failure=='final':raise ValueError('final cold refusal')
    with pytest.raises((OSError,ValueError)):
        install._install_files(kw['output'],guard=lambda:None,_dispatch_final_check=final)
    # Concurrent enable links remain operator-owned; no file is activated or
    # unlinked to hide that drift. All transaction-owned regular files undo.
    after=files(root)
    if failure=='enablement':
        link=root/'timers.target.wants/household-observation-capture.timer'
        assert link.is_symlink();after.pop(str(link.relative_to(root)),None)
    assert after==before


def test_concurrent_observation_edit_is_preserved_and_identified_for_reconciliation(tmp_path,monkeypatch):
    _,handoff,family,kw,root,_=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kw);before=files(root);create=install._create
    target=root/'household-observation-capture.service'
    def mutate(path,raw,base):
        create(path,raw,base)
        if path.name=='household-observation-capture.timer':target.write_bytes(b'operator edit')
    monkeypatch.setattr(install,'_create',mutate)
    with pytest.raises(ValueError) as caught:install._install_files(kw['output'],guard=lambda:None)
    assert target.read_bytes()==b'operator edit'
    assert 'observation_capture_service' in ' '.join(caught.value.__notes__)
    after=files(root);after.pop(target.name);assert after==before


@pytest.mark.parametrize('damage',['collision','active','dropin','other_fragment','wrong_family','unowned_link'])
def test_unreconciled_schedule_refuses_before_handoff_output(tmp_path,monkeypatch,damage):
    _,handoff,family,kw,root,selected=fixture(tmp_path,monkeypatch)
    if damage=='collision':(root/'household-observation-capture.service').write_bytes(b'unknown')
    elif damage=='wrong_family':
        p=selected/'observation-schedule.json';d=json.loads(p.read_bytes());d['family_path']=str(tmp_path/'other');p.write_text(json.dumps(d))
    elif damage=='unowned_link':
        folder=root/'timers.target.wants';folder.mkdir(mode=0o700);(folder/'household-observation-capture.timer').symlink_to(root/'household-observation-capture.timer')
    else:
        state=dict(LoadState='loaded',ActiveState='inactive',MainPID='0',DropInPaths='',FragmentPath=str(root/'household-observation-capture.service'))
        if damage=='active':state.update(ActiveState='active',MainPID='17')
        elif damage=='dropin':state['DropInPaths']='/foreign.conf'
        elif damage=='other_fragment':state['FragmentPath']='/foreign.service'
        monkeypatch.setattr(install,'_effective_state',lambda name:state)
    before=files(root)
    with pytest.raises(ValueError):handoff.prepare(family,**kw)
    assert not kw['output'].exists() and files(root)==before


@pytest.mark.parametrize('damage',['manifest','unit','extra_reference','schema','extra_change'])
def test_resealed_or_changed_transition_is_not_original_evidence(tmp_path,monkeypatch,damage):
    _,handoff,family,kw,root,selected=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kw);p=kw['output']/'handoff.json';d=json.loads(p.read_bytes())
    if damage=='manifest':(selected/'observation-schedule.json').write_bytes(b'changed')
    elif damage=='unit':(selected/'household-observation-capture.service').write_bytes(b'changed unit')
    elif damage=='extra_reference':d['observation_schedules']['other']=None
    elif damage=='schema':d['schema']='earthship-native-thermal-handoff/v2'
    else:d['changes']['unowned']=next(iter(d['changes'].values()))
    d.pop('handoff_sha256');d['handoff_sha256']=sha256(handoff.deploy._encode(d)).hexdigest();p.write_bytes(handoff.deploy._encode(d))
    before=files(root)
    with pytest.raises((ValueError,json.JSONDecodeError)):handoff.verify(kw['output'],guard=lambda:None)
    assert files(root)==before


def test_live_reload_is_refused_until_external_lifecycle_covers_observation_triggers(tmp_path,monkeypatch):
    _,handoff,family,kw,root,_=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kw);before=files(root)
    monkeypatch.setattr(install.deploy,'_systemctl',lambda *a:pytest.fail('activation touched manager'))
    with pytest.raises(ValueError,match='external lifecycle coordination'):
        install._reload_handoff(kw['output'],guard=lambda:None)
    assert files(root)==before


@pytest.mark.parametrize('lose_reservation',[False,True])
def test_v5_reload_keeps_external_reservation_checks_inside_full_undo_boundary(tmp_path,monkeypatch,lose_reservation):
    _,handoff,family,kw,root,selected=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kw);before=files(root);calls=[]
    class Reservation:
        def check(self):calls.append('check')
        def require_observation_transition(self,record):
            assert record['schema']=='earthship-native-thermal-handoff/v5'
            calls.append('proof')
            if lose_reservation and (root/'household-observation-delivery.path').exists():
                raise ValueError('observation reservation lost')
    monkeypatch.setattr(install.deploy,'_systemctl',lambda *args:calls.append(args))
    monkeypatch.setattr(install,'_verify_effective_family',lambda *a,**k:dict(status='native_effective_family_verified'))
    def observation(reference,path,base,*,guard):
        guard();assert path==family and base==root and reference['path']==str(selected/'observation-schedule.json')
        assert all((root/name).read_bytes()==(selected/name).read_bytes() for name in family_api.OBSERVATION_FILES.values())
        calls.append('effective-observations');return dict(status='observation_effective_schedule_verified')
    monkeypatch.setattr(install,'_verify_effective_observation_schedule',observation)
    if lose_reservation:
        with pytest.raises(ValueError,match='reservation lost'):
            install._reload_handoff(kw['output'],guard=lambda:None,_reservation=Reservation())
        assert files(root)==before and ('daemon-reload',) not in calls
    else:
        result=install._reload_handoff(kw['output'],guard=lambda:None,_reservation=Reservation())
        assert result['unit_manager_reloaded'] and 'effective-observations' in calls
    assert calls.count('proof')>2


@pytest.mark.parametrize('remove',[False,True])
def test_owned_upgrade_can_replace_or_explicitly_remove_four_schedule_files(tmp_path,monkeypatch,remove):
    _,handoff,family,kw,targets,old_family=upgrade_fixture(tmp_path,monkeypatch)
    root=next(iter(targets.values())).parents[1]
    monkeypatch.setattr(install,'_effective_state',lambda name:dict(LoadState='loaded',ActiveState='inactive',MainPID='0',DropInPaths='',FragmentPath=str(root/name)))
    old=schedule(tmp_path,monkeypatch,old_family,name='old-schedule')
    selected=None if remove else schedule(tmp_path,monkeypatch,family,name='new-schedule')
    for name in family_api.OBSERVATION_FILES.values():
        (root/name).write_bytes((old/name).read_bytes());(root/name).chmod(0o600)
    handoff.prepare(family,**kw,observation_schedule=selected,previous_observation_schedule=old)
    record=handoff.verify(kw['output'],guard=lambda:None)
    assert record['schema']=='earthship-native-thermal-handoff/v5' and 'previous_family' in record
    result=install._install_files(kw['output'],guard=lambda:None);assert result['file_count']==9
    for name in family_api.OBSERVATION_FILES.values():
        if remove:assert not (root/name).exists()
        else:assert (root/name).read_bytes()==(selected/name).read_bytes()


def test_interrupted_schedule_removal_restores_original_units_and_native_family(tmp_path,monkeypatch):
    _,handoff,family,kw,targets,old_family=upgrade_fixture(tmp_path,monkeypatch)
    root=next(iter(targets.values())).parents[1]
    monkeypatch.setattr(install,'_effective_state',lambda name:dict(LoadState='loaded',ActiveState='inactive',MainPID='0',DropInPaths='',FragmentPath=str(root/name)))
    old=schedule(tmp_path,monkeypatch,old_family,name='old-schedule')
    for name in family_api.OBSERVATION_FILES.values():
        (root/name).write_bytes((old/name).read_bytes());(root/name).chmod(0o600)
    handoff.prepare(family,**kw,previous_observation_schedule=old);before=files(root)
    def final():
        assert all(not (root/name).exists() for name in family_api.OBSERVATION_FILES.values())
        raise ValueError('final refusal after removals')
    with pytest.raises(ValueError,match='final refusal after removals'):
        install._install_files(kw['output'],guard=lambda:None,_dispatch_final_check=final)
    assert files(root)==before
