from household.state_storage import MAX_ARCHIVE_BYTES
import tempfile,unittest,copy
from test_household_state_contracts import snapshot,NOW
from household.state_publication import assemble_household_state,publish_household_state,read_current
from household.state_contracts import validate_household_state
class Publication(unittest.TestCase):
    def state(self,previous=None):return assemble_household_state(snapshot=snapshot([]).to_dict(),forecast=None,advisories=None,history={'event_count':0},applicability={},previous_state=previous,now=NOW)
    def test_atomic_commit_and_old_job_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            b=self.state(a);publish_household_state(b,store=d,expected_current_id=a['state_id'],guard=lambda:None)
            with self.assertRaises(ValueError):publish_household_state(a,store=d,expected_current_id=a['state_id'],guard=lambda:None)
            self.assertEqual(read_current(d)['state_id'],b['state_id'])
    def test_waiting_forecast_writer_cannot_overwrite_observation(self):
        from concurrent.futures import ThreadPoolExecutor
        from pathlib import Path
        from threading import Event
        from unittest.mock import patch
        from household.codec import loads
        import household.state_publication as publication

        first = loads(Path('tests/fixtures/shared-state-forecast.json').read_bytes())
        assembly = dict(snapshot=first['snapshot'], forecast=first['forecast'],
                        advisories=None, applicability={}, previous_state=first,
                        now=first['published_at'])
        observation = assemble_household_state(**assembly, history={'event_count': 1})
        stale_forecast = assemble_household_state(**assembly, history={})
        waiting_for_pointer, lock_contended, release = Event(), Event(), Event()
        real_flock = publication.fcntl.flock

        def hold_observation(_state):
            waiting_for_pointer.set()
            if not release.wait(5):
                raise TimeoutError('competing writer did not reach the lock')

        def witness_contention(fd, operation):
            try:
                return real_flock(fd, operation)
            except BlockingIOError:
                lock_contended.set()
                raise

        with tempfile.TemporaryDirectory() as directory, ThreadPoolExecutor(2) as pool:
            publish_household_state(first, store=directory, expected_current_id=None, guard=lambda: None)
            options = dict(store=directory, expected_current_id=first['state_id'], guard=lambda: None)
            with patch.object(publication.fcntl, 'flock', side_effect=witness_contention):
                pending_observation = pool.submit(
                    publish_household_state, observation, **options, before_pointer=hold_observation)
                try:
                    self.assertTrue(waiting_for_pointer.wait(5))
                    pending_forecast = pool.submit(publish_household_state, stale_forecast, **options)
                    self.assertTrue(lock_contended.wait(5))
                    self.assertEqual(read_current(directory), first)
                finally:
                    release.set()
                self.assertEqual(pending_observation.result(timeout=5), observation)
                with self.assertRaisesRegex(ValueError, 'predecessor changed'):
                    pending_forecast.result(timeout=5)
            self.assertEqual(read_current(directory), observation)
            self.assertEqual(observation['forecast']['valid_until'], first['forecast']['valid_until'])
            self.assertFalse((Path(directory)/'objects'/(stale_forecast['state_id'] + '.json')).exists())

    def test_corrupt_root_refused(self):
        a=self.state();a['generation_sequence']=20
        with self.assertRaises(ValueError):validate_household_state(a,now=NOW)
    def test_failed_write_keeps_old(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            def fail():raise OSError('simulated full disk')
            with self.assertRaises(OSError):publish_household_state(self.state(a),store=d,expected_current_id=a['state_id'],guard=fail)
            self.assertEqual(read_current(d),a)
    def test_closed_schema_and_byte_limit(self):
        a=self.state();a['credential']='forbidden'
        with self.assertRaises(ValueError):validate_household_state(a,now=NOW)
    def test_retention_budget_refuses_without_deleting_originals(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            with self.assertRaises(ValueError):publish_household_state(self.state(a),store=d,expected_current_id=a['state_id'],guard=lambda:None,maximum_store_bytes=1)
            self.assertEqual(read_current(d),a)
    def test_disk_reserve_refuses_without_replacing_current(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            with patch('household.state_publication.shutil.disk_usage',return_value=SimpleNamespace(free=32*1024**2)):
                with self.assertRaisesRegex(ValueError,'disk reserve'):publish_household_state(self.state(a),store=d,expected_current_id=a['state_id'],guard=lambda:None)
            self.assertEqual(read_current(d),a)
    def test_unbounded_or_noninteger_budget_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            for budget in (0,True,1.5,MAX_ARCHIVE_BYTES+1):
                with self.assertRaisesRegex(ValueError,'retention budget'):publish_household_state(self.state(),store=d,expected_current_id=None,guard=lambda:None,maximum_store_bytes=budget)
    def test_bank_change_withdraws_storage_without_erasing_independent_pv(self):
        from pathlib import Path
        from household.codec import loads
        from household.state_fields import build_household_snapshot
        fixture=loads(Path('tests/fixtures/shared-state-forecast.json').read_bytes())
        old=fixture['snapshot'];now=fixture['published_at']
        current=build_household_snapshot(observations=[],estimates=[],entity_registry=old['entity_registry'],operating_context={'bank_configuration':{'status':'declared','epoch_id':'changed-bank','nominal_bank_kwh':15.36,'source_ref':'e'*64,'available_at':now}},as_of=now,known_at=now,temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64)
        state=assemble_household_state(snapshot=current,forecast=fixture['forecast'],advisories=None,history={},applicability={},previous_state=None,now=now)
        self.assertFalse(state['applicability']['products']['reported_soc']['available'])
        self.assertNotIn('potential_pv',state['applicability']['products'])
        self.assertEqual(state['forecast'],fixture['forecast'])
    def test_interrupted_object_link_recovers_under_publication_lock(self):
        import os
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            original=Path(d)/'objects'/(a['state_id']+'.json');raw=original.read_bytes();os.link(original,original.parent/('.pending-'+'c'*32))
            b=self.state(a);publish_household_state(b,store=d,expected_current_id=a['state_id'],guard=lambda:None)
            self.assertEqual(read_current(d),b);self.assertEqual(original.read_bytes(),raw);self.assertEqual(original.stat().st_nlink,1)
