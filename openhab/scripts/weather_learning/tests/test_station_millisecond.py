"""A higher-resolution source clock can distinguish polls sharing one JDBC millisecond."""
from datetime import timedelta
import hashlib
import json
import pytest
from weather_learning.contracts import canonical
from weather_learning.station_wind import FIELD, ITEM, station_wind_hour
from weather_learning.station_wind_rest import _page_rows
from weather_learning.station_wind_projection import project, replay
from test_station_wind import row, START, NEXT_EPOCH, at

END = START + timedelta(hours=1)


def collision():
    first = json.loads(row(10, 0)[1])
    # The station received one observation, then polled it twice.
    second = dict(first, generatedAt=at(10.001006))
    return [dict(time=int((START.timestamp()+10.002)*1000),state=json.dumps(state))
            for state in (first,second)]


def page(data):
    return list(_page_rows(canonical(dict(name=ITEM,datapoints=len(data),data=data)), START, END))


def test_millisecond_collision_keeps_both_rows_and_original_support():
    data=collision()
    pair=page(data)
    assert len(pair)==2 and pair[0][0]==pair[1][0]==at(10.002)
    rows=[row(0,0),*pair,*(row(i,i) for i in range(120,3600,120))]
    p, result=project(rows,start=START,begun=END,clock=lambda:END)
    direct=station_wind_hour(rows,start=START,acquired_at=END)
    expected=hashlib.sha256()
    for stamp,raw in rows:
        expected.update(json.dumps([stamp,hashlib.sha256(raw.encode()).hexdigest()]).encode()+b'\n')
    assert result==replay(json.loads(canonical(p)))
    assert result['source_rows']==32 and result['receiver_samples']==30
    assert direct['source_rows_sha256']==result['source_rows_sha256']==expected.hexdigest()
    assert result['covered_seconds']==3600 and result['mean_m_s']==1
    assert len(p['samples'])==30 and len(p['polls'])==32
    short=station_wind_hour(pair,start=START,acquired_at=END)
    assert short['covered_seconds']==120 and short['receiver_samples']==1
    assert short['mean_m_s'] is None and short['withheld_reason']=='insufficient_coverage'


@pytest.mark.parametrize('bad', ['duplicate','reversed','future','status','epoch','speed','radio','receipt',
                                 'deadline','flat','missing','role','schema','other','jdbc','empty'])
def test_millisecond_collision_rejects_ambiguous_order_and_measurement(bad):
    data=collision()
    obj=json.loads(data[1]['state'])
    reading=obj['fields'][FIELD]
    if bad=='duplicate':obj=json.loads(data[0]['state'])
    elif bad=='reversed':obj['generatedAt']=at(9)
    elif bad=='future':obj['generatedAt']=at(11)
    elif bad=='status':reading['status']='stale'
    elif bad=='epoch':obj['streamEpoch']=NEXT_EPOCH
    elif bad=='speed':reading['value']=obj['flat'][FIELD]=0
    elif bad=='radio':reading['radioDecodedAt']=at(1)
    elif bad=='receipt':reading['receivedAt']=at(1)
    elif bad=='deadline':reading['validUntil']=at(110)
    elif bad=='flat':obj['flat'][FIELD]=0
    elif bad=='missing':obj['fields']={}
    elif bad=='role':reading['role']='another'
    elif bad=='schema':obj['schema']='other'
    elif bad=='other':obj['generatedAt']=at(10);obj['unrelated']='other'
    elif bad=='jdbc':data[1]['time']-=1
    elif bad=='empty':obj={}
    data[1]['state']=json.dumps(obj)
    with pytest.raises(ValueError):
        page(data)
    with pytest.raises(ValueError):
        station_wind_hour([(at((r['time']-int(START.timestamp()*1000))/1000),r['state']) for r in data],
                          start=START,acquired_at=END)
