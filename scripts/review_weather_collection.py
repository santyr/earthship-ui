"""Offline accounting for the full-range plus interim WeatherNext collector."""

from datetime import timedelta
import re

from weather_learning.contracts import digest, instant


def _check(ok):
    if not ok:
        raise ValueError('inconsistent WeatherNext collection evidence')


def _count(n):
    _check(type(n) is int and 0 <= n < 2**63)
    return n


def review(rows, *, first_hour, hours):
    """Receive paired service and worker records, ordered by UTC start time.

    The caller verifies common boot and exactly one worker result per service
    window. A failed attempt can consume requests but cannot establish whether
    any complete snapshots were downloaded. Treat those downloads as unknown.
    """
    _check(type(hours) is int and 1 <= hours <= 31*24 and len(rows) <= hours)
    _check(first_hour.utcoffset() == timedelta(0)
           and not (first_hour.minute or first_hour.second or first_hour.microsecond))
    slots = {first_hour + timedelta(hours=i) for i in range(hours)}
    ids, originals, reverse = set(), {}, {}
    failed = []
    requests = size = downloads = reused = no_download = 0
    previous = first_hour
    for row in rows:
        for key in ('service_id', 'worker_id'):
            uid = row[key]
            _check(isinstance(uid, str) and re.fullmatch('[a-f0-9]{32}', uid) and uid not in ids)
            ids.add(uid)
        start, recorded, finish = (instant(row[k]) for k in ('start', 'recorded', 'finish'))
        slot = start.replace(minute=0, second=0, microsecond=0)
        _check(slot in slots and previous <= start <= recorded <= finish)
        slots.remove(slot)
        previous = finish
        v = row['value']
        _check(v['schema'] == 'earthship-weathernext-ingest-result/v1'
               and v['production_writes'] is False and v['automatic_actuation'] is False)
        requests += _count(v['requests'])
        size += _count(v['bytes_received'])
        if v['status'] == 'UNAVAILABLE':
            _check(row['result'] == 'failed')
            failed.append(slot.isoformat())
            continue
        _check(row['result'] == 'done' and v['status'] == 'ARCHIVED' and v['provider'] == 'weathernext3')
        profiles = [(360, v)]
        if v['near_term'] is not None:
            profiles.append((48, v['near_term']))
        fresh = 0
        prior_run = None
        for horizon, profile in profiles:
            run = profile['run_id']
            _check(isinstance(run, str) and run.startswith('ee:'))
            initialized = instant(run[3:])
            available = instant(profile['ingestion_completed_at'])
            pin = digest(profile['snapshot_sha256'])
            _check(initialized <= available <= recorded and _count(profile['points']) == horizon*12)
            _check(prior_run is None or prior_run < initialized)
            prior_run = initialized
            key = (horizon, initialized)
            _check(originals.setdefault(key, (pin, available)) == (pin, available))
            _check(reverse.setdefault(pin, key) == key)
            fresh += int(start <= available)
        _check(_count(v['downloaded_snapshots']) == fresh)
        downloads += fresh
        reused += len(profiles) - fresh
        no_download += int(fresh == 0)
    return dict(attempts=len(rows), missing=[t.isoformat() for t in sorted(slots)],
                unavailable=failed, requests=requests, response_bytes=size,
                downloads=downloads, reused=reused, no_download=no_download,
                unique={h: sum(k[0] == h for k in originals) for h in (360, 48)})
