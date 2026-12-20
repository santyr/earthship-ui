import json
import unittest

from review_mainui_consumers import inventory


class TestInventory(unittest.TestCase):
    def test_cycle_and_shared_widget(self):
        groups = dict(page=[
            dict(uid='privatePage', component='widget:first name', config={'item':'Weather'}),
            dict(uid='second', component='widget:last')],
            widget=[
                dict(uid='first name', slots=[dict(component='widget:last')]),
                dict(uid='last', component='widget:first name', config={'text':'=items.Thermal.state'})])
        result = inventory(groups, ['Weather', 'Thermal'])
        pages = [row for row in result['components'] if row['kind'] == 'page']
        self.assertEqual([x['via_widgets'] for x in pages], [['Thermal'], ['Thermal']])
        self.assertEqual([x['direct'] for x in pages], [['Weather'], []])
        self.assertNotIn('privatePage', json.dumps(result))
        self.assertNotIn('items.', json.dumps(result))
        self.assertFalse(result['retire'])

    def test_unresolved_and_computed(self):
        page = dict(uid='p', component='widget:missing', config={
            'item': '=items[props.item]', 'other':'Weather_today'})
        result = inventory(dict(page=[page], widget=[]), ['Weather'])
        row, = result['components']
        self.assertEqual(row['unresolved_widgets'], 1)
        self.assertEqual(row['expressions'], 1)
        self.assertEqual(row['direct'], [])
        self.assertFalse(result['complete_external_inventory'])

    def test_root_identifier_is_not_a_widget_invocation(self):
        groups = dict(page=[dict(uid='widget:page', component='widget:widget:panel')],
                      widget=[dict(uid='widget:panel', config={'item': 'Weather'})])
        page, widget = inventory(groups, ['Weather'])['components']
        self.assertEqual(page['via_widgets'], ['Weather'])
        self.assertEqual(page['widget_refs'], 1)
        self.assertEqual(widget['widget_refs'], 0)
        self.assertEqual(widget['unresolved_widgets'], 0)

    def test_nested_uid_parameter_remains_a_candidate(self):
        groups = dict(page=[dict(uid='page', config={'uid': 'widget:missing'})],
                      widget=[])
        page, = inventory(groups, [])['components']
        self.assertEqual(page['unresolved_widgets'], 1)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            inventory(dict(page=[{'uid':'p'}]*2, widget=[]), [])


if __name__ == '__main__':
    unittest.main()
