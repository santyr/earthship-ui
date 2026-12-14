"""One UTC observation opportunity, with exact legacy schedule reconstruction."""
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

import pytest

import household_native_common_capture as common
import household_native_family as family
import household_native_handoff as handoff
import household_native_install as install
from household.codec import canonical
from household.state_storage import _write_new

REVISION = 'a' * 40


def config(tmp_path, archive):
    body = {key: str(tmp_path / key) for key in common.PATHS}
    body.update(schema=common.MEMBERSHIP_SCHEMA if archive else common.HISTORY_SCHEMA,
                profile_sha256='a'*64, extended_pv=False, maximum_store_bytes=8*1024*1024,
                history_catalog=dict(path=str(tmp_path/'catalog'), max_segments=3, legacy_ledger=str(tmp_path/'older')))
    if archive:
        body['history_membership_archive'] = dict(directory=str(tmp_path/'pack'), sha256='b'*64)
    raw = canonical(body)
    path = tmp_path / ('packed-config.json' if archive else 'loose-config.json')
    _write_new(path, raw)
    pin = sha256(raw).hexdigest()
    assert common.read_config(path, pin) == (body, raw)
    return body, dict(path=str(path), sha256=pin)


def test_catalog_observation_slot_replays_old_and_new_definitions(tmp_path, monkeypatch):
    import json
    import household_native_lifecycle as lifecycle
    from household_cycle_deploy import _write, _encode
    body, reference = config(tmp_path, True)
    selected = dict(stage=str(tmp_path/'stage'), deployment_sha256='d'*64,
                    common_capture=reference, shared_state_store=body['shared_state_store'])
    source = tmp_path/'stage/sources/openhab/scripts'
    source.mkdir(parents=True)
    for name in ('component_household_worker.py', 'household/state_history_catalog.py',
                 'household/state_history_membership_pack.py', 'household/state_history_membership_rollover.py'):
        (source/name).parent.mkdir(exist_ok=True)
        copyfile(Path(__file__).parent/name, source/name)
    monkeypatch.setattr(family, '_stage_record', lambda *_: {'code_revision': REVISION})
    monkeypatch.setattr(family, 'verify', lambda *a, **kw: selected)
    tmp_path.chmod(0o700)
    root = tmp_path/'family'
    root.mkdir(mode=0o700)
    _write(root/'family.json', _encode(selected))
    options = dict(guard=lambda:None,history_catalog=body['history_catalog']['path'],history_max_segments=3)
    old = family.prepare_observation_schedule(root,tmp_path/'old',**options)
    new = family.prepare_observation_schedule(root,tmp_path/'new',single_slot=True,**options)
    assert old['schema']==family.CATALOG_OBSERVATION_SCHEDULE_SCHEMA and 'single_slot' not in old['options']
    assert new['schema']==family.SLOT_OBSERVATION_SCHEDULE_SCHEMA and new['options']['single_slot'] is True
    assert not new['install_authorized'] and not new['automatic_actuation'] and not new['live_units_changed']
    timer='household-observation-capture.timer'
    for name in family.OBSERVATION_FILES.values():
        before=(tmp_path/'old'/name).read_bytes()
        after=(tmp_path/'new'/name).read_bytes()
        if name==timer:
            assert before.replace(b'*:*:00,30 UTC',b'*:01/5:48 UTC')==after and before!=after
        else:
            assert before==after
    for directory,expected in [('old',old),('new',new)]:
        path=tmp_path/directory/'observation-schedule.json'
        pin={'path':str(path), 'sha256':sha256(path.read_bytes()).hexdigest()}
        assert lifecycle._observation_manifest(pin,root)==expected
    path.write_text(json.dumps(dict(new,options=dict(new['options'],single_slot=False))))
    with pytest.raises(ValueError,match='closed unselected'):
        family.verify_observation_schedule(tmp_path/'new',guard=lambda:None)
    with pytest.raises(ValueError):
        lifecycle._observation_manifest(pin,root)
    with pytest.raises(ValueError):
        family.prepare_observation_schedule(root,tmp_path/'invalid',single_slot=1,**options)


def test_observation_timer_selection_bound_to_original_bytes(tmp_path):
    unit = 'household-observation-capture.timer'
    _, state = gated(tmp_path, unit)
    calendar = '*-*-* *:01/5:48 UTC'
    original = '*-*-* *:*:00,30 UTC'
    state.update(LoadState='loaded', FragmentPath=str(tmp_path/unit), ActiveState='inactive',
                 MainPID='0', TimersCalendar=[calendar], AccuracyUSec='1s',
                 RandomizedDelayUSec='0', Persistent='no', Unit='household-observation-capture.service')
    raw = ('[Timer]\nOnCalendar='+calendar+'\n').encode()
    install._verify_observation_definition(state, unit, tmp_path, raw)
    for changed in (raw+raw, raw.replace(calendar.encode(), original.encode()), raw.replace(b'48', b'02')):
        with pytest.raises(ValueError):
            install._verify_observation_definition(state, unit, tmp_path, changed)
    with pytest.raises(ValueError):
        install._verify_observation_definition(dict(state, TimersCalendar=[original]), unit, tmp_path, raw)


def test_observation_capture_has_delivery_room_through_utc_rollover():
    from datetime import datetime, timedelta, timezone
    from household.observation_capture import scheduled_observation_fits
    for start in [datetime(2026,11,1,7,56,48,tzinfo=timezone.utc),
                  datetime(2026,12,13,23,56,48,tzinfo=timezone.utc)]:
        for n in range(12):
            trigger = start+timedelta(minutes=5*n)
            assert scheduled_observation_fits(trigger)
            assert scheduled_observation_fits(trigger+timedelta(seconds=29))
            assert not scheduled_observation_fits(trigger+timedelta(seconds=30))
            assert not scheduled_observation_fits(trigger-timedelta(seconds=8))


def gated(root, unit):
    gate = root / (unit + '.d') / handoff.STARTUP_DROPIN
    gate.parent.mkdir(mode=0o700)
    gate.write_bytes(handoff.STARTUP_DROPIN_BYTES)
    gate.chmod(0o600)
    state = dict(DropInPaths=str(gate), Requires=handoff.STARTUP_GATE,
                 After=f'timers.target {handoff.STARTUP_GATE}', NeedDaemonReload='no')
    return gate, state
