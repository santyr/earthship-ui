"""Observation policy identity includes temperature validity and sensor policy."""
from dataclasses import replace
import unittest
import pytest
from learning_fixtures import T,EPOCH
from weather_temperature_evidence import TemperaturePolicy
from weather_learning import monitor_worker

def test_evaluator_counts_wind_at_http_dispatch(tmp_path,monkeypatch,capsys):
    import json
    from contextlib import contextmanager
    from types import SimpleNamespace
    import hourly_temperature_runtime
    import household_capture
    import household_observation
    from datetime import timedelta
    from urllib import request
    from weather_learning import wind_history

    pin='c'*64
    policy=TemperaturePolicy(model='Fineoffset-WH65B',sensor_id=123,minimum_f=-50,maximum_f=130,validity_seconds=120)
    monkeypatch.setattr(monitor_worker,'_context',lambda args:(None,SimpleNamespace(root=tmp_path),None,policy,EPOCH))
    monkeypatch.setattr(hourly_temperature_runtime,'read_db_config',lambda path:{})
    monkeypatch.setattr(household_capture,'_connection',lambda *args:None)
    monkeypatch.setattr(household_observation,'_private_file',lambda *args:(b'{"version":1,"sensor_id":123}',None))
    events=[]
    requests=[]
    wind_reader={}
    read_original_wind=wind_history.read_wind_hour

    def open_wind_history(outgoing, *, timeout):
        requests.append((outgoing.get_method(),outgoing.full_url,timeout))
        raise ConnectionError('fixture transport unavailable')

    def production_callback(*args,read_wind,**kwargs):
        wind_reader['read']=read_wind
        return None

    monkeypatch.setattr(request,'build_opener',lambda *_:SimpleNamespace(open=open_wind_history))
    monkeypatch.setattr(wind_history,'read_wind_hour',
                        lambda **kwargs:read_original_wind(**kwargs,token_reader=lambda:'fixture-token'))
    monkeypatch.setattr(monitor_worker,'production_monitor_callback',production_callback)

    @contextmanager
    def selection(lock_path):
        assert lock_path==tmp_path/'monitor.lock'
        events.append('select')
        yield
        events.append('release')

    def monitor(*args,**kwargs):
        assert events==['select'] and kwargs['apply']
        count=kwargs['wind_http_attempts']
        start=T.replace(minute=0,second=0,microsecond=0)
        work={'start':start.isoformat()}
        with pytest.raises(ValueError,match='mature complete native wind hour'):
            wind_reader['read'](work,start+timedelta(minutes=30))
        assert count()==0 and not requests
        with pytest.raises(ConnectionError,match='fixture transport unavailable'):
            wind_reader['read'](work,start+timedelta(hours=1))
        assert count()==1 and len(requests)==1
        method,url,timeout=requests[0]
        assert method=='GET' and url.startswith('http://127.0.0.1:8080/rest/persistence/items/')
        assert timeout<=5
        events.append('monitor')
        return dict(temperature={'raw':None},solar={'pairs':[]},rain={'pairs':[]},pending=0,report_sha256=pin)

    monkeypatch.setattr(monitor_worker,'collector_lock',selection)
    monkeypatch.setattr(monitor_worker,'monitor_once',monitor)
    argv=['--archive','unused','--state','unused','--temperature-policy','unused',
          '--temperature-db-config','unused','--observation-cutover',T.isoformat(),
          '--code-revision','test','--apply']
    assert monitor_worker.main(argv)==0
    assert events==['select','monitor','release']
    assert json.loads(capsys.readouterr().out)['status']=='weather_performance_refreshed'

class MonitorPolicyTests(unittest.TestCase):
    def test_temperature_freshness_changes_observation_identity(self):
        self.assertTrue(hasattr(monitor_worker,'observation_policy_identity'))
        policy=TemperaturePolicy(model='Fineoffset-WH65B',sensor_id=123,minimum_f=-50,maximum_f=130,validity_seconds=120)
        def key(p=policy,**kw):
            return monitor_worker.observation_policy_identity(temperature_policy=p,
                policies=kw.get('policies',{'radiation':{'version':1},'rain':{'version':1}}),
                cutover=kw.get('cutover',T),sensor_epoch=kw.get('sensor_epoch',EPOCH))
        original=key()
        self.assertEqual(key(),original)
        self.assertNotEqual(key(replace(policy,validity_seconds=60)),original)
        self.assertNotEqual(key(replace(policy,sensor_id=124)),original)
        self.assertNotEqual(key(policies={'radiation':{'version':2}}),original)

    def test_database_reader_adapter_supplies_shared_remaining_deadline(self):
        from unittest.mock import Mock
        clock=Mock(return_value=100.)
        factory=Mock(return_value='fixture-connection')
        connect=monitor_worker.deadline_connection(factory,deadline=190.,clock=clock)
        self.assertEqual(connect(),'fixture-connection')
        remaining=factory.call_args.kwargs['remaining']
        self.assertEqual(remaining(),15.)
        clock.return_value=189.5
        with self.assertRaises(TimeoutError):connect()
        factory.assert_called_once()


def test_marginal_monitor_is_disabled_without_its_separate_index(tmp_path):
    from weather_learning.shadow import ShadowStore
    assert hasattr(monitor_worker,'marginal_monitor_callback'), 'Task7 optional marginal worker adapter missing'
    state=ShadowStore(tmp_path/'state');before=set(state.root.rglob('*'))
    callback=monitor_worker.marginal_monitor_callback(state,observation_policy_sha256='a'*64,sensor_epoch=EPOCH,
        read_temperature=lambda *a:None,read_wind=lambda *a:None,read_solar=lambda *a:None,clock=lambda:T)
    assert callback is None and set(state.root.rglob('*'))==before


def test_marginal_worker_scores_through_existing_native_temperature_reader(tmp_path):
    from test_marginal_queue import setup
    from learning_fixtures import receipt
    from datetime import timedelta
    assert hasattr(monitor_worker,'marginal_monitor_callback'), 'Task7 optional marginal worker adapter missing'
    state,_,_,_,at,_=setup(tmp_path);now=at+timedelta(hours=1,minutes=2);calls=[]
    def temperature(targets,assessed):calls.append((targets,assessed));return {t:receipt(t) for t in targets}
    def unexpected(*a):raise AssertionError('temperature target must not query another domain')
    callback=monitor_worker.marginal_monitor_callback(state,observation_policy_sha256='a'*64,sensor_epoch=EPOCH,
        read_temperature=temperature,read_wind=unexpected,read_solar=unexpected,clock=lambda:now)
    result=callback(now=now,limit=1,apply=True,guard=lambda:None)
    assert result['scored']==1 and len(calls)==1 and calls[0][0]==[at+timedelta(hours=1)]


def test_rain_worker_is_disabled_without_its_separate_optional_index(tmp_path):
    from types import SimpleNamespace
    from test_weather_rain_day import POLICY as native,bounds
    assert hasattr(monitor_worker,'rain_monitor_callback'),'optional rain worker callback missing'
    callback=monitor_worker.rain_monitor_callback(SimpleNamespace(root=tmp_path),observation_policy_sha256='a'*64,native_policy=native,cutover=bounds()[0],connect=lambda:None,clock=lambda:T)
    assert callback is None


def test_rain_worker_uses_original_readonly_native_acquisitions_without_fitting(tmp_path):
    from test_rain_queue import setup
    from test_weather_rain_day import POLICY as native
    from test_weather_rain_history import Connection
    from datetime import timedelta
    from unittest.mock import patch
    module,state,queue,issue,key,start,end=setup(tmp_path);now=end+timedelta(minutes=2);connections=[]
    def connect():
        c=Connection();connections.append(c);return c
    assert hasattr(monitor_worker,'rain_monitor_callback'),'optional rain worker callback missing'
    callback=monitor_worker.rain_monitor_callback(state,observation_policy_sha256='a'*64,native_policy=native,cutover=start,connect=connect,clock=lambda:now)
    with patch('weather_learning.rain_two_part.fit_two_part',side_effect=AssertionError('no scoring fit')):
        result=callback(now=now,limit=1,apply=True,guard=lambda:None)
    assert result['scored']==1 and result['observations_attempted']==1 and len(connections)==1
    assert connections[0].session==dict(readonly=True,autocommit=False,isolation_level='REPEATABLE READ')



def test_production_callback_stays_disabled_without_confirmed_outputs(tmp_path):
 from types import SimpleNamespace
 from weather_learning import monitor_worker
 callback=monitor_worker.production_monitor_callback(SimpleNamespace(root=tmp_path),observation_policy_sha256='c'*64,sensor_epoch=EPOCH,
  read_temperature=lambda *a:pytest.fail('disabled queried temperature'),read_wind=lambda *a:pytest.fail('disabled queried wind'),clock=lambda:T)
 assert callback is None and not list(tmp_path.iterdir())


from test_production_forecast import serving,NOW


def test_production_callback_uses_native_temperature_reader_and_original_acquisition_clock(serving,tmp_path):
 from datetime import timedelta
 from test_production_queue import setup
 from learning_fixtures import receipt
 state,_,emission=setup(serving,tmp_path);now=NOW.replace(minute=0)+timedelta(hours=1,minutes=3);calls=[]
 def read(targets,assessed):
  calls.append((targets,assessed));return {at:receipt(at) for at in targets}
 callback=monitor_worker.production_monitor_callback(state,observation_policy_sha256='c'*64,sensor_epoch=EPOCH,
  read_temperature=read,read_wind=lambda *a:pytest.fail('unready wind queried'),clock=lambda:now)
 value=callback(now=now,limit=1,apply=True,guard=lambda:None)
 assert value['scored']==value['observations_attempted']==1
 assert calls==[([NOW.replace(minute=0)+timedelta(hours=1)],now)]
