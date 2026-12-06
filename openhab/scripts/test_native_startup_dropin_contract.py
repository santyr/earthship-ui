"""Verified native family comparisons with an independent startup prerequisite."""
from hashlib import sha256

import pytest

import household_native_handoff as handoff
import household_native_install as install
import household_native_lifecycle as lifecycle


def gated(root, unit):
    gate = root / (unit + '.d') / handoff.STARTUP_DROPIN
    gate.parent.mkdir(mode=0o700)
    gate.write_bytes(handoff.STARTUP_DROPIN_BYTES)
    gate.chmod(0o600)
    state = dict(DropInPaths=str(gate), Requires=handoff.STARTUP_GATE,
                 After=f'timers.target {handoff.STARTUP_GATE}', NeedDaemonReload='no')
    return gate, state


@pytest.mark.parametrize('problem', ['bytes', 'reload', 'requires', 'after', 'duplicate', 'foreign', 'lookalike', 'not-loaded'])
def test_family_accepts_only_exact_loaded_startup_dropin(tmp_path, problem):
    unit = 'thermal-provisional-forecast.timer'
    gate, state = gated(tmp_path, unit)
    selected = tmp_path / (unit + '.d') / 'selected.conf'
    state['DropInPaths'] += f' {selected}'
    assert handoff._family_dropins(state, tmp_path, unit) == [str(selected)]
    if problem == 'bytes':
        gate.write_bytes(handoff.STARTUP_DROPIN_BYTES + b'Wants=foreign.service\n')
    elif problem == 'reload':
        state['NeedDaemonReload'] = 'yes'
    elif problem == 'requires':
        state['Requires'] = ''
    elif problem == 'after':
        state['After'] = 'timers.target'
    elif problem == 'duplicate':
        state['DropInPaths'] += f' {gate}'
    elif problem == 'not-loaded':
        state.update(DropInPaths=str(selected), Requires='', After='')
    elif problem == 'lookalike':
        state['DropInPaths'] = str(tmp_path / handoff.STARTUP_DROPIN)
        state.update(Requires='', After='')
    else:
        state['DropInPaths'] = str(selected)
    with pytest.raises(ValueError, match='startup prerequisite'):
        handoff._family_dropins(state, tmp_path, unit)


def test_dormant_observation_timer_keeps_original_calendar_and_owner(tmp_path, monkeypatch):
    unit = 'household-observation-capture.timer'
    _, state = gated(tmp_path, unit)
    state.update(LoadState='loaded', FragmentPath=str(tmp_path / unit), ActiveState='inactive',
                 MainPID='0', TimersCalendar=['*-*-* *:*:00,30 UTC'], AccuracyUSec='1s',
                 RandomizedDelayUSec='0', Persistent='no', Unit='household-observation-capture.service')
    monkeypatch.setattr(install, '_effective_state', lambda name: state if name == unit else
                        dict(LoadState='not-found', ActiveState='inactive', MainPID='0'))
    handoff._observation_units_inactive(tmp_path)
    install._verify_observation_definition(state, unit, tmp_path, b'')
    state['TimersCalendar'] = ['changed']
    with pytest.raises(ValueError, match='capture calendar'):
        install._verify_observation_definition(state, unit, tmp_path, b'')


def test_owned_forecast_pause_accepts_gated_family_exchange(tmp_path):
    unit = lifecycle.TIMERS[0]
    gate, state = gated(tmp_path, unit)
    state.update(ActiveState='inactive', FragmentPath=str(tmp_path / unit), UnitFileState='enabled')
    state.update({name: '17' for name in lifecycle.TRANSITIONS})
    file = gate.with_name('zzzz-household-native-forecast-timer.conf')
    family = tmp_path / 'family'
    family.mkdir(mode=0o700)
    original = b'[Timer]\nOnCalendar=old\n'
    replacement = b'[Timer]\nOnCalendar=new\n'
    file.write_bytes(replacement)
    file.chmod(0o600)
    source = family / 'forecast-timer.conf'
    source.write_bytes(replacement)
    source.chmod(0o600)
    before = dict(state, TimersCalendar=['old'])
    after = dict(state, DropInPaths=f'{gate} {file}', TimersCalendar=['new'])
    record = dict(paused={unit: before}, request=dict(root=str(tmp_path)), new_family=str(family),
                  old_targets={str(file): sha256(original).hexdigest()},
                  new_targets={str(file): sha256(replacement).hexdigest()})
    assert lifecycle._owned_pause(record, unit, after)
    after['DropInPaths'] += ' /foreign.conf'
    assert not lifecycle._owned_pause(record, unit, after)
    assert lifecycle._owned_pause(record, unit, before)
    gate.write_bytes(b'[Unit]\nWants=foreign.service\n')
    assert not lifecycle._owned_pause(record, unit, before)


@pytest.mark.parametrize('unit', sorted(lifecycle.OBSERVATION_TRIGGERS))
def test_collected_observation_trigger_preserves_exact_gate(tmp_path, unit):
    gate, before = gated(tmp_path, unit)
    target = str(tmp_path / unit)
    before.update(LoadState='loaded', ActiveState='inactive', UnitFileState='disabled',
                  FragmentPath=target, MainPID='0')
    before.update(dict.fromkeys(lifecycle.TRANSITIONS, '17'))
    after = dict(before, LoadState='not-found', FragmentPath='', DropInPaths='',
                 UnitFileState='', Requires='', After='')
    after.update(dict.fromkeys(lifecycle.TRANSITIONS, '0'))
    record = dict(
        paused={unit: before}, original={unit: before}, phase='quiesced',
        request=dict(root=str(tmp_path), manage_observations=True, previous_observation_schedule={}),
        old_targets={target: sha256(b'old').hexdigest()}, new_targets={target: None},
        new_observation_schedule=None,
    )

    assert handoff._family_dropins(after, tmp_path, unit) == []
    assert lifecycle._owned_pause(record, unit, after)
    assert not lifecycle._owned_pause(record, unit, dict(after, NeedDaemonReload='yes'))
    assert not lifecycle._owned_pause(record, unit, dict(after, Requires=handoff.STARTUP_GATE))
    assert not lifecycle._owned_pause(dict(record, new_targets={}), unit, after)
    fragment = tmp_path / unit
    fragment.write_bytes(b'foreign')
    assert not lifecycle._owned_pause(record, unit, after)
    fragment.unlink()
    gate.write_bytes(handoff.STARTUP_DROPIN_BYTES + b'# modified\n')
    assert not lifecycle._owned_pause(record, unit, after)


@pytest.mark.parametrize('unit', sorted(lifecycle.OBSERVATION_TRIGGERS))
def test_restored_observation_trigger_requires_sealed_fragment(tmp_path, unit):
    gate, after = gated(tmp_path, unit)
    fragment = tmp_path / unit
    target = str(fragment)
    content = b'[Unit]\nDescription=Owned observation trigger\n'
    fragment.write_bytes(content)
    fragment.chmod(0o600)
    after.update(LoadState='loaded', ActiveState='inactive', UnitFileState='static',
                 FragmentPath=target, MainPID='0')
    after.update(dict.fromkeys(lifecycle.TRANSITIONS, '0'))
    before = dict(after, LoadState='not-found', FragmentPath='', DropInPaths='',
                  UnitFileState='', Requires='', After='')
    record = dict(
        paused={unit: before}, original={unit: before}, phase='quiesced',
        request=dict(root=str(tmp_path), manage_observations=True),
        old_targets={target: None},
        new_targets={target: sha256(content).hexdigest()},
    )

    assert lifecycle._owned_pause(record, unit, after)
    with pytest.raises(ValueError, match='startup prerequisite'):
        handoff._family_dropins(before, tmp_path, unit)
    assert not lifecycle._owned_pause(record, unit, dict(after, NeedDaemonReload='yes'))
    assert not lifecycle._owned_pause(record, unit, dict(after, Requires=''))
    assert not lifecycle._owned_pause(record, unit, dict(after, ActiveState='active'))
    fragment.write_bytes(b'foreign')
    assert not lifecycle._owned_pause(record, unit, after)
    fragment.write_bytes(content)
    gate.write_bytes(handoff.STARTUP_DROPIN_BYTES + b'# modified\n')
    assert not lifecycle._owned_pause(record, unit, after)
