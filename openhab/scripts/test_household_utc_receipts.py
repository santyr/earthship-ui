from datetime import datetime,timedelta,timezone
from unittest.mock import MagicMock
import json
import pytest
from household_cycle_sources import read_utc_thermal_receipt
from thermal_model.installed_shade_live_inputs import TelemetryTransport
from thermal_model.capture_readers import ReadBudget

@pytest.mark.parametrize('damage',[None,'duplicates','overflow','naive','wrong_fold','oversize','missing'])
def test_original_utc_receipt_and_strict_refusals(tmp_path,damage):
    at=datetime(2026,11,1,7,10,17,942102,tzinfo=timezone.utc);state='{}';rows=[(at,state)]
    if damage=='duplicates':rows*=2
    if damage=='overflow':rows*=33
    if damage=='naive':rows=[(at.replace(tzinfo=None),state)]
    if damage=='wrong_fold':rows=[(at+timedelta(hours=1),state)]
    if damage=='oversize':rows=[(at,'x'*16384)]
    if damage=='missing':rows=[]
    path=tmp_path/'db.json';path.write_text(json.dumps(dict(host='127.0.0.1',port=5432,dbname='openhab',user='weather_temperature_reader',password='fixture')));path.chmod(0o600)
    connection=MagicMock();cursor=connection.cursor.return_value.__enter__.return_value;cursor.fetchmany.return_value=rows
    factory=MagicMock(return_value=connection)
    transport=TelemetryTransport(base='http://127.0.0.1:8080/rest',token_reader=lambda:'unused',budget=ReadBudget(30),opener=lambda *a,**kw:(_ for _ in ()).throw(AssertionError('HTTP used')))
    kw=dict(since=at.replace(second=15,microsecond=0),until=at+timedelta(seconds=1),guard=lambda:None,connection_factory=factory)
    if damage:
        with pytest.raises(ValueError):read_utc_thermal_receipt(transport,{'native_db_config':str(path)},'Thermal_OriginalForecast_JSON',state,**kw)
    else:
        result=read_utc_thermal_receipt(transport,{'native_db_config':str(path)},'Thermal_OriginalForecast_JSON',state,**kw)
        assert result==dict(item='Thermal_OriginalForecast_JSON',time=1793517017942,state=state)
        sql,args=cursor.execute.call_args.args;assert '%s::timestamptz' in sql and 'LIMIT 33' in sql and 'item0665' in sql
        assert args==(kw['since'],kw['until'],'Thermal_OriginalForecast_JSON')
    connection.set_session.assert_called_once_with(readonly=True,isolation_level='REPEATABLE READ',autocommit=False)
    connection.rollback.assert_called_once();connection.close.assert_called_once()
    assert factory.call_args.kwargs['user']=='weather_temperature_reader'
    assert 'default_transaction_read_only=on' in factory.call_args.kwargs['options']


def test_operational_lazy_backend_routes_receipts_through_cycle_adapter(monkeypatch):
    from types import SimpleNamespace
    import household_cycle as cycle
    import household_cycle_sources as sources
    calls=[];transport=object();settings={'native_db_config':'fixed'}
    def read(actual,config,item,state,**kw):calls.append((actual,config,item,state));kw['guard']();return {'item':item,'state':state}
    monkeypatch.setattr(sources,'read_utc_thermal_receipt',read)
    backend=cycle.LazyForecastBackend(settings,guard=lambda:None)
    with pytest.raises(ValueError):backend.persisted('Thermal_Model_JSON','{}',since=datetime.now(timezone.utc))
    backend.parent=SimpleNamespace(transport=transport)
    assert backend.persisted('Thermal_Model_JSON','{}',since=datetime.now(timezone.utc))=={'item':'Thermal_Model_JSON','state':'{}'}
    assert calls==[(transport,settings,'Thermal_Model_JSON','{}')]
