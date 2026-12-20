from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.fixture
def package(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).parent))
    import maintain_history_slot as m
    import maintain_multiday_schedule as schedule
    binding = dict(python='/python', sources='/sources', analytics='/analytics',
                   catalog='/catalog', journal='/journal')
    path = tmp_path/'binding.json'
    path.write_text(json.dumps(binding))
    inputs = tmp_path/'inputs.json'
    inputs.write_text(json.dumps({'binding.json': sha256(path.read_bytes()).hexdigest()}))
    monkeypatch.setattr(schedule, 'headroom', lambda: True)
    monkeypatch.setattr(schedule, 'quiet', lambda: True)
    return m, schedule, tmp_path, sha256(inputs.read_bytes()).hexdigest()


@pytest.mark.parametrize('apply', [True, False])
def test_only_selection_and_journal_writable(package, monkeypatch, apply):
    m, schedule, root, digest = package
    sent = []

    def execute(command, **kwargs):
        sent.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(m.subprocess, 'run', execute)
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    assert m.launch(root, digest, apply=apply, wait=0) == 'checked'
    command, = sent
    assert command[2:4] == ['-P', '/sources/household_job_run.py']
    assert '--unshare-net' in command and '--ro-bind' in command
    assert ('--apply' in command) == apply
    assert [command[i+1:i+3] for i, x in enumerate(command) if x == '--bind'] == (
        [['/catalog', '/catalog'], ['/journal', '/journal']] if apply else [])


@pytest.mark.parametrize('key', ['quiet', 'headroom'])
def test_production_priority(package, monkeypatch, key):
    m, schedule, root, digest = package
    monkeypatch.setattr(schedule, key, lambda: False)
    monkeypatch.setattr(m.subprocess, 'run', lambda *a, **k: pytest.fail('no admission expected'))
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    assert m.launch(root, digest, apply=True, wait=0).startswith('deferred')


@pytest.mark.parametrize('key', ['binding.json', 'inputs.json'])
def test_changed_package(package, key):
    m, schedule, root, digest = package
    (root/key).write_text('{}')
    with pytest.raises(ValueError, match='input changed'):
        m.launch(root, digest, apply=True, wait=0)
