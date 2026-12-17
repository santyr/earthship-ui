"""The coordinator profile pins the code that interprets history observations."""
from hashlib import sha256
from unittest.mock import patch
import unittest

import weather_learning.production_pv_runtime as runtime


DEPENDENCIES = ('household/action_history.py', 'household/state_history.py',
                'household/receiver_temperature_context.py',
                'household/state_sources.py', 'household/state_fields.py')


class ReceiverContextRuntime(unittest.TestCase):
    def test_receiver_context_and_history_owners_are_exactly_pinned(self):
        manifest = runtime.runtime_manifest()
        for name in DEPENDENCIES:
            relative = 'openhab/scripts/'+name
            self.assertEqual(manifest[relative], sha256((runtime.ROOT/relative).read_bytes()).hexdigest())
        self.assertLessEqual(len(manifest), 128)

    def test_changed_helper_invalidates_the_existing_runtime_identity(self):
        before = runtime.runtime_manifest()
        original = runtime._read
        target = runtime.ROOT/'openhab/scripts/household/receiver_temperature_context.py'
        def changed(path, *args, **kwargs):
            raw = original(path, *args, **kwargs)
            return raw+b'\n' if path==target else raw
        with patch.object(runtime, '_read', changed):
            self.assertNotEqual(before, runtime.runtime_manifest())
