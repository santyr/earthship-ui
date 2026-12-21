"""Join retained shared thermal scores to original-origin candidate vectors.

Reuses the native score arithmetic validator; raw-query replay remains separate.
No current feature reconstruction, fitting or selected-model changes occur.
"""
from math import isfinite
from zoneinfo import ZoneInfo
from .codec import canonical,loads,identity
from .state_fields import clock
from .shared_thermal_performance import validate_score


def build_thermal_action_dataset(*,scores,feature_sets,cutoff,guard=lambda:None):
    if not isinstance(scores,list) or len(scores)>512 or not isinstance(feature_sets,dict) or len(feature_sets)>512:
        raise ValueError('bounded original score and feature inputs required')
    at=clock(cutoff);rows=[];excluded=[];seen=set();sources=[]
    for original in scores:
        guard();score=validate_score(original);packet=score['inputs'];source=packet['forecast_origin'];output=score['output']
        issue=clock(source['origin']['issued_at']);target=clock(output['target_at']);h=packet['horizon_hours']
        key=identity(dict(origin_id=source['origin_id'],horizon_hours=h))
        if key in seen:raise ValueError('duplicate original thermal target refused')
        seen.add(key);sources.append(score['receipt_sha256'])
        available=max(clock(packet['assessed_at']),clock(packet['outcome']['storedAt']))
        if available>at or target>at:
            excluded.append(dict(row_id=key,reason='label_not_mature'));continue
        candidate=feature_sets.get(source['origin_id'])
        if candidate is None:
            excluded.append(dict(row_id=key,reason='original_origin_features_missing'));continue
        candidate=loads(canonical(candidate))
        if (candidate.get('schema') not in ('earthship-thermal-action-candidate-features/v1','earthship-thermal-action-candidate-features/v2','earthship-thermal-action-candidate-features/v3')
                or candidate.get('candidate_features_id')!=identity({k:v for k,v in candidate.items() if k!='candidate_features_id'})):
            raise ValueError('original thermal candidate vector required')
        if (clock(candidate['origin'])!=issue or clock(candidate['known_at'])>issue
                or candidate['snapshot_id']!=source['input_snapshot_id']):
            raise ValueError('candidate features differ from original forecast snapshot/clock')
        if any(candidate.get(k) is not False for k in
               ('automatic_actuation', 'selected_model_changed', 'action_effect_qualified')):
            raise ValueError('observation-only thermal features required')
        observed = [role for role in ('fan_power', 'vent_open', 'shade_open')
                    if candidate['values'].get(role) is not None]
        for role in observed:
            value=candidate['values'][role]
            if (type(value) not in (int,float) or not isfinite(value) or value<0
                    or (role!='fan_power' and value>100)):
                raise ValueError('invalid observed action value')
        cohort=identity(dict(forecast_cohort=source['origin']['cohort_id'],feature_cohort=candidate['cohort_id'],horizon_hours=h))
        rows.append(dict(row_id=key,episode_id=issue.astimezone(ZoneInfo('America/Denver')).date().isoformat(),
            origin=source['origin']['issued_at'],target_end=output['target_at'],label_available_at=available.isoformat(),
            target=output['actual_air_f'],baseline=output['predictions_f']['model'],
            baseline_artifact_sha256=source['origin']['cohort']['artifact_sha256'],
            forecast_origin_id=source['origin_id'],
            forecast_cohort=loads(canonical(source['origin']['cohort'])),
            cohort_id=cohort,forecast_cohort_id=source['origin']['cohort_id'],horizon_hours=h,
            features=candidate,source_score_receipt_sha256=score['receipt_sha256'],
            state_id=source['state_id'],input_snapshot_id=source['input_snapshot_id'],
            published_state_snapshot_id=source['snapshot_id'],regime='+'.join(observed) or 'action_state_unknown',
            target_scope='air_sensor_location_not_mass_proxy'))
    rows.sort(key=lambda r:(clock(r['origin']),r['row_id']));excluded.sort(key=lambda r:r['row_id'])
    body=dict(schema='earthship-thermal-action-dataset/v1',classification='as_known_reconstruction',
        cutoff=cutoff,target='qualified_shared_air_endpoint_degF',rows=rows,excluded=excluded,
        source_score_receipts=sorted(sources),baseline='original_selected_shared_thermal_prediction',
        original_query_replay_qualified=False,action_effect_qualified=False,selected_model_changed=False,automatic_actuation=False)
    return {**body,'dataset_id':identity(body)}
