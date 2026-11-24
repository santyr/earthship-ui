#!/usr/bin/env python3
"""Reproducible, read-only retained H04 diagnostic. No acquisition or selection."""
import argparse
import gzip
import json
import os
from pathlib import Path
import sys
import time
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.charge_learning import retained_charge_dataset,evaluate_phase_residual
from household.codec import canonical,loads
from household_observation import _private_file,_directory
from household_ac_load_store import _immutable


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state',type=Path,required=True)
    parser.add_argument('--acquisition',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--horizon-hours',type=int,choices=(1,6,12,24),default=1)
    args=parser.parse_args();os.umask(0o077)
    args.output.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(args.output)
    acquisition_raw=_private_file(args.acquisition,32768)[0];acquisition=loads(acquisition_raw)
    if acquisition['schema']!='earthship-charge-experiment-acquisition/v1' or acquisition['automatic_actuation'] is not False:
        raise ValueError('original read-only charge acquisition required')
    index=Path(acquisition['source_index']);original=_private_file(index,1048576)[0]
    if sha256(original).hexdigest()!=acquisition['source_index_sha256']:
        raise ValueError('original acquisition index differs')
    sources=[];started=time.monotonic()
    def guard():
        if time.monotonic()-started>75:raise TimeoutError('bounded charge experiment deadline elapsed')
    for ref in acquisition['phase_sources']:
        guard();raw=_private_file(Path(ref['path']),2097152)[0]
        from io import BytesIO
        with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(2097153)
        if len(expanded)>2097152:raise ValueError('bounded original phase response required')
        source=loads(expanded)
        if source['source_sha256']!=ref['source_sha256']:raise ValueError('original phase source differs')
        sources.append(source)
    dataset=retained_charge_dataset(args.state,cutoff=acquisition['cutoff'],phase_sources=sources,
        index_snapshot=index,horizon_hours=args.horizon_hours,guard=guard)
    report=evaluate_phase_residual(dataset)
    _immutable(args.output/(sha256(acquisition_raw).hexdigest()+'.acquisition.json'),acquisition_raw)
    _immutable(args.output/(dataset['source_index_sha256']+'.source-index.json'),original)
    _immutable(args.output/(dataset['dataset_id']+'.charge-dataset.json'),canonical(dataset))
    _immutable(args.output/(report['experiment_id']+'.charge-experiment.json'),canonical(report))
    print(json.dumps(dict(dataset_id=dataset['dataset_id'],experiment_id=report['experiment_id'],
        horizon_hours=args.horizon_hours,rows=len(dataset['rows']),excluded=len(dataset['excluded']),
        phase_supported=sum(r['phase'] is not None for r in dataset['rows']),
        matched=sum(c['comparisons']['all']['matched_count'] for c in report['cohorts']),
        promotion_allowed=False,production_changed=False)))


if __name__=='__main__':main()
