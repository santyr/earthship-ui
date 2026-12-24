"""Offline two-release publication contention, handoff and original expiry check.

Run with -IB inside a network-isolated, read-only job with disposable /tmp.
Pass two retained checkout paths and the Solar_PV analytics source directory.
"""
from datetime import datetime, timedelta
import json
import shutil
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    if not __debug__ or not os.statvfs('/').f_flag & os.ST_RDONLY:
        raise RuntimeError('requires assertions and a read-only job')
    if len(sys.argv) not in (4, 7):
        raise SystemExit('expected previous checkout, current checkout, analytics source')
    roots = [Path(p).resolve(strict=True) for p in sys.argv[1:4]]

    def worker(index, action, directory):
        result = subprocess.run([sys.executable, '-IB', __file__, *roots, str(index), action, directory],
                                timeout=15)
        expected = {'exit-before': 81, 'exit-after': 82}.get(action, 0)
        if result.returncode != expected:
            raise RuntimeError(f'{index} {action} exited {result.returncode}, expected {expected}')

    if len(sys.argv) == 4:
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            for i in (0, 1):
                folder = Path(tmp) / str(i)
                folder.mkdir(mode=0o700)
                worker(i, 'publish', folder)
                for stage in ('before', 'after'):
                    copy = Path(tmp) / f'{i}-{stage}'
                    shutil.copytree(folder, copy)
                    worker(i, 'exit-' + stage, copy)
                    worker(1-i, 'recover-' + stage, copy)
                    worker(i, 'read-recovered', copy)
                worker(1-i, 'stale', folder)
                worker(1-i, 'handoff', folder)
                worker(i, 'read', folder)
        return

    index, action, directory = sys.argv[4:]
    index = int(index)
    store = Path(directory).resolve(strict=True)
    assert store.is_relative_to('/tmp') and store.parent.parent == Path('/tmp')
    root = roots[index]
    sys.path[:0] = [str(root/'openhab/scripts'), str(roots[2])]
    from household.state_contracts import seal
    from household.state_publication import publish_household_state, read_current
    from household.state_projection_delivery import deliver_openhab_projection, ITEM
    from household.state_projection_reader import read_openhab_projection

    for func in (publish_household_state, read_current, deliver_openhab_projection, read_openhab_projection):
        assert Path(sys.modules[func.__module__].__file__).is_relative_to(root)
    state = json.loads((root/'tests/fixtures/shared-state-full-forecast.json').read_bytes())
    expiry = state['forecast']['valid_until']
    pointer = store/'current.json'

    def submit(value, before=None):
        publish_household_state(value, store=store, expected_current_id=value['previous_state_id'],
                                guard=lambda: None, before_pointer=before)

    def check_delivery(value):
        assert read_current(store) == value
        for delta in (-1, 0, 1):
            now = (datetime.fromisoformat(expiry)+timedelta(seconds=delta)).isoformat()
            items = {}
            receipt = deliver_openhab_projection(store, update_state=items.__setitem__,
                                                  read_state=items.get, clock_now=lambda: now,
                                                  guard=lambda: None)
            view = read_openhab_projection(items[ITEM], now=now)
            assert receipt['state_id'] == value['state_id']
            assert view['projection']['valid_until'] == expiry
            assert view['available'] == (delta < 0)
            assert receipt['status'] == ('confirmed' if delta < 0 else 'expired_after_delivery')
            assert view['automatic_actuation'] is False

    if action == 'block':
        try:
            submit(state)
        except BlockingIOError:
            pass
        else:
            raise AssertionError('simultaneous publisher accepted')
    elif action == 'publish':
        calls = []

        def race(value):
            assert value['state_id'] == state['state_id'] and not pointer.exists()
            worker(1-index, 'block', store)
            assert not pointer.exists()
            calls.append(1)

        submit(state, race)
        assert calls == [1]
        check_delivery(state)
    elif action == 'stale':
        before = pointer.read_bytes()
        try:
            submit(state)
        except ValueError as error:
            assert 'predecessor changed' in str(error)
        else:
            raise AssertionError('stale writer accepted')
        assert pointer.read_bytes() == before
    elif action in ('handoff', 'read', 'exit-before', 'exit-after',
                    'recover-before', 'recover-after', 'read-recovered'):
        body = dict(state)
        body.update(previous_state_id=body.pop('state_id'), generation_sequence=2)
        successor = seal(body, 'state_id')
        if action.startswith('exit-'):
            assert read_current(store) == state
            if action == 'exit-before':
                def interrupt(value):
                    assert value == successor and read_current(store) == state
                    os._exit(81)
                submit(successor, interrupt)
            else:
                # Terminate only the disposable worker after the actual rename
                # and before directory sync, readback or application cleanup.
                replace = os.replace

                def interrupt_replace(src, dst, **kwargs):
                    replace(src, dst, **kwargs)
                    if Path(dst) == pointer:
                        os._exit(82)

                os.replace = interrupt_replace
                submit(successor)
            raise AssertionError('interruption checkpoint missed')
        if action == 'recover-before':
            check_delivery(state)
            submit(successor)
        if action in ('recover-after', 'recover-before', 'read-recovered'):
            if action != 'read-recovered':
                check_delivery(successor)
                before = pointer.read_bytes()
                try:
                    submit(successor)
                except ValueError as error:
                    assert 'predecessor changed' in str(error)
                else:
                    raise AssertionError('committed successor accepted twice')
                assert pointer.read_bytes() == before
            body = dict(successor)
            body.update(previous_state_id=body.pop('state_id'), generation_sequence=3)
            third = seal(body, 'state_id')
            if action != 'read-recovered':
                submit(third)
            check_delivery(third)
            print(index, action, third['state_id'], expiry, flush=True)
            return
        if action == 'handoff':
            check_delivery(state)
            submit(successor)
        check_delivery(successor)
    else:
        raise ValueError('unknown rehearsal step')
    print(index, action, state['state_id'], expiry, flush=True)


if __name__ == '__main__':
    main()
