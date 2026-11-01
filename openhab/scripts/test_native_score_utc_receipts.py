"""Original receipt reverification belongs to the operational score adapter."""
from datetime import datetime,timedelta,timezone
from copy import deepcopy
from pathlib import Path
import pytest
import household_native_score_queries as queries


@pytest.mark.parametrize('item',['Thermal_OriginalForecast_JSON','Thermal_Model_JSON'])
def test_score_reader_preserves_exact_first_fold_receipt_and_bounded_window(monkeypatch,item):
    at=datetime(2026,11,1,7,40,17,888000,tzinfo=timezone.utc)
    receipt=dict(item=item,time=int(at.timestamp()*1000),state='{}');calls=[];checks=[]
    reader=queries.EndpointWindowScoreReader.__new__(queries.EndpointWindowScoreReader)
    reader.transport=object();reader.settings={'native_db_config':'private-config'}
    reader._acquisition_check=lambda:checks.append(True)
    def utc(transport,settings,actual,state,**kw):
        assert transport is reader.transport and settings is reader.settings
        assert actual==item and state==receipt['state']
        assert kw['since']==at-timedelta(seconds=1) and kw['until']==at+timedelta(seconds=1)
        kw['guard']();calls.append(True);return deepcopy(receipt)
    monkeypatch.setattr(queries,'_utc_receipt_reader',lambda:utc)
    assert reader.publication(receipt)==receipt and len(calls)==1 and len(checks)>=3


def test_same_state_at_different_original_instant_is_not_a_verified_receipt(monkeypatch):
    r=queries.EndpointWindowScoreReader.__new__(queries.EndpointWindowScoreReader)
    r.transport=object();r.settings={};r._acquisition_check=lambda:None
    receipt=dict(item='Thermal_Model_JSON',time=1793518820896,state='{}')
    monkeypatch.setattr(queries,'_utc_receipt_reader',lambda:lambda *a,**kw:{**receipt,'time':receipt['time']+1})
    with pytest.raises(ValueError,match='receipt differs'):r.publication(receipt)


def test_receipt_loader_uses_verified_sibling_source_not_an_archived_import(monkeypatch):
    import household_cycle_sources
    monkeypatch.setattr(household_cycle_sources,'read_utc_thermal_receipt',lambda *a,**k:pytest.fail('unverified imported adapter'))
    actual=queries._utc_receipt_reader()
    assert callable(actual) and actual is not household_cycle_sources.read_utc_thermal_receipt


def test_changed_sibling_source_is_refused_before_execution(tmp_path,monkeypatch):
    source=tmp_path/'household_native_score_queries.py';source.write_text('# disposable source path\n')
    helper=tmp_path/'household_cycle_sources.py';helper.write_text("raise RuntimeError('unverified adapter executed')\n")
    helper.chmod(0o644)
    monkeypatch.setattr(queries,'__file__',str(source))
    with pytest.raises(ValueError,match='adapter source differs'):queries._utc_receipt_reader()
