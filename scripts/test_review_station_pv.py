from datetime import datetime, timedelta
import json
import pytest

from review_station_pv import compare
from test_review_pv_exclusions import rows

start = datetime.fromisoformat('2026-12-22T16:00:00+00:00')
end = start + timedelta(hours=1)
data = list(rows())
light = {datetime.fromisoformat(row['start']): row['input_w'] for row in data}


def run(grid=light, events=(), through=end, records=data):
    return compare(map(json.dumps, reversed(records)), grid, events, through.isoformat())


def test_reversed_complete_and_missing_stage():
    result = run()
    assert result['unknown'] == result['all']
    assert result['all']['pearson'] == pytest.approx(1)
    assert run(dict.fromkeys(light, 0))['all']['pearson'] is None


def test_event_inside_bin_and_future_event_excluded():
    events = [(start, 769), (start + timedelta(minutes=12), 769), (end, 769)]
    result = run(events=events)
    assert result['transition']['count'] == 1
    assert result['transition']['pearson'] is None
    assert 'unknown' not in result
    events[-1] = (end + timedelta(seconds=1), 769)
    assert run(events=events)['unknown']['count'] == 9


@pytest.mark.parametrize('bad', [None, True, float('nan'), 1601, -1])
def test_invalid_daylight(bad):
    with pytest.raises(ValueError):
        run({**light, start: bad})


def test_duplicate_incomplete_and_early_cutoff():
    for records in (data[:-1], data + data[:1]):
        with pytest.raises(ValueError):
            run(records=records)
    with pytest.raises(ValueError):
        run(through=start)
