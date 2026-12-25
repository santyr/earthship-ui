from datetime import datetime, timedelta, timezone

import pytest

from review_weather_collection import review


BASE = datetime(2026, 12, 25, 15, tzinfo=timezone.utc)


def packet(hour):
    start = BASE + timedelta(hours=hour, minutes=41)
    return dict(start=start.isoformat(), finish=(start+timedelta(seconds=15)).isoformat(),
                recorded=(start+timedelta(seconds=14)).isoformat(), result='done',
                service_id=str(hour+1)*32, worker_id=str(hour+4)*32,
                value=dict(schema='earthship-weathernext-ingest-result/v1', status='ARCHIVED',
                           provider='weathernext3', production_writes=False, automatic_actuation=False,
                           run_id='ee:2026-12-25T06:00:00+00:00', snapshot_sha256='a'*64,
                           ingestion_completed_at='2026-12-25T14:41:09Z', points=4320,
                           near_term=dict(run_id='ee:2026-12-25T08:00:00+00:00', points=576,
                                          snapshot_sha256='b'*64,
                                          ingestion_completed_at='2026-12-25T15:41:10Z'),
                           downloaded_snapshots=int(hour == 0), requests=8 if hour == 0 else 6,
                           bytes_received=1000))


def run(*rows):
    return review(rows, first_hour=BASE, hours=2)


def test_transport_is_separate_from_points_and_reuse():
    result = run(packet(0), packet(1))
    assert result['requests'] == 14 and result['response_bytes'] == 2000
    assert result['downloads'] == 1 and result['reused'] == 3
    assert result['no_download'] == 1 and result['unique'] == {360: 1, 48: 1}
    assert result['missing'] == result['unavailable'] == []


def test_failure_and_gap_never_count_as_cache_hits():
    row = packet(1)
    row['result'] = 'failed'
    row['value'].update(status='UNAVAILABLE', requests=4, downloaded_snapshots=None)
    result = run(row)
    assert result['missing'] == [BASE.isoformat()]
    assert result['unavailable'] == [(BASE+timedelta(hours=1)).isoformat()]
    assert result['requests'] == 4
    assert result['downloads'] == result['reused'] == result['no_download'] == 0


def test_full_run_only():
    row = packet(0)
    row['value'].update(near_term=None, downloaded_snapshots=0)
    assert run(row)['reused'] == 1


@pytest.mark.parametrize('damage', ['completion', 'future', 'horizon', 'digest', 'clock', 'failure',
                                    'duplicate', 'service', 'worker', 'count', 'range', 'bool',
                                    'actuation', 'near', 'same_hash', 'missing_counter'])
def test_refusal(damage):
    a, b = packet(0), packet(1)
    v = b['value']
    if damage == 'completion':
        v['ingestion_completed_at'] = '2026-12-25T14:42:09Z'
    elif damage == 'future':
        v['near_term']['ingestion_completed_at'] = '2026-12-25T18:41:00Z'
    elif damage == 'horizon':
        v['points'] = 576
    elif damage == 'digest':
        v['snapshot_sha256'] = 'c'*64
    elif damage == 'clock':
        b['finish'] = b['start']
    elif damage == 'failure':
        b['result'] = 'failed'
    elif damage == 'duplicate':
        b = a
    elif damage in ('service', 'worker'):
        b[damage+'_id'] = a[damage+'_id']
    elif damage == 'count':
        v['downloaded_snapshots'] = 1
    elif damage == 'range':
        b = packet(2)
    elif damage == 'bool':
        v['requests'] = True
    elif damage == 'actuation':
        v['automatic_actuation'] = True
    elif damage == 'near':
        v['near_term']['run_id'] = v['run_id']
    elif damage == 'same_hash':
        v['near_term']['run_id'] = 'ee:2026-12-25T09:00:00Z'
    elif damage == 'missing_counter':
        v['requests'] = None
    with pytest.raises(ValueError):
        run(a, b)
