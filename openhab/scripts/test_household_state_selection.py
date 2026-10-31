import unittest
from household.forecast_selection import select_forecast_inputs
class Selection(unittest.TestCase):
    def test_explicit_selection_and_future_source_exclusion(self):
        original=dict(source_id='selected',target='weather',source_ref='a'*64,quality='qualified',origin='2026-10-31T10:00:00Z',available_at='2026-10-31T10:01:00Z',valid_until='2026-10-31T14:00:00Z',coverage_start='2026-10-31T10:00:00Z',coverage_end='2026-11-01T10:00:00Z')
        args=dict(originals=[original],model_registry={'native':{'selected':True}},policy={'products':{'weather':{'source_ids':['selected'],'model_id':'native'}}},as_of='2026-10-31T10:02:00Z',requested_coverage={'start':'2026-10-31T10:00:00Z','end':'2026-11-01T10:00:00Z'})
        self.assertTrue(select_forecast_inputs(**args)['component_status']['weather']['available'])
        args['originals']=[{**original,'available_at':'2026-10-31T11:00:00Z'}]
        self.assertFalse(select_forecast_inputs(**args)['component_status']['weather']['available'])
    def test_near_extended_segments_keep_original_parents(self):
        base=dict(target='weather',quality='qualified',available_at='2026-10-31T10:01:00Z',valid_until='2026-10-31T14:00:00Z',coverage_start='2026-10-31T10:00:00Z')
        near={**base,'source_id':'near','source_ref':'a'*64,'origin':'2026-10-31T10:00:00Z','coverage_end':'2026-10-31T22:00:00Z'}
        extended={**base,'source_id':'extended','source_ref':'b'*64,'origin':'2026-10-31T09:00:00Z','coverage_end':'2026-11-03T10:00:00Z'}
        v=select_forecast_inputs(originals=[near,extended],model_registry={'native':{'selected':True}},policy={'products':{'weather':{'source_ids':['near','extended'],'model_id':'native','mode':'composite'}}},as_of='2026-10-31T10:02:00Z',requested_coverage={'start':'2026-10-31T10:00:00Z','end':'2026-11-01T10:00:00Z'})
        segments=v['selected']['weather']['segments'];self.assertEqual([s['source_ref'] for s in segments],['a'*64,'b'*64]);self.assertFalse(v['selected']['weather']['joint_probability_qualified'])
