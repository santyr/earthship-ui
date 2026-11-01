"""Receipt inventory retains identities, not the full historical payload set."""
from datetime import datetime,timezone
from pathlib import Path
import weakref
import pytest
import household_calibrated_score as scorer
import component_household_confirmation as confirmation

class Receipt(dict):
    pass

def test_inventory_releases_full_receipts_and_preserves_order_identity(tmp_path,monkeypatch):
    now=datetime(2026,11,1,tzinfo=timezone.utc);alive=[]
    def originals(*args,**kwargs):
        for i in range(24):
            # The generator and caller may each hold a current receipt, never
            # a growing history of payload objects.
            assert sum(r() is not None for r in alive)<=2
            value=Receipt(schema='earthship-household-calibrated-energy-receipt/v2',inputs={},output=dict(issued_at=now.isoformat(),calibration_model_sha256='a'*64),payload='x'*100000)
            alive.append(weakref.ref(value));yield now,Path(str(i)),value
    monkeypatch.setattr(confirmation,'iter_confirmed_inventory',originals)
    result=scorer._inventory(tmp_path,now=now,guard=lambda:None)
    assert len(result)==24 and all(set(row[2])=={'schema','sample_key','document_sha256'} for row in result)
    assert sum(r() is not None for r in alive)==0
    assert [str(r[1]) for r in result]==sorted(map(str,range(24)))

def test_inventory_reopen_refuses_changed_original(monkeypatch):
    value={'original':1};pin=scorer.identity(value)
    monkeypatch.setattr(scorer,'_forecast',lambda _:value)
    row=(None,Path('original'),{'document_sha256':pin})
    assert scorer._inventory_forecast(row)==value
    value['original']=2
    with pytest.raises(ValueError,match='inventoried original'):scorer._inventory_forecast(row)
