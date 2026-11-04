"""History audits verify originals and never repair or create ledger state."""
from hashlib import sha256
from pathlib import Path
import sqlite3
import tempfile
import unittest

from household.state_history import HistoryStore
from test_household_state_history import fact


def files(directory):
    return {str(p.relative_to(directory)):sha256(p.read_bytes()).hexdigest()
            for p in Path(directory).rglob('*') if p.is_file()}


class ReadOnlyHistory(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'history'
        self.owner = HistoryStore(self.path)
        self.row = fact()
        self.owner.append_fact(self.row)

    def test_verified_query_and_counts_preserve_every_file(self):
        before = files(self.path)
        reader = HistoryStore(self.path, read_only=True)
        result = reader.read_as_known(keys=[self.row['key']], as_of=self.row['event_at'],
            known_at=self.row['available_at'], policy={'limit':1})
        self.assertEqual(result, [self.row])
        self.assertEqual(reader.count(), 1)
        self.assertEqual(reader.references(), self.owner.references())
        self.assertEqual(files(self.path), before)

    def test_missing_directory_or_lock_is_not_created(self):
        missing = self.path/'absent'
        with self.assertRaises((ValueError, FileNotFoundError)):
            HistoryStore(missing, read_only=True)
        self.assertFalse(missing.exists())
        (self.path/'ledger.lock').unlink()
        before = files(self.path)
        with self.assertRaises(FileNotFoundError): HistoryStore(self.path, read_only=True)
        self.assertEqual(files(self.path), before)

    def test_append_and_rebuild_are_refused_before_any_mutation(self):
        reader = HistoryStore(self.path, read_only=True)
        before = files(self.path)
        for action in (lambda:reader.append_fact(fact(at='2026-10-31T10:01:00Z')),
                       reader.rebuild_index):
            with self.assertRaisesRegex(ValueError, 'read.only'): action()
        self.assertEqual(files(self.path), before)

    def test_sql_connection_itself_cannot_write(self):
        reader = HistoryStore(self.path, read_only=True)
        before = files(self.path)
        with reader._connection() as db:
            with self.assertRaises(sqlite3.OperationalError): db.execute('DELETE FROM facts')
        self.assertEqual(files(self.path), before)

    def test_corrupt_index_is_refused_without_quarantine_or_repair(self):
        (self.path/'index.sqlite').write_bytes(b'corrupt index')
        before = files(self.path)
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            HistoryStore(self.path, read_only=True)
        self.assertEqual(files(self.path), before)

    def test_missing_binding_or_table_is_not_rebuilt(self):
        (self.path/'index-digest.json').unlink()
        before = files(self.path)
        with self.assertRaises(FileNotFoundError): HistoryStore(self.path, read_only=True)
        self.assertEqual(files(self.path), before)
        # The ordinary owner can still perform its original recovery workflow.
        HistoryStore(self.path)
        with sqlite3.connect(self.path/'index.sqlite') as db: db.execute('DROP TABLE source_keys')
        before = files(self.path)
        with self.assertRaises(ValueError): HistoryStore(self.path, read_only=True)
        self.assertEqual(files(self.path), before)

    def test_index_tampering_and_modified_original_remain_detected(self):
        with sqlite3.connect(self.path/'index.sqlite') as db:
            db.execute("UPDATE facts SET available_at='2000-01-01T00:00:00+00:00'")
        before = files(self.path)
        with self.assertRaises(ValueError): HistoryStore(self.path, read_only=True)
        self.assertEqual(files(self.path), before)
        self.owner.rebuild_index()
        reader = HistoryStore(self.path, read_only=True)
        source = self.path/'originals'/(self.row['fact_id']+'.json')
        source.write_bytes(source.read_bytes().replace(b'unknown', b'changed'))
        with self.assertRaises(ValueError):
            reader.read_as_known(keys=[self.row['key']], as_of=self.row['event_at'],
                known_at=self.row['available_at'])

    def test_pending_write_and_exclusive_owner_do_not_trigger_recovery(self):
        pending = self.path/'originals'/('.pending-'+'f'*32)
        pending.write_bytes(b'preserve me')
        before = files(self.path)
        with self.assertRaises(ValueError): HistoryStore(self.path, read_only=True)
        self.assertEqual(files(self.path), before)
        pending.unlink()
        with self.owner._lock(exclusive=True):
            with self.assertRaisesRegex(ValueError, 'busy'):
                HistoryStore(self.path, read_only=True)
