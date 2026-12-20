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

    def test_review_manifest(self):
        self.assertFalse(set(audit.HANDLERS) & set(audit.LOCAL_CALLERS))
        self.assertEqual(sum(len(x[-1]) for x in audit.HANDLERS.values()), 8)
        self.assertEqual(sum(map(len, audit.LOCAL_CALLERS.values())), 13)
        self.assertEqual(len({x[2] for x in audit.HANDLERS.values()}), 7)

    def test_rule_source_alignment_and_rejections(self):
        def digest(text):
            return sha256(text.encode()).hexdigest()

        names = [audit.ASTRO] + [f'Item_{i}' for i in range(35)]
        owner = 'hex_astro_forecast_context'
        # The non-BMP character occupies two JavaScript code units.
        header = "const OUTPUT = 'Astro_Forecast_Context_JSON'; // ☀🌞\n"
        start = len(header.encode('utf-16-le')) // 2
        callback = '()=>items.getItem(OUTPUT).postUpdate(body)'
        source = header + callback
        handler = ' ' * audit.PREAMBLE + callback
        local = 'items.getItem(fixed)'
        pos = audit.PREAMBLE + 4
        files = [source]
        rules = [(owner, handler), ('test', local)]
        sites = {(digest(handler), pos), (digest(local), 0)}
        links = {digest(handler): (digest(source), start, owner, (pos,))}
        with patch.multiple(audit, NAMES=digest('\n'.join(sorted(names))), HANDLERS=links,
                            LOCAL_CALLERS={digest(local): (0,)}):
            self.assertEqual(audit.review_occurrences(names, files, rules, sites), dict(
                mirrored=1, mirrored_forecast_writes=1, standalone_local=1, retire=False))
            for originals, segments, remaining in [
                (files * 2, rules, sites), ([source + ' '], rules, sites),
                (files, rules * 2, sites), (files, rules[:1], sites),
                (files, [('other', handler), rules[1]], sites),
                (files, [rules[0], ('test', local + ' ')], sites),
                (files, rules, set()),
            ]:
                with self.assertRaises(ValueError):
                    audit.review_occurrences(names, originals, segments, remaining)
            links[digest(handler)] = (digest(source), start - 1, owner, (pos,))
            with self.assertRaisesRegex(ValueError, 'handler'):
                audit.review_occurrences(names, files, rules, sites)

    def test_supervision_template(self):
        from services.lorawan.generate_openhab import generate
        config = generate(SimpleNamespace(devices={}), dict(host='', port=1, username='', password=''))
        body = config['automation/js/earthship-sensor-supervision.js']
        self.assertEqual(sha256(body.encode()).hexdigest(), audit.SUPERVISION)


if __name__ == '__main__':
    unittest.main()
