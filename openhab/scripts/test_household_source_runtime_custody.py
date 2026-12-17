"""Original byte gates remain mandatory; fresh metadata checks cannot revive."""
from hashlib import sha256
from pathlib import Path
import os
import pytest
from household.source_handoff_worker import _UnchangedSources


def synthetic_decoder_boundary(monkeypatch,worker):
    """Only for old fixtures already stubbing both original decoder validators.

    Their invented fixture.py manifest has no physical source tree. Genuine
    decoder/custody tests retain the real binding and original byte validators.
    """
    from types import SimpleNamespace
    monkeypatch.setattr(worker,'_source_runtime_binding',lambda *a,**kw:SimpleNamespace(verify=lambda:None))


def test_original_byte_validator_runs_before_any_point_reuse(tmp_path):
    path=tmp_path/'source.py';path.write_bytes(b'original');calls=[]
    expected=sha256(path.read_bytes()).digest()
    def validate():
        calls.append(1)
        if sha256(path.read_bytes()).digest()!=expected:raise ValueError('original byte gate')
    binding=_UnchangedSources([path],validate)
    for _ in range(100):binding.verify()
    assert calls==[1]
    path.write_bytes(b'changed!')
    with pytest.raises(ValueError,match='original byte gate'):_UnchangedSources([path],validate)
    with pytest.raises(ValueError,match='original byte gate'):binding.verify()


@pytest.mark.parametrize('damage',['preserved_mtime','replace','mode','hardlink','remove','symlink'])
def test_changed_source_cannot_reuse_or_revive_qualified_bytes(tmp_path,damage):
    path=tmp_path/'source.py';path.write_bytes(b'original');info=path.stat()
    binding=_UnchangedSources([path],lambda:None)
    if damage=='preserved_mtime':
        path.write_bytes(b'changed!');os.utime(path,ns=(info.st_atime_ns,info.st_mtime_ns))
    elif damage=='replace':
        other=tmp_path/'replacement';other.write_bytes(b'original');other.replace(path)
    elif damage=='mode':path.chmod(0o400)
    elif damage=='hardlink':os.link(path,tmp_path/'alias')
    elif damage=='remove':path.unlink()
    else:
        target=tmp_path/'target';path.rename(target);path.symlink_to(target)
    with pytest.raises((ValueError,OSError)) as failed:binding.verify()
    if path.is_symlink():path.unlink()
    if path.exists():path.chmod(0o600)
    path.write_bytes(b'original');os.utime(path,ns=(info.st_atime_ns,info.st_mtime_ns))
    with pytest.raises(type(failed.value)) as again:binding.verify()
    assert again.value is failed.value


def test_original_validator_cannot_modify_an_earlier_bound_source(tmp_path):
    first=tmp_path/'first';second=tmp_path/'second'
    first.write_bytes(b'first');second.write_bytes(b'second')
    def mutate():first.write_bytes(b'other')
    with pytest.raises(ValueError,match='source files changed'):_UnchangedSources([first,second],mutate)


def test_original_gate_refusal_is_not_replaced_by_stat_success(tmp_path):
    path=tmp_path/'source';path.write_bytes(b'original')
    def reject():raise ValueError('original deployment/model/runtime refusal')
    with pytest.raises(ValueError,match='original deployment/model/runtime refusal'):_UnchangedSources([path],reject)
