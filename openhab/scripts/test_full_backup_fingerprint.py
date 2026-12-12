import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[2] / 'scripts/verify-openhab-full-backup.py'
spec = importlib.util.spec_from_file_location('full_backup', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FingerprintTests(unittest.TestCase):
    def test_identifiers_are_quoted(self):
        self.assertIn('FROM "public"."items" t', module.fingerprint_query('public', 'items'))

    def test_unsafe_identifiers_refused(self):
        for value in ('x;DROP TABLE items', 'x.y', '"x"', '', '1table'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                module.fingerprint_query('public', value)

    def test_constant_size_multiset_accumulator(self):
        query = module.fingerprint_query('public', 'items')
        self.assertNotIn('string_agg', query)
        self.assertNotIn('DISTINCT', query)
        self.assertEqual(query.count('COALESCE(sum('), 4)
        self.assertIn('count(*)', query)
        for offset in (1, 17, 33, 49):
            self.assertIn(f'substr(h,{offset},16)', query)


if __name__ == '__main__':
    unittest.main()


class RestoreToolsTests(unittest.TestCase):
    def test_uses_source_major_and_pins_local_image(self):
        for major in (16, 18):
            calls = []
            def run(argv, *, timeout):
                calls.append(argv)
                if argv[-1] == '--version':
                    return f'pg_dump (PostgreSQL) {major}.7 (Ubuntu)'.encode()
                return b'sha256:' + b'a' * 64 + b'\n'
            binary, image = module.restore_tools(major * 10000 + 7, run)
            self.assertEqual(binary, f'/usr/lib/postgresql/{major}/bin/pg_dump')
            self.assertEqual(calls[-1], ['docker', 'image', 'inspect', '--format', '{{.Id}}',
                                        f'postgres:{major}'])
            self.assertEqual(image, 'sha256:' + 'a' * 64)
            module.verify_server(major * 10000 + 7, major * 10000 + 8)

    def test_rejects_version_and_image_drift(self):
        with self.assertRaisesRegex(RuntimeError, 'unqualified'):
            module.restore_tools(170000, None)
        with self.assertRaisesRegex(RuntimeError, 'pg_dump'):
            module.restore_tools(180007, lambda *a, **kw: b'pg_dump (PostgreSQL) 16.7')
        with self.assertRaisesRegex(RuntimeError, 'pinned'):
            module.restore_tools(180007, lambda *a, **kw: b'pg_dump (PostgreSQL) 18.7')
        with self.assertRaisesRegex(RuntimeError, 'restore server'):
            module.verify_server(180007, 160007)
