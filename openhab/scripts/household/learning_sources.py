"""Point-in-time dataset adapter for existing immutable solar/storage outcomes.

Reuses the operational sample index and qualified atomic BMS endpoints. It never
queries sensors, rewrites scores, or calls numerical prediction kernels.
"""
from pathlib import Path
from .codec import canonical,loads,identity
from .state_fields import clock
from .features import build_features
from household_observation import _private_file
from household_solar_score import read_forecast,read_score,unchanged

AGE_SPECS=[dict(feature_id=role+'_age',version='v1',key='quality/'+role+'/age/source_observation',unit='s',window_seconds=0,
 transform_id='latest/v1',permitted_use='predictive',epoch_policy='single') for role in ('battery_soc','estimated_load_w')]

def retained_storage_dataset(directory,*,cutoff,horizon_hours=1,guard=lambda:None):
    if horizon_hours not in (1,6,12,24):raise ValueError('supported original outcome horizon required')
    root=Path(directory);index_path=root/'energy-outcomes/samples.json';original=_private_file(index_path,262144);index=loads(original[0])
    if index.get('schema')!='earthship-household-solar-storage-samples/v1' or set(index)!={'schema','samples'} or len(index['samples'])>192:raise ValueError('bounded original sample index required')
    rows=[];excluded=[];seen=set();sources=[]
    for ref in index['samples'].values():
        guard()
        if ref['score_path'] is None:excluded.append({'reason':'score_missing'});continue
        score_path=Path(ref['score_path'])
        if score_path.parent!=root/'energy-outcomes':raise ValueError('original score namespace differs')
        score_original=_private_file(score_path,65536);score=read_score(score_path);forecast,plan,originals=read_forecast(Path(ref['forecast_path']))
        if score['inputs']['forecast_receipt_sha256']!=forecast['receipt_sha256'] or score['inputs']['plan_receipt_sha256']!=plan['receipt_sha256']:raise ValueError('original score parents differ')
        target=score['output']['by_horizon'][str(horizon_hours)]
        if target['status']!='scored':excluded.append({'reason':target['status']});continue
        endpoint=score['inputs']['endpoint_sources'][str(horizon_hours)]
        available=endpoint['received_at'];snapshot=plan['inputs']['snapshot'];origin=snapshot['as_of'];epoch=score['output']['cohort']['bank_epoch']
        if clock(available)>clock(cutoff) or clock(target['target_at'])>clock(cutoff):excluded.append({'reason':'label_not_mature'});continue
        facts=[]
        for spec in AGE_SPECS:
            role=spec['feature_id'].removesuffix('_age');e=snapshot['domains']['energy'][role]['evidence']
            if e is None or e['quality']!='qualified' or e.get('observed_at') is None:continue
            if not clock(e['available_at'])<=clock(origin)<clock(e['valid_until']):continue
            age=(clock(origin)-clock(e['observed_at'])).total_seconds()
            fact=dict(key=spec['key'],kind='derived_estimate',value=age,unit='s',epoch=epoch,event_at=origin,available_at=origin,valid_until=e['valid_until'],source_ref=e['digest'])
            fact['fact_id']=identity(fact);facts.append(fact)
        features=build_features(snapshot={'snapshot_id':snapshot['snapshot_id']},history_reader=lambda **kw:facts,feature_specs=AGE_SPECS,origin=origin,known_at=origin)
        from zoneinfo import ZoneInfo
        episode=clock(origin).astimezone(ZoneInfo('America/Denver')).date().isoformat();row_id=identity([forecast['receipt_sha256'],horizon_hours])
        if row_id in seen:continue
        seen.add(row_id)
        rows.append(dict(row_id=row_id,episode_id=episode,origin=origin,target_end=target['target_at'],label_available_at=available,
          target=target['actual_soc_pct'],baseline=target['predictions_soc_pct']['pv_load_scenario'],bank_epoch=epoch,features=features,
          regime='initial_soc_ge_99' if score['output']['origin']['initial_soc_pct']>=99 else 'initial_soc_below_99'))
        sources.append(dict(forecast_receipt_sha256=forecast['receipt_sha256'],score_receipt_sha256=score['receipt_sha256'],label_source_sha256=endpoint['source_sha256']))
        unchanged(originals)
        if _private_file(score_path,65536)!=score_original:raise ValueError('original score changed')
    if _private_file(index_path,262144)!=original:raise ValueError('sample index changed during reconstruction')
    body=dict(schema='earthship-household-dataset/v1',classification='as_known_reconstruction',cutoff=cutoff,horizon_hours=horizon_hours,
      feature_registry_id=identity({'specs':AGE_SPECS}),rows=sorted(rows,key=lambda r:clock(r['origin'])),excluded=excluded,sources=sources)
    return {**body,'dataset_id':identity(body)}
