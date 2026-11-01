from datetime import timedelta
import pytest
from test_cycle_weather_custody import custody,selected,serving,NOW
from learning_fixtures import receipt as temperature_receipt,EPOCH
from household.state_publication import publish_household_state
from household.weather_originals import confirm_weather_publication
from household.shared_weather_queue import SharedWeatherQueue,monitor_shared_weather
from weather_learning.shadow import ShadowStore
from weather_learning.marginal_outcomes import temperature_observation


def setup(tmp_path,custody):
 state,evidence=custody;root=tmp_path/'shared'
 publish_household_state(state,store=root,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
 emission=confirm_weather_publication(state,store=root,now=state['published_at'],guard=lambda:None,maximum_store_bytes=16*1024**2)
 queue=SharedWeatherQueue(ShadowStore(tmp_path/'outcomes'),root);return queue,emission,state


def test_shared_queue_reuses_existing_database_and_deduplicates_confirmations(tmp_path,custody):
 queue,emission,state=setup(tmp_path,custody)
 assert queue.db.name=='production-scores.sqlite3'
 queue.register_shared(emission['emission_id'])
 other=confirm_weather_publication(state,store=queue.shared_store,now=(NOW+timedelta(seconds=4)).isoformat(),guard=lambda:None,maximum_store_bytes=16*1024**2)
 queue.register_shared(other['emission_id'])
 with queue.connect() as db:
  assert db.execute('SELECT COUNT(*) FROM shared_weather_targets').fetchone()[0]==len(emission['score_rows'])
  assert db.execute('PRAGMA max_page_count').fetchone()[0]*db.execute('PRAGMA page_size').fetchone()[0]<=256*1024**2


def test_shared_monitor_scores_original_once_within_allowance(tmp_path,custody):
 queue,emission,state=setup(tmp_path,custody);now=NOW.replace(minute=0)+timedelta(hours=1,minutes=3);calls=[]
 def read(work,assessed):
  calls.append(work)
  assert work['kind']=='temperature'
  at=__import__('datetime').datetime.fromisoformat(work['end'])
  return temperature_observation(temperature_receipt(at,celsius=12),target=at,acquired_at=now,sensor_epoch=EPOCH,observation_policy_sha256='c'*64)
 args=dict(now=now,observation_policy_sha256='c'*64,read_observation=read,limit=1,clock_now=lambda:now,guard=lambda:None)
 r=monitor_shared_weather(queue,**args)
 assert r['completed_scores']==r['new_scores']==r['observations_attempted']==1 and len(calls)==1
 r=monitor_shared_weather(queue,**args);assert r['completed_scores']==1 and r['new_scores']==0 and r['observations_attempted']==0


def test_zero_shared_allowance_never_reads_observations(tmp_path,custody):
 queue,_,_=setup(tmp_path,custody)
 r=monitor_shared_weather(queue,now=NOW+timedelta(days=1),observation_policy_sha256='c'*64,
     read_observation=lambda *a:pytest.fail('zero allowance acquired labels'),limit=0,clock_now=lambda:NOW+timedelta(days=1),guard=lambda:None)
 assert r['observations_attempted']==0 and r['pending']>0
