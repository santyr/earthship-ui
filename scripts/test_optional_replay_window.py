import subprocess

import pytest

import optional_replay_window as gate

NOW = 100000
ARGS = ['--seconds', '45', '--', '/bin/true']


@pytest.fixture
def rows():
    result = {}
    for name in gate.SERVICES:
        result[name] = dict(ActiveState='inactive', SubState='dead', MainPID='0')
    for name, delta in ((gate.PREP, 60), (gate.CAPTURE, 133), (gate.LEARNER, 10000)):
        period = 21600 if name == gate.LEARNER else 300
        result[name] = dict(ActiveState='active', SubState='waiting', Unit=gate.TIMERS[name],
                            LastTriggerUSec=f'@{NOW+delta-period}',
                            NextElapseUSecRealtime=f'@{NOW+delta}')
    for row in result.values():
        row.update(LoadState='loaded', NeedDaemonReload='no')
    return result


@pytest.mark.parametrize('name', gate.SERVICES)
def test_busy(rows, name):
    rows[name]['MainPID'] = '19'
    assert not gate.ready(rows, NOW, 45)


def test_boundaries(rows):
    assert gate.ready(rows, NOW, 45)
    assert not gate.ready(rows, NOW + 5, 45)
    assert not gate.ready(rows, NOW - 200, 45)
    assert not gate.ready(rows, NOW + 60, 45)
    rows[gate.PREP]['NextElapseUSecRealtime'] = '@100280'
    assert not gate.ready(rows, NOW, 1)


@pytest.mark.parametrize('field,value', [
    ('Unit', 'other.service'), ('NeedDaemonReload', 'yes'), ('ActiveState', 'inactive'),
    ('LastTriggerUSec', '@93400'), ('NextElapseUSecRealtime', '@100955')])
def test_learner(rows, field, value):
    rows[gate.LEARNER][field] = value
    assert not gate.ready(rows, NOW, 45)


def test_duplicate(monkeypatch):
    monkeypatch.setattr(subprocess, 'check_output', lambda *a, **kw: 'Id=x\n\nId=x\n')
    with pytest.raises(ValueError):
        gate.snapshot()


def test_dispatch(rows, monkeypatch):
    calls = []
    monkeypatch.setattr(gate.os, 'execv', lambda exe, cmd: calls.append(cmd))
    monkeypatch.setattr(gate, 'snapshot', lambda: rows)
    monkeypatch.setattr(gate.time, 'time', lambda: NOW)
    monkeypatch.setattr(gate, 'in_work_scope', lambda: False)
    assert gate.main(ARGS) == 75
    monkeypatch.setattr(gate, 'in_work_scope', lambda: True)
    assert gate.main(['--seconds', '50', '--', '/bin/true']) == 75
    assert not calls
    gate.main(ARGS)
    cmd, = calls
    assert cmd[:4] == ['/usr/bin/timeout', '--kill-after=2s', '45', '/usr/bin/bwrap']
    assert '--unshare-net' in cmd and '--ro-bind' in cmd and cmd[-1] == '/bin/true'
    rows[gate.PREP]['LastTriggerUSec'] = ''
    assert gate.main(ARGS) == 75
    del rows[gate.PREP]
    assert gate.main(ARGS) == 75
    assert len(calls) == 1


@pytest.mark.parametrize('args', [['--seconds', '76', '--', '/bin/true'], ARGS[:-1]+['true']])
def test_invalid(args):
    with pytest.raises(SystemExit):
        gate.main(args)
