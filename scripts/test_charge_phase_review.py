from datetime import datetime, timedelta, timezone
import pytest
from charge_phase_review import review

T = datetime(2026, 12, 23, 19, tzinfo=timezone.utc)
END = T + timedelta(minutes=5)
ROW = dict(start=T.isoformat(), soc=[100]*3, charge_kwh=.12, discharge_kwh=.02,
           battery_seconds=300, light=None)
EVENTS = [(T, 770), (END, 769)]


def test_absorption_can_charge_at_reported_full():
    r, = review([ROW], EVENTS, END.isoformat())
    assert (r['band'], r['phase']) == ('reported_full', 'absorption')
    assert r['median_net_w'] == pytest.approx(1200)
    assert r['discharge_kwh'] == .02
    assert r['median_light'] is None and r['light_count'] == 0


def test_boundaries_and_unknown():
    crossing = [EVENTS[0], (T+timedelta(seconds=7), 769)]
    r, = review([ROW], crossing, END.isoformat())
    assert r['phase'] == 'transition'
    r, = review([ROW], [EVENTS[0], (END+timedelta(seconds=1), 769)], END.isoformat())
    assert r['phase'] == 'unknown'


def test_mixed_charge_and_missing_light():
    second = dict(ROW, start=END.isoformat(), light=0, soc=[90,91,92])
    r, s = review([ROW, second], [], (END+timedelta(minutes=5)).isoformat())
    assert r['band'] == 'crossing_90' and r['median_light'] == 0
    assert s['band'] == 'reported_full'
    assert r['charge_kwh'] + s['charge_kwh'] == .24


@pytest.mark.parametrize('update', [dict(soc=[100,None,100]),dict(battery_seconds=284),
    dict(charge_kwh=float('nan')),dict(discharge_kwh=-1),dict(light=True)])
def test_invalid(update):
    with pytest.raises(ValueError):
        review([dict(ROW, **update)], EVENTS, END.isoformat())


def test_duplicates():
    with pytest.raises(ValueError):
        review([ROW, ROW], EVENTS, END.isoformat())
