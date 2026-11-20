import json
import os
import sys
import pytest
import household_job_run as runner
from household_job_budget import AdmissionDeferred


@pytest.fixture
def configured_launcher(monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['launcher', '--', '/usr/bin/true', 'private argument'])
    monkeypatch.setattr(runner.signal, 'signal', lambda *args: None)
    monkeypatch.setattr(runner.subprocess, 'check_output', lambda *a, **kw:
                        f'/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/earthship.slice/earthship-work.slice')


@pytest.mark.parametrize('message,scope,reason,phase', [
    ('another job is being admitted', None, 'admission_lock', 'admission'),
    ('insufficient shared RAM headroom', None, 'memory_budget', 'admission'),
    ('sustained host memory pressure', None, 'host_memory_pressure', 'admission'),
    ('emergency host RAM reserve reached', 'earthship-job-test.scope', 'host_memory_reserve', 'running'),
    ('private detail', None, 'unclassified', 'unknown'),
])
def test_reports_terminal_deferral_without_relaunch(configured_launcher, monkeypatch, capsys, message, scope, reason, phase):
    calls = []
    def refuse(command, **kwargs):
        calls.append(command)
        error = AdmissionDeferred(message)
        if scope:
            error.authorized_scope = scope
        raise error

    monkeypatch.setattr(runner, 'launch_job', refuse)
    assert runner.main() == 75
    assert calls == [['/usr/bin/true', 'private argument']]
    raw = capsys.readouterr().err
    assert 'private' not in raw
    assert json.loads(raw.splitlines()[0]) == dict(event='household_job_deferred', phase=phase, reason=reason, scope=scope)

def test_child_tempfail_is_not_a_launcher_deferral(configured_launcher, monkeypatch, capsys):
    monkeypatch.setattr(runner, 'launch_job', lambda *args, **kwargs: 75)
    assert runner.main() == 75
    assert not capsys.readouterr().err


def test_closed_diagnostic_pipe_preserves_exit_status(configured_launcher, monkeypatch):
    def refuse(*args, **kwargs):
        raise AdmissionDeferred('another job is being admitted')
    def broken(*args, **kwargs):
        raise BrokenPipeError()
    monkeypatch.setattr(runner, 'launch_job', refuse)
    monkeypatch.setattr(runner, 'print', broken, raising=False)
    assert runner.main() == 75
