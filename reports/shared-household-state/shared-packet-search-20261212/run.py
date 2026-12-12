from pathlib import Path
from time import monotonic
from hashlib import sha256
import os
from household.codec import canonical, loads
from household.state_storage import read_private_file, _write_new
from household_cycle_pressure import PublicationHeadroom
from packet_search import snapshot_pins, search, core, clock, require

start=monotonic()
guard=PublicationHeadroom().check
root,=Path.cwd().glob('inventory-*')
report,=Path('revision-audit').glob('coverage-*.private.json')
owner=Path.home()/'.local/state/household-intel/calibrated-energy'
require(os.statvfs(owner).f_flag & os.ST_RDONLY)
manifest=loads(read_private_file(root/'MANIFEST.json',1<<20)[0])
require(manifest['store']==str(owner))
pins=snapshot_pins(manifest,root.name.removeprefix('inventory-'),
                   lambda pin:read_private_file(root/(pin+'.json'),1<<20)[0],guard)
raw=read_private_file(report,1<<20)[0]
coverage=loads(raw)
missing={clock(k):v for k,v in coverage['targets'].items() if None in v}
require(len(missing)==33 and len(pins)==3707)
def read(pin):
    return core._read_score_payload(owner/'outcomes',dict(score_file_sha256=pin))
version=sha256(Path(__file__).read_bytes()+Path(__file__).with_name('packet_search.py').read_bytes()).hexdigest()
out=Path.cwd()/'historical-packets'
results=[]
for offset in range(0,len(pins),128):
    segment=pins[offset:offset+128]
    binding=dict(inventory=manifest['inventory_id'],coverage=sha256(raw).hexdigest(),version=version,
                 batch=sha256(canonical(segment)).hexdigest(),offset=offset)
    path=out/f'batch-{offset:04d}.private.json'
    guard()
    if not path.exists():
        if monotonic()-start>28:
            print('yielding between segments',offset,monotonic()-start)
            break
        result=search(segment,missing,read=read,validate=core.validate_shared_score,
                      assessed=clock(coverage['at']),guard=guard)
        result.update(binding=binding)
        _write_new(path,canonical(dict(body=result,pin=sha256(canonical(result)).hexdigest())))
    page=loads(read_private_file(path,1<<20)[0])
    body=page['body']
    require(body['binding']==binding and page['pin']==sha256(canonical(body)).hexdigest()
            and body['execution_authorized'] is False and body['counts']['inspected']==len(segment))
    results.append(body)
else:
    counts={key:sum(row['counts'].get(key,0) for row in results) for key in ('inspected','validated','later')}
    hits=[hit for row in results for hit in row['hits']]
    require(counts['inspected']==len(pins))
    summary=dict(counts=counts,hits=hits,inventory=manifest['inventory_id'],coverage=sha256(raw).hexdigest(),
                 version=version,batches=len(results),execution_authorized=False)
    _write_new(out/'result.private.json',canonical(summary))
    print(counts,len(hits),len({r['target'] for r in hits}),monotonic()-start)
