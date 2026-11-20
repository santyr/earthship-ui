"""One pure transformation library for serving and point-in-time reconstruction."""
from datetime import timedelta
from math import fsum,isfinite
from .codec import canonical,loads,identity
from .state_fields import clock
SPEC_KEYS={'feature_id','version','key','unit','window_seconds','transform_id','permitted_use','epoch_policy'}

def build_features(*,snapshot,history_reader,feature_specs,origin,known_at):
    if isinstance(feature_specs,list) and any(isinstance(s,dict) and s.get('version')=='v3' for s in feature_specs):
        from .feature_weighted_windows import build_weighted_features
        return build_weighted_features(snapshot=snapshot,history_reader=history_reader,feature_specs=feature_specs,origin=origin,known_at=known_at)
    if isinstance(feature_specs,list) and any(s.get('version')=='v2' for s in feature_specs):
        from .feature_windows import build_window_features
        return build_window_features(snapshot=snapshot,history_reader=history_reader,feature_specs=feature_specs,origin=origin,known_at=known_at)
    if not isinstance(feature_specs,list) or len(feature_specs)>64:raise ValueError('bounded explicit feature set required')
    t,k=clock(origin),clock(known_at);values={};refs=set()
    for spec in feature_specs:
        if set(spec)!=SPEC_KEYS or spec['transform_id'] not in ('latest/v1','mean/v1','delta/v1') or spec['permitted_use'] not in ('predictive','effect-analysis','diagnostic'):raise ValueError('registered transform required')
        if type(spec['window_seconds']) is not int or not 0<=spec['window_seconds']<=7*86400 or spec['feature_id'] in values:raise ValueError('bounded unique feature required')
        start=t-timedelta(seconds=spec['window_seconds'])
        rows=history_reader(keys=[spec['key']],as_of=origin,known_at=known_at,policy={'limit':4096})
        # Recheck even when the history owner already filters. Imported retrospective
        # rows can never gain as-known status from their event timestamp alone.
        rows=[r for r in rows if r['key']==spec['key'] and start<=clock(r['event_at'])<=t and clock(r['available_at'])<=k and r.get('valid_until') is not None and clock(r['valid_until'])>t and r.get('kind') in ('measurement','operator_report','derived_estimate')]
        superseded={r['supersedes_id'] for r in rows if r.get('supersedes_id')}
        rows=[r for r in rows if r['fact_id'] not in superseded]
        rows.sort(key=lambda r:(clock(r['event_at']),clock(r['available_at']),r['fact_id']))
        reason=None;value=None
        epochs={r.get('epoch') for r in rows}
        if not rows:reason='no_point_in_time_support'
        elif spec['epoch_policy']=='single' and (None in epochs or len(epochs)!=1):reason='mixed_or_unknown_epoch'
        elif any(type(r.get('value')) not in (float,int) or not isfinite(r['value']) for r in rows):reason='missing_or_nonnumeric_input'
        elif any(r.get('unit',spec['unit'])!=spec['unit'] for r in rows):reason='unit_mismatch'
        elif spec['transform_id']=='latest/v1':value=rows[-1]['value']
        elif spec['transform_id']=='mean/v1':value=fsum(r['value'] for r in rows)/len(rows)
        elif len(rows)<2:reason='insufficient_delta_support'
        else:value=rows[-1]['value']-rows[0]['value']
        selected=[] if reason else [r['fact_id'] for r in rows];refs.update(selected)
        values[spec['feature_id']]={'value':value,'unit':spec['unit'],'reason':reason,'source_ids':selected,'contains_estimate':any(r.get('kind')=='derived_estimate' for r in rows)}
    body=dict(schema='earthship-household-features/v1',snapshot_id=snapshot['snapshot_id'],origin=origin,known_at=known_at,
      registry_id=identity({'specs':feature_specs}),values=values,source_ids=sorted(refs))
    return {**body,'feature_set_id':identity(body)}

def build_training_dataset(*,feature_specs,episode_index,origins,cutoff,policy):
    if policy.get('classification') not in ('as_served','as_known_reconstruction','retrospective_physical_analysis'):raise ValueError('dataset provenance classification required')
    if len(origins)>4096:raise ValueError('bounded dataset origins required')
    rows=[];excluded=[]
    for origin in origins:
        e=episode_index(origin)
        if e is None:excluded.append({'origin':origin,'reason':'episode_missing'});continue
        target_end,label_available=clock(e['target_end']),clock(e['label_available_at'])
        if (policy['classification']!='retrospective_physical_analysis'
                and target_end<clock(origin)):
            excluded.append({'origin':origin,'reason':'target_precedes_origin'});continue
        if label_available<target_end:
            excluded.append({'origin':origin,'reason':'label_precedes_target'});continue
        if target_end>clock(cutoff) or label_available>clock(cutoff):excluded.append({'origin':origin,'reason':'label_not_mature'});continue
        if e.get('label_kind')!='measurement' or e.get('censored'):
            excluded.append({'origin':origin,'reason':'label_not_observed_or_censored'});continue
        target = e.get('target')
        if target is None or (isinstance(target, float) and not isfinite(target)):
            excluded.append({'origin':origin, 'reason':'label_value_unavailable'})
            continue
        f=build_features(snapshot=e['snapshot'],history_reader=e['history_reader'],feature_specs=feature_specs,origin=origin,known_at=origin)
        if policy['classification']=='as_served':
            retained=e.get('serving_features')
            if retained is None:
                excluded.append({'origin':origin,'reason':'serving_vector_missing'});continue
            retained_body={key:value for key,value in retained.items() if key!='feature_set_id'}
            if retained.get('feature_set_id')!=identity(retained_body):
                excluded.append({'origin':origin,'reason':'serving_vector_identity_invalid'});continue
            if canonical(retained)!=canonical(f):
                excluded.append({'origin':origin,'reason':'serving_reconstruction_disagreement',
                                 'serving_feature_set_id':retained['feature_set_id'],
                                 'reconstructed_feature_set_id':f['feature_set_id']});continue
        rows.append({'row_id':identity({'origin':origin,'episode_id':e['episode_id'],'feature_set_id':f['feature_set_id'],'target_end':e['target_end']}),'origin':origin,'episode_id':e['episode_id'],'target_end':e['target_end'],'label_available_at':e['label_available_at'],
          'target':e['target'],'features':f,'regime':e.get('regime','unknown')})
    body=dict(schema='earthship-household-dataset/v1',classification=policy['classification'],cutoff=cutoff,feature_registry_id=identity({'specs':feature_specs}),rows=rows,excluded=excluded)
    return {**body,'dataset_id':identity(body)}


def build_retained_receiver_features(**kwargs):
    """Versioned original-input reconstruction; never a backdated history fact."""
    from .retained_input_features import build_retained_receiver_features as build
    return build(**kwargs)
