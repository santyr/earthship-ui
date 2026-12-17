from datetime import datetime, timezone, timedelta
import json

import pytest

from household_astro_item_audit import compare, audit

AT = datetime(2026, 12, 13, 20, tzinfo=timezone.utc)
SECOND = timedelta(seconds=1)
SUN = 'Sun_Azimuth'


def check(samples, *, item=SUN, issued=359, confirmed=AT-60*SECOND, cutoff=AT+12*SECOND,
          **changes):
    rows = [dict(time=int((AT+offset*SECOND).timestamp()*1000), state=v)
            for offset, v in samples]
    data = dict(name=item, data=rows, datapoints=str(len(rows)), unit='°')
    data.update(changes)
    position = dict(azimuth_degrees=issued, elevation_degrees=issued)
    return compare(item, json.dumps(data).encode(), [(AT, position)], confirmed, cutoff)


def test_nearest_and_wrap():
    result = check([(-11, 351), (4, 1)])
    assert result['mae'] == 2
    assert result['rows'][0]['item_minus_issued'] == 2
    assert result['max_offset'] == 4
    assert check([(-12, 358), (12, 3)])['mae'] == 1


def test_elevation_and_cutoff():
    assert check([(0, -4)], issued=3, item='Sun_Position_Elevation')['mae'] == 7
    assert check([(-5, 358), (1, 2)], cutoff=AT)['mae'] == 1


@pytest.mark.parametrize('samples', [[], [(-13, 2)], [(13, 0)]])
def test_missing(samples):
    result = check(samples)
    assert result['missing'] == [AT.isoformat()]
    assert result['matched'] == 0
    assert result['mae'] is result['maximum'] is result['max_offset'] is None


def test_confirmation():
    assert check([(1, 0)], confirmed=AT)['matched'] == 0
    assert check([(-2, 2)], confirmed=AT-SECOND)['matched'] == 0


@pytest.mark.parametrize('changes', [dict(unit='rad'), dict(name='Other'), dict(datapoints=0)])
def test_mismatched_export(changes):
    with pytest.raises(ValueError):
        check([(0, 0)], **changes)


@pytest.mark.parametrize('samples', [[(1, 1), (0, 0)], [(1, 0), (1, 1)],
                                    [(1, 'NaN')], [(1, False)], [(0, -1)], [(0, 361)]])
def test_bad_rows(samples):
    with pytest.raises(ValueError):
        check(samples)


@pytest.mark.parametrize('steps', [0, 289])
def test_bounds_before_io(steps):
    with pytest.raises(ValueError, match='endpoints'):
        audit(None, None, None, steps, None)
