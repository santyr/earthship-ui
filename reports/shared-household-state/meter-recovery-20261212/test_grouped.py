from datetime import timedelta
from pathlib import Path
import pytest
from grouped import select, sources, schedule
from meter_packets import HOUR, GRACE
from originals import offer
from test_meter_packets import TARGET, example


def lookup(target):
    pair=example(target)
    return pair['hour'],pair['endpoint']


def test_combine_all_six_preserves_first_window_exclusion():
    hours,endpoints=sources(TARGET,TARGET+timedelta(seconds=1),TARGET+144*HOUR,lookup)
    assert set(hours)=={'6','12','24','48','72'}
    assert set(endpoints)==set(hours)|{'1'}


def test_stop_at_last_mature_target():
    def real_time(target):
        base=example(target)
        return tuple(dict(p,received_at=(target+GRACE).isoformat()) for p in base.values())
    start=TARGET+6*HOUR+GRACE
    assert set(sources(TARGET,TARGET,start,real_time)[0])=={'1','6'}
    assert set(sources(TARGET,TARGET,start-timedelta(seconds=1),real_time)[0])=={'1'}


@pytest.mark.parametrize('error',['missing_load','missing_endpoint','clock','future','immature'])
def test_defer_without_partial_report(error):
    def read(target):
        hour,endpoint=lookup(target)
        if error=='clock':
            endpoint['target_at']=TARGET.isoformat()
        if error=='future':
            hour['received_at']=(TARGET+170*HOUR).isoformat()
        return (None if error=='missing_load' else hour,None if error=='missing_endpoint' else endpoint)
    with pytest.raises(ValueError):
        sources(TARGET,TARGET,TARGET if error=='immature' else TARGET+144*HOUR,read)


@pytest.mark.parametrize('stage',['archived','active'])
def test_no_existing_candidate_overwrite(stage,monkeypatch):
    name='aa'+'b'*62+'.multiday-retention-v2.json'
    row=dict(name=name,retention_id='k')
    index=dict(origins={'k':{}} if stage=='active' else {},archive={'aa':'pin'})
    monkeypatch.setattr(schedule,'_read_archive_page',lambda *a:({}, {name:{}}))
    with pytest.raises(ValueError,match='archived|enrolled'):
        select(Path('/unused'),index,None,row,pytest.fail)


def test_take_earliest_qualified_pair_only():
    pairs={}
    hour,endpoint=lookup(TARGET)
    assessed=TARGET+90*HOUR
    def submit(at,source,hour):
        inputs=dict(hour_sources={'6':hour},endpoint_sources={'6':endpoint},assessed_at=at.isoformat())
        offer(pairs,source,TARGET-6*HOUR,dict(score=dict(inputs=inputs)),{TARGET},assessed)
    submit(assessed,'b',None)
    assert not pairs
    submit(assessed,'b',hour)
    submit(assessed,'a',hour)
    assert pairs[TARGET][0][1]=='a'
    with pytest.raises(ValueError):
        submit(TARGET,'c',hour)
