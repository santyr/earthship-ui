import pytest
import maintenance_window as window


def sample(state):
    return {unit: ('loaded', state) for unit in window.TRIGGERS}


def test_regular_and_managed_windows(tmp_path):
    assert window.condition(sample('active'), tmp_path, lambda: pytest.fail()) == 0
    paused = sample('inactive')
    assert window.condition(paused, tmp_path, lambda: True) == 1
    with pytest.raises(RuntimeError):
        window.condition(paused, tmp_path, lambda: False)
    (tmp_path / 'pending').touch()
    with pytest.raises(RuntimeError):
        window.condition(paused, tmp_path, lambda: True)
    # The installed owner checks pending transactions on ordinary starts.
    assert window.condition(sample('active'), tmp_path, lambda: pytest.fail()) == 0


@pytest.mark.parametrize('change', [None, ('loaded','active'), ('loaded','failed'),
                                    ('not-found','inactive'), ('masked','inactive')])
def test_broken_or_partial_pause_is_not_a_clean_deferral(tmp_path, change):
    rows = sample('inactive')
    if change is None:
        del rows[window.LEARNER]
    else:
        rows['daily-pv-score.timer'] = change
    with pytest.raises(RuntimeError):
        window.condition(rows, tmp_path, lambda: True)


def test_recovery_command_and_state():
    unit = 'earthship-job-' + '2'*32 + '.service'
    command = 'argv[]=/bin/python -B /home/test/manage.py managed-example recover ' + 'a'*64 + ' ;'
    record = dict(Id=unit, ActiveState='activating', ExecStopPost=command, MainPID='123')
    assert window.managed(record)
    for changes in [dict(ActiveState='inactive'), dict(MainPID='0'), dict(Id='unrelated.service'),
                    dict(ExecStopPost=command.replace('recover', 'run')), dict(ExecStopPost='')]:
        assert not window.managed({**record, **changes})


def test_manager_errors_are_failures(monkeypatch):
    def unavailable(*args):
        raise RuntimeError('unavailable')
    monkeypatch.setattr(window, 'show', unavailable)
    assert window.main() == 255


def test_manager_projection_and_guard(monkeypatch, tmp_path):
    monkeypatch.setenv('HOME', str(tmp_path))
    (tmp_path / '.local/state/household-schedule-maintenance').mkdir(parents=True)

    def fake(command, **kwargs):
        assert kwargs['timeout'] == 5
        if command[-1] == 'earthship-job-*.service':
            return ('Id=earthship-job-' + '0'*32 + '.service\nMainPID=445\nActiveState=active\n'
                    'ExecStopPost={ path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -B '
                    '/home/test/operation/manage.py managed-storage-view-20261221 recover '
                    + 'a'*64 + ' ; ignore_errors=no }\n')
        assert set(command[-8:]) == set(window.TRIGGERS)
        return '\n\n'.join('Id=' + name + '\nLoadState=loaded\nActiveState=inactive'
                            for name in window.TRIGGERS)

    monkeypatch.setattr(window.subprocess, 'check_output', fake)
    assert window.main() == 1


@pytest.mark.parametrize('code,expected', [(0, 0), (42, 1), (1, 255), (2, 255), (255, 255), (None, 255)])
def test_only_explicit_hold_is_a_systemd_skip(tmp_path, code, expected):
    import shlex
    import subprocess
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    dropin = root / 'deploy/household-schedule-maintenance.service.d/50-managed-window.conf.in'
    argv = shlex.split(dropin.read_text().split('ExecCondition=:', 1)[1])
    program = tmp_path / 'window.py'
    if code is not None:
        program.write_text(f'raise SystemExit({code})')
    assert subprocess.run([*argv[:-1], program], timeout=3).returncode == expected
