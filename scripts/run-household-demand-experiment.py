#!/usr/bin/env python3
"""Read-only retained-demand experiment. Invoke under household_job_run.py."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.demand_learning import retained_demand_dataset, evaluate_demand_anomaly
from household.codec import canonical
from household_ac_load_store import _immutable
from household_observation import _directory, _private_file


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--cutoff',required=True)
    parser.add_argument('--index-snapshot',type=Path)
    parser.add_argument('--horizon-hours',type=int,choices=(1,6,12,24),default=1)
    parser.add_argument('--by-target-hour',action='store_true',help='Score held-out predictions by Denver target-window start hour')
    parser.add_argument('--regime-metrics',action='store_true',help='Report matched bias and high-demand, weekday, season and behavior support')
    args=parser.parse_args()
    os.umask(0o077)
    args.output.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(args.output)
    started=time.monotonic()
    def guard():
        if time.monotonic()-started>75:
            raise TimeoutError('bounded demand experiment deadline elapsed')
    index_path=args.index_snapshot or args.state/'calibrated-energy/outcomes/index.json'
    index_original=_private_file(index_path,1048576)[0]
    dataset=retained_demand_dataset(args.state,cutoff=args.cutoff,
        horizon_hours=args.horizon_hours,index_snapshot=index_path,guard=guard)
    if sha256(index_original).hexdigest()!=dataset['source_index_sha256']:
        raise ValueError('index changed before dataset reconstruction')
    _immutable(args.output/(dataset['source_index_sha256']+'.source-index.json'),index_original)
    report=evaluate_demand_anomaly(dataset,by_target_hour=args.by_target_hour,regime_metrics=args.regime_metrics)
    _immutable(args.output/(dataset['dataset_id']+'.demand-dataset.json'),canonical(dataset))
    _immutable(args.output/(report['experiment_id']+'.demand-experiment.json'),canonical(report))
    print(json.dumps(dict(dataset_id=dataset['dataset_id'],experiment_id=report['experiment_id'],
        rows=len(dataset['rows']),excluded=len(dataset['excluded']),
        matched=sum(c['comparison']['matched_count'] for c in report['cohorts']),
        promotion_allowed=False,production_changed=False)))


if __name__=='__main__':main()
