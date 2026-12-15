"""Bounded receiver evidence for a separate wind outcome cohort.

Keep every poll, including stale barriers. Only the station fields actually
consumed by the reducer are retained. The source digest identifies the full
JDBC rows; the projection digest covers the replayable subset.
"""
from datetime import datetime, timedelta, timezone
import json
from urllib.parse import urlencode
from urllib.request import Request, build_opener, ProxyHandler

from openhab_runtime_io import ReadBudget
from .monitor_wind_budget import MonitorWindBudget, ORDINARY_LIMIT, RECEIVER_PAGES
from .contracts import canonical, digest, identity, instant
from .evidence import utc
from .station_wind import CARRY, FIELD, ITEM, POLICY_ID, measure_station_wind_hour, station_wind_hour
from .station_wind_rest import (ENDPOINT, HOUR, MAX_HOUR, NoRedirect,
                                _page_rows)

SCHEMA = 'earthship-station-wind-projection/v1'
READING = ('role', 'status', 'value', 'receivedAt', 'radioDecodedAt', 'validUntil')
MAX_ROWS = 8192
MAX_BYTES = 4 * 1024**2
# Six equally sized windows include the two-minute carry. Independent
# of the five-minute windows in the original archive replay format.
PAGES = RECEIVER_PAGES
MAX_PAGE = 8 * 1024**2


def windows(start):
    span = (HOUR + CARRY) / PAGES
    left = start - CARRY
    for _ in range(PAGES):
        yield left, left + span
        left += span


FIELDS = {'schema', 'item', 'policy', 'start', 'acquired_from', 'acquired_until',
          'source_rows_sha256', 'polls', 'samples', 'projection_sha256'}


def _columns(rows, polls, samples):
    indices = {}
    size = 0
    for stamp, raw in rows:
        if len(polls) >= MAX_ROWS or not isinstance(raw, str) or len(raw) > 65536:
            raise ValueError('station projection row limit')
        state = json.loads(raw)
        reading = state['fields'].get(FIELD)
        if reading is not None and not isinstance(reading, dict):
            raise ValueError('expected station reading')
        values = None if reading is None else [reading.get(k) for k in READING]
        sample = [state['streamEpoch'], state['flat'][FIELD], values]
        key = canonical(sample)
        if key not in indices:
            indices[key] = len(samples)
            samples.append(sample)
            size += len(key)
        poll = [stamp, state['generatedAt'], indices[key]]
        size += len(canonical(poll))
        if size > MAX_BYTES:
            raise ValueError('station projection byte limit')
        polls.append(poll)
        yield stamp, raw


def _restore(polls, samples):
    seen = 0
    unique = set()
    for stamp, generated, index in polls:
        if (type(index) is not int or not 0 <= index < len(samples)
                or index > seen):
            raise ValueError('invalid receiver sample reference')
        if index == seen:
            key = canonical(samples[index])
            if key in unique:
                raise ValueError('duplicate receiver sample')
            unique.add(key)
            seen += 1
        epoch, flat, values = samples[index]
        fields = {} if values is None else {FIELD: dict(zip(READING, values, strict=True))}
        state = dict(schema='earthship-station-ingestion/v2', generatedAt=generated,
                     streamEpoch=epoch, fields=fields, flat={FIELD: flat})
        yield stamp, canonical(state).decode()
    if seen != len(samples):
        raise ValueError('unreferenced receiver sample')


def replay(projection):
    if (set(projection) != FIELDS or projection['schema'] != SCHEMA
            or projection['policy'] != POLICY_ID or projection['item'] != ITEM):
        raise ValueError('station evidence scope differs')
    polls, samples = projection['polls'], projection['samples']
    if (not isinstance(polls, list) or not isinstance(samples, list)
            or not len(samples) <= len(polls) <= MAX_ROWS
            or len(canonical(projection)) > MAX_BYTES
            or identity({k:v for k,v in projection.items() if k != 'projection_sha256'})
            != projection['projection_sha256']):
        raise ValueError('station evidence bounds or digest differ')
    digest(projection['source_rows_sha256'])
    start = instant(projection['start'])
    begun, finished = map(instant, (projection['acquired_from'], projection['acquired_until']))
    if not start + HOUR <= begun <= finished:
        raise ValueError('station evidence acquisition clocks differ')
    result = station_wind_hour(_restore(polls, samples), start=start, acquired_at=finished)
    projected = result.pop('source_rows_sha256')
    return dict(result, source_rows_sha256=projection['source_rows_sha256'],
                projected_rows_sha256=projected, projection_sha256=projection['projection_sha256'])


def project(rows, *, start, begun, clock):
    polls, samples = [], []
    start, begun = utc(start), utc(begun)
    if not start + HOUR <= begun <= start + HOUR + timedelta(days=7):
        raise ValueError('ineligible station hour')
    original = measure_station_wind_hour(_columns(rows, polls, samples), start=start)
    finished = utc(clock())
    if finished < begun:
        raise ValueError('station clock regressed')
    projection = dict(schema=SCHEMA, item=ITEM, policy=POLICY_ID, start=start.isoformat(),
                      acquired_from=begun.isoformat(), acquired_until=finished.isoformat(),
                      source_rows_sha256=original['source_rows_sha256'], polls=polls, samples=samples)
    projection['projection_sha256'] = identity(projection)
    result = replay(projection)
    # Acquisition is complete only after consuming the final page.
    if any(result[k] != v for k,v in original.items()):
        raise ValueError('station projection replay differs')
    return projection, result


def read_hour(start, *, budget, clock=lambda: datetime.now(timezone.utc), opener=None):
    start = utc(start)
    if isinstance(budget, MonitorWindBudget):
        ready = budget.can_capture()
    else:
        ready = (isinstance(budget, ReadBudget) and budget.max_requests <= ORDINARY_LIMIT
                 and budget.max_requests - budget.requests >= PAGES)
    if not ready:
        raise ValueError('insufficient station request budget')
    begun = utc(clock())
    if opener is None:
        opener = build_opener(ProxyHandler({}), NoRedirect()).open

    def rows():
        total = 0
        for left, right in windows(start):
            query = urlencode(dict(serviceId='jdbc', starttime=left.strftime('%Y-%m-%dT%H:%M:%SZ'),
                                   endtime=right.strftime('%Y-%m-%dT%H:%M:%SZ')))
            url = ENDPOINT + '?' + query
            request = Request(url, headers={'Accept':'application/json'}, method='GET')
            budget.begin()
            with opener(request, timeout=min(3, budget.remaining())) as response:
                if response.status != 200 or response.geturl() != url:
                    raise ValueError('original station response required')
                raw = response.read(MAX_PAGE + 1)
            total += len(raw)
            if not 0 < len(raw) <= MAX_PAGE or total > MAX_HOUR:
                raise ValueError('station response byte limit')
            yield from _page_rows(raw, left, right)
            budget.remaining()

    result = project(rows(), start=start, begun=begun, clock=clock)
    budget.remaining()
    return result
