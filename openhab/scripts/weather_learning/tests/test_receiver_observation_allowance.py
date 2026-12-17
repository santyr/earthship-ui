"""One unrenewed wind deadline with separate ordinary and receiver limits."""
from datetime import timedelta
from io import BytesIO

import pytest

from openhab_runtime_io import ReadBudget
from weather_learning import station_wind_projection as station
from weather_learning.contracts import canonical
from test_station_wind import START, row

END = START + timedelta(hours=1)


def allowance():
    from weather_learning.monitor_wind_budget import MonitorWindBudget
    seconds = [0.]
    def sleep(delay):
        seconds[0] += delay
    return MonitorWindBudget(clock=lambda: seconds[0], sleeper=sleep), seconds


@pytest.mark.parametrize('ordinary', [0, 26, 27, 31, 32])
def test_six_receiver_pages_use_the_same_paced_counter_after_numeric_reads(ordinary):
    budget, seconds = allowance()
    original_deadline = budget.deadline
    for _ in range(ordinary):
        budget.begin()
    assert budget.requests == ordinary and budget.max_requests == 32
    with pytest.raises(ValueError):
        station.read_hour(START, budget=budget, clock=lambda: END, opener=lambda *a,**kw: pytest.fail())
    assert budget.for_receiver() is budget
    starts = []
    def page(request, *, timeout):
        assert timeout <= 3
        left, right = list(station.windows(START))[len(starts)]
        starts.append(seconds[0])
        data = [dict(time=int(t.timestamp()*1000), state=row(int((t-START).total_seconds()),
                                                            int((t-START).total_seconds()))[1])
                for t in (left, right)]
        result = BytesIO(canonical(dict(name=station.ITEM,datapoints=2,data=data)))
        result.status = 200
        result.geturl = lambda: request.full_url
        return result
    projection, observation = station.read_hour(START, budget=budget, opener=page,
        clock=lambda: END + timedelta(minutes=2, seconds=seconds[0]))
    assert len(starts) == station.PAGES == 6
    assert starts == [ordinary+i for i in range(6)]
    assert budget.requests == budget.max_requests == ordinary+6 <= 38
    assert observation['source_rows'] == 6
    assert observation['mean_m_s'] is None
    assert station.replay(projection) == observation
    assert budget.deadline == original_deadline
    with pytest.raises(ValueError):
        budget.for_receiver()
    with pytest.raises(ValueError):
        budget.begin()
    with pytest.raises(ValueError):
        budget.require_ordinary()


def test_full_ordinary_ledger_cannot_borrow_a_receiver_request():
    budget, _ = allowance()
    for _ in range(32):
        budget.require_ordinary()
        budget.begin()
    with pytest.raises(ValueError):
        budget.begin()
    assert budget.requests == 32


def test_generic_http_budget_still_rejects_more_than_32_attempts():
    oversized = ReadBudget(90, max_requests=33)
    with pytest.raises(ValueError):
        station.read_hour(START, budget=oversized, clock=lambda: END, opener=lambda *a,**kw: pytest.fail())
    assert not oversized.requests


def test_receiver_cannot_restart_the_clock_after_the_last_primary_call():
    budget, seconds = allowance()
    seconds[0] = 89.5
    budget.begin()
    budget.for_receiver()
    with pytest.raises(ValueError,match='deadline'):
        budget.begin()
    assert budget.requests == 1 and budget.deadline == 90


def test_close_on_error_without_replaying_the_first_page():
    budget, _ = allowance()
    for _ in range(27):
        budget.begin()
    def interrupted(*args,**kwargs):
        raise OSError('failed transport')
    with pytest.raises(OSError):
        station.read_hour(START, budget=budget.for_receiver(), clock=lambda: END, opener=interrupted)
    assert budget.requests == 28
    with pytest.raises(ValueError):
        station.read_hour(START, budget=budget, clock=lambda: END, opener=lambda *a,**kw: pytest.fail())
    assert budget.requests == 28
