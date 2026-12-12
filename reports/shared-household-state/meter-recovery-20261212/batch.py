"""Resumable private assessment of the fixed December cohort."""
from time import monotonic
from pathlib import Path
import os
from grouped import (read,check,schedule,ReceiptSelection,PublicationHeadroom,assess,
                     retained_candidate_validations,read_private_file,sha256)


def remaining(rows,owner,index,folder,guard):
    seen=set()
    for row in sorted(rows,key=lambda r:r['origin']):
        name,key=row['name'],row['retention_id']
        check(schedule.MARKER.fullmatch(name) and schedule.DIGEST.fullmatch(key) and key not in seen,
              'fixed distinct candidates required')
        seen.add(key)
        guard()
        shard=name[:2]
        pin=index.get('archive',{}).get(shard)
        archived=schedule._read_archive_page(owner,shard,pin)[1].get(name) if pin else None
        if archived:
            check(archived['retention_id']==key and key not in index['origins'],'different archived membership')
            continue
        if key in index['origins']:
            check(index['origins'][key]['marker_path']==str(owner/'forecasts'/name),'different active marker')
            continue
        path=folder/'reports'/(key+'.private.json')
        if path.exists():
            record=read(path)
            digest=record['report_sha256']
            check(schedule.DIGEST.fullmatch(digest) and record['origin']==row['origin'],'different private assessment')
            raw=read_private_file(path.parent/(digest+schedule.SUFFIX),schedule.MAX_BYTES+327680)[0]
            check(sha256(raw).hexdigest()==digest,'changed private assessment')
            continue
        yield row


def main():
    start=monotonic()
    root=Path.cwd()
    folder=root/'meter-recovery'
    manifest=read(root/'CANDIDATE-MANIFEST.private.json')
    owner=Path(manifest['owner_store'])
    for path in (owner,owner.parent/'shared-state',Path(manifest['candidate'])):
        check(os.statvfs(path).f_flag & os.ST_RDONLY,'read-only production required')
    check(Path(schedule.__file__).resolve().is_relative_to(Path(manifest['candidate'])),'unexpected scorer')
    route=manifest['receipt_selection']
    selection=ReceiptSelection(Path(route['path']),manifest_sha256=route['sha256'],owner_store=owner)
    rows=read(root/'census-182733.private.json')['missing']
    check(len(rows)==73,'fixed census required')
    guard=PublicationHeadroom().check
    index=schedule._parse_index(read_private_file(owner/'outcomes'/schedule.INDEX_NAME,schedule.MAX_INDEX_BYTES)[0])
    pending=list(remaining(rows,owner,index,folder,guard))
    print('pending',len(pending),flush=True)
    with retained_candidate_validations():
        for row in pending[:6]:
            if monotonic()-start>20:
                break
            result=assess(owner,row,selection,folder,guard)
            print(result['origin'],result['endpoints'],result['bytes'],round(monotonic()-start,2),flush=True)
    selection.verify()
    guard()


if __name__=='__main__':
    main()
