"""Installation carries one complete history validation into continuous custody."""
from pathlib import Path
import pytest


def case(tmp_path,monkeypatch):
    import household_native_install as install
    import household_native_history as history
    from test_household_native_handoff import retirement_upgrade_fixture
    handoff,family,kwargs,proof,refs,binding,selected=retirement_upgrade_fixture(tmp_path,monkeypatch)
    handoff.prepare(family,**kwargs)
    record=handoff.verify(kwargs['output'],guard=lambda:None)
    targets=[Path(v['target']) for v in record['changes'].values()]
    before={p:p.read_bytes() if p.exists() else None for p in targets}
    return install,history,handoff,kwargs,binding,before


def test_install_does_not_repeat_the_just_completed_full_history_scan(tmp_path,monkeypatch):
    install,history,handoff,kwargs,binding,before=case(tmp_path,monkeypatch)
    normal=history.revalidate;calls=[]
    def count(*args,**kw):calls.append(1);return normal(*args,**kw)
    monkeypatch.setattr(history,'revalidate',count)
    assert install._install_files(kwargs['output'],guard=lambda:None)['file_count']==5
    assert len(calls)==1,'the verified handoff already performed the complete history scan'


@pytest.mark.parametrize('damage',['binding','directory_addition','proof_bytes','delete_binding'])
def test_install_keeps_verified_history_fixed_before_the_first_write(tmp_path,monkeypatch,damage):
    install,history,handoff,kwargs,binding,before=case(tmp_path,monkeypatch)
    verify=getattr(handoff,'verify_installation',None)
    assert callable(verify),'handoff verification must return its original history custody'
    def changed(output,*,guard):
        record,check=verify(output,guard=guard)
        if damage=='binding':binding.write_bytes(binding.read_bytes()+b' ')
        elif damage=='directory_addition':(binding.parent/'new-dependency.json').write_bytes(b'{}')
        elif damage=='proof_bytes':
            p=Path(record['history_proof']['path']);p.write_bytes(p.read_bytes()+b' ')
        else:binding.unlink()
        return record,check
    monkeypatch.setattr(handoff,'verify_installation',changed)
    with pytest.raises((ValueError,OSError)):
        install._install_files(kwargs['output'],guard=lambda:None)
    assert all((p.read_bytes() if p.exists() else None)==raw for p,raw in before.items())


def test_history_custody_keeps_original_proof_pin_when_returned_record_changes(tmp_path,monkeypatch):
    from hashlib import sha256
    install,history,handoff,kwargs,binding,before=case(tmp_path,monkeypatch)
    record,check=handoff.verify_installation(kwargs['output'],guard=lambda:None)
    proof=Path(record['history_proof']['path']);proof.write_bytes(proof.read_bytes()+b' ')
    record['history_proof']['sha256']=sha256(proof.read_bytes()).hexdigest()
    with pytest.raises(ValueError,match='history proof changed'):
        check()


@pytest.mark.parametrize("refuse_at", [1, 2])
def test_commit_guard_runs_after_verification_and_undoes_on_refusal(tmp_path, monkeypatch, refuse_at):
    install, history, handoff, kwargs, binding, before = case(tmp_path, monkeypatch)
    original = history.revalidate
    read_passes = []
    commit_attempts = []

    def verify(*args, **kwargs):
        result = original(*args, **kwargs)
        read_passes.append(result)
        return result

    def refuse_commit():
        commit_attempts.append(1)
        assert len(read_passes) == 1
        pristine = all((p.read_bytes() if p.exists() else None) == raw for p, raw in before.items())
        assert pristine == (len(commit_attempts) == 1)
        if len(commit_attempts) == refuse_at:
            raise ValueError("effective reservation changed at commit")

    monkeypatch.setattr(history, "revalidate", verify)
    with pytest.raises(ValueError, match="effective reservation changed at commit"):
        install._install_files(kwargs["output"], guard=lambda: None, _commit_guard=refuse_commit)

    assert len(commit_attempts) == refuse_at
    assert all((p.read_bytes() if p.exists() else None) == raw for p, raw in before.items())
