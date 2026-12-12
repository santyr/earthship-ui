"""Isolated historical replay and return drill. Only private fixtures may move."""
from hashlib import sha256
from pathlib import Path
import os
import sys

from household.codec import canonical, loads, identity
from household.multiday_replay import replay_retained_score
from fixture_moves import _original, _rename, _exists
from household.state_storage import signature, read_private_file, require_private_directory, _write_new
from household_cycle_pressure import PublicationHeadroom
from multiday_revisions import census, check, schedule


def layout(root, row):
    require_private_directory(root)
    pin = row['bytes_sha256']
    check(schedule.DIGEST.fullmatch(pin), 'invalid fixture digest')
    paths = []
    for name in ('active', 'archive'):
        folder = root / name
        require_private_directory(folder)
        paths.append(folder / (pin + schedule.SUFFIX))
    check(sum(_exists(p) for p in paths) == 1, 'exactly one fixture original required')
    existing = next(p for p in paths if _exists(p))
    _original(existing, row)
    return existing, paths


def select_fixture(root, row, destination):
    current, paths = layout(root, row)
    check(destination in ('active', 'archive'), 'explicit rehearsal direction required')
    target = paths[int(destination == 'archive')]
    if target != current:
        _rename(current, target)
    check(layout(root, row)[0] == target, 'fixture selection differs')


def prepare(owner, root, guard):
    check(os.statvfs(owner).f_flag & os.ST_RDONLY, 'read-only owner required')
    check(root.resolve() == root and not root.is_relative_to(owner), 'isolated drill required')
    require_private_directory(root.parent)
    audit = census(owner, guard, inspect_pin='latest_matching')
    pin = audit['inspected']['pin']
    path = owner / 'outcomes' / (pin + schedule.SUFFIX)
    raw = read_private_file(path, schedule.MAX_BYTES + 327680)[0]
    check(sha256(raw).hexdigest() == pin and signature(path) == audit['inspected']['signature'],
          'original changed after census')
    root.mkdir(mode=0o700)
    for name in ('active', 'archive'):
        (root / name).mkdir(mode=0o700)
    fixture = root / 'active' / path.name
    _write_new(fixture, raw)
    row = dict(bytes=len(raw), bytes_sha256=pin, signature=signature(fixture))
    plan = dict(schema='multiday-revision-drill/v1', audit=audit, fixture=row, owner=str(owner))
    check(row['signature'][:2] != signature(path)[:2], 'independent fixture required')
    _write_new(root / 'PLAN.json', canonical(plan))
    guard()
    select_fixture(root, row, 'archive')
    print('Isolated fixture selected', identity(plan), flush=True)


def verify(owner, root, plan, stage, guard):
    check(stage in ('archive', 'active'), 'explicit replay view required')
    row = plan['fixture']
    actual, _ = layout(root, row)
    projected = owner / 'outcomes' / actual.name
    check(actual.parent.name == stage and actual.samefile(projected)
          and os.statvfs(projected).f_flag & os.ST_RDONLY
          and os.statvfs(owner).f_flag & os.ST_RDONLY, 'read-only fixture mount required')
    result = replay_retained_score(owner_store=owner, report_path=projected,
        report_sha256=row['bytes_sha256'], interpreter=sys.executable,
        scratch=Path.cwd() / 'scratch', guard=guard)
    check(result['report_id'] == plan['audit']['inspected']['report']
          and result['original_clocks_and_bytes_equal'] is True
          and result['automatic_actuation'] is False and result['observation_acquisition'] is False
          and result['operational_selection_changed'] is False, 'replay differs')
    _original(projected, row)
    _write_new(root / (stage + '.json'), canonical(result))
    print('Reproduced from', stage, result['report_id'][:12], result['report_bytes_sha256'][:12])


if __name__ == '__main__':
    owner = Path.home() / '.local/state/household-intel/calibrated-energy'
    root = Path.cwd() / 'revision-drill'
    guard = PublicationHeadroom().check
    guard()
    mode = sys.argv[1]
    if mode == 'prepare':
        prepare(owner, root, guard)
    else:
        plan = loads(read_private_file(root / 'PLAN.json', 32768)[0])
        check(identity(plan) == sys.argv[2] and plan['owner'] == str(owner), 'drill plan differs')
        if mode == 'return':
            check(os.statvfs(owner).f_flag & os.ST_RDONLY, 'read-only owner required')
            select_fixture(root, plan['fixture'], 'active')
            print('Private fixture restored')
        else:
            verify(owner, root, plan, mode, guard)
    guard()
