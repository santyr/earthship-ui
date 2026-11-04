#!/usr/bin/env python3
"""Read-only H02/H03 diagnostic over retained original-origin feature datasets."""
import argparse
from datetime import datetime,timezone
from hashlib import sha256
import json,os,sys,time
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.codec import canonical,loads
from household.thermal_residual_experiment import evaluate_thermal_residuals
from household_observation import _private_file,_directory
from household_ac_load_store import _immutable

MAX_BYTES=16*1024**2

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset',type=Path,required=True)
    parser.add_argument('--protocol',type=Path,required=True)
    parser.add_argument('--policy',type=Path)
    parser.add_argument('--trained-at',required=True,help='recorded experiment fitting/replay clock; never historical serving availability')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();os.umask(0o077);started=time.monotonic()
    args.output.mkdir(parents=True,mode=0o700,exist_ok=True);_directory(args.output)
    inputs=[]
    for path,limit in [(args.dataset,MAX_BYTES),(args.protocol,16384)]+([] if args.policy is None else [(args.policy,16384)]):
        raw,signature=_private_file(path,limit);inputs.append((path,limit,raw,signature))
    dataset=loads(inputs[0][2]);protocol=loads(inputs[1][2]);policy={} if args.policy is None else loads(inputs[2][2])
    def guard():
        if time.monotonic()-started>75:raise TimeoutError('bounded thermal residual experiment deadline')
    result=evaluate_thermal_residuals(dataset=dataset,protocol=protocol,trained_at=args.trained_at,evaluation_policy=policy,guard=guard)
    encoded=canonical(result)
    if len(encoded)>MAX_BYTES:raise ValueError('bounded thermal experiment report required')
    for path,limit,raw,signature in inputs:
        if _private_file(path,limit)!=(raw,signature):raise ValueError('original experiment input changed')
    for path,limit,raw,signature in inputs:_immutable(args.output/(sha256(raw).hexdigest()+'.original.json'),raw)
    _immutable(args.output/(result['experiment_id']+'.thermal-experiment.json'),encoded)
    import numpy
    from household import thermal_residual_experiment,learning,thermal_action_evaluation
    from weather_learning import site_calibration,weights
    modules=(thermal_residual_experiment,learning,thermal_action_evaluation,site_calibration,weights)
    receipt=dict(schema='earthship-thermal-experiment-run/v1',completed_at=datetime.now(timezone.utc).isoformat(),
        seconds=time.monotonic()-started,dataset_id=dataset['dataset_id'],experiment_id=result['experiment_id'],
        recorded_fitting_clock=args.trained_at,fit_executed=result['fit_executed'],
        source_files={str(p):sha256(raw).hexdigest() for p,_,raw,_ in inputs},
        implementation_sources={m.__name__:sha256(Path(m.__file__).read_bytes()).hexdigest() for m in modules},
        runtime=dict(python=sys.version,executable=sys.executable,numpy=numpy.__version__,complete_binary_environment_qualified=False),
        historical_artifact_availability_verified=False,selected_model_changed=False,production_changed=False)
    _immutable(args.output/('run-'+uuid4().hex+'.json'),canonical(receipt))
    print(json.dumps(dict(experiment_id=result['experiment_id'],rows=len(dataset['rows']),fit_executed=result['fit_executed'],
        matched={name:sum(c['comparison']['comparison']['matched_count'] for c in h['cohorts']) for name,h in result['hypotheses'].items()},
        decision=result['decision'],production_changed=False)))
    return 0

if __name__=='__main__':raise SystemExit(main())
