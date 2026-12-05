import tempfile,unittest
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from household.state_history import HistoryStore
from household.codec import identity

def fact(at='2026-10-31T10:00:00+00:00',available='2026-10-31T11:00:00+00:00',**kw):
    v=dict(schema='earthship-household-history-fact/v1',key='shades/front/position/feedback',event_at=at,available_at=available,source_ref='a'*64,value=None,reason='unknown',**kw)
    return {**v,'fact_id':identity(v)}
class History(unittest.TestCase):
    def test_streamed_index_digest_matches_previous_canonical_bytes_across_pages(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(directory)
            origin = datetime(2026, 10, 31, 10, tzinfo=timezone.utc)
            events = [fact(at=(origin + timedelta(seconds=index)).isoformat()) for index in range(520)]
            for start in range(0, len(events), 256):
                store.append_facts(events[start:start + 256])
            with store._connection() as db:
                rows = db.execute('SELECT id,key,event_at,available_at,kind FROM facts ORDER BY id').fetchall()
                sources = db.execute('SELECT source_key,event_id FROM source_keys ORDER BY source_key').fetchall()
            self.assertEqual(store.references()['event_watermark'], identity({'facts': rows, 'source_keys': sources}))

    def test_history_capacity_extends_only_the_bound_ledger(self):
        from household import state_history

        with tempfile.TemporaryDirectory() as directory, patch.object(state_history, 'MAX_OBJECTS', 2):
            store = HistoryStore(directory)
            events = [fact(), fact(at='2026-10-31T10:01:00Z'), fact(at='2026-10-31T10:02:00Z')]
            store.append_facts(events[:2])
            before = store.references()
            with self.assertRaisesRegex(ValueError, 'object-count'):
                store.append_fact(events[2])
            path = Path(directory) / state_history.HISTORY_CAPACITY_FILE
            profile = dict(schema='earthship-household-history-capacity/v1', max_originals=3,
                           max_original_bytes=16 * 1024**2, max_index_bytes=32 * 1024**2)
            path.write_text(json.dumps(profile))
            path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, 'capacity changed'):
                store.count()
            enlarged = HistoryStore(directory)
            self.assertEqual(enlarged.references(), before)
            enlarged.append_fact(events[2])
            reader = HistoryStore(directory, read_only=True)
            self.assertEqual(reader.count(), 3)
            self.assertEqual(reader.max_bytes, 16 * 1024**2)
            self.assertEqual(reader.max_index_bytes, 32 * 1024**2)
            with enlarged._connection() as db:
                page_size = db.execute('PRAGMA page_size').fetchone()[0]
                self.assertEqual(db.execute('PRAGMA max_page_count').fetchone()[0], 32 * 1024**2 // page_size)

    def test_history_capacity_refuses_conflicting_or_unbounded_authority(self):
        from household import state_history

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / state_history.HISTORY_CAPACITY_FILE
            profile = dict(schema='earthship-household-history-capacity/v1', max_originals=16384,
                           max_original_bytes=16 * 1024**2, max_index_bytes=16 * 1024**2)
            path.write_text(json.dumps(profile))
            path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, 'one household history capacity authority'):
                HistoryStore(directory, max_bytes=16 * 1024**2)
            path.write_text(json.dumps(dict(profile, max_originals=32769)))
            with self.assertRaisesRegex(ValueError, 'exceeds bounded profile'):
                HistoryStore(directory)

    def test_batch_verifies_and_writes_index_once_with_identical_results(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as batch_directory:
            sequential = HistoryStore(directory)
            batch = HistoryStore(batch_directory)
            events = [fact(), fact(at='2026-10-31T10:01:00Z'), fact()]
            expected = [sequential.append_fact(event) for event in events]
            with (patch.object(batch, '_verify_index', wraps=batch._verify_index) as verify,
                  patch.object(batch, '_write_binding', wraps=batch._write_binding) as write):
                self.assertEqual(batch.append_facts(events), expected)
                self.assertEqual(verify.call_count, 1)
                self.assertEqual(write.call_count, 1)
            self.assertEqual(batch.references(), sequential.references())
            for identifier in set(expected):
                path = identifier + '.json'
                self.assertEqual((batch.originals / path).read_bytes(),
                                 (sequential.originals / path).read_bytes())

    def test_interrupted_batch_recovers_linked_prefix_with_original_clocks(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(directory)
            events = [fact(), fact(at='2026-10-31T10:01:00Z')]
            linked = store.originals / (events[0]['fact_id'] + '.json')
            def guard():
                if linked.exists():
                    raise TimeoutError('test interruption after linking the first original')
            with self.assertRaises(TimeoutError):
                store.append_facts(events, guard=guard)
            recovered = HistoryStore(directory)
            query = dict(keys=[events[0]['key']], as_of=events[0]['available_at'],
                         known_at=events[0]['available_at'])
            self.assertEqual(recovered.read_as_known(**query), events[:1])
            recovered.append_facts(events)
            self.assertEqual(recovered.read_as_known(**query), events)

    def test_late_report_not_known_earlier(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(directory)
            original = fact()
            store.append_fact(original)
            window = dict(keys=[original['key']], as_of=original['event_at'])
            self.assertEqual(store.read_as_known(**window, known_at=original['event_at']), [])
            self.assertEqual(store.read_as_known(**window, known_at=original['available_at']), [original])

    def test_ack_not_physical_action(self):
        from household.action_history import import_operator_feedback

        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(directory)
            at = '2026-10-31T11:00:00+00:00'
            record = dict(event_id='entry1', episode_id='b'*64, recommendation_id='c'*64,
                          kind='acknowledge', at=at, origin='operator')
            import_operator_feedback(record, source_ref=identity(record), store=store, guard=lambda: None)
            fields, = store.read_as_known(keys=['human_advice'], as_of=at, known_at=at)
            self.assertEqual(fields['event_kind'], 'acknowledged')
            fields.pop('event_id')
            fields['confirmed_value'] = 50
            with self.assertRaisesRegex(ValueError, 'physical action cannot be inferred'):
                store.append_action_event(dict(fields, event_id=identity(fields)))
            self.assertEqual(store.count(), 1)

    def test_append_correction_preserves_original(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(directory)
            original = fact()
            correction = fact(at='2026-10-31T10:01:00+00:00', supersedes_id=original['fact_id'])
            store.append_fact(original)
            store.append_fact(correction)
            query = dict(keys=[original['key']], as_of=correction['event_at'], known_at=correction['available_at'])
            self.assertEqual(store.read_as_known(**query), [original, correction])

    def test_distinct_unchanged_observations_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(directory)
            store.append_fact(fact())
            store.append_fact(fact(at='2026-10-31T10:00:01+00:00'))
            self.assertEqual(store.count(), 2)

    def test_index_rebuild_reproduces_history(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(directory)
            original = fact()
            store.append_fact(original)
            expected = store.references()
            (Path(directory) / 'index.sqlite').unlink()
            rebuilt = HistoryStore(directory)
            self.assertEqual(rebuilt.references(), expected)
            query = dict(keys=[original['key']], as_of=original['event_at'], known_at=original['available_at'])
            self.assertEqual(rebuilt.read_as_known(**query), [original])

    def test_replay_duplicate_idempotent(self):
        from household.action_history import import_operator_feedback
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);r={'event_id':'entry1','episode_id':'b'*64,'recommendation_id':'c'*64,'kind':'report_action_taken','at':'2026-10-31T11:00:00Z','origin':'operator'}
            a=import_operator_feedback(r,source_ref=identity(r),store=s,guard=lambda:None);b=import_operator_feedback(r,source_ref=identity(r),store=s,guard=lambda:None)
            self.assertEqual(a,b);self.assertEqual(s.count(),1)
            row=s.read_as_known(keys=['human_advice'],as_of=r['at'],known_at=r['at'])[0]
            self.assertEqual(row['event_kind'],'operator_reported');self.assertIsNone(row['confirmed_value'])

    def test_restart_recovers_interrupted_links_without_changing_original_bytes(self):
        import os
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);f=fact();s.append_fact(f);original=Path(d)/'originals'/(f['fact_id']+'.json');raw=original.read_bytes()
            os.link(original,original.parent/('.pending-'+'a'*32));(Path(d)/'index.sqlite').unlink()
            restarted=HistoryStore(d)
            self.assertEqual(restarted.count(),1);self.assertEqual(original.read_bytes(),raw);self.assertEqual(original.stat().st_nlink,1)
    def test_partial_interrupted_bytes_are_retained_without_becoming_facts(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);p=Path(d)/'originals'/('.pending-'+'b'*32);p.write_bytes(b'{partial');p.chmod(0o600)
            restarted=HistoryStore(d);self.assertEqual(restarted.count(),0)
            self.assertEqual(p.with_name('.interrupted-'+'b'*32).read_bytes(),b'{partial')
    def test_restart_rebuilds_a_complete_fact_missing_its_index_commit(self):
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);s.append_fact(fact())
            with s._connection() as db:db.execute('DELETE FROM facts')
            self.assertEqual(HistoryStore(d).count(),1)
    def test_changed_index_timestamp_cannot_make_a_future_fact_visible(self):
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);f=fact();s.append_fact(f)
            with s._connection() as db:db.execute("UPDATE facts SET available_at='2026-10-31T09:00:00+00:00'")
            with self.assertRaises(ValueError):s.read_as_known(keys=[f['key']],as_of=f['event_at'],known_at=f['event_at'])
            restored=HistoryStore(d)
            self.assertEqual(restored.read_as_known(keys=[f['key']],as_of=f['event_at'],known_at=f['event_at']),[])
    def test_changed_original_cannot_become_an_unverified_training_fact(self):
        from pathlib import Path
        from household.codec import canonical
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);f=fact();s.append_fact(f)
            p=Path(d)/'originals'/(f['fact_id']+'.json');raw=p.read_bytes();p.write_bytes(canonical({**f,'value':100,'reason':None}))
            with self.assertRaises(ValueError):s.read_as_known(keys=[f['key']],as_of=f['available_at'],known_at=f['available_at'])
            self.assertNotEqual(p.read_bytes(),raw)  # Refusal must not rewrite damaged evidence.
    def test_minimal_fact_schema_still_requires_original_event_and_value_semantics(self):
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d)
            for changes in ({'kind':'prediction'},{'key':'temperature'},{'value':70,'reason':'unknown'}):
                original=fact();body={k:v for k,v in {**original,**changes}.items() if k!='fact_id'}
                with self.assertRaises(ValueError):s.append_fact({**body,'fact_id':identity(body)})
    def test_corrupt_owned_index_is_quarantined_and_original_facts_rebuild(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);f=fact();s.append_fact(f);root=Path(d)
            original=(root/'originals'/(f['fact_id']+'.json')).read_bytes()
            damaged=b'not a sqlite database';(root/'index.sqlite').write_bytes(damaged)
            restored=HistoryStore(d);self.assertEqual(restored.count(),1)
            self.assertEqual((root/'originals'/(f['fact_id']+'.json')).read_bytes(),original)
            self.assertEqual(next(root.glob('.corrupt-index-*')).read_bytes(),damaged)
    def test_unmarked_foreign_corrupt_index_is_preserved_and_refused(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'index.sqlite';p.write_bytes(b'other owner data');p.chmod(0o600)
            with self.assertRaisesRegex(ValueError,'owned index marker'):HistoryStore(d)
            self.assertEqual(p.read_bytes(),b'other owner data')
    def test_correction_cannot_rewrite_a_different_entity_or_earlier_knowledge(self):
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);original=fact();s.append_fact(original)
            for changes in ({'key':'shades/other/position/feedback'},{'available_at':'2026-10-31T10:30:00Z'}):
                body={k:v for k,v in {**original,**changes,'supersedes_id':original['fact_id']}.items() if k!='fact_id'}
                with self.assertRaisesRegex(ValueError,'knowledge ordering'):s.append_fact({**body,'fact_id':identity(body)})
