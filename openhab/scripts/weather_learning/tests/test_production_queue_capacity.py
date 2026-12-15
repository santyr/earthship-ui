"""Exercise the durable weather score allowance without allocating the real ceiling."""
from types import SimpleNamespace
import sqlite3

import pytest

from household.shared_weather_queue import SharedWeatherQueue, shared_weather_scope
from weather_learning import production_queue as storage


@pytest.mark.parametrize('shared', [False, True])
def test_existing_score_store_gets_same_space_from_both_queue_readers(tmp_path, shared):
    state = SimpleNamespace(root=tmp_path)
    queue = (SharedWeatherQueue(state, tmp_path / 'household') if shared
             else storage.ProductionQueue(state))
    assert queue.db == tmp_path / 'production-scores.sqlite3'
    for _ in range(2):
        with queue.connect() as db:
            cap = db.execute('PRAGMA max_page_count').fetchone()[0]
            page = db.execute('PRAGMA page_size').fetchone()[0]
            assert cap * page == 768 * 1024**2
            assert db.execute('PRAGMA cache_size').fetchone() == (-2048,)
            assert db.execute('PRAGMA synchronous').fetchone() == (2,)


def test_full_database_and_incompatible_readers_preserve_accepted_scores(tmp_path, monkeypatch):
    state = SimpleNamespace(root=tmp_path)
    queue = SharedWeatherQueue(state, tmp_path / 'household')
    with queue.connect() as db:
        db.execute("INSERT INTO shared_weather_scores VALUES ('scope','retained','captured')")
        count = db.execute('PRAGMA page_count').fetchone()[0]
        size = db.execute('PRAGMA page_size').fetchone()[0]
    # Bound the real sqlite engine in pages on a tiny database.
    monkeypatch.setattr(storage, 'MAX_DATABASE_BYTES', count * size)
    with pytest.raises(sqlite3.OperationalError) as failure:
        with queue.connect() as db:
            db.execute("INSERT INTO shared_weather_scores VALUES ('scope','later',zeroblob(?))", (4 * size,))
    assert failure.value.sqlite_errorcode == sqlite3.SQLITE_FULL
    with queue.connect() as db:
        assert db.execute('SELECT id,body FROM shared_weather_scores').fetchall() == [('retained','captured')]
    monkeypatch.setattr(storage, 'MAX_DATABASE_BYTES', (count + 12) * size)
    with queue.connect() as db:
        db.execute("INSERT INTO shared_weather_scores VALUES ('scope','later',zeroblob(?))", (4 * size,))
    monkeypatch.setattr(storage, 'MAX_DATABASE_BYTES', count * size)
    with pytest.raises(ValueError, match='production database capacity exceeded'):
        storage.ProductionQueue(state)
    monkeypatch.setattr(storage, 'MAX_DATABASE_BYTES', (count + 12) * size)
    with storage.ProductionQueue(state).connect() as db:
        assert db.execute('SELECT id,length(body) FROM shared_weather_scores ORDER BY id').fetchall() == [
            ('later', 4 * size), ('retained', 8)]


def test_capacity_does_not_change_metric_or_deadline_identity(monkeypatch):
    prior = (storage._producer(), shared_weather_scope('a' * 64), storage.CONTRACT_SHA256)
    monkeypatch.setattr(storage, 'MAX_DATABASE_BYTES', 512 * 1024**2)
    assert (storage._producer(), shared_weather_scope('a' * 64), storage.CONTRACT_SHA256) == prior
    assert storage.CONTRACT['arrival_allowance_days'] == 7
    assert storage.CONTRACT['maximum_label_attempts'] == 48


def test_independent_disk_free_floor_still_applies(tmp_path, monkeypatch):
    monkeypatch.setattr(storage.shutil, 'disk_usage', lambda _: SimpleNamespace(free=32*1024**2-1))
    with pytest.raises(ValueError, match='disk headroom exhausted'):
        storage.ProductionQueue(SimpleNamespace(root=tmp_path))
