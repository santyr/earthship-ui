import errno
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest.mock import patch
from household.codec import canonical, loads
from test_household_state_contracts import snapshot,NOW
from household.state_publication import assemble_household_state,publish_household_state,read_current
from household.state_contracts import validate_household_state
class Publication(unittest.TestCase):
    def state(self,previous=None):return assemble_household_state(snapshot=snapshot([]).to_dict(),forecast=None,advisories=None,history={'event_count':0},applicability={},previous_state=previous,now=NOW)
    def test_atomic_state_commit(self):
        with tempfile.TemporaryDirectory() as directory, ThreadPoolExecutor(1) as pool:
            first = self.state()
            publish_household_state(first, store=directory, expected_current_id=None, guard=lambda: None)
            next_state = self.state(first)
            waiting, release = Event(), Event()
            def before_pointer(state):
                waiting.set()
                if not release.wait(5):
                    raise TimeoutError('reader did not finish')
            pending = pool.submit(publish_household_state, next_state, store=directory,
                expected_current_id=first['state_id'], guard=lambda: None, before_pointer=before_pointer)
            try:
                self.assertTrue(waiting.wait(5))
                self.assertEqual(read_current(directory), first)
                original = Path(directory)/'objects'/(next_state['state_id'] + '.json')
                self.assertEqual(original.read_bytes(), canonical(next_state))
            finally:
                release.set()
            self.assertEqual(pending.result(timeout=5), next_state)
            self.assertEqual(read_current(directory), next_state)

    def test_old_job_cannot_replace_newer(self):
        with tempfile.TemporaryDirectory() as directory:
            first = self.state()
            publish_household_state(first, store=directory, expected_current_id=None, guard=lambda: None)
            stale = self.state(first)
            newer = assemble_household_state(snapshot=first['snapshot'], forecast=None, advisories=None,
                history={'event_count':1}, applicability={}, previous_state=first, now=NOW)
            publish_household_state(newer, store=directory, expected_current_id=first['state_id'], guard=lambda: None)
            with self.assertRaisesRegex(ValueError, 'predecessor changed'):
                publish_household_state(stale, store=directory, expected_current_id=first['state_id'], guard=lambda: None)
            self.assertEqual(read_current(directory), newer)
            self.assertFalse((Path(directory)/'objects'/(stale['state_id'] + '.json')).exists())
    def test_future_snapshot_cannot_become_an_earlier_publication(self):
        from household.state_fields import build_household_snapshot
        later = '2026-10-31T12:01:00Z'
        for as_of, known_at in ((NOW, later), (later, NOW)):
            with self.subTest(as_of=as_of, known_at=known_at):
                physical = build_household_snapshot(observations=[], estimates=[], entity_registry={'epoch':'e1'},
                    operating_context={}, as_of=as_of, known_at=known_at, temporal_policy={'groups':{}},
                    code_revision='a'*40, config_revision='b'*64)
                with self.assertRaisesRegex(ValueError, 'snapshot clocks'):
                    assemble_household_state(snapshot=physical, forecast=None, advisories=None, history={},
                        applicability={}, previous_state=None, now=NOW)

    def test_restart_does_not_refresh_observation(self):
        from household.state_fields import build_household_snapshot, normalize_observation
        from test_household_state_contracts import receipt, spec
        field = normalize_observation(receipt(), field_spec=spec(), available_at=NOW)
        before = snapshot([field]).to_dict()
        state = assemble_household_state(snapshot=before, forecast=None, advisories=None,
            history={}, applicability={}, previous_state=None, now=NOW)
        with tempfile.TemporaryDirectory() as directory:
            publish_household_state(state, store=directory, expected_current_id=None, guard=lambda: None)
            restored = read_current(directory)['snapshot']
            source = restored['fields'][spec()['key']]
            later = build_household_snapshot(observations=[source], estimates=[],
                entity_registry=restored['entity_registry'], operating_context=restored['operating_context'],
                as_of=source['valid_until'], known_at=source['valid_until'], temporal_policy={'groups':{}},
                code_revision=restored['code_revision'], config_revision=restored['config_revision']).to_dict()
            expired = later['fields'][spec()['key']]
            self.assertIsNone(expired['value'])
            self.assertEqual(expired['reason'], 'expired_source')
            for key in ('observed_at','available_at','valid_until','source_ref'):
                self.assertEqual(expired[key], source[key])
            self.assertEqual(read_current(directory), state)

    def test_corrupt_root_refused(self):
        a=self.state();a['generation_sequence']=20
        with self.assertRaises(ValueError):validate_household_state(a,now=NOW)
    def test_failed_write_keeps_old_id_old_expiry(self):
        first = loads(Path('tests/fixtures/shared-state-forecast.json').read_bytes())
        candidate = assemble_household_state(snapshot=first['snapshot'], forecast=first['forecast'],
            advisories=None, history={}, applicability={}, previous_state=first, now=first['published_at'])
        with tempfile.TemporaryDirectory() as directory:
            publish_household_state(first, store=directory, expected_current_id=None, guard=lambda: None)
            pointer = Path(directory)/'current.json'
            before = pointer.read_bytes()
            with patch('household.state_publication.os.replace', side_effect=OSError(errno.ENOSPC, 'full disk')):
                with self.assertRaises(OSError):
                    publish_household_state(candidate, store=directory, expected_current_id=first['state_id'], guard=lambda: None)
            self.assertEqual(pointer.read_bytes(), before)
            restored = read_current(directory)
            self.assertEqual(restored['forecast']['valid_until'], first['forecast']['valid_until'])
            self.assertEqual(restored['state_id'], first['state_id'])
            self.assertEqual(list(Path(directory).glob('.state-*')), [])
            publish_household_state(candidate, store=directory, expected_current_id=first['state_id'], guard=lambda: None)
            self.assertEqual(read_current(directory), candidate)
    def test_closed_schema_and_byte_limit(self):
        from household.state_contracts import MAX_STATE_BYTES, seal
        state = self.state()
        body = {key:value for key,value in state.items() if key != 'state_id'}
        with self.assertRaisesRegex(ValueError, 'closed read-only state'):
            validate_household_state(seal(dict(body, extra=True), 'state_id'), now=NOW)
        oversized = seal(dict(body, producer_revision='a' * MAX_STATE_BYTES), 'state_id')
        with self.assertRaisesRegex(ValueError, 'exceeds 512 KiB'):
            validate_household_state(oversized, now=NOW)

    def test_public_context_only_accepts_original_snapshot_digest(self):
        from household.codec import identity

        def assemble_with(reference):
            original = snapshot([]).to_dict()
            original['operating_context']['original_snapshot_id'] = reference
            original.pop('snapshot_id')
            original['snapshot_id'] = identity(original)
            return assemble_household_state(snapshot=original, forecast=None, advisories=None,
                history={}, applicability={}, previous_state=None, now=NOW)

        digest = 'f' * 64
        state = assemble_with(digest)
        self.assertEqual(state['snapshot']['operating_context']['original_snapshot_id'], digest)
        for invalid in (None, 'local filename', {'payload': 'private source data'}):
            with self.subTest(reference=invalid), self.assertRaises(ValueError):
                assemble_with(invalid)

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
            for budget in (0,True,1.5,4*1024**3+1):
                with self.assertRaisesRegex(ValueError,'retention budget'):publish_household_state(self.state(),store=d,expected_current_id=None,guard=lambda:None,maximum_store_bytes=budget)
    def test_bank_change_withdraws_storage_without_erasing_independent_pv(self):
        from pathlib import Path
        from household.codec import loads
        from household.state_fields import build_household_snapshot
        fixture=loads(Path('tests/fixtures/shared-state-forecast.json').read_bytes())
        old=fixture['snapshot'];now=fixture['published_at']
        current=build_household_snapshot(observations=[],estimates=[],entity_registry=old['entity_registry'],operating_context={'bank_configuration':{'status':'declared','epoch_id':'changed-bank','nominal_bank_kwh':15.36,'source_ref':'e'*64,'available_at':now}},as_of=now,known_at=now,temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64)
        state=assemble_household_state(snapshot=current,forecast=fixture['forecast'],advisories=fixture['advisories'],history={},applicability={},previous_state=None,now=now)
        self.assertFalse(state['applicability']['products']['reported_soc']['available'])
        self.assertNotIn('potential_pv',state['applicability']['products'])
        self.assertEqual(state['forecast'],fixture['forecast'])

        from household.state_views import openhab_projection
        from household.state_projection_reader import read_openhab_projection
        from household.codec import canonical
        from household.forecast_views import select_state_product
        projection = openhab_projection(state, now=now, version=2)
        observed = read_openhab_projection(canonical(projection), now=now)
        self.assertFalse(observed['advice_available'])
        self.assertFalse(observed['storage_available'])
        self.assertIsNone(projection['advice'])
        self.assertEqual(projection['advisory_id'], fixture['advisories']['advisory_id'])
        self.assertEqual(projection['advice_valid_until'], fixture['advisories']['valid_until'])
        self.assertIsNotNone(select_state_product(state, target='potential_pv', now=now))

    def test_interrupted_object_link_recovers_under_publication_lock(self):
        import os
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            original=Path(d)/'objects'/(a['state_id']+'.json');raw=original.read_bytes();os.link(original,original.parent/('.pending-'+'c'*32))
            b=self.state(a);publish_household_state(b,store=d,expected_current_id=a['state_id'],guard=lambda:None)
            self.assertEqual(read_current(d),b);self.assertEqual(original.read_bytes(),raw);self.assertEqual(original.stat().st_nlink,1)
