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


class SelectionLineage(unittest.TestCase):
    def setUp(self):
        self.start = '2026-10-31T10:00:00Z'
        self.split = '2026-10-31T22:00:00Z'
        self.end = '2026-11-01T10:00:00Z'
        self.near = dict(source_id='near', target='weather', source_ref='a'*64,
            origin=self.start, available_at='2026-10-31T10:01:00Z', valid_until='2026-10-31T14:00:00Z',
            coverage_start=self.start, coverage_end=self.split, quality='qualified', temperature_f=68)
        self.extended = dict(self.near, source_id='extended', source_ref='b'*64,
            origin='2026-10-31T09:00:00Z', coverage_end=self.end, temperature_f=56)
        self.rule = dict(source_ids=['near','extended'], model_id='native', mode='composite')

    def select(self, *, originals=None, model=None, start=None, end=None):
        return select_forecast_inputs(originals=[self.near,self.extended] if originals is None else originals,
            model_registry={'native': {'selected':True} if model is None else model},
            policy={'products':{'weather':self.rule}}, as_of='2026-10-31T10:02:00Z',
            requested_coverage={'start':start or self.start,'end':end or self.end})

    def test_short_slice_does_not_reselect(self):
        full = self.select()['selected']['weather']
        for start,end,index in ((self.start,self.split,0), (self.split,self.end,1)):
            with self.subTest(start=start):
                view = self.select(start=start,end=end)['selected']['weather']
                self.assertEqual(view['segments'], [full['segments'][index]])
                self.assertEqual(view['sources'], [full['sources'][index]])

    def test_same_interval_same_parent(self):
        first = self.select()
        reverse = self.select(originals=[self.extended,self.near])
        self.assertEqual(reverse, first)
        self.assertEqual([s['source_ref'] for s in first['selected']['weather']['segments']],
                         [self.near['source_ref'], self.extended['source_ref']])

    def test_original_run_identity_retained(self):
        selected = self.select()['selected']['weather']
        self.assertEqual(selected['sources'], [self.near,self.extended])
        self.assertEqual([row['temperature_f'] for row in selected['sources']], [68,56])
        self.assertFalse(selected['joint_probability_qualified'])

    def test_unqualified_model_not_selected(self):
        for changes in ({'selected':False}, {'qualified':False}, {'available_at':'2026-11-01T00:00:00Z'},
                        {'valid_until':'2026-10-31T10:02:00Z'}):
            with self.subTest(changes=changes):
                result = self.select(model={'selected':True, **changes})
                self.assertNotIn('weather',result['selected'])
                self.assertFalse(result['component_status']['weather']['available'])

    def test_invalid_original_not_silent_fallback(self):
        for changes in ({'quality':'invalid'}, {'source_ref':'bad'}, {'available_at':'2026-10-31T09:00:00Z'},
                        {'coverage_end':self.start}):
            with self.subTest(changes=changes):
                result = self.select(originals=[dict(self.near,**changes),self.extended])
                self.assertNotIn('weather', result['selected'])

    def test_no_future_source(self):
        for changes in ({'origin':'2026-10-31T10:03:00Z'}, {'available_at':'2026-10-31T10:03:00Z'}):
            result = self.select(originals=[dict(self.near,**changes)])
            self.assertNotIn('weather', result['selected'])

    def test_conflicting_versions_of_same_source_run_refuse_selection(self):
        for other in (dict(self.near,temperature_f=12), dict(self.near,source_ref='c'*64)):
            for originals in ([self.near,other,self.extended], [self.extended,other,self.near]):
                self.assertNotIn('weather', self.select(originals=originals)['selected'])
        self.assertEqual(self.select(originals=[self.near,self.near,self.extended]), self.select())

    def test_selected_coverage_cannot_be_changed_by_mutating_request(self):
        from household.codec import identity
        coverage = {'start':self.start, 'end':self.end}
        result = select_forecast_inputs(originals=[self.near,self.extended], model_registry={'native':{'selected':True}},
            policy={'products':{'weather':self.rule}}, as_of='2026-10-31T10:02:00Z', requested_coverage=coverage)
        coverage['end'] = self.split
        self.assertEqual(result['coverage']['end'], self.end)
        self.assertEqual(result['selection_id'], identity({k:v for k,v in result.items() if k!='selection_id'}))
