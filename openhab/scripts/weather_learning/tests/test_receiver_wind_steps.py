from datetime import timedelta
import sqlite3
import pytest
from household import receiver_wind_steps as steps
from weather_learning.shadow import ShadowStore
from openhab_runtime_io import ReadBudget
from test_station_wind_projection import START, END, row
from weather_learning.station_wind_projection import project

NOW=END+timedelta(minutes=3)


@pytest.fixture
def service(tmp_path,monkeypatch):
    owner=ShadowStore(tmp_path/'archive')
    db=sqlite3.connect(':memory:')
    db.execute('create table shared_weather_targets(id, emission, row, target, kind)')
    db.execute('create index shared_weather_target_time on shared_weather_targets(target,id)')
    db.execute("insert into shared_weather_targets values('a','b','c',?,'wind')",(END.isoformat(),))
    captures=[]
    admissions=[]
    def capture(start,**kw):
        captures.append(start)
        return project([row(0,0)],start=start,begun=NOW,clock=lambda:NOW)
    monkeypatch.setattr(steps,'read_hour',capture)
    def run(**kwargs):
        args=dict(start=START,now=NOW,budget=ReadBudget(15,max_requests=12),
                  guard=lambda:None,clock=lambda:NOW,admit=lambda:admissions.append('commit'))
        return steps.step(owner,None,db,**(args|kwargs))
    try:
        yield run,owner,db,captures,admissions
    finally:
        db.close()


def test_phase_boundaries_and_retry(service):
    run,owner,db,calls,admissions=service
    result=run()
    assert result['status']=='captured' and result['withheld']=='insufficient_coverage'
    assert len(list((owner.root/'weather-outcomes').glob('*.json')))==1
    result=run()
    assert result['status']=='assessed' and result['scored']==0
    assert run()==dict(status='already_assessed',digest=result['digest'])
    db.execute("insert into shared_weather_targets values('d','e','f',?,'wind')",(END.isoformat(),))
    assert run()['digest']!=result['digest']
    assert len(calls)==1 and len(admissions)==3
    assert len(list((owner.root/'weather-outcomes').glob('*.json')))==3


def test_preserve_original_acquisition_on_refusal(service):
    run,owner,db,calls,admissions=service
    def refuse():
        raise TimeoutError('capacity')
    with pytest.raises(TimeoutError):
        run(admit=refuse)
    assert not list((owner.root/'weather-outcomes').glob('*.json'))
    assert run()['status']=='captured'
    with pytest.raises(TimeoutError):
        run(admit=refuse)
    assert run()['status']=='assessed' and len(calls)==2


def test_no_publication_from_future_or_beyond_acquisition_window(service):
    run,owner,db,calls,admissions=service
    with pytest.raises(ValueError):
        run(now=END)
    assert run(now=END+timedelta(days=8))['status']=='outside_acquisition_window'
    assert run(budget=ReadBudget(15,max_requests=5))['status']=='deferred'
    assert run(budget=ReadBudget(8,max_requests=12))['status']=='deferred'
    assert run(start=START-timedelta(hours=1))['status']=='no_registered_targets'
    assert not calls and not admissions


def test_corruption_fails_without_reacquisition(service):
    run,owner,db,calls,admissions=service
    run()
    path,=(owner.root/'weather-outcomes').glob('*.receiver.json')
    path.write_text(path.read_text().replace('station-wind-projection','untrusted'))
    with pytest.raises(ValueError):
        run()
    assert len(calls)==1 and len(admissions)==1


def test_explicit_admission_and_score_replay(service):
    import json
    from weather_learning.contracts import identity
    run,owner,db,calls,admissions=service
    with pytest.raises(ValueError,match='admission'):
        run(admit=None)
    assert not calls
    run()
    run()
    path,=(owner.root/'weather-outcomes').glob('*.receiver-score.json')
    record=json.loads(path.read_bytes())
    report=record['assessment']
    report['training_eligible']=True
    report['diagnostic_sha256']=identity({k:v for k,v in report.items() if k!='diagnostic_sha256'})
    record['digest']=identity({k:v for k,v in record.items() if k!='digest'})
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match='retained assessment'):
        run()
