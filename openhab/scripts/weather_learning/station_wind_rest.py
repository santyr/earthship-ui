"""Capture and replay bounded, original OpenHAB history pages for station wind."""
import gzip
import hashlib
import io
import json
import os
from datetime import datetime, timedelta, timezone
from time import monotonic
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

from .contracts import canonical, identity, instant
from .station_wind import CARRY, ITEM, require_ordered_polls, station_wind_hour

SCHEMA = 'earthship-station-wind-rest-archive/v1'
ENDPOINT = 'http://127.0.0.1:8080/rest/persistence/items/' + ITEM
SPAN = timedelta(minutes=5)
HOUR = timedelta(hours=1)
MAX_PAGE = 5 * 1024**2
MAX_HOUR = 64 * 1024**2


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _windows(start):
    left = start - CARRY
    end = start + HOUR
    while left < end:
        right = min(left + SPAN, end)
        yield left, right
        left = right


def _page_rows(raw, left, right):
    page = json.loads(raw)
    rows = page['data']
    if (page['name'] != ITEM or not isinstance(rows, list) or len(rows) > 8192
            or str(page['datapoints']) != str(len(rows))):
        raise ValueError('complete original station history page required')
    previous = previous_raw = None
    for row in rows:
        if type(row['time']) is not int or not isinstance(row['state'], str):
            raise ValueError('original OpenHAB persistence row required')
        stamp = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=row['time'])
        if previous is not None and stamp < previous:
            raise ValueError('station history page is unordered')
        if stamp == previous:
            require_ordered_polls(previous_raw, row['state'], stamp)
        previous, previous_raw = stamp, row['state']
        # OpenHAB may include the right endpoint. Only the next page owns it.
        if not left <= stamp <= right:
            raise ValueError('station history row outside requested range')
        if stamp < right:
            yield stamp.isoformat(), row['state']


def archived_rest_station_hour(folder, manifest):
    """Replay one hour without network or a database account."""
    from household_observation import _private_file

    if (manifest['schema'] != SCHEMA or manifest['source_item'] != ITEM
            or manifest['manifest_sha256'] != identity({k: v for k, v in manifest.items() if k != 'manifest_sha256'})):
        raise ValueError('original station REST archive manifest required')
    start = instant(manifest['start'])
    begun, finished = (instant(manifest[k]) for k in ('acquired_from', 'acquired_until'))
    if not start + HOUR <= begun <= finished <= start + HOUR + timedelta(days=7):
        raise ValueError('station REST archive acquisition clocks differ')

    def source():
        expanded = 0
        for index, ((left, right), entry) in enumerate(zip(_windows(start), manifest['pages'], strict=True)):
            name = f'part-{index:02d}.json.gz'
            if (entry['file'], entry['start'], entry['end']) != (name, left.isoformat(), right.isoformat()):
                raise ValueError('station history page window or order differs')
            packed, _ = _private_file(folder / name, MAX_PAGE + 64 * 1024)
            with gzip.GzipFile(fileobj=io.BytesIO(packed)) as page:
                raw = page.read(MAX_PAGE + 1)
            expanded += len(raw)
            if (not 0 < len(raw) == entry['bytes'] <= MAX_PAGE or expanded > MAX_HOUR
                    or hashlib.sha256(raw).hexdigest() != entry['response_sha256']):
                raise ValueError('station REST archive response differs')
            yield from _page_rows(raw, left, right)

    result = station_wind_hour(source(), start=start, acquired_at=finished)
    return dict(result, source_archive_sha256=manifest['manifest_sha256'], acquisition_started_at=manifest['acquired_from'],
                source_transport='openhab_loopback_jdbc_persistence_rest')


def acquire_rest_station_hour(folder, start, *, clock):
    """Capture fixed half-open slices and seal the manifest only after replay."""
    from household.state_storage import require_private_directory

    require_private_directory(folder)
    start, begun = instant(start), clock()
    if start != start.replace(minute=0, second=0, microsecond=0) or not start + HOUR <= begun <= start + HOUR + timedelta(days=7):
        raise ValueError('eligible complete UTC station wind hour required')
    client = build_opener(ProxyHandler({}), NoRedirect())
    deadline = monotonic() + 15
    pages = []
    total_bytes = 0
    for index, (left, right) in enumerate(_windows(start)):
        request = Request(ENDPOINT + '?' + urlencode(dict(
            serviceId='jdbc', starttime=left.strftime('%Y-%m-%dT%H:%M:%SZ'),
            endtime=right.strftime('%Y-%m-%dT%H:%M:%SZ'))), headers={'Accept': 'application/json'}, method='GET')
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError('station REST acquisition deadline reached')
        with client.open(request, timeout=min(3, remaining)) as response:
            if response.status != 200 or response.geturl() != request.full_url:
                raise ValueError('original loopback station response required')
            raw = response.read(MAX_PAGE + 1)
        total_bytes += len(raw)
        if not 0 < len(raw) <= MAX_PAGE or total_bytes > MAX_HOUR:
            raise ValueError('station REST response byte limit exceeded')
        name = f'part-{index:02d}.json.gz'
        with (folder / name).open('xb') as private:
            os.fchmod(private.fileno(), 0o600)
            with gzip.GzipFile(fileobj=private, filename='', mode='wb', compresslevel=1, mtime=0) as page:
                page.write(raw)
            private.flush()
            os.fsync(private.fileno())
        pages.append(dict(file=name, start=left.isoformat(), end=right.isoformat(), bytes=len(raw),
                          response_sha256=hashlib.sha256(raw).hexdigest()))
    finished = clock()
    if monotonic() >= deadline:
        raise TimeoutError('station REST acquisition deadline reached')
    manifest = dict(schema=SCHEMA, source_item=ITEM, start=start.isoformat(), acquired_from=begun.isoformat(),
                    acquired_until=finished.isoformat(), pages=pages)
    manifest['manifest_sha256'] = identity(manifest)
    result = archived_rest_station_hour(folder, manifest)
    with (folder / 'manifest.json').open('xb') as file:
        os.fchmod(file.fileno(), 0o600)
        file.write(canonical(manifest) + b'\n')
        file.flush()
        os.fsync(file.fileno())
    return result
