"""Inert schedule packaging for existing-owner capture and claimed delivery."""
from hashlib import sha256
from pathlib import Path
import json,shlex,subprocess
import pytest
import household_native_family as family
from household.codec import canonical


def fixture(tmp_path,monkeypatch):
    tmp_path.chmod(0o700);root=tmp_path/'family';root.mkdir(mode=0o700)
    (root/'family.json').write_bytes(b'original family');(root/'family.json').chmod(0o600)
    stage=tmp_path/'stage';scripts=stage/'sources/openhab/scripts';scripts.mkdir(parents=True)
    (scripts/'component_household_worker.py').write_bytes(b'--shared-observations --shared-observation-capture --shared-dispatch-observations')
    common=dict(schema='earthship-native-common-capture-config/v1',
        **{k:str(tmp_path/k) for k in ('profile_path','weather_config','conditioning_selection','state','view','observation_path','shared_state_store','source_handoff_store')},
        profile_sha256='a'*64,maximum_store_bytes=4*1024**3,extended_pv=True)
    config=tmp_path/'common.json';config.write_bytes(canonical(common));config.chmod(0o600)
    selected=dict(stage=str(stage),deployment_sha256='b'*64,shared_state_store=common['shared_state_store'],
        common_capture=dict(path=str(config),sha256=sha256(config.read_bytes()).hexdigest()),
        interpreter=dict(path='/retained/python',sha256='c'*64))
    monkeypatch.setattr(family,'verify',lambda *a,**k:dict(selected))
    monkeypatch.setattr(family,'_stage_record',lambda *a,**k:dict(code_revision='d'*40))
    return root,tmp_path/'schedule',selected,common,config


def test_capture_is_admitted_and_delivery_claims_before_admission(tmp_path,monkeypatch):
    root,out,selected,common,_=fixture(tmp_path,monkeypatch)
    metadata=family.prepare_observation_schedule(root,out,guard=lambda:None,
        baseline_advice=True,openhab_projection=True,history_store=tmp_path/'history')
    assert metadata['install_authorized'] is False and metadata['live_units_changed'] is False
    commands={}
    for role in ('capture','delivery'):
        raw=(out/f'household-observation-{role}.service').read_text()
        commands[role]=shlex.split(next(row[10:] for row in raw.splitlines() if row.startswith('ExecStart=')))
        assert 'Restart=no' in raw and 'MemorySwapMax=0' in raw and 'TimeoutStartSec=105' in raw and 'CPUQuota=20%' in raw
        args=commands[role]
        for flag,key in [('--profile','profile_path'),('--state','state'),('--view','view'),('--observation','observation_path'),('--shared-state-store','shared_state_store')]:
            assert args[args.index(flag)+1]==common[key]
        assert args[args.index('--shared-state-max-bytes')+1]==str(common['maximum_store_bytes'])
        assert args[args.index('--shared-state-revision')+1]=='d'*40
        assert '--shared-baseline-advice' in args and '--shared-openhab-projection' in args
        assert '--shared-common-prepare' not in args and '--shared-independent-capture' not in args
    capture=commands['capture'];delivery=commands['delivery']
    assert capture[0]=='/usr/bin/python3' and capture[1].endswith('/household_job_run.py')
    assert capture[capture.index('--')+1]=='/retained/python' and '--shared-observation-capture' in capture
    assert capture[capture.index('--seconds')+1]=='90'
    assert delivery[0]=='/retained/python' and delivery[1].endswith('/component_household_worker.py')
    assert '--shared-dispatch-observations' in delivery and '--production' not in delivery
    assert '--shared-observation-capture' not in delivery
    path=(out/'household-observation-delivery.path').read_text()
    assert 'PathExists='+common['shared_state_store']+'/observation-capture-ready.json' in path
    assert 'OnCalendar=*-*-* *:*:00,30 UTC' in (out/'household-observation-capture.timer').read_text()
    assert (root/'family.json').read_bytes()==b'original family'


@pytest.mark.parametrize('option',['baseline_advice','openhab_projection'])
@pytest.mark.parametrize('value',[1,None,'true'])
def test_nonboolean_options_refuse_before_creating_output(tmp_path,monkeypatch,option,value):
    root,out,*_=fixture(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match='explicit observation presentation'):
        family.prepare_observation_schedule(root,out,guard=lambda:None,**{option:value})
    assert not out.exists()


@pytest.mark.parametrize('change',['no_common','other_store','old_worker','changed_config'])
def test_unpaired_or_old_family_refuses_before_output(tmp_path,monkeypatch,change):
    root,out,selected,common,config=fixture(tmp_path,monkeypatch)
    if change=='no_common':selected.pop('common_capture')
    elif change=='other_store':selected['shared_state_store']=str(tmp_path/'other')
    elif change=='old_worker':(Path(selected['stage'])/'sources/openhab/scripts/component_household_worker.py').write_bytes(b'old worker')
    else:config.write_bytes(b'changed')
    with pytest.raises(ValueError):family.prepare_observation_schedule(root,out,guard=lambda:None)
    assert not out.exists()


@pytest.mark.parametrize('change',['unit','resealed_unit','extra_file','authority','options','family','common'])
def test_readback_reconstructs_originals_instead_of_trusting_manifest(tmp_path,monkeypatch,change):
    root,out,_,_,config=fixture(tmp_path,monkeypatch)
    family.prepare_observation_schedule(root,out,guard=lambda:None)
    manifest=out/'observation-schedule.json';data=json.loads(manifest.read_bytes())
    unit=out/'household-observation-delivery.service'
    if change in ('unit','resealed_unit'):
        unit.write_bytes(unit.read_bytes().replace(b'--shared-dispatch-observations',b'--shared-common-prepare'))
        if change=='resealed_unit':data['file_sha256'][unit.name]=sha256(unit.read_bytes()).hexdigest()
    elif change=='extra_file':(out/'unexpected.service').write_bytes(b'extra')
    elif change=='authority':data['install_authorized']=True
    elif change=='options':data['options']['other']=True
    elif change=='family':(root/'family.json').write_bytes(b'new family')
    else:config.write_bytes(b'new common')
    manifest.write_bytes(canonical(data))
    with pytest.raises(ValueError):family.verify_observation_schedule(out,guard=lambda:None)


def test_final_guard_refusal_is_propagated_without_repairing_files(tmp_path,monkeypatch):
    root,out,*_=fixture(tmp_path,monkeypatch)
    family.prepare_observation_schedule(root,out,guard=lambda:None)
    before={p.name:p.read_bytes() for p in out.iterdir()};calls=[]
    def guard():
        calls.append(1)
        if len(calls)==2:raise TimeoutError('owner changed')
    with pytest.raises(TimeoutError,match='owner changed'):family.verify_observation_schedule(out,guard=guard)
    assert before=={p.name:p.read_bytes() for p in out.iterdir()}


def test_systemd_accepts_the_explicit_utc_half_minute_calendar():
    result=subprocess.run(['/usr/bin/systemd-analyze','calendar','--iterations=3','*-*-* *:*:00,30 UTC'],capture_output=True,text=True,check=True)
    assert ':30' in result.stdout and 'UTC' in result.stdout
