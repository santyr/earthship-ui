import tempfile,unittest
from household.state_history import HistoryStore
from household.codec import identity

def fact(at='2026-10-31T10:00:00+00:00',available='2026-10-31T11:00:00+00:00',**kw):
    v=dict(schema='earthship-household-history-fact/v1',key='shades/front/position/feedback',event_at=at,available_at=available,source_ref='a'*64,value=None,reason='unknown',**kw)
    return {**v,'fact_id':identity(v)}
class History(unittest.TestCase):
    def test_late_report_not_known_earlier_and_rebuild(self):
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);f=fact();s.append_fact(f);s.append_fact(f)
            self.assertEqual(s.read_as_known(keys=[f['key']],as_of=f['event_at'],known_at=f['event_at']),[])
            self.assertEqual(len(s.read_as_known(keys=[f['key']],as_of=f['available_at'],known_at=f['available_at'])),1)
            s.rebuild_index();self.assertEqual(s.count(),1)
    def test_ack_not_physical_action(self):
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d)
            with self.assertRaises(ValueError):s.append_action_event(dict(event_kind='acknowledged',confirmed_value=50))
    def test_correction_preserves_original(self):
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);a=fact();b=fact(at='2026-10-31T10:01:00+00:00',supersedes_id=a['fact_id']);s.append_fact(a);s.append_fact(b)
            self.assertEqual(s.count(),2)
    def test_distinct_unchanged_observations_retained(self):
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);s.append_fact(fact());s.append_fact(fact(at='2026-10-31T10:00:01+00:00'))
            self.assertEqual(s.count(),2)
    def test_lost_index_is_rebuilt_on_restart(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            s=HistoryStore(d);s.append_fact(fact());(Path(d)/'index.sqlite').unlink()
            self.assertEqual(HistoryStore(d).count(),1)
    def test_existing_operator_action_report_stays_unconfirmed_and_idempotent(self):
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
