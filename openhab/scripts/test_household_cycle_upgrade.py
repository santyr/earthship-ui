"""Owned observer upgrades preserve originals and never restart services."""
from pathlib import Path
import signal
import subprocess
import sys

import pytest
from test_household_cycle_deploy import api,active_fixture as fixture


def upgrade_fixture(tmp_path,monkeypatch):
    args,_=fixture(tmp_path);old=args['stage'];new=tmp_path/'new-stage'
    api().stage_deployment(**args);api().stage_deployment(**{**args,'stage':new})
    folder=args['service_file'].parent/(args['service_file'].name+'.d');folder.mkdir(mode=0o700)
    target=folder/'zzzz-household-cycle.conf';target.write_bytes((old/'service.conf').read_bytes());target.chmod(0o600)
    calls=[]
    def state(service):
        command=next(line[10:] for line in target.read_text().splitlines() if line.startswith('ExecStart=') and len(line)>10)
        return dict(ActiveState='inactive',MainPID='0',ExecStart=command,**api().EFFECTIVE_LIMITS)
    monkeypatch.setattr(api(),'_service_state',state)
    monkeypatch.setattr(api(),'_qualify',lambda stage:calls.append('qualified'))
    monkeypatch.setattr(api(),'_systemctl',lambda *args:calls.append(args))
    return args,old,new,target,calls


def test_owned_stage_upgrade_only_reloads_and_preserves_base_service(tmp_path,monkeypatch):
    args,old,new,target,calls=upgrade_fixture(tmp_path,monkeypatch);base=args['service_file'].read_bytes()
    result=api().upgrade_stage(new,previous_stage=old)
    assert result['status']=='deployment_upgraded' and result['service_restarted'] is False
    assert target.read_bytes()==(new/'service.conf').read_bytes()
    assert args['service_file'].read_bytes()==base
    assert calls==['qualified',('daemon-reload',)]


@pytest.mark.parametrize('damage',['override','old_source','active','cache'])
def test_upgrade_refuses_unowned_drift_active_worker_or_different_cache(damage,tmp_path,monkeypatch):
    args,old,new,target,calls=upgrade_fixture(tmp_path,monkeypatch)
    if damage=='override':target.write_bytes(b'[Service]\nExecStart=/unknown\n')
    elif damage=='old_source':(old/'sources/openhab/scripts/household_cycle.py').write_bytes(b'drift')
    elif damage=='active':
        state=api()._service_state
        monkeypatch.setattr(api(),'_service_state',lambda service:{**state(service),'ActiveState':'activating','MainPID':'123'})
    else:
        import json
        p=new/'cycle.json';v=json.loads(p.read_bytes());v['observation_cache']=str(tmp_path/'other-cache');p.write_bytes(api()._encode(v))
        p=new/'deployment.json';v=json.loads(p.read_bytes())
        from hashlib import sha256
        v['cycle_sha256']=sha256((new/'cycle.json').read_bytes()).hexdigest();p.write_bytes(api()._encode(v))
    before=target.read_bytes()
    with pytest.raises(ValueError):api().upgrade_stage(new,previous_stage=old)
    assert target.read_bytes()==before and calls==[]


@pytest.mark.parametrize('damage',['refused','override','active'])
def test_qualification_failure_or_concurrent_change_prevents_upgrade(damage,tmp_path,monkeypatch):
    args,old,new,target,calls=upgrade_fixture(tmp_path,monkeypatch);original=target.read_bytes()
    def qualify(stage):
        if damage=='refused':raise ValueError('qualification refused')
        if damage=='override':target.write_bytes(b'concurrent edit')
        else:
            state=api()._service_state
            monkeypatch.setattr(api(),'_service_state',lambda service:{**state(service),'ActiveState':'activating','MainPID':'123'})
    monkeypatch.setattr(api(),'_qualify',qualify)
    with pytest.raises(ValueError):api().upgrade_stage(new,previous_stage=old)
    assert target.read_bytes()==(b'concurrent edit' if damage=='override' else original)
    assert calls==[]


@pytest.mark.parametrize('concurrent',[False,True])
def test_failed_reload_restores_only_exact_owned_replacement(concurrent,tmp_path,monkeypatch):
    args,old,new,target,calls=upgrade_fixture(tmp_path,monkeypatch);original=target.read_bytes()
    def reload(*args):
        calls.append(args)
        if len(calls)==2:
            if concurrent:target.write_bytes(b'concurrent edit')
            raise ValueError('reload failed')
    monkeypatch.setattr(api(),'_systemctl',reload)
    with pytest.raises(ValueError):api().upgrade_stage(new,previous_stage=old)
    assert target.read_bytes()==(b'concurrent edit' if concurrent else original)
    assert len(calls)==(2 if concurrent else 3)


@pytest.mark.parametrize('replacement',[b'new override',b'previous override'])
def test_atomic_replacement_never_destroys_edit_after_last_byte_check(replacement,tmp_path,monkeypatch):
    folder=tmp_path/'dropin';folder.mkdir(mode=0o700)
    target=folder/'zzzz-household-cycle.conf';target.write_bytes(b'expected override');target.chmod(0o600)
    original=api()._bytes;changed=False
    def read(path,**kw):
        nonlocal changed
        result=original(path,**kw)
        if Path(path)==target and not changed:
            changed=True;target.write_bytes(b'concurrent override')
        return result
    from pathlib import Path
    monkeypatch.setattr(api(),'_bytes',read)
    with pytest.raises(ValueError):api()._replace_owned(target,b'expected override',replacement)
    assert target.read_bytes()==b'concurrent override'


def test_atomic_replacement_pins_original_parent_and_preserves_substituted_parent(tmp_path,monkeypatch):
    folder=tmp_path/'dropin';folder.mkdir(mode=0o700)
    target=folder/'zzzz-household-cycle.conf';target.write_bytes(b'expected override');target.chmod(0o600)
    displaced=tmp_path/'displaced';original=api()._bytes;changed=False
    def read(path,**kw):
        nonlocal changed
        result=original(path,**kw)
        if Path(path)==target and not changed:
            changed=True;folder.rename(displaced);folder.mkdir(mode=0o700)
            target.write_bytes(b'new parent override');target.chmod(0o600)
        return result
    from pathlib import Path
    monkeypatch.setattr(api(),'_bytes',read)
    with pytest.raises(ValueError):api()._replace_owned(target,b'expected override',b'new override')
    assert target.read_bytes()==b'new parent override'
    assert (displaced/target.name).read_bytes()==b'expected override'


@pytest.mark.parametrize('executable,extra,valid',[
    ('/usr/bin/python3','',True),
    ('/usr/bin/false','',False),
    ('/usr/bin/python3',' ; { path=/usr/bin/false ; argv[]=/usr/bin/false ; }',False),
])
def test_structured_effective_entry_binds_executable_and_exactly_one_command(executable,extra,valid):
    command='/usr/bin/python3 /private/household_cycle.py --config /private/cycle.json --forecast-config /private/forecast.json --code-revision '+'a'*40
    raw=('[Service]\nExecStart=\nExecStart='+command+'\n').encode()
    effective='{ path='+executable+' ; argv[]='+command+' ; ignore_errors=no ; start_time=[n/a] ; }'+extra
    assert api()._entry_matches({'ExecStart':effective},raw) is valid


@pytest.mark.parametrize('boundary', ['before-exchange', 'after-exchange'])
def test_sigkill_leaves_a_complete_named_override(tmp_path, boundary):
    root = tmp_path / 'dropin'
    root.mkdir(mode=0o700)
    target = root / 'zzzz-household-cycle.conf'
    original = b'old complete unit'
    candidate = b'new complete unit'
    target.write_bytes(original)
    target.chmod(0o600)
    child = """
from pathlib import Path
import os
import signal
import sys
import household_cycle_deploy as deploy
exchange = deploy._exchange_overrides
def kill_at_boundary(fd, source, target):
    if sys.argv[2] == 'after-exchange':
        exchange(fd, source, target)
    os.kill(os.getpid(), signal.SIGKILL)
deploy._exchange_overrides = kill_at_boundary
deploy._replace_owned(Path(sys.argv[1]), b'old complete unit', b'new complete unit')
"""
    result = subprocess.run([sys.executable, '-B', '-c', child, str(target), boundary],
                            cwd=Path(__file__).resolve().parent, check=False, timeout=10)
    assert result.returncode == -signal.SIGKILL
    named, retained = (original, candidate) if boundary == 'before-exchange' else (candidate, original)
    assert target.read_bytes() == named
    extra, = root.glob('.household-upgrade-*')
    assert extra.read_bytes() == retained
    assert (target.stat().st_mode & 0o777) == (extra.stat().st_mode & 0o777) == 0o600


@pytest.mark.parametrize('edit_at', ['before', 'after'])
def test_exchange_preserves_edit_at_atomic_boundary(tmp_path, monkeypatch, edit_at):
    root = tmp_path / 'dropin'
    root.mkdir(mode=0o700)
    target = root / 'zzzz-household-cycle.conf'
    original = b'old complete unit'
    candidate = b'new complete unit'
    foreign = b'concurrent unrelated edit'
    target.write_bytes(original)
    target.chmod(0o600)
    exchange = api()._exchange_overrides
    called = []

    def racing_exchange(fd, source, destination):
        called.append(None)
        if len(called) == 1 and edit_at == 'before':
            target.write_bytes(foreign)
        exchange(fd, source, destination)
        if len(called) == 1 and edit_at == 'after':
            target.write_bytes(foreign)

    monkeypatch.setattr(api(), '_exchange_overrides', racing_exchange)
    with pytest.raises(ValueError, match='changed during exchange'):
        api()._replace_owned(target, original, candidate)
    assert target.read_bytes() == foreign
    retained = list(root.glob('.household-upgrade-*'))
    if edit_at == 'before':
        assert retained == []
    else:
        assert len(retained) == 1 and retained[0].read_bytes() == original
