"""Offline fixtures. No installed credentials, scripts or Item requests."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import check_household_rule_bindings as audit

TABLE = """val key = Input.state.toString
var result = "none"
switch key {
 case 'X': result = "one"
 case "Y": result = 'two'
}
Output.postUpdate(result)"""


class Bindings(unittest.TestCase):
    def test_table(self):
        self.assertEqual(audit.check_table(TABLE, ['Input', 'Output'], ['Other']), 2)
        for item in ['Input', 'Output']:
            with self.assertRaises(ValueError):
                audit.check_table(TABLE, ['Input', 'Output'], [item])
            with self.assertRaises(ValueError):
                audit.check_table(TABLE, [item], [])

    def test_wrong_structure(self):
        for bad in [TABLE + ' extra', TABLE.replace('result)', 'key)'),
                    TABLE.replace('Output.', 'items.getItem(key).'),
                    TABLE.replace('case', 'default'), TABLE.replace('case', '/* */case'),
                    TABLE.replace('result = "one"', 'result = dynamic'),
                    TABLE.replace('Input', 'Output'), TABLE * 100]:
            with self.assertRaises(ValueError):
                audit.check_table(bad, ['Input', 'Output'], [])

    def test_reviewed_bindings_expire(self):
        names = sorted(f'Item_{i}' for i in range(36))
        with patch.object(audit, 'NAMES', sha256('\n'.join(names).encode()).hexdigest()):
            records = [dict(content=k, group=g, parsed=True,
                            local=[dict(pos=p, basis='partial', candidates=names) for p in positions])
                       for k, (g, positions) in audit.REVIEWED.items()]
            sites = {(k, p) for k, (_, positions) in audit.REVIEWED.items() for p in positions}
            self.assertEqual(audit.reviewed_sites(names, records, sites), sites)
            with self.assertRaises(ValueError):
                audit.reviewed_sites(['New'] + names[1:], records, sites)
            with self.assertRaises(ValueError):
                audit.reviewed_sites(names, records, set())
            with self.assertRaises(ValueError):
                audit.reviewed_sites(names, records[1:], sites)
            records[0]['local'] *= 2
            with self.assertRaises(ValueError):
                audit.reviewed_sites(names, records, sites)

    def test_reference_rules(self):
        root = Path(__file__).resolve().parents[1]
        for name in ('night-load-owner.js', 'southoutlet-cycle-installed.js'):
            content = (root/'openhab/rules'/name).read_bytes()
            key = sha256(content).hexdigest()
            group, offsets = audit.REVIEWED[key]
            self.assertEqual(group, 'rules')
            for pos in offsets:
                self.assertTrue(content.decode()[pos:].startswith('items.getItem('))

    def test_supervision_template(self):
        from services.lorawan.generate_openhab import generate
        config = generate(SimpleNamespace(devices={}), dict(host='', port=1, username='', password=''))
        body = config['automation/js/earthship-sensor-supervision.js']
        self.assertEqual(sha256(body.encode()).hexdigest(), audit.SUPERVISION)


if __name__ == '__main__':
    unittest.main()
