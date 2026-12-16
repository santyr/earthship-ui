from pathlib import Path
from hashlib import sha256
import pytest
import household_native_lifecycle as life
import household_native_family as family


@pytest.mark.parametrize('effective,elapsed,allowed', [
    (False,7,True),(False,8,True),(False,9,True),(False,10,False),(True,19,True),(True,20,False)])
def test_final_verification_has_its_own_nonrenewable_budget(tmp_path,monkeypatch,effective,elapsed,allowed):
    import household_native_install as install
    from household_native_training import directory
    root=directory(tmp_path/'reservation');old=directory(tmp_path/'old/family')
    request=dict(run=str(tmp_path/'new'),previous={'stage':str(tmp_path/'old/final')},
        sources={str(Path(life.__file__)):life.fingerprint(Path(life.__file__))},
        source_sha256=sha256(Path(life.__file__).read_bytes()).hexdigest())
    life.save(root/'request.json',request)
    clock=[100.0];monkeypatch.setattr(life.time,'monotonic',lambda:clock[0])
    def verify(path,*,guard):
        guard();clock[0]+=elapsed;guard()
        return {'checked':str(path)}
    monkeypatch.setattr(family,'verify',verify)
    monkeypatch.setattr(install,'_verify_effective_family',verify)
    output=root/'verification-budget.json'
    if allowed:
        life._verification_worker(root/'request.json',life._request_pin(request),old,output,effective=effective)
        assert life.read(output)['effective'] is effective
    else:
        with pytest.raises(TimeoutError,match='bounded family verification expired'):
            life._verification_worker(root/'request.json',life._request_pin(request),old,output,effective=effective)
        assert not output.exists()
