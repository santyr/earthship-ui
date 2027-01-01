from dataclasses import replace
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from paired_error import Target, paired


T = datetime(2026,11,28,13,tzinfo=timezone.utc)
H = timedelta(hours=1)


def row(i, **updates):
    r = Target(str(i), T+i*H, T+(i+1)*H, 3., 4., 3.)
    return replace(r, **updates)


def test_connected_weather_windows_coalesce_before_gaps_and_large_episodes_count_once():
    rows = [row(0),row(1,measured=None),row(2),
            row(4,spell='cloud',proposed=0.),row(6,regime='missing',reference=None),
            row(10,spell='cloud',proposed=0.),row(11,proposed=0.)]
    out = paired('air',rows,floor=.5)
    assert out==paired('air',rows[::-1],floor=.5)
    assert out['scheduled']==7 and out['matched']==5 and out['unavailable']==['1','6']
    assert out['slices']['missing']==dict(scheduled=1,count=0)
    assert out['grouped']==dict(blocks=2,improvement=-.5,interval=[-2,1],leave_one_out=[-2,1])
    assert out['proposed']['tails']['worst_under']==3 and out['proposed']['tails']['worst_over']==0.
    assert out['reference']['tails']['over_p90']==1. and out['proposed']['mae']==1.8
    assert not out['promotion_allowed'] and out['decision']=='retain_baseline'


def test_one_or_no_episodes_do_not_have_sample_intervals():
    x = paired('power',[row(0)],floor=.2)
    assert x['grouped']['interval'] is None and x['grouped']['leave_one_out'] is None
    x = paired('power',[row(0,measured=None)],floor=.2)
    assert x['reference']['tails'] is None and x['coverage']==0 and x['grouped']['improvement'] is None


def test_repeated_clock_with_offset_is_two_different_targets():
    here = ZoneInfo('America/Denver')
    moment = datetime(2026,11,1,1,30,tzinfo=here)
    a, b = moment.replace(fold=0), moment.replace(fold=1)
    rows = [row(0,start=a,end=a),row(1,start=b,end=b)]
    assert paired('instant',rows,floor=.5)['grouped']['blocks']==2


@pytest.mark.parametrize('bad', [
    [row(0),row(0)], [row(0,end=T-H)], [row(0,start=datetime(2026,11,30))],
    [row(1,measured=True)], [row(1,proposed=float('nan'))], [row(0)]*733, []
])
def test_reject_wrong_units_shape_or_identity(bad):
    with pytest.raises(ValueError):
        paired('air',bad,floor=.5)
