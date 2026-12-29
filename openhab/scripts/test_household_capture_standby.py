"""A short PSI spike can clear in existing idle time, never during acquisition."""
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from household_cycle_pressure import PublicationHeadroom
from household_cycle_resources import publication_resource_preflight
from test_household_cycle_resources import shared_fixture
from test_household_common_capture_opportunity import case
from test_component_household_worker import cycle


@pytest.fixture
def host(tmp_path, monkeypatch):
    args, pool = shared_fixture(tmp_path, monkeypatch)
    vmstat = tmp_path / 'vmstat'
    events = args['leaf'] / 'memory.events'
    vmstat.write_text('oom_kill 2\n')
    events.write_text('max 0\noom 0\noom_kill 0\n')

    def psi(full, some=2.0):
        args['pressure'].write_text(f'some avg10={some}\nfull avg10={full}\n')

    monitor = PublicationHeadroom(vmstat=vmstat, memory_events=events,
        resource_check=lambda: publication_resource_preflight(**args))
    return SimpleNamespace(monitor=monitor, psi=psi, vmstat=vmstat, events=events,
                           args=args, pool=pool)


def test_full_pressure_clears_before_single_on_time_capture(cycle, case, host, monkeypatch):
    import household_cycle_pressure as pressure
    import household.native_selection_reader as reader
    import household.source_handoff as handoff
    import household.forecast_opportunity as opportunities
    worker, args, _ = cycle
    monkeypatch.setattr(pressure, 'PublicationHeadroom', lambda: host.monitor)
    selected = case.args['selected']
    monkeypatch.setattr(worker, 'effective_selection', lambda: selected)
    monkeypatch.setattr(reader, 'NativeSelectionReader', lambda **kw: nullcontext(lambda: selected))
    monkeypatch.setattr(handoff, 'read', case.api.read)
    monkeypatch.setattr(handoff, 'lease', case.api.lease)
    monkeypatch.setattr(opportunities, 'mark_capture_ready', lambda **kw: {'status': 'ready'})
    samples = []
    calls = []
    original = case.api.collect_common_thermal

    def collect(**kw):
        calls.append(kw['known_at'])
        return original(**kw)

    def guard():
        lead = (case.issue - case.now[0]).total_seconds()
        # A five-minute issue occurs at second 15. The observed refusal came
        # about 33 s earlier and was below threshold six seconds later.
        value = 1.44 if 31 < lead <= 33 else 1.18 if 27 < lead <= 31 else 0.97
        if not samples or samples[-1] != value:
            host.psi(value)
            samples.append(value)

    monkeypatch.setattr(case.api, 'collect_common_thermal', collect)
    args.update(clock=case.args['clock_now'], guard=guard)
    result = worker.run(**args, publish=True, shared_state_store=case.args['store'],
        shared_state_revision='b'*40, source_handoff_store=case.args['handoff_store'],
        shared_independent_capture=True, shared_common_capture=True)
    assert samples == [0.97, 1.44, 1.18, 0.97]
    assert result['standby_pressure_rechecks'] == 6
    assert result['status'] == 'common_forecast_inputs_captured'
    assert result['models_executed'] is result['automatic_actuation'] is False
    assert calls == [case.issue - timedelta(seconds=25)]
    assert case.backend.calls == 1 and case.events.count('physical') == 1
    assert case.events.count('checkpoint') == 1


@pytest.fixture
def idle(host, monkeypatch):
    import component_household_worker as worker
    start = datetime(2026, 12, 29, 13, 59, 41, tzinfo=timezone.utc)
    state = SimpleNamespace(elapsed=0, delays=[], guards=[], on_sleep=lambda: None)
    state.clock = lambda: start + timedelta(seconds=state.elapsed)

    def sleep(seconds):
        state.delays.append(seconds)
        state.elapsed += seconds
        state.on_sleep()

    def guard():
        state.guards.append(state.elapsed)

    monkeypatch.setattr(worker, 'time', SimpleNamespace(monotonic=lambda: state.elapsed, sleep=sleep))
    state.standby = worker._CaptureStandby(clock=state.clock, guard=guard, pressure=host.monitor)
    state.until = start + timedelta(seconds=9)
    state.standby.check(80)
    return state


def test_sustained_pressure_preserves_original_diagnostic(host, idle):
    from household_forecast_score import _publication_resource_detail
    host.psi(1.44)
    with idle.standby.idle_until(idle.until), pytest.raises(ValueError) as caught:
        idle.standby.check(80)
    assert idle.delays == [1]*6
    assert idle.guards == [0] + list(range(7))
    assert _publication_resource_detail(caught.value)['memory_psi'] == dict(
        category='full', avg10_pct=1.44, limit_pct=1.0)


def test_one_recovery_only_and_never_outside_standby(host, idle):
    host.psi(1.44)
    with pytest.raises(ValueError):
        idle.standby.check(80)
    assert idle.delays == []
    idle.on_sleep = lambda: host.psi(1.0)
    with idle.standby.idle_until(idle.until):
        idle.standby.check(80)
        host.psi(1.44)
        with pytest.raises(ValueError):
            idle.standby.check(80)
    assert idle.delays == [1]


@pytest.mark.parametrize('fault', ['oom', 'worker_max', 'caps', 'headroom', 'threads', 'clock', 'oversleep'])
def test_full_checks_still_required_after_wait(host, idle, fault):
    host.psi(1.44)

    def after():
        host.psi(0.97)
        if fault == 'oom':
            host.vmstat.write_text('oom_kill 3\n')
        elif fault == 'worker_max':
            host.events.write_text('max 1\noom 0\noom_kill 0\n')
        elif fault == 'caps':
            (host.pool / 'memory.swap.max').write_text('1')
        elif fault == 'headroom':
            host.args['meminfo'].write_text('MemAvailable: 1572863 kB\n')
        elif fault == 'threads':
            host.args['environ']['MKL_NUM_THREADS'] = '2'
        elif fault == 'clock':
            idle.elapsed = -1
        elif fault == 'oversleep':
            idle.elapsed = 10

    idle.on_sleep = after
    with idle.standby.idle_until(idle.until), pytest.raises(ValueError):
        idle.standby.check(80)
    assert idle.delays == [1]


@pytest.mark.parametrize('fault', ['nan','inf',-1,101,'invalid','some','worker','target','initial','impostor'])
def test_no_wait_without_trusted_full_sample_and_spare_time(host, idle, fault):
    deadline = 1 if fault == 'worker' else 80
    if fault == 'target':
        idle.until = idle.clock() + timedelta(seconds=1)
    if fault == 'initial':
        host.monitor.previous = None
    if fault == 'impostor':
        def untrusted():
            try:
                raise ValueError('publication memory pressure unavailable')
            except ValueError:
                raise ValueError('verified publication resources required') from None
        host.monitor.resource_check = untrusted
    host.psi(1.44 if fault in ('some','worker','target','initial','impostor') else fault,
             some=6 if fault == 'some' else 2)
    with idle.standby.idle_until(idle.until), pytest.raises(ValueError):
        idle.standby.check(deadline)
    assert idle.delays == []


def test_capture_wait_changes_only_the_opted_in_service(tmp_path, monkeypatch):
    from hashlib import sha256
    from pathlib import Path
    import household_native_family as family
    from test_household_native_common_capture import configured_family
    from test_household_cycle_deploy import write

    monkeypatch.setattr(family, '_shared_job_pool', lambda stage: True)
    _, args, libraries, _, pin, settings = configured_family(tmp_path, monkeypatch)
    stage = args['stage']
    scripts = stage / 'sources/openhab/scripts'
    path = tmp_path / 'capture.json'
    capture = dict(path=str(path), sha256=sha256(path.read_bytes()).hexdigest())
    def render(selected=capture):
        return family._render(stage, stage/'config.json', libraries, deployment_sha256=pin,
            shared_state_store=Path(settings['shared_state_store']), common_capture=selected)
    write(scripts/'household/source_handoff.py', b'CAPTURE_MEMORY_MIB = (640, 768)\n', 0o644)
    launcher = scripts / 'household_job_run.py'
    write(launcher, Path(family.__file__).with_name(launcher.name).read_bytes(), 0o644)
    original, separate = render(), render(None)
    assert b'--admission-wait-seconds' not in original['forecast.conf']
    owner = scripts/'household_native_common_capture.py'
    owner.write_bytes(b'WARM_LEAD_SECONDS = 57\nCAPTURE_ADMISSION_WAIT_SECONDS = 5\n')
    current = render()
    assert render(None) == separate
    assert current['forecast.conf'].count(
        b'--minimum-mib 640 --preferred-mib 768 --tasks 24 --seconds 90 --admission-wait-seconds 5 -- ') == 1
    current['forecast.conf'] = current['forecast.conf'].replace(b' --admission-wait-seconds 5', b'')
    assert current == original
    launcher.write_bytes(b'# older launcher\n')
    with pytest.raises(ValueError, match='capture admission'):
        render()
    owner.write_bytes(b'# prior capture\n')
    assert render() == original


@pytest.mark.parametrize('recovery', [True, False])
def test_five_seconds_allow_only_prestart_attempts(recovery):
    from household_job_run import launch_with_admission_wait
    from household_job_budget import AdmissionDeferred
    from test_household_job_admission_wait import Clock
    clock = Clock()
    attempts, spawned = [], []

    def launch(command, spawn):
        attempts.append(clock())
        if not recovery or clock() < 4:
            raise AdmissionDeferred('insufficient shared RAM headroom')
        return spawn(command)

    with nullcontext() if recovery else pytest.raises(AdmissionDeferred):
        launch_with_admission_wait(['fixture'], wait_seconds=5, launch=launch,
            spawn=spawned.append, clock=clock, sleep=clock.sleep)
    assert attempts == [0, 2, 4]
    assert spawned == ([['fixture']] if recovery else [])
    assert clock() == (4 if recovery else 5)
