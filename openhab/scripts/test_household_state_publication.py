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


class PublicationStatusParity(unittest.TestCase):
    def assemble(self, applicability, forecast=None):
        return assemble_household_state(
            snapshot=snapshot([]).to_dict(), forecast=forecast, advisories=None,
            history={}, applicability=applicability, previous_state=None, now=NOW)

    def test_malformed_product_status_is_refused_even_without_forecast(self):
        for products in (None, [], {'storage': True},
                         {'storage': {'available': 1, 'reason': None}},
                         {'storage': {'available': False, 'reason': None}},
                         {'storage': {'available': True, 'reason': 'old_reason'}},
                         {'storage': {'available': False, 'reason': 'free text'}},
                         {'storage': {'available': False, 'reason': 'a'*97}},
                         {'storage': {'available': False, 'reason': 'missing', 'details': {}}},
                         {'raw output': {'available': True, 'reason': None}}):
            with self.subTest(products=products), self.assertRaises(ValueError):
                self.assemble({'products': products})

    def test_explicit_unavailable_is_preserved(self):
        links = {'products': {'storage': {'available': False, 'reason': 'missing_bank'}}}
        self.assertEqual(self.assemble(links)['applicability'], links)

    def test_absent_forecast_does_not_allow_untyped_links(self):
        for links in ({'same_snapshot': 1}, {'current_snapshot_id': []},
                      {'forecast_input_snapshot_id': 'unspecified'}):
            with self.subTest(links=links), self.assertRaises(ValueError):
                self.assemble(links)

    def test_invalid_metadata_cannot_replace_current_even_when_resealed(self):
        from household.state_contracts import seal
        with tempfile.TemporaryDirectory() as store:
            current = self.assemble({})
            publish_household_state(current, store=store, expected_current_id=None, guard=lambda: None)
            for key, value in (
                    ('learning_status', {'promotion_allowed': False, 'reason': {'raw': []}}),
                    ('component_status', {'history': {'available': True, 'reason': 'stale'}}),
                    ('applicability', {'products': {'thermal': {'available': False, 'reason': []}}}),
                    ('history', {'event_count': 2**53}), ('generation_sequence', 2**53)):
                candidate = dict(current, generation_sequence=2, previous_state_id=current['state_id'])
                candidate[key] = value
                del candidate['state_id']
                candidate = seal(candidate, 'state_id')
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'public status'):
                    publish_household_state(candidate, store=store, expected_current_id=current['state_id'],
                                            guard=lambda: None)
                self.assertEqual(read_current(store), current)

    def test_bundle_status_uses_same_rules_as_root(self):
        from pathlib import Path
        from household.codec import loads
        from household.forecast_contracts import seal_bundle
        fixture = loads(Path('tests/fixtures/shared-state-forecast.json').read_bytes())
        bundle = fixture['forecast']
        del bundle['bundle_id']
        bundle['component_status'] = {'thermal': {'available': False, 'reason': ['raw']}}
        with self.assertRaisesRegex(ValueError, 'public status'):
            assemble_household_state(
                snapshot=fixture['snapshot'], forecast=seal_bundle(bundle), advisories=None,
                history={}, applicability={}, previous_state=None, now=fixture['published_at'])

    def test_product_metadata_is_checked_before_publication(self):
        from pathlib import Path
        from household.codec import loads
        from household.forecast_contracts import seal_bundle, seal_product
        fixture = loads(Path('tests/fixtures/shared-state-forecast.json').read_bytes())
        bundle = fixture['forecast']
        del bundle['bundle_id']
        original = bundle['products'][0]
        del original['product_id']
        for changes in (
                {'model_id': {}}, {'unit': ''}, {'physical_scope': '🌡'*65},
                {'quality': 'unavailable', 'reason': 'free text'},
                {'uncertainty': {'qualification': [], 'assumptions': {}}},
                {'uncertainty': {'qualification': 'initial', 'assumptions': {'bank_epoch_id': []}}},
                {'uncertainty': {'qualification': 'initial', 'assumptions': {'charge_completion_modeled': 0}}}):
            with self.subTest(keys=changes.keys()):
                bundle['products'] = [seal_product({**original, **changes})]
                invalid = seal_bundle(bundle)
                with self.assertRaisesRegex(ValueError, 'public status'):
                    assemble_household_state(
                        snapshot=fixture['snapshot'], forecast=invalid, advisories=None,
                        history={}, applicability={}, previous_state=None, now=fixture['published_at'])
