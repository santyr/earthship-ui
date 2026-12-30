from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest
from review_household_meters import summarize, PowerInterval, METERS, join_hour, total

A = datetime(2026, 11, 1, 7, 0, 15, tzinfo=timezone.utc)
B = A + timedelta(hours=1)
HALF = A + timedelta(minutes=30)


def test_signed_common_energy_and_gap_across_fall_back():
    streams = {k: [PowerInterval(A, B, 2000)] for k in METERS}
    streams['battery'] = [PowerInterval(A, HALF, 1000), PowerInterval(HALF, B, -500)]
    streams['inverter_output'] = [PowerInterval(A + timedelta(seconds=900), B, 475)]
    streams['controller_output'] = [PowerInterval(A, B - timedelta(seconds=300), 1000)]
    tz = ZoneInfo('America/Denver')
    result = summarize(streams, A.astimezone(tz), B.astimezone(tz))
    assert result['battery'] == dict(seconds=3600, positive_kwh=.5, negative_kwh=.25)
    assert result['mppt_input']['positive_kwh'] == 2
    joint = result['common']
    assert {v['seconds'] for v in joint.values()} == {2400}
    assert joint['battery']['positive_kwh'] == .25
    assert joint['battery']['negative_kwh'] == pytest.approx(.5 * 25/60)  # Discharge from minute 30 to 55.
    assert joint['inverter_output']['positive_kwh'] == pytest.approx(.475*2/3)


def test_gaps_and_partial_zero():
    streams = {k: [] for k in METERS}
    streams['battery'] = [PowerInterval(A, HALF, 0)]
    result = summarize(streams, A, B)
    assert result['common']['battery']['positive_kwh'] is None
    assert result['battery']['positive_kwh'] == 0
    assert total(result['battery'], result['controller_output'])['seconds'] == 1800
    streams['battery'].append(PowerInterval(A, B, 1))
    with pytest.raises(ValueError):
        summarize(streams, A, B)


def test_offset_join_keeps_exact_gauge_and_epoch():
    def hour(t, soc):
        left, right = t - timedelta(seconds=15), t + timedelta(seconds=3585)
        streams = {k: [PowerInterval(left, right, 1500)] for k in METERS}
        return dict(policy='v1', bank='a', epochs=dict(ac=['a'], power=['b'], soc=['c']),
                    source=str(t), parts=[dict(start=x.isoformat(), end=y.isoformat(), soc=g,
                         values=summarize(streams, x, y)) for x, y, g in ((left, t, None), (t, right, soc))])
    a, b = hour(A, 79), hour(B, 82)
    out = join_hour(a, b)
    assert (out['soc_start'], out['soc_end']) == (79, 82)
    assert out['values']['controller_output']['positive_kwh'] == pytest.approx(1.5)
    b['epochs']['ac'] = ['other']
    out = join_hour(a, b)
    assert out['values']['common'] is None and out['values']['inverter_output']['reason'] == 'boundary'
    assert out['values']['controller_output']['seconds'] == 3600
    b['bank'] = 'new'
    assert join_hour(a, b)['soc_end'] is None
    with pytest.raises(ValueError):
        join_hour(b, a)
