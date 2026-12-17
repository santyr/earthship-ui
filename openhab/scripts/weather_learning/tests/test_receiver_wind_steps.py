from datetime import timedelta
import sqlite3
import pytest
from household import receiver_wind_steps as steps
from household.receiver_wind_store import ReceiverStore
from weather_learning.contracts import canonical, identity


def count(owner):
    archive=ReceiverStore(owner,START)
    if not archive.path.exists():
        return 0
    with archive.connect() as db:
        return db.execute('SELECT COUNT(*) FROM evidence').fetchone()[0]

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
    assert count(owner)==1
    result=run()
    assert result['status']=='assessed' and result['scored']==0
    assert run()==dict(status='already_assessed',digest=result['digest'])
    db.execute("insert into shared_weather_targets values('d','e','f',?,'wind')",(END.isoformat(),))
    assert run()['digest']!=result['digest']
    assert len(calls)==1 and len(admissions)==6
    assert count(owner)==3 and not list((owner.root/'weather-outcomes').glob('*.json'))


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
    assert run(budget=ReadBudget(15,max_requests=5)) == dict(status='deferred', reason='wind_http_reserve')
    assert run(budget=ReadBudget(8,max_requests=12)) == dict(status='deferred', reason='wind_deadline')
    assert run(start=START-timedelta(hours=1))['status']=='no_registered_targets'
    assert not calls and not admissions


def test_corruption_fails_without_reacquisition(service):
    run,owner,db,calls,admissions=service
    run()
    with ReceiverStore(owner,START).connect(write=True) as db:
        db.execute("UPDATE evidence SET checksum='changed'")
    with pytest.raises(ValueError):
        run()
    assert len(calls)==1 and len(admissions)==2


def test_explicit_admission_and_score_replay(service):
    import json
    from weather_learning.contracts import identity
    run,owner,db,calls,admissions=service
    with pytest.raises(ValueError,match='admission'):
        run(admit=None)
    assert not calls
    run()
    run()
    with ReceiverStore(owner,START).connect() as db:
        record=json.loads(db.execute("SELECT body FROM evidence WHERE kind='assessment'").fetchone()[0])
    report=record['assessment']
    report['training_eligible']=True
    report['diagnostic_sha256']=identity({k:v for k,v in report.items() if k!='diagnostic_sha256'})
    record['digest']=identity({k:v for k,v in record.items() if k!='digest'})
    with ReceiverStore(owner,START).connect(write=True) as db:
        db.execute("UPDATE evidence SET body=?,checksum=? WHERE kind='assessment'",(canonical(record),identity(record)))
    with pytest.raises(ValueError, match='retained assessment'):
        run()


def test_sqlite_rollback_reopen_and_immutable_retry(service):
    run,owner,db,calls,admissions=service
    archive=ReceiverStore(owner,START)
    pin='b'*64
    def admit():
        if admissions:
            raise TimeoutError('lost headroom')
        admissions.append(True)
    with pytest.raises(TimeoutError):
        archive.commit('projection',pin,{'a':1},admit=admit)
    assert count(owner)==0 and archive.read('projection',pin) is None
    for _ in range(2):
        ReceiverStore(owner,START).commit('projection',pin,{'a':1},admit=lambda:None)
    assert count(owner)==1
    with pytest.raises(ValueError,match='immutable'):
        archive.commit('projection',pin,{'a':2},admit=lambda:None)
    assert archive.read('projection',pin)=={'a':1}


def test_database_bounds_do_not_affect_production_or_existing_rows(service,monkeypatch):
    from household import receiver_wind_store as storage
    run,owner,db,calls,admissions=service
    monkeypatch.setattr(storage,'LIMIT',32768)
    archive=ReceiverStore(owner,START)
    archive.commit('assessment','a'*64,{'a':1},admit=lambda:None)
    with pytest.raises(sqlite3.OperationalError, match='full'):
        archive.commit('projection','b'*64,{'a':'a'*65536},admit=lambda:None)
    assert count(owner)==1 and archive.read('assessment','a'*64)=={'a':1}
    assert archive.path.stat().st_size<=32768
    assert not (owner.root/'production-scores.sqlite3').exists()
    assert not list((owner.root/'weather-outcomes').iterdir())


def test_month_follows_target_not_replay_clock_and_never_evicts(service,monkeypatch):
    from household import receiver_wind_store as storage
    run,owner,db,calls,admissions=service
    december=START.replace(month=12,day=31,hour=23)
    jan=december+timedelta(hours=1)
    a,b=ReceiverStore(owner,december),ReceiverStore(owner,jan)
    a.commit('assessment','f'*64,{'value':1},admit=lambda:None)
    b.commit('assessment','f'*64,{'value':2},admit=lambda:None)
    assert a.path!=b.path and a.capacity()['partitions']==2
    assert a.capacity()['month']=='202612' and b.capacity()['month']=='202701'
    assert a.capacity()['total_bytes']==a.path.stat().st_size+b.path.stat().st_size
    monkeypatch.setattr(storage,'TOTAL',a.capacity()['total_bytes']+1024)
    assert b.capacity()['warning']
    with pytest.raises(ValueError,match='capacity'):
        b.commit('projection','a'*64,{'value':'a'*65536},admit=lambda:None)
    assert b.read('projection','a'*64) is None
    assert a.read('assessment','f'*64)=={'value':1}
    assert b.read('assessment','f'*64)=={'value':2}
    with pytest.raises(ValueError,match='capacity'):
        ReceiverStore(owner,START).commit('assessment','a'*64,{},admit=lambda:None)
