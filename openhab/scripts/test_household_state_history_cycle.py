"""Synthetic source events and ingestion clocks; no device or provider reads."""
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from household.codec import identity
from household.state_history import HistoryStore
from household.action_history import record_snapshot_facts
from household.state_fields import normalize_observation
from test_household_state_contracts import snapshot,spec,receipt,NOW

ENTERED='2026-10-31T12:00:10+00:00'
LATER='2026-10-31T12:00:20+00:00'

class HistoryCycle(unittest.TestCase):
    def observed(self,**changes):return snapshot([normalize_observation({**receipt(),**changes},field_spec=spec(),available_at=NOW)]).to_dict()
    def test_ingestion_does_not_backdate_new_interpretation_or_refresh_event(self):
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d);s=self.observed();report=record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            self.assertEqual(report['references']['event_count'],1)
            self.assertEqual(store.read_as_known(keys=[spec()['key']],as_of=NOW,known_at=NOW),[])
            value=store.read_as_known(keys=[spec()['key']],as_of=NOW,known_at=ENTERED)[0]
            self.assertEqual(value['event_at'],NOW);self.assertEqual(value['available_at'],ENTERED)
    def test_repeated_delivery_retains_first_available_clock_and_one_original(self):
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d);s=self.observed()
            a=record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            original=(Path(d)/'originals'/(a['fact_ids'][0]+'.json')).read_bytes()
            b=record_snapshot_facts(s,store=store,available_at=LATER,guard=lambda:None)
            self.assertEqual(a['fact_ids'],b['fact_ids']);self.assertEqual(a['references'],b['references'])
            self.assertEqual(store.count(),1);self.assertEqual((Path(d)/'originals'/(a['fact_ids'][0]+'.json')).read_bytes(),original)
    def test_reentry_cannot_claim_it_was_available_before_first_interpretation(self):
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d);s=self.observed();record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            with self.assertRaisesRegex(ValueError,'backdated'):record_snapshot_facts(s,store=store,available_at=NOW,guard=lambda:None)
    def test_distinct_native_observations_of_unchanged_value_remain_distinct(self):
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d);s=self.observed();record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            f=normalize_observation({**receipt(),'observed_at':'2026-10-31T11:59:59Z','source_ref':'c'*64},field_spec=spec(),available_at=NOW)
            record_snapshot_facts(snapshot([f]).to_dict(),store=store,available_at=LATER,guard=lambda:None)
            self.assertEqual(store.count(),2)
    def test_unavailable_native_clock_is_explicitly_omitted_not_fabricated(self):
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d);s=self.observed(value=None,reason='native_observation_clock_unavailable',observed_at=None)
            report=record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            self.assertEqual(store.count(),0);self.assertEqual(report['omitted'][spec()['key']],'native_observation_clock_unavailable')
    def test_index_manifest_crash_recovers_from_originals_without_changing_clocks(self):
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d);s=self.observed()
            with patch.object(store,'_write_binding',side_effect=OSError('simulated crash after index commit')):
                with self.assertRaises(OSError):record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            restored=HistoryStore(d)
            row=restored.read_as_known(keys=[spec()['key']],as_of=NOW,known_at=ENTERED)[0]
            self.assertEqual(row['available_at'],ENTERED);self.assertEqual(row['event_at'],NOW);self.assertEqual(restored.count(),1)
    def test_changed_payload_for_same_original_source_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d);s=self.observed();record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            with self.assertRaisesRegex(ValueError,'source sequence'):record_snapshot_facts(self.observed(value=71),store=store,available_at=LATER,guard=lambda:None)
