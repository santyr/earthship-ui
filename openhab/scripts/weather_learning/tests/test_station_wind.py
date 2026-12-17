from datetime import datetime, timedelta, timezone
import json

import pytest

from weather_learning.station_wind import FIELD, POLICY_ID, station_wind_hour

START = datetime(2026, 11, 14, tzinfo=timezone.utc)
EPOCH = '00000000-0000-4000-8000-000000000001'
NEXT_EPOCH = '00000000-0000-4000-8000-000000000002'


def at(seconds):
    return (START + timedelta(seconds=seconds)).isoformat()


def row(poll, received=None, *, speed=2.2369362921, status='fresh', epoch=EPOCH, radio=True):
    reading = None if received is None else dict(role='outdoor', value=speed, status=status, receivedAt=at(received),
            validUntil=at(received + 120), radioDecodedAt=at(received) if radio else None)
    state = dict(schema='earthship-station-ingestion/v2', streamEpoch=epoch, generatedAt=at(poll),
                 fields={} if reading is None else {FIELD: reading},
                 flat={FIELD: speed if reading and status == 'fresh' else None})
    return at(poll), json.dumps(state)


def measure(rows):
    return station_wind_hour(rows, start=START, acquired_at=START + timedelta(hours=1))


def test_constant_wind_qualifies_on_original_receipts():
    rows = [row(i, i) for i in range(0, 3600, 120)]
    value = measure(rows)
    assert value['observation_policy_sha256'] == POLICY_ID
    assert value['covered_seconds'] == 3600 and value['mean_m_s'] == 1
    assert value['receiver_samples'] == 30 and value['withheld_reason'] is None


@pytest.mark.parametrize('barrier', [row(60), row(60, 0, status='stale'), row(60, 50, radio=False)])
def test_disappearance_truncates_previous_support_then_recovers(barrier):
    value = measure([row(0, 0), row(30, 0), barrier, row(90, 90), row(119, 90)])
    assert value['covered_seconds'] == 150
    assert value['mean_m_s'] is None and value['receiver_samples'] == 2


def test_poll_does_not_move_expiry_and_left_carry_clipped():
    value = measure([row(-10, -60), row(40, -60), row(180, 180)])
    assert value['covered_seconds'] == 180


def test_epoch_transition_withholds_even_if_full():
    rows = [row(i, i, epoch=EPOCH if i < 1800 else NEXT_EPOCH) for i in range(0, 3600, 60)]
    value = measure(rows)
    assert value['withheld_reason'] == 'mixed_stream_epochs' and value['mean_m_s'] is None


@pytest.mark.parametrize('rows', [[row(0, 0), row(10, 0, speed=3)], [row(0, 0), row(10), row(20, 0)],
                                  [row(30, 30), row(29, 29)]])
def test_conflict_or_regression_refused(rows):
    with pytest.raises(ValueError):
        measure(rows)


def test_empty_window_has_explicit_missing_status():
    result = measure([])
    assert result['withheld_reason'] == 'insufficient_coverage' and result['source_rows'] == 0


def test_acquisition_window_rejects_late_or_premature_read():
    for offset in (timedelta(minutes=59), timedelta(days=7, hours=1, microseconds=1)):
        with pytest.raises(ValueError):
            station_wind_hour([], start=START, acquired_at=START+offset)


def test_new_sample_cannot_predate_poll_that_still_reported_previous_sample():
    with pytest.raises(ValueError, match='predates preceding'):
        measure([row(0, 0), row(60, 0), row(90, 40)])


def test_threshold_is_inclusive():
    full = [row(i, i) for i in range(180, 3600, 60)]
    assert measure(full)['covered_seconds'] == 3420
    assert measure(full)['mean_m_s'] == 1
    assert measure([row(181, 181), *full[1:]])['mean_m_s'] is None


def test_jdbc_reader_releases_cursor_and_connection_after_partial_consumption():
    from unittest.mock import MagicMock
    from weather_learning.station_wind_history import station_snapshot_rows
    connection = MagicMock()
    setup, source = [MagicMock() for _ in range(2)]
    connection.cursor.side_effect = [setup, source]
    setup.__enter__.return_value.fetchall.return_value = [(7,)]
    stream = source.__enter__.return_value
    stream.__iter__.return_value = [(START,'{}'),(START + timedelta(seconds=1),'{}')]
    with station_snapshot_rows(lambda:connection, start=START) as rows:
        assert next(rows) == (START.isoformat(), '{}')
    connection.set_session.assert_called_once_with(readonly=True, autocommit=False, isolation_level='REPEATABLE READ')
    connection.close.assert_called_once()
    source.__exit__.assert_called_once()
    query, bounds = stream.execute.call_args.args
    assert 'public.item0007' in query and 'LIMIT 8193' in query
    assert bounds == (START-timedelta(seconds=120), START+timedelta(hours=1))


def test_bad_jdbc_mapping_closes_connection_before_reading_data():
    from unittest.mock import MagicMock
    from weather_learning.station_wind_history import station_snapshot_rows
    db = MagicMock()
    db.cursor.return_value.__enter__.return_value.fetchall.return_value = [(1,), (2,)]
    with pytest.raises(ValueError, match='unique station'):
        with station_snapshot_rows(lambda:db, start=START):
            pytest.fail('invalid table mapping accepted')
    db.close.assert_called_once()


def test_acquire_replays_and_preserves_first_archive(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from weather_learning import station_wind_history as history
    stamps = [START + timedelta(hours=2), START + timedelta(hours=2, seconds=3)]
    source = [row(i, i) for i in range(0, 3600, 120)]
    monkeypatch.setattr(history, 'station_snapshot_rows', lambda factory, start: nullcontext(iter(source)))
    entry, measured = history.acquire_station_hour(tmp_path, START, connection_factory=None, clock=iter(stamps).__next__)
    assert entry['acquired_from'] == stamps[0].isoformat()
    assert entry['acquired_until'] == stamps[1].isoformat()
    assert entry['rows']['jdbc_rows'] == len(source)
    assert measured == history.archived_station_hour(tmp_path, entry)
    assert measured['mean_m_s'] == 1
    with pytest.raises(FileExistsError):
        history.acquire_station_hour(tmp_path, START, connection_factory=None, clock=lambda: stamps[-1])


def test_acquire_withholds_gaps_and_refuses_late_completion(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from weather_learning import station_wind_history as history
    limit = START + timedelta(days=7, hours=1)
    monkeypatch.setattr(history, 'station_snapshot_rows', lambda factory, start: nullcontext(iter([])))
    folder = tmp_path / 'empty'
    folder.mkdir(mode=0o700)
    _, measured = history.acquire_station_hour(folder, START, connection_factory=None, clock=lambda: limit)
    assert measured['withheld_reason'] == 'insufficient_coverage' and measured['mean_m_s'] is None
    with pytest.raises(ValueError, match='clock'):
        history.acquire_station_hour(tmp_path, START, connection_factory=None,
                                     clock=iter([limit, limit+timedelta(seconds=1)]).__next__)
