"""Cold readback of a grouped assessment via the original isolated runtime."""
from pathlib import Path
import os
import sys
from household.calibrated_multiday_pack import replay_packed_score
from household.multiday_replay import replay_retained_score
from household.multiday_schedule import SUFFIX, _original
from household.state_fields import DIGEST, clock
from grouped import read, ReceiptSelection, PublicationHeadroom, canonical, check, _write_new, sha256

root=Path.cwd()
folder=root/'meter-recovery'
manifest=read(root/'CANDIDATE-MANIFEST.private.json')
owner=Path(manifest['owner_store'])
outcomes=owner/'outcomes'
check(outcomes.samefile(folder/'reports') and os.statvfs(outcomes).f_flag & os.ST_RDONLY,
      'read-only private projection required')
check(os.statvfs(owner).f_flag & os.ST_RDONLY, 'production must be read-only')
route=manifest['receipt_selection']
selection=ReceiptSelection(Path(route['path']),manifest_sha256=route['sha256'],owner_store=owner)
guard=PublicationHeadroom().check
rows=read(root/'census-182733.private.json')['missing']
row,=[r for r in rows if r['origin']==sys.argv[1]]
key=row['retention_id']
check(DIGEST.fullmatch(key), 'original retention key required')
summary=read(outcomes/(key+'.private.json'))
pin=summary['report_sha256']
check(DIGEST.fullmatch(pin),'original report digest required')
report_path=outcomes/(pin+SUFFIX)
path=owner/'forecasts'/row['name']
check(path.parent==owner/'forecasts' and path.resolve()==path,'original path required')
ref=dict(marker_path=str(path), marker_sha256=sha256(path.read_bytes()).hexdigest(),
         report_path=str(report_path),report_sha256=pin)
marker,receipt,origin,report=_original(owner,ref,guard,receipt_selection=selection)
check(marker['retention_id']==key and origin==clock(row['origin'])==clock(summary['origin'])
      and report['score']['inputs']['assessed_at']==summary['assessed'], 'source clocks differ')
options=dict(report_path=report_path,report_sha256=pin,interpreter=sys.executable,
             scratch=folder/'scratch',timeout_seconds=20,guard=guard)
entry=selection._routes.get(path.name)
if entry:
    result=replay_packed_score(**selection._packs[entry['pack']],original_path=owner/'forecasts'/entry['receipt'],**options)
else:
    result=replay_retained_score(owner_store=owner,**options)
selection.verify()
guard()
check(result['original_clocks_and_bytes_equal'] is True and result['report_id']==report['report_id']
      and result['scratch_cleaned'] is True and result['observation_acquisition'] is False,
      'original cold replay differs')
_write_new(folder/(key+'.replay.private.json'),canonical(result))
print('verified',summary['origin'],pin[:12],len(result['loaded_project_modules']))
