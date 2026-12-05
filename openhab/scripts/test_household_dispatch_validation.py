from pathlib import Path
import pytest
import household_dispatch_validation as api


def test_reuses_only_inside_scope_and_cold_verifies_before_completion(monkeypatch):
    calls=[];guards=[]
    def cold(stage,pin):calls.append((stage,pin));return {'schema':'original'}
    monkeypatch.setattr(api,'_cold',cold)
    stage=Path('/original');pin='a'*64
    with api.installation_dispatch_validation(lambda:guards.append(1)) as final:
        for _ in range(8):assert api.historical_stage_record(stage,pin)['schema']=='original'
        assert len(calls)==1
        final();assert len(calls)==2
    api.historical_stage_record(stage,pin);assert len(calls)==3 and guards


def test_changed_original_refuses_final_and_clears_failed_scope(monkeypatch):
    changed=[False];calls=[]
    def cold(stage,pin):
        calls.append(1)
        if changed[0]:raise ValueError('original source changed')
        return {'schema':'original'}
    monkeypatch.setattr(api,'_cold',cold)
    with pytest.raises(ValueError,match='source changed'):
        with api.installation_dispatch_validation(lambda:None) as final:
            api.historical_stage_record(Path('/original'),'a'*64);changed[0]=True;final()
    with pytest.raises(ValueError):api.historical_stage_record(Path('/original'),'a'*64)
    assert len(calls)==3


def test_distinct_pins_and_nested_scopes_do_not_share_admission(monkeypatch):
    calls=[]
    monkeypatch.setattr(api,'_cold',lambda *a:(calls.append(a) or {'schema':'original'}))
    path=Path('/original')
    with api.installation_dispatch_validation(lambda:None) as outer:
        api.historical_stage_record(path,'a'*64)
        with api.installation_dispatch_validation(lambda:None) as inner:
            api.historical_stage_record(path,'a'*64);inner()
        api.historical_stage_record(path,'b'*64);outer()
    assert len(calls)==6


def test_observation_readback_reuses_existing_scope_and_preserves_final_check(monkeypatch):
    calls=[]
    monkeypatch.setattr(api,'_cold',lambda *args:(calls.append(args) or {'schema':'original'}))
    path=Path('/original');pin='a'*64
    with api.installation_dispatch_validation(lambda:None) as final:
        api.historical_stage_record(path,pin)
        with api.readback_dispatch_validation(lambda:None):
            api.historical_stage_record(path,pin)
        assert len(calls)==1
        final()
    assert len(calls)==2


def test_standalone_observation_readback_cold_revalidates_before_return(monkeypatch):
    calls=[]
    def cold(*args):
        calls.append(args)
        if len(calls)>1:raise ValueError('original source changed')
        return {'schema':'original'}
    monkeypatch.setattr(api,'_cold',cold)
    with pytest.raises(ValueError,match='original source changed'):
        with api.readback_dispatch_validation(lambda:None):
            for _ in range(4):api.historical_stage_record(Path('/original'),'a'*64)
            assert len(calls)==1
    assert len(calls)==2


def test_source_preparation_and_installation_share_custody_only_with_the_same_guard(monkeypatch):
    from datetime import datetime, timedelta, timezone
    import household_native_history as history

    scans=[]
    cold_checks=[]
    changed=False
    now=datetime(2026,12,5,11,57,tzinfo=timezone.utc)
    def guard():
        pass
    def inventory(original, *, now, guard):
        guard()
        scans.append(now)
        return original
    def custody(original):
        def check():
            if changed:
                raise ValueError('original history dependency changed')
        return check
    def cold(stage,pin):
        cold_checks.append((stage,pin))
        return {'schema':'original'}
    monkeypatch.setattr(history,'revalidate',inventory)
    monkeypatch.setattr(history,'snapshot_guard',custody)
    monkeypatch.setattr(api,'_cold',cold)
    proof={'identity':'original'}
    path=Path('/original')
    pin='a'*64

    with api.installation_dispatch_validation(guard) as final:
        api.historical_stage_record(path,pin)
        _,check=api.historical_inventory(proof,proof_bytes=b'original',now=now,guard=guard)
        with api.installation_dispatch_validation(guard) as installation_final:
            assert installation_final is final
            api.historical_stage_record(path,pin)
            assert api.historical_inventory(proof,proof_bytes=b'original',
                now=now+timedelta(seconds=1),guard=guard,custody=True)[1] is check
            assert len(scans)==1
            assert len(cold_checks)==1
            with pytest.raises(ValueError,match='history proof changed'):
                api.historical_inventory(proof,proof_bytes=b'replaced',now=now,guard=guard)
            with pytest.raises(ValueError,match='proof clock changed'):
                api.historical_inventory(proof,proof_bytes=b'original',now=now+timedelta(days=1),guard=guard)
            installation_final()
            assert len(cold_checks)==2
            changed=True
            with pytest.raises(ValueError,match='dependency changed'):
                installation_final()
    api.historical_inventory(proof,proof_bytes=b'original',now=now,guard=guard)
    assert len(scans)==2
