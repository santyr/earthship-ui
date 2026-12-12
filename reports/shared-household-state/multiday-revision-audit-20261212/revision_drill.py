"""Isolated historical replay and return drill. Only private fixtures may move."""
from hashlib import sha256
from pathlib import Path
import os
import sys

from household.codec import canonical, loads, identity
from household.multiday_replay import replay_retained_score
from household.calibrated_multiday_pack import replay_packed_score
from household.calibrated_receipt_selection import ReceiptSelection, MAX_SELECTION_BYTES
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


def selected_routes(owner, route):
    path = Path(route['path'])
    selected = ReceiptSelection(path, manifest_sha256=route['sha256'], owner_store=owner)
    raw = read_private_file(path, MAX_SELECTION_BYTES)[0]
    check(sha256(raw).hexdigest() == route['sha256'], 'receipt manifest changed')
    selected.verify()
    return selected, loads(raw)


def packed_options(owner, table, name):
    entry = table['routes'][name]
    receipt = owner / 'forecasts' / entry['receipt']
    check(not _exists(receipt), 'loose candidate must be absent in packed drill')
    return dict(table['packs'][entry['pack']], original_path=receipt)


def prepare(owner, root, guard, route=None):
    check(os.statvfs(owner).f_flag & os.ST_RDONLY, 'read-only owner required')
    check(root.resolve() == root and not root.is_relative_to(owner), 'isolated drill required')
    require_private_directory(root.parent)
    if route is not None:
        selection, table = selected_routes(owner, route)
        audit = census(owner, guard, inspect_pin='latest_matching', packed_routes=table['routes'])
        name = audit['packed_marker']
        packed_options(owner, table, name)
        check(selection.read_candidate(owner, owner / 'forecasts' / name,
              table['routes'][name]['marker_sha256'], guard) is not None, 'packed candidate required')
        selection.verify()
    else:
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
    if route is not None:
        plan.update(schema='multiday-revision-drill/v2', receipt_selection=route)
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
    options = dict(report_path=projected, report_sha256=row['bytes_sha256'],
                   interpreter=sys.executable, scratch=Path.cwd() / 'scratch', guard=guard)
    if plan['schema'] == 'multiday-revision-drill/v2':
        selection, table = selected_routes(owner, plan['receipt_selection'])
        name = plan['audit']['packed_marker']
        sources = packed_options(owner, table, name)
        result = replay_packed_score(**sources, **options)
        selection.verify()
        check(sources == packed_options(owner, table, name), 'packed route changed')
    else:
        check(plan['schema'] == 'multiday-revision-drill/v1' and 'receipt_selection' not in plan,
              'explicit fixture schema required')
        result = replay_retained_score(owner_store=owner, **options)
    check(result['report_id'] == plan['audit']['inspected']['report']
          and result['original_clocks_and_bytes_equal'] is True
          and result['automatic_actuation'] is False and result['observation_acquisition'] is False
          and result['operational_selection_changed'] is False, 'replay differs')
    _original(projected, row)
    _write_new(root / (stage + '.json'), canonical(result))
    print('Reproduced from', stage, result['report_id'][:12], result['report_bytes_sha256'][:12])


if __name__ == '__main__':
    owner = Path.home() / '.local/state/household-intel/calibrated-energy'
    args = sys.argv[1:]
    packed = args[0] == '--packed'
    if packed:
        args = args[1:]
    root = Path.cwd() / ('packed-revision-drill' if packed else 'revision-drill')
    guard = PublicationHeadroom().check
    guard()
    mode = args[0]
    if mode == 'prepare':
        route = None
        if packed:
            manifest = loads(read_private_file(Path.cwd() / 'CANDIDATE-MANIFEST.private.json', 1 << 20)[0])
            check(manifest['owner_store'] == str(owner), 'different calibrated owner')
            route = manifest['receipt_selection']
        prepare(owner, root, guard, route)
    else:
        plan = loads(read_private_file(root / 'PLAN.json', 32768)[0])
        check(('receipt_selection' in plan) == packed and identity(plan) == args[1] and plan['owner'] == str(owner), 'drill plan differs')
        if mode == 'return':
            check(os.statvfs(owner).f_flag & os.ST_RDONLY, 'read-only owner required')
            select_fixture(root, plan['fixture'], 'active')
            print('Private fixture restored')
        else:
            verify(owner, root, plan, mode, guard)
    guard()
