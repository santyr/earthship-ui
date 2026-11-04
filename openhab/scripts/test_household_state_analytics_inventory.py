from datetime import datetime
from copy import deepcopy
import pytest
from household.state_analytics_inventory import capture
from test_household_state_archive_analytics import evidence


class Database:
    def __init__(self, rows, at):
        self.rows = rows; self.at = at; self.closed = False; self.queries = []
        self.readonly = 'on'; self.isolation = 'repeatable read'
    def get_transaction_status(self): return 0
    def set_session(self, **kw): self.session = kw
    def cursor(self): return self
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def execute(self, sql, params=None):
        self.queries.append(sql); self.sql = sql; self.params = params
        assert sql.startswith(('SELECT', 'SET LOCAL', 'SHOW'))
    def fetchone(self):
        return ((self.readonly,) if self.sql == 'SHOW transaction_read_only' else
                (self.isolation,) if self.sql == 'SHOW transaction_isolation' else (self.at,))
    def fetchall(self): return [r for r in self.rows if self.params[2] is None or r[0] > self.params[2]][:16]
    def close(self): self.closed = True


@pytest.fixture
def db(evidence):
    _, snapshot, _ = evidence; row = snapshot['roots'][0]
    at = datetime.fromisoformat(row['published_at'])
    marker = dict(schema='earthship-shared-analytics-marker/v1', projection=row['projection'])
    return Database([(i, at, at, at, None, None, deepcopy(marker)) for i in range(1, 34)],
                    datetime.fromisoformat(snapshot['snapshot_at']))


def test_complete_keyset_census_keeps_original_wires_and_closes(db):
    pages = []; result = capture(lambda: db, consume=pages.append)
    assert result['rows'] == 33 and [len(p['rows']) for p in pages] == [16, 16, 1]
    assert [r['database_locator']['snapshot_id'] for p in pages for r in p['rows']] == list(range(1, 34))
    assert pages[0]['rows'][0]['projection'] == db.rows[0][-1]['projection']
    assert result['complete_source_metric_at_snapshot'] and not result['collection_authorized']
    assert not result['future_consumer_inventory_complete'] and db.closed
    assert db.session == dict(readonly=True, autocommit=False, isolation_level='REPEATABLE READ')


@pytest.mark.parametrize('failure', ['readonly', 'isolation', 'payload', 'clock', 'callback', 'mutation', 'bound', 'guard'])
def test_failure_never_returns_a_complete_census_and_closes(db, failure, monkeypatch):
    import household.state_analytics_inventory as module
    if failure == 'readonly': db.readonly = 'off'
    if failure == 'isolation': db.isolation = 'read committed'
    if failure == 'payload': db.rows[-1] = (*db.rows[-1][:-1], None)
    if failure == 'clock': db.rows[-1] = (*db.rows[-1][:3], datetime.fromisoformat('2099-01-01T00:00:00+00:00'), *db.rows[-1][4:])
    if failure == 'bound': monkeypatch.setattr(module, 'MAX_ROWS', 16)
    calls = []
    def consume(page):
        calls.append(page)
        if failure == 'callback': raise ValueError('disk failure')
        if failure == 'mutation': page['rows'].clear()
    def guard():
        if failure == 'guard' and calls: raise ValueError('deadline')
    with pytest.raises(ValueError): capture(lambda: db, consume=consume, guard=guard)
    assert db.closed


def test_empty_snapshot_is_complete_but_not_collection_authority(db):
    db.rows = []; result = capture(lambda: db, consume=lambda _: pytest.fail('empty page'))
    assert result['rows'] == 0 and result['page_sha256'] == [] and db.closed


def test_invalid_nonpositive_key_is_not_silently_omitted(db):
    db.rows.insert(0, (0, *db.rows[0][1:]))
    with pytest.raises(ValueError, match='increasing database keys'):
        capture(lambda: db, consume=lambda _: pytest.fail('invalid key was skipped'))
    assert db.closed
