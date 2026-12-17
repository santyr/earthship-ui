from datetime import timedelta
import sqlite3
import pytest
from household import receiver_wind_evaluation as w
from test_station_wind_projection import make, END

REFS=[('key-1','receipt-1','row-1'),('key-2','receipt-2','row-2')]
NOW=(END+timedelta(minutes=3)).isoformat()


def test_read_only_inventory_bounds():
    with sqlite3.connect(':memory:') as db:
        db.execute('create table shared_weather_targets(id, emission, row, target, kind)')
        db.execute('create index shared_weather_target_time on shared_weather_targets(target,id)')
        db.executemany("insert into shared_weather_targets values(?,?,?,'hour','wind')",REFS)
        db.execute("insert into shared_weather_targets values('a','b','c','hour','temperature')")
        assert w.registered_wind(db,'hour')==REFS
        db.executemany("insert into shared_weather_targets values(?,1,2,'hour','wind')",[(i,) for i in range(48)])
        with pytest.raises(ValueError,match='inventory'):
            w.registered_wind(db,'hour')


def test_observation_reused_once_and_excluded_from_training(monkeypatch):
    projection,_=make()
    observed=[]
    def resolve(store,ref,observation):
        observed.append(observation)
        return dict(key=ref[0])
    monkeypatch.setattr(w,'_resolve',resolve)
    result=w.evaluate(None,REFS,projection,assessed_at=NOW,guard=lambda:None)
    assert len(observed)==2 and observed[0] is observed[1]
    assert not result['training_eligible'] and not result['measurement_cohort_compatible']
    assert not result['automatic_actuation'] and not result['probability_claim']
    assert len(result['scores'])==2


def test_no_synthetic_label_during_silence():
    p,_=make([])
    result=w.evaluate(None,REFS,p,assessed_at=NOW,guard=lambda:None)
    assert result['scores']==[] and result['observation']['withheld_reason']=='insufficient_coverage'


@pytest.mark.parametrize('refs',[[],REFS*2,[('key'+str(i),'e','r') for i in range(49)]])
def test_refuse_partial_or_duplicate_population(refs):
    with pytest.raises(ValueError,match='distinct'):
        w.evaluate(None,refs,make([])[0],assessed_at=NOW,guard=lambda:None)


def test_no_label_before_maturity():
    with pytest.raises(ValueError,match='mature'):
        w.evaluate(None,REFS,make([])[0],assessed_at=END.isoformat(),guard=lambda:None)


def test_refuse_cross_target_and_undeclared_rows(monkeypatch):
    receipt=dict(schema='earthship-confirmed-shared-weather-emission/v2',production_issue_id='p',
                 confirmed_at=NOW, score_rows=[dict(kind='wind',row_sha256='r')])
    monkeypatch.setattr(w,'read_shared_weather_emission',lambda *args:(receipt,None,{}))
    ref=(w.identity(dict(issue='p',row='r',policy=w.POLICY_ID)),'e','r')
    with pytest.raises(ValueError,match='predeclared'):
        w._resolve(None,ref,dict(target_start=END.isoformat()))
    receipt['score_rows']=[]
    with pytest.raises(ValueError,match='predeclared'):
        w._resolve(None,ref,dict(target_start=NOW))
