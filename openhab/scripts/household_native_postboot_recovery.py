"""Apply one exact reviewed supporting-selector plan while retaining the startup hold."""

from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import fcntl
import json
import os
import stat

from household.state_storage import _write_new, read_private_file
from household_cycle_deploy import MAX_BYTES
import household_native_lifecycle as lifecycle
from household_native_postboot import check_startup, plan_managed_alignment
from thermal_model.runtime_bundle import _sync_directory


@contextmanager
def _alignment_lock(state):
    lock = state / 'managed-postboot-alignment.lock'
    fd = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
            raise ValueError('Owned private managed alignment lock required')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if lock.lstat().st_ino != info.st_ino:
            raise ValueError('Managed alignment lock changed')
        yield
    finally:
        os.close(fd)


def apply_reviewed_plan(reservations, packet_path, plan_pin, *, exchange, guard):
    """Keep every completed atomic exchange visible for a fresh plan on retry."""
    state = Path(reservations).parent
    hold = lifecycle.managed_startup_hold(state)
    with _alignment_lock(state):
        original_hold = lifecycle.read(hold)
        plan = plan_managed_alignment(reservations, packet_path, guard=guard)
        if lifecycle._request_pin(plan) != plan_pin:
            raise ValueError('Reviewed alignment plan differs from live readback')
        side = plan['observation']['effective_selection']
        while plan['changes']:
            guard()
            change, *remaining = plan['changes']
            target, source = Path(change['target']), Path(change['source'])
            current, _ = read_private_file(target, MAX_BYTES)
            replacement, _ = read_private_file(source, MAX_BYTES)
            if (sha256(current).hexdigest() != change['current_sha256']
                    or sha256(replacement).hexdigest() != change['source_sha256']
                    or lifecycle.read(hold) != original_hold):
                raise ValueError('Managed selector preimage, replacement, or hold changed')
            exchange(target, current, replacement)
            plan = plan_managed_alignment(reservations, packet_path, guard=guard)
            if (plan['changes'] != remaining or plan['observation']['effective_selection'] != side
                    or lifecycle.read(hold) != original_hold):
                raise ValueError('Managed alignment changed after atomic exchange')
        return dict(aligned=side, hold_retained=True, timers_started=False, automatic_actuation=False)


def retire_reviewed_hold(reservations, packet_path, plan_pin, *, verify_pair, guard):
    """Persist proof of a coherent serving pair before letting the manager start."""
    state = Path(reservations).parent
    hold = lifecycle.managed_startup_hold(state)
    with _alignment_lock(state):
        held = lifecycle.read(hold)
        plan = plan_managed_alignment(reservations, packet_path, guard=guard)
        if plan['changes'] or lifecycle._request_pin(plan) != plan_pin:
            raise ValueError('Exact reviewed aligned plan required for hold retirement')
        observed = plan['observation']
        verify_pair(observed['effective_selection'])
        if (plan_managed_alignment(reservations, packet_path, guard=guard) != plan
                or lifecycle.read(hold) != held):
            raise ValueError('Aligned state changed during effective pair verification')
        receipt = state / ('managed-postboot-aligned-' + observed['binding'] + '.json')
        record = dict(schema='earthship-managed-postboot-retirement/v1', boot=observed['boot'],
                      previous_boot=observed['previous_boot'], plan_sha256=plan_pin,
                      hold_sha256=lifecycle._request_pin(held), side=observed['effective_selection'],
                      binding=observed['binding'], automatic_actuation=False)
        try:
            _write_new(receipt, json.dumps(record, sort_keys=True, separators=(',', ':')).encode())
        except FileExistsError:
            if lifecycle.read(receipt) != record:
                raise ValueError('Prior managed retirement receipt differs')
        _sync_directory(state)
        if lifecycle.read(receipt) != record or lifecycle.read(hold) != held:
            raise ValueError('Managed hold or retirement receipt changed before release')
        # Revalidate manager and sources after recording proof, before admission.
        if plan_managed_alignment(reservations, packet_path, guard=guard) != plan:
            raise ValueError('Aligned state changed before hold retirement')
        guard()
        hold.unlink()
        _sync_directory(state)
        return receipt


def resume_reviewed_triggers(reservations, binding_path, receipt_pin, *,
                             trigger_set, verify_pair, verify_ready_gate, guard):
    """Reconcile schedules from the sealed pre-pause set after hold retirement."""
    state = Path(reservations).parent
    with _alignment_lock(state):
        binding_raw, _ = read_private_file(Path(binding_path), MAX_BYTES)
        binding_pin = sha256(binding_raw).hexdigest()
        binding = json.loads(binding_raw)
        receipt_path = state / f'managed-postboot-aligned-{binding_pin}.json'
        receipt = lifecycle.read(receipt_path)
        ready = check_startup(reservations, guard=guard)
        if (ready['status'] != 'ready' or receipt.get('boot') != ready['boot']
                or receipt.get('previous_boot') != binding.get('boot')
                or receipt.get('binding') != binding_pin
                or receipt.get('schema') != 'earthship-managed-postboot-retirement/v1'
                or receipt.get('side') not in ('before', 'after')
                or receipt.get('automatic_actuation') is not False
                or lifecycle._request_pin(receipt) != receipt_pin):
            raise ValueError('Retired hold and exact verified recovery receipt required')
        triggers = trigger_set(binding['triggers'])
        if triggers.binding != binding['triggers']:
            raise ValueError('Exact sealed trigger bindings required')

        def verify_resume():
            guard()
            verify_pair(receipt['side'])
            if (check_startup(reservations, guard=guard)['status'] != 'ready'
                    or lifecycle.read(receipt_path) != receipt
                    or read_private_file(Path(binding_path), MAX_BYTES)[0] != binding_raw):
                raise ValueError('Managed resumption preimages changed')

        restored = triggers.restore(verify_resume)
        if tuple(binding['triggers']) != restored:
            raise ValueError('Restored outside the exact originally active cohort')
        verify_ready_gate()
        verify_resume()
        triggers.verify(phase='active')
        terminal = state / f'managed-postboot-restored-{binding_pin}.json'
        record = dict(schema='earthship-managed-postboot-restoration/v1', boot=ready['boot'],
                      retirement_sha256=receipt_pin, binding=binding_pin,
                      restored=list(restored), automatic_actuation=False)
        try:
            _write_new(terminal, json.dumps(record, sort_keys=True, separators=(',', ':')).encode())
        except FileExistsError:
            if lifecycle.read(terminal) != record:
                raise ValueError('Existing managed restoration receipt differs')
        _sync_directory(state)
        if lifecycle.read(terminal) != record:
            raise ValueError('Managed restoration receipt changed')
        return terminal
