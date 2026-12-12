from hashlib import sha256
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from household.codec import canonical, identity
import multiday_revisions as audit


class TestRevisions(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.owner = Path(d.name)
        self.root = self.owner / 'outcomes'
        self.root.mkdir(mode=0o700)
        self.key = 'b' * 64
        self.source = dict(owner_store=str(self.owner), marker_path=str(self.owner / 'forecasts' /
                           ('aa' * 32 + '.multiday-retention-v2.json')), marker_sha256='c' * 64)
        self.prior = self.report(1)
        self.head = self.report(2)
        self.index()

    def save(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        path.chmod(0o600)
        return path

    def report(self, h, packet=12, candidate='d' * 64, bad=False):
        inputs = dict(assessed_at=f'2026-12-07T0{h}:00:00+00:00', candidate_id=candidate,
                      availability=dict(source_ref=self.source['marker_sha256'], candidate_id=candidate),
                      endpoint_sources={'1':dict(value=packet)}, hour_sources={})
        score = dict(inputs=inputs)
        score['score_id'] = 'x' if bad else identity(score)
        report = dict(schema='earthship-retained-multiday-outcomes/v1', retention_id=self.key, score=score,
                      inputs=self.source, automatic_actuation=False, promotion_allowed=False)
        report['report_id'] = identity(report)
        raw = gzip.compress(canonical(report), mtime=0)
        pin = sha256(raw).hexdigest()
        path = self.save(pin + audit.schedule.SUFFIX, raw)
        ref = dict(marker_path=self.source['marker_path'], marker_sha256=self.source['marker_sha256'],
                   report_path=str(path), report_sha256=pin)
        return dict(retention_id=self.key, report_id=report['report_id'], reference=ref)

    def index(self, archived=False):
        data = dict(schema=audit.schedule.ARCHIVED_SCHEMA, origins={}, cursor=None, archive={})
        if archived:
            for row in (self.prior, self.head):
                name = Path(self.source['marker_path']).name
                raw = canonical(dict(schema=audit.schedule.ARCHIVE_PAGE_SCHEMA, shard='aa', entries={name: row}))
                pin = sha256(raw).hexdigest()
                self.save(pin + audit.PAGE, raw)
                data['archive']['aa'] = pin
        else:
            data['origins'][self.key] = self.head['reference']
        self.save(audit.schedule.INDEX_NAME, canonical(data))

    def read(self, guard=lambda: None):
        return audit.census(self.owner, guard)

    def test_only_earlier_matching_inputs(self):
        self.report(1, packet=14)
        self.report(1, candidate='e' * 64)
        self.report(3)
        result = self.read()
        self.assertEqual(result['classifications'], dict(referenced=1, earlier_matching_packets=1,
            different_packets=1, different_inputs=1, not_earlier=1))
        self.assertIs(result['relocation_authorized'], False)

    def test_protect_inactive_page(self):
        self.index(archived=True)
        self.assertEqual(self.read()['classifications'], dict(referenced=2))

    def test_bad_identity(self):
        self.report(1, bad=True)
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.read()

    def test_damage(self):
        Path(self.prior['reference']['report_path']).write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'hash'):
            self.read()

    def test_limit(self):
        with patch.object(audit, 'MAX_ENTRIES', 2), self.assertRaisesRegex(ValueError, 'namespace'):
            self.read()

    def test_replaced_schedule(self):
        def guard():
            self.index()
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.read(guard)


if __name__ == '__main__':
    unittest.main()
