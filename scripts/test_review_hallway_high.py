from datetime import datetime, timedelta, timezone

import pytest

from review_hallway_high import compare


def record(hour=13):
    issue = datetime(2026, 12 if hour == 13 else 7, 24, hour, 0, 15, tzinfo=timezone.utc)
    start = issue.replace(second=0) + timedelta(hours=2)
    return dict(issue=issue.isoformat(), confirmed=(issue + timedelta(minutes=1)).isoformat(),
                sensor_matches=True, epoch_matches=True,
                points=[dict(end=(issue + timedelta(hours=i)).isoformat(), value=79)
                        for i in range(2, 11)],
                measurements=[[(start + timedelta(minutes=5*i)).isoformat(), 80]
                              for i in range(109)])


@pytest.mark.parametrize('hour', [12, 13])
def test_local_grid_and_ties(hour):
    result = compare(record(hour))
    assert result['error_f'] == -1
    assert result['first_max_local'][11:19] == '08:00:00'
    assert result['coverage'] == 109


@pytest.mark.parametrize('value,bound', [(80, -1), (77, 2), (79, 0)])
def test_partial_never_scored(value, bound):
    r = record()
    r['measurements'] = [[r['measurements'][1][0], value]]
    result = compare(r)
    assert result['error_upper_bound_f'] == bound
    assert 'error_f' not in result
    assert result['coverage'] == 1


def test_no_readings():
    assert compare(dict(record(), measurements=[])) == {'coverage': 0}


@pytest.mark.parametrize('flag', ['sensor_matches', 'epoch_matches'])
def test_identity_required(flag):
    r = record()
    for value in (False, None, 'true'):
        r[flag] = value
        assert compare(r) == {'excluded': 'identity'}


@pytest.mark.parametrize('bad', ['duplicate', 'outside', 'naive', 'late', 'nan', 'hour'])
def test_invalid(bad):
    r = record()
    if bad == 'duplicate':
        r['measurements'][-1] = r['measurements'][0]
    elif bad == 'outside':
        r['measurements'][0][0] = r['issue']
    elif bad == 'naive':
        r['issue'] = r['issue'][:-6]
    elif bad == 'late':
        r['confirmed'] = r['points'][0]['end']
    elif bad == 'nan':
        r['measurements'][0][1] = float('nan')
    else:
        r['points'].pop()
    with pytest.raises(ValueError):
        compare(r)
