"""Private handoff preparation reuses history within one checked transaction."""
from pathlib import Path
import pytest
from test_household_native_handoff import fixture


def instrument(tmp_path,monkeypatch,*,damage=False):
    import household_dispatch_validation as history
    m,args,previous,family,out,base=fixture(tmp_path,monkeypatch)
    original=m._assemble;cold=[];assemblies=[];changed=[False]
    def verify_original(stage,pin):
        if changed[0]:raise ValueError('historical source changed after private readback')
        cold.append((stage,pin));return {'schema':'original'}
    monkeypatch.setattr(history,'_cold',verify_original)
    def assemble(*args,**kwargs):
        result=original(*args,**kwargs)
        history.historical_stage_record(Path('/retained/history'),'a'*64)
        assemblies.append(1)
        if len(assemblies)==2:
            assert len(cold)==1,'private readback must reuse transaction-local historical verification'
            if damage:changed[0]=True
        return result
    monkeypatch.setattr(m,'_assemble',assemble)
    return m,previous,family,out,base,history,cold,assemblies


def test_preparation_reuses_history_then_checks_cold_before_return(tmp_path,monkeypatch):
    m,previous,family,out,base,history,cold,assemblies=instrument(tmp_path,monkeypatch)
    result=m.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=out,guard=lambda:None)
    assert result['status']=='native_handoff_staged' and len(assemblies)==2 and len(cold)==2
    assert not (base/'thermal-native-geometry-prepare.service').exists()
    history.historical_stage_record(Path('/retained/history'),'a'*64)
    assert len(cold)==3  # No verification lease survives preparation.


def test_preparation_refuses_history_changed_after_private_readback(tmp_path,monkeypatch):
    m,previous,family,out,base,history,cold,assemblies=instrument(tmp_path,monkeypatch,damage=True)
    with pytest.raises(ValueError,match='historical source changed after private readback'):
        m.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=out,guard=lambda:None)
    assert not (base/'thermal-native-geometry-prepare.service').exists()
    with pytest.raises(ValueError):history.historical_stage_record(Path('/retained/history'),'a'*64)


def test_preparation_checks_guard_during_final_cold_history_pass(tmp_path,monkeypatch):
    m,previous,family,out,base,history,cold,assemblies=instrument(tmp_path,monkeypatch)
    def guard():
        if len(assemblies)==2:raise TimeoutError('original preparation deadline')
    with pytest.raises(TimeoutError,match='original preparation deadline'):
        m.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=out,guard=guard)
    assert len(cold)==1 and not (base/'thermal-native-geometry-prepare.service').exists()
    history.historical_stage_record(Path('/retained/history'),'a'*64)
    assert len(cold)==2
