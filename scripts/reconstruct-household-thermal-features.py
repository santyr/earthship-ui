#!/usr/bin/env python3
"""Reconstruct predictive inputs from pinned original shared thermal scores.

Read-only archive/history access. No provider/query replay, acquisition,
forecast execution, fact import, fitting or model selection.
"""
import argparse,gzip,io,json,os,sys,time
from hashlib import sha256
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'openhab/scripts'))
from household.codec import canonical,loads
from household_observation import _private_file,_directory
from household_ac_load_store import _immutable
from household.state_confirmation import read_confirmed_state
from household.forecast_originals import read_original
from household.weather_originals import read_forecast_inputs,read_thermal_inputs,retained_input_reads
from household.shared_thermal_performance import validate_score
from household.thermal_action_dataset import build_thermal_action_dataset
from household.thermal_retained_inputs import build_retained_action_candidate_inputs
from household.state_fields import clock

LIMIT=16*1024**2

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for option in ['sources','binding-policy','store','output']:parser.add_argument('--'+option,type=Path,required=True)
    parser.add_argument('--history',type=Path)
    parser.add_argument('--cutoff',required=True);parser.add_argument('--interpreted-at',required=True)
    args=parser.parse_args();os.umask(0o077);started=time.monotonic()
    def guard():
        if time.monotonic()-started>75:raise TimeoutError('bounded thermal reconstruction deadline')
    source_raw,source_sig=_private_file(args.sources,131072);policy_raw,policy_sig=_private_file(args.binding_policy,16384)
    manifest=loads(source_raw);policy=loads(policy_raw)
    if set(manifest)!={'schema','scores'} or manifest['schema']!='earthship-retained-thermal-score-sources/v1' or not isinstance(manifest['scores'],list) or len(manifest['scores'])>512:
        raise ValueError('bounded pinned original score manifest required')
    if set(policy)!={'registry','receiver_roles','unbound_reasons','duration_policy','glazing'}:raise ValueError('explicit original-input binding policy required')
    if clock(args.interpreted_at)<clock(args.cutoff):raise ValueError('reconstruction clock precedes dataset cutoff')
    history=None
    if args.history is not None:
        from household.state_history import HistoryStore
        history=HistoryStore(args.history,read_only=True)
    if policy['registry'] and history is None:raise ValueError('read-only history required for measured bindings')
    def no_history(**kwargs):raise ValueError('unbound history role must not be read')
    reader=no_history if history is None else history.read_as_known
    scores=[];originals=[];features={};bindings=[];raw_total=expanded_total=0
    with retained_input_reads():
        for reference in manifest['scores']:
            guard()
            if set(reference)!={'path','sha256'}:raise ValueError('literal original score byte pin required')
            path=Path(reference['path']);raw,signature=_private_file(path,LIMIT)
            if sha256(raw).hexdigest()!=reference['sha256']:raise ValueError('original score bytes differ')
            raw_total+=len(raw)
            if raw_total>32*1024**2:raise ValueError('aggregate original score budget exceeded')
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:expanded=stream.read(LIMIT+1)
            expanded_total+=len(expanded)
            if len(expanded)>LIMIT or expanded_total>64*1024**2:raise ValueError('expanded score budget exceeded')
            score=validate_score(loads(expanded));scores.append(score);originals.append((path,raw,signature))
            source=score['inputs']['forecast_origin'];identifier=source['origin_id']
            if identifier in features:continue
            marker,state=read_confirmed_state(args.store,source['state_id'],guard=guard)
            prepared=read_original(args.store,state['forecast']);frozen=read_forecast_inputs(args.store,prepared['input_retention']).to_dict()
            snapshot=frozen['input_snapshot'];original=frozen['handoff']['sources']['power_receipt']['snapshot']
            if (snapshot['snapshot_id']!=source['input_snapshot_id'] or state['forecast']['bundle_id']!=source['bundle_id']
                    or prepared['preparation_id']!=source['preparation_id']):raise ValueError('same original forecast input custody required')
            geometry=None;geometry_reason='not_requested_by_binding_policy'
            if policy['glazing'] is not None:
                geometry_reason='original_thermal_geometry_not_retained'
                if frozen.get('thermal_retention') is not None:
                    from household.thermal_inputs import _geometry
                    candidate=_geometry(read_thermal_inputs(args.store,frozen['thermal_retention']).to_dict())
                    if clock(candidate.descriptor()['available_at'])>clock(snapshot['known_at']):geometry_reason='original_geometry_after_input_cutoff'
                    elif not any(clock(at)==clock(source['origin']['issued_at']) for at in candidate.to_dict()['request']['instants']):geometry_reason='original_geometry_has_no_exact_origin'
                    else:geometry=candidate;geometry_reason=None
            vector=build_retained_action_candidate_inputs(snapshot=snapshot,original_snapshot=original,history_reader=reader,
                registry=policy['registry'],receiver_roles=policy['receiver_roles'],unbound_reasons=policy['unbound_reasons'],
                origin=source['origin']['issued_at'],known_at=snapshot['known_at'],interpreted_at=args.interpreted_at,
                glazing_scope='glazing_plane',duration_policy=policy['duration_policy'],
                geometry=geometry,glazing=policy['glazing'] if geometry is not None else None)
            features[identifier]=vector;bindings.append(dict(origin_id=identifier,state_id=state['state_id'],
                confirmation_id=marker['confirmation_id'],input_snapshot_id=snapshot['snapshot_id'],
                original_snapshot_sha256=sha256(canonical(original)).hexdigest(),input_retention=prepared['input_retention'],
                candidate_features_id=vector['candidate_features_id'],geometry_unavailable_reason=geometry_reason,
                available_roles=sorted(k for k,v in vector['base_features']['values'].items() if v is not None)))
    dataset=build_thermal_action_dataset(scores=scores,feature_sets=features,cutoff=args.cutoff,guard=guard)
    for path,raw,signature in originals:
        if _private_file(path,LIMIT)!=(raw,signature):raise ValueError('original score changed during reconstruction')
    if _private_file(args.sources,131072)!=(source_raw,source_sig) or _private_file(args.binding_policy,16384)!=(policy_raw,policy_sig):raise ValueError('reconstruction declarations changed')
    outputs={sha256(source_raw).hexdigest()+'.sources.json':source_raw,sha256(policy_raw).hexdigest()+'.binding-policy.json':policy_raw,
        dataset['dataset_id']+'.dataset.json':canonical(dataset)}
    outputs.update({v['candidate_features_id']+'.features.json':canonical(v) for v in features.values()})
    outputs.update({sha256(raw).hexdigest()+'.score-original.json.gz':raw for _,raw,_ in originals})
    if sum(map(len,outputs.values()))>64*1024**2 or any(len(v)>LIMIT for v in outputs.values()):raise ValueError('bounded reconstructed output required')
    report=dict(schema='earthship-thermal-feature-reconstruction-result/v1',interpreted_at=args.interpreted_at,
        dataset_id=dataset['dataset_id'],source_manifest_sha256=sha256(source_raw).hexdigest(),
        binding_policy_sha256=sha256(policy_raw).hexdigest(),bindings=bindings,source_scores=len(scores),
        rows=len(dataset['rows']),source_exclusions=dataset['excluded'],
        as_served=False,history_facts_created=False,physical_measurement_clock_inferred=False,
        original_query_replay_executed=False,forecast_inference_executed=False,fit_executed=False,production_changed=False)
    report_raw=canonical(report)
    if len(report_raw)>LIMIT:raise ValueError('bounded reconstruction report required')
    args.output.mkdir(parents=True,mode=0o700,exist_ok=True);_directory(args.output)
    for name,raw in outputs.items():_immutable(args.output/name,raw)
    _immutable(args.output/'RECONSTRUCTION.json',report_raw)
    print(json.dumps(dict(dataset_id=dataset['dataset_id'],rows=len(dataset['rows']),feature_vectors=len(features),
        available_role_counts={role:sum(role in b['available_roles'] for b in bindings) for role in ['air','mass_proxy','outdoor','wind','glazing_irradiance','shade_open','vent_open','fan_power']},production_changed=False)))
    return 0

if __name__=='__main__':raise SystemExit(main())
