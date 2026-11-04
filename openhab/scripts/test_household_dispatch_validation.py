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
