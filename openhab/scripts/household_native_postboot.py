"""Read-only diagnosis of an unfinished native thermal handoff after a reboot.

An interruption can leave old, new or mixed unit files. The previous boot's
timer-transition counters and monotonic deadlines cannot establish ownership
in the new manager. This checker identifies the on-disk family and separately
reads the new manager. It never closes the reservation or starts a timer.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import stat
import time

import household_native_lifecycle as lifecycle
from household.state_storage import read_private_file
from household_cycle_deploy import MAX_BYTES, _bytes, _systemctl
from household_native_training import effective_selection
from thermal_model.forcing_capture import _private_directory

NONCE = re.compile(r'[0-9a-f]{32}')
BOOT = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
HANDOFF_PHASES = {'preparing', 'armed', 'stopping', 'reserved', 'quiesced', 'reconciliation_required'}
STARTUP_UNIT = 'earthship-native-startup-readiness.service'


def _boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def _identity_boot(identity):
    if (not isinstance(identity, list) or len(identity) != 3
            or type(identity[0]) is not int or identity[0] <= 0
            or not isinstance(identity[1], str) or not identity[1].isdigit()
            or not isinstance(identity[2], str) or not BOOT.fullmatch(identity[2])):
        raise ValueError('Recorded process identity is invalid')
    return identity[2]


def _read_manager(nonce):
    fields = ('ActiveState', 'MainPID', 'ControlPID', 'Job')
    raw = _systemctl('show', f'thermal-native-activation-owner@{nonce}.service',
                     *[f'--property={name}' for name in fields])
    return dict(line.split('=', 1) for line in raw.splitlines())


def _check_inactive(nonce):
    state = _read_manager(nonce)
    if (state.keys() != {'ActiveState', 'MainPID', 'ControlPID', 'Job'}
            or state['ActiveState'] not in ('inactive', 'failed')
            or state['MainPID'] != '0' or state['ControlPID'] != '0' or state['Job']):
        raise ValueError('Current manager has an active or indeterminate reservation owner')


def _file_pin(path):
    target = Path(path)
    try:
        target.lstat()
    except FileNotFoundError:
        return None
    return sha256(_bytes(target, private=True)).hexdigest()


def _file_state(old, candidate):
    target_pins = {path: _file_pin(path) for path in old}
    if target_pins == old == candidate:
        return 'ambiguous', target_pins
    if target_pins == old:
        return 'original', target_pins
    if target_pins == candidate:
        return 'candidate', target_pins
    if candidate is not None and all(target_pins[path] in (old[path], candidate[path]) for path in old):
        return 'mixed', target_pins
    return 'unexpected', target_pins


def _lock_identity(path):
    lock = Path(path)
    info = lock.lstat()
    if (lock.resolve() != lock or not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1):
        raise ValueError('Original serving lock is invalid')
    return [info.st_dev, info.st_ino]


def _read_triggers(units):
    keys = ('LoadState', 'ActiveState', 'UnitFileState', 'FragmentPath', 'DropInPaths')
    return {
        unit: {key: value for key, value in lifecycle._timer(unit).items() if key in keys}
        for unit in units
    }


def inspect_reservation(directory, *, guard):
    """Bind observations to an exact persisted reservation. Return no authority."""
    directory = _private_directory(Path(directory))
    if directory.parent.name != 'activation-reservations' or not NONCE.fullmatch(directory.name):
        raise ValueError('Explicit native activation reservation required')
    status_path = directory / 'status.json'
    request_path = directory / 'request.json'
    status = lifecycle.read(status_path)
    data = status['request']
    request = lifecycle._bound_request(request_path, data)
    if status['phase'] not in HANDOFF_PHASES or request['phase'] not in ('reserve', 'handoff', 'release'):
        raise ValueError('Unfinished native activation required')
    if request['nonce'] != directory.name or request['start_attempted'] is not True:
        raise ValueError('Dispatched native reservation identity required')
    boot = _boot_id()
    previous_boot = _identity_boot(data['owner'])
    if not BOOT.fullmatch(boot) or boot == previous_boot or _identity_boot(status['manager']) != previous_boot:
        raise ValueError('Different boot from both reservation owners required')
    if any(lifecycle.process_identity(owner[0]) == owner for owner in (data['owner'], status['manager'])):
        raise ValueError('Previous reservation owner is still live')
    _check_inactive(directory.name)
    guard()
    lifecycle.verify_sources(data)
    root = Path(data['root'])
    run = Path(data['run'])
    if run.parent != directory.parent.parent or run.resolve() != run:
        raise ValueError('Original activation run is outside the reservation state')
    if lifecycle._reservation_dependencies(root, data) != status['dependencies']:
        raise ValueError('Boot-time unit dependency identity differs')
    if _lock_identity(data['shared_lock']) != status['lock_identity']:
        raise ValueError('Serving lock identity differs')

    old = Path(data['previous']['stage']).parent / 'family'
    if str(old) != status['old_family']:
        raise ValueError('Original family path differs')
    original_targets = lifecycle._reservation_targets(root, old, data)
    if original_targets != status['old_targets']:
        raise ValueError('Original family bytes differ')
    candidate = status['new_family']
    candidate_targets = status['new_targets']
    if candidate is None:
        if candidate_targets is not None:
            raise ValueError('Unacknowledged candidate target mapping')
    elif (request['phase'] not in ('handoff', 'release') or str(run / 'family') != candidate
          or request['family'] != candidate or status.get('stopping') is not None
          or lifecycle._reservation_targets(root, Path(candidate), request) != candidate_targets
          or candidate_targets.keys() != original_targets.keys()):
        raise ValueError('Candidate family or durable handoff acknowledgement differs')

    owned_triggers = lifecycle._reservation_triggers(data)
    if (set(status['original']) != set(owned_triggers)
            or set(status['paused']) - set(owned_triggers)
            or status.get('stopping') not in (*owned_triggers, None)):
        raise ValueError('Unexpected trigger ownership in reservation')
    if candidate is not None and set(status['paused']) != set(owned_triggers):
        raise ValueError('Candidate selection lacks complete trigger custody')

    disk, pins = _file_state(original_targets, candidate_targets)
    if candidate is None and disk == 'original':
        identities = {path: lifecycle._target_fingerprint(path) for path in original_targets}
        if identities != status['original_target_identities']:
            raise ValueError('Pre-handoff target identities differ')
    selection = effective_selection()
    trigger_states = _read_triggers(owned_triggers)

    guard()
    if (lifecycle.read(status_path) != status or lifecycle.read(request_path) != request
            or _boot_id() != boot or lifecycle._reservation_dependencies(root, data) != status['dependencies']
            or _lock_identity(data['shared_lock']) != status['lock_identity']
            or lifecycle._reservation_targets(root, old, data) != original_targets
            or (candidate is not None and
                lifecycle._reservation_targets(root, Path(candidate), request) != candidate_targets)
            or _file_state(original_targets, candidate_targets) != (disk, pins)
            or (candidate is None and disk == 'original' and any(
                lifecycle._target_fingerprint(path) != saved for path, saved in identities.items()))
            or effective_selection() != selection or _read_triggers(owned_triggers) != trigger_states):
        raise ValueError('Postboot handoff evidence changed during diagnosis')
    _check_inactive(directory.name)
    lifecycle.verify_sources(data, full=False)
    return dict(schema='earthship-native-postboot-observation/v1', reservation=directory.name,
                previous_boot=previous_boot, boot=boot,
                recorded_phase=status['phase'], on_disk_family=disk, effective_forecast=selection,
                status_payload_sha256=lifecycle._request_pin(status),
                request_payload_sha256=lifecycle._request_pin(request),
                target_sha256s=pins, trigger_states=trigger_states, activation_authorized=False,
                reservation_closed=False, automatic_actuation=False)


def plan_original_recovery(directory, *, guard):
    """Describe a rollback from a verified full or partial candidate install."""
    directory = Path(directory)
    observed = inspect_reservation(directory, guard=guard)
    if observed['on_disk_family'] not in ('mixed', 'candidate'):
        raise ValueError('Recovery plan requires a verified full or partial candidate install')
    status = lifecycle.read(directory / 'status.json')
    if lifecycle._request_pin(status) != observed['status_payload_sha256']:
        raise ValueError('Reservation status changed before recovery plan')
    data = status['request']
    root = Path(data['root'])
    candidate = Path(status['new_family'])
    from household_native_handoff import FILES
    forecast_source = candidate / FILES['forecast']
    forecast_target, = (target for target, source in lifecycle._target_sources(root, candidate).items()
                        if source == forecast_source)
    raw = _bytes(forecast_source, private=True)
    if sha256(raw).hexdigest() != status['new_targets'][forecast_target]:
        raise ValueError('Acknowledged candidate forecast definition changed')
    matches = re.findall(
        rb'^ExecStart=/[^\n]* --stage ([^\s;]+) --deployment-sha256 ([0-9a-f]{64})(?=\s|;)',
        raw, re.MULTILINE)
    if len(matches) != 1:
        raise ValueError('One acknowledged candidate forecast selection required')
    stage, deployment = (value.decode() for value in matches[0])
    if Path(stage).resolve() != Path(stage) or Path(stage).parent != candidate.parent:
        raise ValueError('Acknowledged candidate stage is outside its recorded family')
    candidate_selection = dict(stage=stage, deployment_sha256=deployment)
    if observed['effective_forecast'] not in (data['previous'], candidate_selection):
        raise ValueError('Effective forecast is outside the recorded native handoff')

    old = Path(status['old_family'])
    sources = lifecycle._target_sources(root, old)
    if data.get('manage_observations') is True:
        from household_native_family import OBSERVATION_FILES
        reference = data['previous_observation_schedule']
        if reference is not None:
            lifecycle._observation_manifest(reference, old)
        sources.update({str(root / name): None if reference is None else Path(reference['path']).parent / name
                        for name in OBSERVATION_FILES.values()})
    if sources.keys() != status['old_targets'].keys():
        raise ValueError('Incomplete original unit source mapping')

    changes = []
    for target, observed_pin in observed['target_sha256s'].items():
        guard()
        previous_pin = status['old_targets'][target]
        if previous_pin == observed_pin:
            continue
        if observed_pin != status['new_targets'][target]:
            raise ValueError('Unowned unit file in reversal plan')
        source = sources[target]
        if (source is None and previous_pin is not None
                or source is not None and sha256(_bytes(source, private=True)).hexdigest() != previous_pin):
            raise ValueError('Original unit source bytes changed')
        changes.append(dict(target=target, expected_sha256=observed_pin, original_sha256=previous_pin,
                            original_source=None if source is None else str(source)))
    if inspect_reservation(directory, guard=guard) != observed:
        raise ValueError('Handoff observation changed before recovery plan completed')
    return dict(schema='earthship-native-original-recovery-plan/v1', observation=observed,
                changes=changes, activation_authorized=False, reservation_closed=False)


def check_startup(reservations, *, guard):
    """Admit startup only after a bounded, stable read of terminal reservations."""
    root = _private_directory(reservations)
    boot = _boot_id()
    if not BOOT.fullmatch(boot):
        raise ValueError('Current boot identity required')

    def fingerprint(path):
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None
        return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns

    def inventory():
        records = {}
        for entry in root.iterdir():
            guard()
            if len(records) >= 512 or not NONCE.fullmatch(entry.name):
                raise ValueError('Bounded native reservation namespace required')
            _private_directory(entry)
            records[entry.name] = (fingerprint(entry), fingerprint(entry / 'request.json'),
                                   fingerprint(entry / 'status.json'))
        return records

    managed_hold = lifecycle.managed_startup_hold(root.parent)
    hold_before = fingerprint(managed_hold)
    before = inventory()
    unfinished = []
    for nonce in sorted(before):
        guard()
        if not lifecycle._finished_attempt(root / nonce):
            unfinished.append(nonce)
    if inventory() != before or fingerprint(managed_hold) != hold_before or _boot_id() != boot:
        raise ValueError('Native reservation inventory changed during startup readback')
    return dict(schema='earthship-native-startup-readiness/v1', boot=boot,
                status='blocked' if unfinished or hold_before is not None else 'ready',
                reservations=len(before), unfinished=unfinished,
                managed_hold_present=hold_before is not None, automatic_actuation=False)


def inspect_managed_hold(reservations, packet_path, *, guard):
    """Read a sealed outer handoff across boots without granting recovery authority."""
    root = _private_directory(reservations)
    if root.name != 'activation-reservations':
        raise ValueError('Explicit native reservation namespace required')
    hold_path = lifecycle.managed_startup_hold(root.parent)
    hold = lifecycle.read(hold_path)
    boot = _boot_id()
    if (hold.get('schema') != 'earthship-managed-native-startup-hold/v1'
            or not BOOT.fullmatch(hold.get('boot', ''))
            or not BOOT.fullmatch(boot) or hold['boot'] == boot):
        raise ValueError('Managed hold from a different boot required')
    intent_path = Path(hold['intent'])
    if intent_path.name != 'intent.json' or not intent_path.is_absolute():
        raise ValueError('Exact managed pause intent required')
    _private_directory(intent_path.parent)
    intent = lifecycle.read(intent_path)
    binding_path = intent_path.with_name('BINDING.json')
    binding_raw = _bytes(binding_path, private=True)
    binding = json.loads(binding_raw)
    pin = sha256(binding_raw).hexdigest()
    if (pin != hold.get('binding') or pin != intent.get('binding')
            or lifecycle._request_pin(intent) != hold.get('intent_sha256')
            or binding.get('boot') != hold['boot']):
        raise ValueError('Managed pause intent or binding changed')
    packet_path = Path(packet_path)
    if not packet_path.is_absolute() or packet_path.name != 'SELECTORS.private.json':
        raise ValueError('Explicit sealed selector packet required')
    packet_raw = _bytes(packet_path, private=True)
    if sha256(packet_raw).hexdigest() != binding.get('packet'):
        raise ValueError('Managed selector packet binding differs')
    packet = json.loads(packet_raw)
    records = packet['selectors']
    if set(records) != {'learner', 'owner', 'writer'} or packet.get('automatic_actuation') is not False:
        raise ValueError('Exact read-only managed selector cohort required')
    targets = {name: Path(row['target']) for name, row in records.items()}
    if len(set(targets.values())) != len(targets) or any(not path.is_absolute() for path in targets.values()):
        raise ValueError('Distinct absolute selector targets required')
    sides = {side: {name: row[side]['sha256'] for name, row in records.items()}
             for side in ('before', 'after')}
    if any(not isinstance(pin, str) or not re.fullmatch('[0-9a-f]{64}', pin)
           for side in sides.values() for pin in side.values()):
        raise ValueError('Exact selector image digests required')

    def observations():
        observed = {}
        for name, target in targets.items():
            guard()
            try:
                raw, _ = read_private_file(target, MAX_BYTES)
                observed[name] = sha256(raw).hexdigest()
            except (OSError, ValueError):
                observed[name] = None
        return observed, effective_selection()

    pins, effective = observations()
    if (observations() != (pins, effective) or _boot_id() != boot
            or lifecycle.read(hold_path) != hold or lifecycle.read(intent_path) != intent
            or _bytes(binding_path, private=True) != binding_raw
            or _bytes(packet_path, private=True) != packet_raw):
        raise ValueError('Managed postboot evidence changed during readback')
    guard()
    matching = [side for side, expected in sides.items() if pins == expected]
    if matching:
        disk = matching[0] if len(matching) == 1 else 'ambiguous'
    else:
        disk = ('mixed' if all(pin in (sides['before'][name], sides['after'][name])
                               for name, pin in pins.items()) else 'unexpected')
    selection = ('before' if effective == packet['previous'] else
                 'after' if effective == packet['candidate'] else 'unexpected')
    return dict(schema='earthship-managed-native-postboot/v1', boot=boot, previous_boot=hold['boot'],
                binding=pin, on_disk_selectors=disk, selector_pins=pins, effective_selection=selection,
                status='attended_recovery_required', automatic_actuation=False)


def _managed_boot_quiescence(binding, guard):
    scope = 'earthship-job-' + sha256(('capture-recovery:' + binding['pin']).encode()).hexdigest()[:32] + '.scope'
    states = ('ActiveState', 'MainPID', 'ControlPID', 'Job')

    def properties(unit, fields):
        guard()
        raw = _systemctl('show', unit, *[f'--property={field}' for field in fields])
        values = dict(line.split('=', 1) for line in raw.splitlines())
        if values.keys() != set(fields):
            raise ValueError('Incomplete managed startup manager observation')
        return values

    observed = properties(STARTUP_UNIT, (*states, 'Result', 'ExecMainStatus'))
    if observed != dict(ActiveState='failed', MainPID='0', ControlPID='0', Job='',
                        Result='exit-code', ExecMainStatus='2'):
        raise ValueError('Current startup prerequisite has not refused admission')
    units = binding['triggers']
    if not isinstance(units, dict) or not 1 <= len(units) <= 16:
        raise ValueError('Bounded managed trigger set required')
    for unit, row in units.items():
        worker = row['route']['Unit']
        if (not re.fullmatch(r'[A-Za-z0-9_.@-]+\.(?:timer|path)', unit)
                or not re.fullmatch(r'[A-Za-z0-9_.@-]+\.service', worker)):
            raise ValueError('Exact managed trigger and service names required')
        trigger = properties(unit, ('ActiveState', 'Job'))
        work = properties(worker, states)
        if (trigger['ActiveState'] not in ('inactive', 'failed') or trigger['Job']
                or work['ActiveState'] not in ('inactive', 'failed') or work['Job']
                or work['MainPID'] != '0' or work['ControlPID'] != '0'):
            raise ValueError('Managed trigger or worker is not quiescent')
    guard()
    active = _systemctl('list-units', '--all', '--no-legend', '--plain',
                        '--state=active,activating,reloading,deactivating',
                        scope, 'thermal-native-activation-owner@*.service')
    if active:
        raise ValueError('Managed scope or native activation owner still active')


def plan_managed_alignment(reservations, packet_path, *, guard):
    """Prepare exact supporting-file changes after native recovery has settled."""
    observed = inspect_managed_hold(reservations, packet_path, guard=guard)
    side = observed['effective_selection']
    if side == 'unexpected' or observed['on_disk_selectors'] in ('unexpected', 'ambiguous'):
        raise ValueError('Managed alignment requires a known effective selection and owned selector bytes')
    readiness = check_startup(reservations, guard=guard)
    if readiness['unfinished'] or not readiness['managed_hold_present']:
        raise ValueError('Native reservations must settle while the managed hold remains')
    hold = lifecycle.read(lifecycle.managed_startup_hold(Path(reservations).parent))
    binding_raw = _bytes(Path(hold['intent']).with_name('BINDING.json'), private=True)
    packet_raw = _bytes(packet_path, private=True)
    binding = json.loads(binding_raw)
    if (sha256(binding_raw).hexdigest() != observed['binding']
            or sha256(packet_raw).hexdigest() != binding.get('packet')):
        raise ValueError('Managed alignment seals changed')
    _managed_boot_quiescence(dict(binding, pin=observed['binding']), guard)
    changes = []
    for name, record in json.loads(packet_raw)['selectors'].items():
        guard()
        image = record[side]
        original = observed['selector_pins'][name]
        if sha256(_bytes(image['path'], private=True)).hexdigest() != image['sha256']:
            raise ValueError('Sealed managed selector image changed')
        if original != image['sha256']:
            changes.append(dict(target=record['target'], current_sha256=original,
                                source=image['path'], source_sha256=image['sha256']))
    if (inspect_managed_hold(reservations, packet_path, guard=guard) != observed
            or check_startup(reservations, guard=guard) != readiness):
        raise ValueError('Managed state changed before alignment plan completed')
    _managed_boot_quiescence(dict(binding, pin=observed['binding']), guard)
    return dict(schema='earthship-managed-native-alignment-plan/v1', observation=observed,
                changes=changes, activation_authorized=False, managed_hold_cleared=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reservation', type=Path,
                        help='reservation directory, or its parent for startup and managed modes')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--startup-check', action='store_true',
                      help='refuse startup while any native activation reservation is unfinished')
    mode.add_argument('--plan-original', action='store_true',
                        help='describe restoring the original family after a full or partial candidate install')
    mode.add_argument('--inspect-managed', type=Path, metavar='PACKET',
                      help='inspect a previous boot’s managed hold using its sealed selector packet')
    mode.add_argument('--plan-managed', type=Path, metavar='PACKET',
                      help='plan selector alignment while the blocked manager is quiescent')
    args = parser.parse_args()
    deadline = time.monotonic() + 30

    def guard():
        if time.monotonic() >= deadline:
            raise TimeoutError('Bounded postboot diagnosis elapsed')

    if args.startup_check:
        result = check_startup(args.reservation, guard=guard)
        print(json.dumps(result, sort_keys=True))
        return 0 if result['status'] == 'ready' else 2
    if args.plan_original:
        result = plan_original_recovery(args.reservation, guard=guard)
        print(json.dumps(result, sort_keys=True))
        return 0
    if args.inspect_managed:
        result = inspect_managed_hold(args.reservation, args.inspect_managed, guard=guard)
        print(json.dumps(result, sort_keys=True))
        return 2
    if args.plan_managed:
        result = plan_managed_alignment(args.reservation, args.plan_managed, guard=guard)
        print(json.dumps(result, sort_keys=True))
        return 2
    result = inspect_reservation(args.reservation, guard=guard)
    print(json.dumps(result, sort_keys=True))
    return 2 if result['on_disk_family'] in ('ambiguous', 'mixed', 'unexpected') else 0


if __name__ == '__main__':
    raise SystemExit(main())
