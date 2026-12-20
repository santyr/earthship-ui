import errno
import os
from pathlib import Path
import signal
import tempfile
import unittest
from unittest.mock import patch

import household_recovery_journal as journal


class Journal(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / 'finished.json'
        self.options = dict(binding='a'*64, packet={
            'previous': dict(deployment_sha256='b'*64),
            'candidate': dict(deployment_sha256='c'*64)},
            triggers=['writer.path', 'score.timer'], score_only=False)
        self.record = dict(at='2026-12-20T17:53:01+00:00', binding='a'*64, side='after',
                           deployment='c'*64, restored=self.options['triggers'], automatic_actuation=False)

    def test_exclusive(self):
        self.assertIsNone(journal.completion(self.path, **self.options))
        journal.publish(self.path, self.record)
        with self.assertRaises(FileExistsError):
            journal.publish(self.path, {})
        self.assertEqual(journal.completion(self.path, **self.options), self.record)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_bad_receipts(self):
        for change in [dict(side='before'), dict(automatic_actuation=0), dict(binding='other'),
                       dict(deployment='b'*64), dict(restored=['writer.path']), dict(at='2026-12-20')]:
            self.path.write_bytes(journal.encode(self.record | change))
            with self.assertRaises(ValueError):
                journal.completion(self.path, **self.options)
        for raw in (b'{', b'', b'null', b' '*(journal.LIMIT+1)):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                journal.completion(self.path, **self.options)

    def test_score_only(self):
        row = dict(at=self.record['at'], side='before', score_only=True,
                   binding=self.record['binding'], automatic_actuation=False)
        journal.publish(self.path, row)
        with self.assertRaises(ValueError):
            journal.completion(self.path, **self.options)
        self.options['score_only'] = True
        self.assertEqual(journal.completion(self.path, **self.options), row)

    def test_storage_failure(self):
        for method in ('fsync', 'link'):
            with patch.object(os, method, side_effect=OSError(errno.ENOSPC, 'full')):
                with self.assertRaises(OSError):
                    journal.publish(self.path, self.record)
            self.assertFalse(self.path.exists())
        with self.assertRaises(ValueError):
            journal.publish(self.path, {'value': 'x'*journal.LIMIT})
        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_failed_directory_sync_after_link_leaves_complete_record(self):
        sync = os.fsync
        def fail_after_link(fd):
            if self.path.exists():
                raise OSError(errno.EIO, 'directory sync')
            sync(fd)
        with patch.object(os, 'fsync', fail_after_link):
            with self.assertRaises(OSError):
                journal.publish(self.path, self.record)
        self.assertEqual(journal.completion(self.path, **self.options), self.record)
        with self.assertRaises(FileExistsError):
            journal.publish(self.path, self.record)

    def test_interrupted_commit(self):
        link = os.link
        for committed in (False, True):
            def interrupt(*args, **kwargs):
                if committed:
                    link(*args, **kwargs)
                os.kill(os.getpid(), signal.SIGKILL)
            pid = os.fork()
            if pid == 0:
                try:
                    with patch.object(os, 'link', interrupt):
                        journal.publish(self.path, self.record)
                finally:
                    os._exit(1)
            status = os.waitpid(pid, 0)[1]
            self.assertEqual(os.waitstatus_to_exitcode(status), -signal.SIGKILL)
            self.assertEqual(journal.completion(self.path, **self.options), self.record if committed else None)


    def test_recovery_requires_matching_predecessors(self):
        directory = self.path.parent
        packet = self.options['packet']
        packet.update(candidate_family='f'*64)
        args = dict(self.options, unit='test.service')
        args.pop('score_only')
        def phase():
            return journal.recovery_phase(directory, **args)
        hold = dict(binding=args['binding'], unit=args['unit'], at=self.record['at'],
                    protected_issue='2026-12-20T17:55:15+00:00')
        inspection = dict(binding=args['binding'], parent=args['unit'], previous=packet['previous'],
                          next_family=packet['candidate_family'])
        intent = dict(binding=args['binding'], at=hold['at'], protected_issue=hold['protected_issue'],
                      inspection=inspection)
        h, i = directory/'score-hold.json', directory/'intent.json'
        (directory/'.pending-handoff-orphan').write_bytes(b'{')
        self.assertEqual(phase(), 'idle')
        journal.publish(i, intent)
        with self.assertRaises(ValueError):
            phase()
        i.unlink()
        journal.publish(h, hold)
        self.assertEqual(phase(), 'score')
        score = dict(binding=args['binding'], at=hold['at'], side='before',
                     automatic_actuation=False, score_only=True)
        journal.publish(self.path, score)
        self.assertEqual(phase(), 'complete')
        journal.publish(i, intent)
        with self.assertRaises(ValueError):
            phase()
        self.path.unlink()
        self.assertEqual(phase(), 'full')
        journal.publish(self.path, self.record)
        self.assertEqual(phase(), 'complete')
        for key in ('parent', 'binding', 'next_family', 'previous'):
            i.write_bytes(journal.encode(intent | dict(inspection=inspection | {key: 'other'})))
            with self.subTest(key=key), self.assertRaises(ValueError):
                phase()
        for path, record in ((i, intent), (h, hold)):
            for key in ('binding', 'protected_issue'):
                path.write_bytes(journal.encode(record | {key: 'other'}))
                with self.subTest(name=path.name, key=key), self.assertRaises(ValueError):
                    phase()
            path.write_bytes(journal.encode(record))
        h.write_bytes(journal.encode(hold | dict(unit='other.service')))
        with self.assertRaises(ValueError):
            phase()
        h.unlink()
        with self.assertRaises(ValueError):
            phase()

    def test_partial_or_dangling_intent_never_selects_score_only(self):
        directory = self.path.parent
        args = dict(self.options, unit='test.service')
        args.pop('score_only')
        journal.publish(directory/'score-hold.json', dict(
            at=self.record['at'], protected_issue='2026-12-20T17:55:15+00:00',
            binding=args['binding'], unit=args['unit']))
        path = directory/'intent.json'
        path.write_bytes(b'{')
        with self.assertRaises(ValueError):
            journal.recovery_phase(directory, **args)
        path.unlink()
        path.symlink_to(directory/'missing')
        with self.assertRaises(OSError):
            journal.recovery_phase(directory, **args)


if __name__ == '__main__':
    unittest.main()
