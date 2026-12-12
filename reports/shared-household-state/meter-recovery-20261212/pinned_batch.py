"""Consume an explicit, independently pinned rehearsal with the selected scorer."""
import argparse
import os
from pathlib import Path
from grouped import (check, read, read_private_file, sha256, schedule, loads,
                     PublicationHeadroom, retained_candidate_validations, ReceiptSelection)
from transition import prepare, pins, change

SCORER = '0825f70326a2424a56f3626e14b806114b0f55fb2e82450e96c10dbd9cd73e1a'


def verified(path, pin):
    blob = read_private_file(path,1<<20)[0]
    check(sha256(blob).hexdigest() == pin, 'different pinned input')
    return loads(blob)


def exact_plan(forward, reverse, owner, selection):
    plan = forward['plan']
    check(forward['reverse'] is False and reverse['reverse'] is True
          and reverse['plan'] == plan and forward['before'] == reverse['after']
          and forward['after'] == reverse['before'] and forward['before'] != forward['after']
          and forward['completed'] and reverse['completed']
          and plan == pins(owner,selection,plan['additions'])
          and 1 <= len(plan['additions']) <= 6, 'rehearsal mismatch')
    return plan


def check_return(evidence, plan, selected):
    intent = read(evidence/'intent.json')
    check(intent['reverse'] is False and intent['plan'] == plan, 'different forward operation')
    for field in ('before', 'after'):
        verified(evidence/(field+'.json'),intent[field])
    completed = evidence/'completed.json'
    if completed.exists():
        result = read(completed)
        check(all(result[k] == v for k,v in intent.items()) and result['completed'],
              'completion record differs')
    else:
        check(sha256(selected).hexdigest() == intent['after'], 'unconfirmed forward index')


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['check','install','return'])
    parser.add_argument('drill',type=Path)
    parser.add_argument('forward_pin')
    parser.add_argument('reverse_pin')
    parser.add_argument('evidence',type=Path)
    parser.add_argument('--installed',type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    folder = root/'meter-recovery'
    guard = PublicationHeadroom().check
    guard()
    manifest = verified(root/'CANDIDATE-MANIFEST.private.json',SCORER)
    owner = Path(manifest['owner_store'])
    check(owner == Path.home()/'.local/state/household-intel/calibrated-energy'
          and owner.resolve() == owner and
          Path(schedule.__file__).resolve().is_relative_to(Path(manifest['candidate'])),
          'unexpected scorer or owner')
    for src in (root,Path(manifest['candidate']),owner,owner/'forecasts',owner/'packages',args.drill):
        check(os.statvfs(src).f_flag & os.ST_RDONLY,'read-only original required')
    check(args.drill.parent == folder and args.drill.resolve() == args.drill
          and args.drill.name.startswith('drill-'), 'literal rehearsal required')
    check(args.evidence.parent == folder and args.evidence.resolve() == args.evidence
          and args.evidence.name.startswith('operation-') and not list(args.evidence.iterdir()),
          'unused operation evidence required')
    route = manifest['receipt_selection']
    selection = ReceiptSelection(Path(route['path']),manifest_sha256=route['sha256'],owner_store=owner)
    rehearsal = exact_plan(verified(args.drill/'forward/completed.json',args.forward_pin),
                           verified(args.drill/'return/completed.json',args.reverse_pin),owner,selection)
    path = owner/'outcomes'/schedule.INDEX_NAME
    if args.action == 'return':
        snapshot = read_private_file(path,schedule.MAX_INDEX_BYTES)
        check(args.installed is not None and args.installed.parent == folder
              and args.installed.resolve() == args.installed and args.installed.name.startswith('operation-')
              and os.statvfs(args.installed).f_flag & os.ST_RDONLY, 'original operation directory required')
        check_return(args.installed,rehearsal,snapshot[0])
        additions = rehearsal['additions']
        files = {}
        for ref in additions.values():
            dest = Path(ref['report_path'])
            check(schedule.DIGEST.fullmatch(ref['report_sha256'])
                  and dest == path.parent/(ref['report_sha256']+schedule.SUFFIX), 'unexpected return path')
            files[dest] = read_private_file(dest,schedule.MAX_BYTES+327680)[0]
    else:
        snapshot, additions, files = prepare(owner,folder,selection,guard)
        check(pins(owner,selection,additions) == rehearsal, 'prepared batch differs from rehearsal')
    if args.action == 'check':
        from component_household_capacity import capacity
        from rehearsal import projected
        check(os.statvfs(path.parent).f_flag & os.ST_RDONLY, 'check requires read-only outcomes')
        encoded = projected(snapshot[0], additions)
        capacity(owner,sum(map(len,files.values()))+len(encoded)+16384,
                 guard=guard,reserve_entries=len(additions)+4)
        check(read_private_file(path,schedule.MAX_INDEX_BYTES) == snapshot, 'advanced during check')
        print('preflight',len(additions),len(encoded),sha256(snapshot[0]).hexdigest())
        return
    check(not os.statvfs(path.parent).f_flag & os.ST_RDONLY, 'outcome namespace unavailable')
    with retained_candidate_validations():
        result = change(owner,selection,snapshot,additions,files,args.evidence,guard,
                        reverse=args.action=='return')
    print(args.action,len(additions),result['before'],result['after'],result['elapsed'])


if __name__ == '__main__':
    run()
