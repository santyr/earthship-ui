"""Read-only ordinary scorer confirmation for a completed recovery operation."""
from collections import Counter
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from io import BytesIO
from gzip import GzipFile
import json
import sys
import os
import subprocess


def require(ok):
    if not ok:
        raise ValueError('post-installation confirmation differs')


def read(path, maximum=1<<20):
    with path.open('rb') as fp:
        raw = fp.read(maximum+1)
    require(len(raw) <= maximum)
    return raw


def main():
    folder = Path(__file__).resolve().parent
    operation = Path(sys.argv[1])
    require(operation.parent == folder and operation.resolve() == operation
            and operation.name.startswith('operation-'))
    receipt = json.loads(read(operation/'completed.json'))
    owner = Path(receipt['plan']['owner'])
    require(owner == Path.home()/'.local/state/household-intel/calibrated-energy'
            and receipt['reverse'] is False)
    service = 'household-calibrated-score.service'
    def props():
        return subprocess.check_output(['systemctl','--user','show',service,'--value','-pWorkingDirectory',
            '-pResult','-pActiveState','-pInvocationID','-pExecMainStatus'],timeout=5,text=True).splitlines()
    state = props()
    require(str(folder.parent/'scorer') in state and 'success' in state and 'inactive' in state and '0' in state)
    score_path = owner/'last-score-result.json'
    raw = read(score_path)
    result = json.loads(raw)
    if result['checked_at'] <= receipt['completed']:
        raise SystemExit(75)
    require(result['status'] == 'shared_energy_outcomes_retained' and result['performance_published'] is True
            and result['automatic_actuation'] is False)
    multiday = result['multiday_candidates']
    path = owner/'outcomes/multiday-index.json'
    snap = read(path)
    index = json.loads(snap)
    require(multiday['sampled_origins'] == len(index['origins']) and multiday['automatic_actuation'] is False)
    counts = Counter()
    rows = receipt['plan']['additions']
    require(1 <= len(rows) <= 6)
    for key,ref in rows.items():
        require(index['origins'][key] == ref)
        source = Path(ref['report_path'])
        require(source == owner/'outcomes'/(ref['report_sha256']+'.multiday-outcomes-v1.json.gz'))
        data = read(source,2<<20)
        require(sha256(data).hexdigest() == ref['report_sha256'] and data == read(folder/'reports'/source.name,2<<20))
        with GzipFile(fileobj=BytesIO(data)) as stream:
            decoded = stream.read((8<<20)+1)
        require(len(decoded) <= 8<<20)
        report = json.loads(decoded)
        require(report['retention_id'] == key and report['automatic_actuation'] is False
                and report['promotion_allowed'] is False)
        leads = report['score']['output']['by_horizon']
        require(set(leads) == {'1','6','12','24','48','72'})
        for pair in leads.values():
            for metric in ('load','soc'):
                counts[metric+'_'+pair[metric]['status']] += 1
    require(read(path) == snap and read(score_path) == raw and props() == state)
    record = dict(at=datetime.now(timezone.utc).isoformat(),checked=result['checked_at'],
                  status=multiday['status'],origins=len(index['origins']),verified=len(rows),
                  score_hash=sha256(raw).hexdigest(),index_hash=sha256(snap).hexdigest(),
                  categories=dict(counts),actuation=False)
    with (operation/'ordinary.private.json').open('x') as target:
        json.dump(record,target)
    print(record)


if __name__ == '__main__':
    os.umask(0o077)
    main()
