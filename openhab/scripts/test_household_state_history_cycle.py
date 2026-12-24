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

    def test_native_unavailable_observation_is_a_retained_gap_barrier(self):
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d)
            s=self.observed(value=None,reason='native_disconnected')
            a=record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            b=record_snapshot_facts(s,store=store,available_at=LATER,guard=lambda:None)
            self.assertEqual(store.count(),1);self.assertEqual(a['fact_ids'],b['fact_ids'])
            row=store.read_as_known(keys=[spec()['key']],as_of=NOW,known_at=LATER)[0]
            self.assertIsNone(row['value']);self.assertEqual(row['reason'],'native_disconnected')
            self.assertEqual(row['event_at'],NOW);self.assertEqual(row['available_at'],ENTERED)
            self.assertEqual(row['source_ref'],receipt()['source_ref'])

    def test_missing_native_sample_prevents_a_complete_demand_day_label(self):
        from datetime import datetime,timedelta,timezone
        from household.state_fields import build_household_snapshot
        from household.episodes import build_demand_days
        from test_household_state_episodes import KEY
        start=datetime(2026,10,31,6,tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d)
            for minute in list(range(0,24*60+1,60))+[30]:
                at=(start+timedelta(minutes=minute)).isoformat()
                raw={**receipt(),'observed_at':at,'received_at':at,'available_at':at,'valid_until':(start+timedelta(minutes=minute,seconds=3601)).isoformat(),
                     'source_ref':identity({'minute':minute}),'value':None if minute==30 else 1000}
                if minute==30:raw['reason']='native_disconnected'
                field=normalize_observation(raw,field_spec={**spec(),'key':KEY,'unit':'W','max_age_seconds':3600},available_at=at)
                s=build_household_snapshot(observations=[field],estimates=[],entity_registry={'epoch':'e1'},operating_context={},as_of=at,known_at=at,
                    temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64).to_dict()
                record_snapshot_facts(s,store=store,available_at=at,guard=lambda:None)
            known='2026-11-01T07:00:00Z'
            rows=store.read_as_known(keys=[KEY],as_of=known,known_at=known)
            result=build_demand_days(samples=rows,key=KEY,first_day='2026-10-31',day_count=1,known_at=known,maximum_gap_seconds=3600)[0]
            self.assertTrue(result['censored']);self.assertIsNone(result['target'])
            self.assertIn('unqualified_observation',result['censor_reasons'])

    def test_wrapper_expiry_does_not_create_a_new_native_gap_event(self):
        from household.state_fields import build_household_snapshot
        with tempfile.TemporaryDirectory() as d:
            store=HistoryStore(d);s=self.observed()
            record_snapshot_facts(s,store=store,available_at=ENTERED,guard=lambda:None)
            expired=build_household_snapshot(observations=list(s['fields'].values()),estimates=[],entity_registry=s['entity_registry'],operating_context=s['operating_context'],
                as_of='2026-10-31T12:05:00Z',known_at='2026-10-31T12:05:00Z',temporal_policy=s['temporal_policy'],code_revision=s['code_revision'],config_revision=s['config_revision']).to_dict()
            report=record_snapshot_facts(expired,store=store,available_at='2026-10-31T12:05:00Z',guard=lambda:None)
            self.assertEqual(store.count(),1);self.assertEqual(report['fact_ids'],[])
            self.assertEqual(report['omitted'][spec()['key']],'expired_source')
