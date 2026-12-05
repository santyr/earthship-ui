"""Keep cleanup admission available through an externally owned timer pause."""
import subprocess
import pytest

import household_job_launch as jobs
import household_native_lifecycle as lifecycle
from household_job_budget import AdmissionDeferred, admit_memory, MiB


def test_reserved_slice_is_charged_to_later_jobs_at_overnight_pressure():
    # Use the observed parent charges and host availability from the failed cleanup.
    competitor = dict(limit_bytes=805306368, used_bytes=116621312)
    running = {
        'learner': dict(limit_bytes=536870912, used_bytes=202088448),
        'owner': dict(limit_bytes=268435456, used_bytes=58105856),
    }
    parent_without_competitor = 4996653056 - competitor['used_bytes']
    snapshot = dict(available_bytes=11041046528, pool_limit_bytes=6442450944,
                    pool_used_bytes=parent_without_competitor, reserve_bytes=3*1024*MiB)
    with pytest.raises(AdmissionDeferred):
        admit_memory(**(snapshot | {'pool_used_bytes': 4996653056}),
                     jobs=running | {'late-job': competitor},
                     minimum_bytes=256*MiB, preferred_bytes=256*MiB)
    assert admit_memory(**snapshot, jobs=running,
                        minimum_bytes=256*MiB, preferred_bytes=256*MiB) == 256*MiB
    # Under the new layout the equally sized commitment is charged continuously.
    reserved = running | {lifecycle.VERIFICATION_SLICE: dict(limit_bytes=256*MiB, used_bytes=0)}
    with pytest.raises(AdmissionDeferred):
        admit_memory(**snapshot, jobs=reserved,
                     minimum_bytes=competitor['limit_bytes'], preferred_bytes=competitor['limit_bytes'])


@pytest.mark.parametrize('outcome', ['success', 'running', 'pressure', 'occupied', 'deadline'])
def test_reserved_leaf_launch_does_not_readmit_or_retry(monkeypatch, tmp_path, outcome):
    calls = []
    pool = tmp_path / lifecycle.VERIFICATION_SLICE
    pool.mkdir()
    monkeypatch.setattr(lifecycle, '_verification_pool', lambda: pool)
    monkeypatch.setattr(jobs, 'admission_gate', lambda *a: pytest.fail('shared gate taken again'))
    monkeypatch.setattr(jobs, 'read_pool', lambda *a: pytest.fail('siblings readmitted'))
    monkeypatch.setattr(lifecycle.time, 'sleep', lambda n: pytest.fail('unexpected retry'))

    class Process:
        def poll(self):
            return None if outcome == 'running' else 0

        def wait(self, timeout=None):
            if outcome == 'running':
                assert timeout == 1
                if 'elapsed' not in calls:
                    calls.append('elapsed')
                    raise subprocess.TimeoutExpired('worker', timeout)
            calls.append('reap')
            return 0

        def cancel(self):
            calls.append('revoke')

    process = Process()

    def spawn(command, **options):
        calls.append('spawn')
        assert command == ['/usr/bin/true']
        assert options == dict(unit=options['unit'], memory_bytes=256*MiB,
                               production=True, tasks=24, seconds=24,
                               slice_name=lifecycle.VERIFICATION_SLICE)
        return process

    def confirm(child, leaf, *, memory_bytes, verify, check):
        calls.append('confirm')
        assert child is process and leaf.parent == pool and memory_bytes == 256*MiB
        check()
        verify()

    def guard():
        if outcome == 'pressure':
            raise AdmissionDeferred('running host pressure')
        if outcome == 'deadline' and 'spawn' in calls:
            raise TimeoutError('elapsed during scope confirmation')

    monkeypatch.setattr(jobs, 'start_scope', spawn)
    monkeypatch.setattr(jobs, 'confirm_scope', confirm)
    monkeypatch.setattr(jobs, 'stop_scope', lambda unit: calls.append('stop'))
    run = lambda: lifecycle._run_reserved_verification(['/usr/bin/true'], seconds=24, guard=guard)
    if outcome == 'success':
        assert run() == 0
        assert calls == ['spawn', 'confirm', 'reap']
    elif outcome == 'running':
        assert run() == 0
        assert calls == ['spawn', 'confirm', 'elapsed', 'reap']
    elif outcome == 'pressure':
        with pytest.raises(AdmissionDeferred):
            run()
        assert not calls
    elif outcome == 'occupied':
        (pool/'other.scope').mkdir()
        with pytest.raises(ValueError, match='already has a child'):
            run()
        assert not calls
    else:
        with pytest.raises(TimeoutError, match='scope confirmation'):
            run()
        assert calls == ['spawn', 'confirm', 'revoke', 'stop', 'reap']
