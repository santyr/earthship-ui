from pathlib import Path
from datetime import datetime
import argparse,json,os,time
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.codec import canonical,identity
from household.state_selected_sources import read_selected_component
from household.model_snapshot import restore_snapshot
from household.forecast_compute import evaluate_cycle_baseline,evaluate_profiled_cycle,evaluate_thermal_weather
from household_ac_load_store import verify_admitted_source,_immutable
from household_profiled_forecast import profiled_runtime_manifest
from household_energy_forecast import forecast_runtime_manifest
from household_observation import _directory
parser=argparse.ArgumentParser(description='Read-only exact native graph parity over retained production originals')
parser.add_argument('--state',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
os.umask(0o077)
start=time.monotonic()
def guard():
 if time.monotonic()-start>75:raise TimeoutError('native graph rehearsal deadline elapsed')
sources=read_selected_component(args.state)
energy,plan,profiled=sources['energy'],sources['plan'],sources['profiled']
snapshot=restore_snapshot(plan['inputs']['snapshot'],plan['inputs']['source_contexts'])
i=energy['inputs'];now=datetime.fromisoformat(i['assessed_at']);cache={}
products=evaluate_cycle_baseline(snapshot=snapshot,system_source=i['system_source'],horizon_source=i['horizon_source'],topology_source=i['topology_source'],metric_source=plan['inputs'].get('energy_persistence_source'),now=now,cache=cache,guard=guard)
for name,key in [('array_pv','array_pv'),('power_flows','current_flows'),('nominal_storage','nominal_storage')]:
 assert products[name]['status']=='available',products[name]
 assert canonical(products[name]['value'])==canonical(energy['output'][key]),key
assert profiled is not None
pi=profiled['inputs'];origin=datetime.fromisoformat(profiled['output']['issued_at'])
source=None if pi['load_source'] is None else verify_admitted_source(pi['load_source'],runtime_manifest=profiled['load_runtime_manifest'],as_of=origin)
loadproducts=evaluate_profiled_cycle(profile=None if source is None else source['artifact']['profile'],pv_steps=energy['output']['array_pv'].get('steps',[]),original_storage=energy['output']['nominal_storage'],origin=origin,now=datetime.fromisoformat(pi['assessed_at']),runtime_id=identity(profiled_runtime_manifest()),cache=cache,guard=guard)
assert canonical(loadproducts['load_forecast'])==canonical(profiled['output']['load_forecast'])
assert canonical(loadproducts['profiled_storage']['storage'])==canonical(profiled['output']['profiled_storage'])
assert loadproducts['profiled_storage']['reason']==profiled['output']['reason']
weather=snapshot.weather;prepared=weather.prepared
thermalproducts=evaluate_thermal_weather(prepared=prepared,weather_context=weather,
    runtime_id=identity({'planner':forecast_runtime_manifest(),'thermal':prepared.to_dict()['executing_runtime']}),
    cache=cache,guard=guard)
for target in ('thermal','weather'):
 assert thermalproducts[target]['status']=='available'
 assert canonical(thermalproducts[target]['value'])==canonical(plan['output']['projections'][target]),target
sources['verify_unchanged']()
report=dict(schema='earthship-native-graph-parity/v2',tested_energy_runtime_manifest=forecast_runtime_manifest(),tested_profiled_runtime_manifest=profiled_runtime_manifest(),origin=origin.isoformat(),original_energy_receipt_sha256=energy['receipt_sha256'],original_profiled_receipt_sha256=profiled['receipt_sha256'],exact_raw_pv_parity=True,exact_power_flows_parity=True,exact_constant_storage_parity=True,exact_learned_load_parity=True,exact_profiled_storage_parity=True,exact_thermal_parity=True,exact_weather_parity=True,numerical_cache_entries=len(cache),production_changed=False,seconds=round(time.monotonic()-start,3))
args.output.parent.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(args.output.parent)
report['evidence_id']=identity(report)
_immutable(args.output,canonical(report));print(json.dumps({key:value for key,value in report.items() if not key.startswith('tested_')}))
