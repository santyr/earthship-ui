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
