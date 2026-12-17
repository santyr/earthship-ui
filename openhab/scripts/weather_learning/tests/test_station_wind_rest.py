from datetime import datetime, timedelta, timezone
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest

from weather_learning.contracts import canonical
from weather_learning.station_wind_rest import (
    ENDPOINT, ITEM, _page_rows, acquire_rest_station_hour, archived_rest_station_hour,
)


def test_rest_page_requires_complete_ordered_original_rows_and_excludes_right_boundary():
    start = datetime(2026, 12, 3, 22, tzinfo=timezone.utc)
    end = start + timedelta(minutes=5)

    def row(at):
        return {'time': int(at.timestamp() * 1000), 'state': '{}'}
    actual = row(start)
    body = dict(name=ITEM, datapoints='2', data=[actual, row(end)])
    assert list(_page_rows(canonical(body), start, end)) == [(start.isoformat(), '{}')]
    with pytest.raises(ValueError, match='complete'):
        list(_page_rows(canonical(dict(body, datapoints='3')), start, end))
    with pytest.raises(ValueError, match='unordered'):
        list(_page_rows(canonical(dict(body, data=[actual, actual])), start, end))
    with pytest.raises(ValueError, match='outside'):
        list(_page_rows(canonical(dict(body, data=[row(start-timedelta(seconds=1)), actual])), start, end))


def test_rest_capture_replays_offline_with_original_bounds_and_refuses_modified_page(monkeypatch, tmp_path):
    import json
    from weather_learning import station_wind_rest as archive

    start = datetime(2026, 12, 3, 22, tzinfo=timezone.utc)
    acquired = start + timedelta(hours=1, seconds=5)
    seen = []

    class Response(BytesIO):
        status = 200
        def geturl(self):
            return seen[-1]

    class Opener:
        def open(self, request, *, timeout):
            assert request.method == 'GET' and request.full_url.startswith(ENDPOINT + '?')
            assert 0 < timeout <= 3
            assert parse_qs(urlsplit(request.full_url).query)['serviceId'] == ['jdbc']
            seen.append(request.full_url)
            return Response(canonical(dict(name=ITEM, datapoints='0', data=[])))

    monkeypatch.setattr(archive, 'build_opener', lambda *args: Opener())
    with pytest.raises(ValueError, match='eligible'):
        acquire_rest_station_hour(tmp_path, start.isoformat(), clock=lambda: start)
    assert seen == []
    observed = acquire_rest_station_hour(tmp_path, start.isoformat(), clock=lambda: acquired)
    assert observed['withheld_reason'] == 'insufficient_coverage'
    manifest = json.loads((tmp_path / 'manifest.json').read_bytes())
    assert len(seen) == len(manifest['pages']) == 13
    assert manifest['pages'][0]['start'] == (start-timedelta(minutes=2)).isoformat()
    assert manifest['pages'][-1]['end'] == (start+timedelta(hours=1)).isoformat()
    assert archived_rest_station_hour(tmp_path, manifest) == observed
    assert len(seen) == 13
    with (tmp_path / manifest['pages'][0]['file']).open('wb') as file:
        import gzip
        file.write(gzip.compress(b'different body'))
    with pytest.raises(ValueError, match='response differs'):
        archived_rest_station_hour(tmp_path, manifest)
