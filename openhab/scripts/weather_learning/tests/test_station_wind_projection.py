from datetime import timedelta
import json
import pytest
from openhab_runtime_io import ReadBudget
from weather_learning import station_wind_projection as w
from weather_learning.contracts import canonical, identity
from test_station_wind import row, START, NEXT_EPOCH

END = START + timedelta(hours=1)


def make(rows=None):
    if rows is None:
        rows = [row(i, i//20*20) for i in range(0,3600,2)]
    return w.project(iter(rows), start=START, begun=END, clock=lambda: END+timedelta(seconds=13))


def reseal(p):
    p['projection_sha256'] = identity({k:v for k,v in p.items() if k != 'projection_sha256'})
    return p


def test_constant_readings_replay_all_polls_once_per_sample():
    p, result = make()
    assert len(p['polls']) == 1800 and len(p['samples']) == 180
    assert len(canonical(p)) < 200000
    assert result['source_rows'] == 1800 and result['receiver_samples'] == 180
    assert result['mean_m_s'] == 1 and result['covered_seconds'] == 3600
    assert result['acquired_at'] == (END+timedelta(seconds=13)).isoformat()
    assert result['measurement_health_qualified'] is False
    assert w.replay(json.loads(canonical(p))) == result


def test_stale_barrier_and_unknown_fields():
    stamp, raw = row(0,0)
    raw = json.dumps(dict(json.loads(raw), unrelated='private ancillary field'))
    p, result = make([(stamp,raw),row(30,0),row(60),row(90,90)])
    assert result['covered_seconds'] == 150 and result['mean_m_s'] is None
    assert b'private ancillary field' not in canonical(p)
    assert w.replay(p) == result


def test_epoch_change_withholds():
    _, result = make([row(0,0),row(120,120,epoch=NEXT_EPOCH)])
    assert result['withheld_reason']=='mixed_stream_epochs'


@pytest.mark.parametrize('idx',[-1,True,1,999])
def test_invalid_reference_after_reseal(idx):
    p,_=make([row(0,0),row(20,20)])
    p['polls'][0][-1]=idx
    with pytest.raises(ValueError):
        w.replay(reseal(p))


def test_replay_detects_edit_and_clock_regression():
    p,_=make([row(0,0)])
    p['polls'].clear()
    with pytest.raises(ValueError):
        w.replay(p)
    with pytest.raises(ValueError):
        w.project([],start=START,begun=END,clock=lambda:END-timedelta(seconds=1))
    with pytest.raises(ValueError):
        w.project([],start=START,begun=END,clock=lambda:END+timedelta(days=7,seconds=1))


def test_refuse_before_request_if_budget_or_maturity_missing():
    def forbidden(*args,**kwargs):
        pytest.fail('unexpected request')
    for count,at in [(12, END), (32,START), (32,END+timedelta(days=8))]:
        budget=ReadBudget(19,max_requests=count)
        with pytest.raises(ValueError):
            w.read_hour(START,budget=budget,clock=lambda:at,opener=forbidden)
        assert not budget.requests


def test_byte_limit(monkeypatch):
    monkeypatch.setattr(w,'MAX_BYTES',128)
    with pytest.raises(ValueError):
        make([row(0,0)])
