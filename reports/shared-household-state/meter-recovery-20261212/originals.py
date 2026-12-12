"""Find exact-clock complete pairs in the active multiday schedule first."""
from datetime import timedelta
from pathlib import Path
from hashlib import sha256
import os

from household import multiday_schedule as schedule
from household.calibrated_multiday_pack import retained_candidate_validations
from household.calibrated_receipt_selection import ReceiptSelection
from household.codec import canonical, loads
from household.state_fields import clock
from household.state_storage import read_private_file, _write_new
from household_cycle_pressure import PublicationHeadroom
from meter_packets import check, missing_targets, validate, now, retain


def offer(pairs, source, origin, report, targets, assessed):
    if report is None:
        return
    inputs = report['score']['inputs']
    for h in schedule.HORIZONS:
        target = origin + timedelta(hours=h)
        if target not in targets:
            continue
        pair = {key:inputs[key+'_sources'].get(str(h)) for key in ('hour','endpoint')}
        if None in pair.values():
            continue
        received = max(clock(p['received_at']) for p in pair.values())
        check(received <= clock(inputs['assessed_at']) <= assessed, 'future selected packet')
        validate(pair, target, assessed)
        key = (received,source)
        if target not in pairs or key < pairs[target][0]:
            pairs[target] = (key,pair)


def main():
    root=Path.cwd()
    manifest=loads(read_private_file(root/'CANDIDATE-MANIFEST.private.json',1<<20)[0])
    owner=Path(manifest['owner_store'])
    check(os.statvfs(owner).f_flag & os.ST_RDONLY,'read-only owner required')
    route=manifest['receipt_selection']
    selection=ReceiptSelection(Path(route['path']),manifest_sha256=route['sha256'],owner_store=owner)
    folder=root/'meter-recovery/private'
    guard=PublicationHeadroom().check
    coverage=read_private_file(root/'revision-audit/coverage-20261212T183704.private.json',1<<20)[0]
    historical=loads(read_private_file(root/'historical-packets/result.private.json',1<<20)[0])
    targets=set(missing_targets(coverage,historical))
    possible={target-timedelta(hours=h) for target in targets for h in schedule.HORIZONS}
    path=owner/'outcomes'/schedule.INDEX_NAME
    snap=read_private_file(path,schedule.MAX_INDEX_BYTES)
    current=schedule._parse_index(snap[0])
    assessed=now()
    pairs={}
    with retained_candidate_validations():
        for key,ref in current['origins'].items():
            guard()
            if ref['report_sha256'] is None:
                continue
            _, origin, previous=schedule._read_scheduled_origin(owner,key,ref,assessed,guard,selection)
            if origin in possible:
                offer(pairs,ref['report_sha256'],origin,previous,targets,assessed)
    selection.verify()
    check(read_private_file(path,schedule.MAX_INDEX_BYTES)==snap,'schedule changed')
    guard()
    records=[]
    for target,((received,source),pair) in sorted(pairs.items()):
        row=retain(folder,target,acquire=lambda _:pair,guard=guard)
        check(row['digest']==sha256(canonical(pair)).hexdigest(),'different retained packet')
        records.append(dict(row,source=source))
    _write_new(folder/'reused.json',canonical(dict(rows=records,index=sha256(snap[0]).hexdigest(),
                                                   assessed=assessed.isoformat())))
    print('reusable pairs',len(records),'remaining',len(targets)-len(records))


if __name__=='__main__':
    main()
