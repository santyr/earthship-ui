"""Privacy-reduced lineage for existing selected local weather predictions.

Preparation/inference remains in its current owner. This module projects the
immutable result; it cannot fit, select models, acquire sensors or mark issued.
"""
from datetime import timedelta
from math import isfinite
import re
from .codec import identity
from .state_fields import clock,DIGEST

FIELDS=set('schema issue_id provider_id inputs_available_at contexts models points selected_row_count total_row_count issued local_coverage_qualified probability_claim automatic_actuation'.split())
MODEL=set('kind model_id bundle_id admission_id procedure_id fit_completed_at admitted_at valid_until method_family support'.split())
CONTEXT=set('context_id semantics sampled_at available_at'.split())
POINT=set('kind at profile source_id model_id admission_id value reason raw local'.split())
REFERENCE={'source_id','model_id','admission_id'}


def _reference_key(reference):
    return ':'.join(reference[k] or '' for k in ('source_id','model_id','admission_id'))


def compact_production_lineage(value):
    """Lossless repeated source/model/admission normalization, never lossy ranges."""
    if not isinstance(value,dict) or set(value)!=FIELDS or value['schema']!='earthship-selected-weather-model-lineage/v1':
        raise ValueError('original expanded production lineage required')
    references={_reference_key(p):{k:p[k] for k in REFERENCE} for p in value['points']}
    keys=sorted(references);indices={key:i for i,key in enumerate(keys)}
    return dict(value,schema='earthship-selected-weather-model-lineage/v2',references=[references[k] for k in keys],
        points=[{**{k:v for k,v in p.items() if k not in REFERENCE},'reference':indices[_reference_key(p)]} for p in value['points']])


def expand_production_lineage(value):
    """Validate bounded internal references before applying original semantics."""
    if not isinstance(value,dict) or value.get('schema')!='earthship-selected-weather-model-lineage/v2':return value
    if set(value)!=FIELDS|{'references'}:raise ValueError('closed compact production lineage required')
    refs=value['references'];points=value['points']
    if not isinstance(refs,list) or len(refs)>32 or not isinstance(points,list) or len(points)>500:
        raise ValueError('bounded compact production lineage required')
    for ref in refs:
        if not isinstance(ref,dict) or set(ref)!=REFERENCE:raise ValueError('closed production reference required')
        _pin(ref['source_id'])
        for k in ('model_id','admission_id'):
            if ref[k] is not None:_pin(ref[k])
    keys=[_reference_key(ref) for ref in refs]
    if keys!=sorted(set(keys)):raise ValueError('unique ordered production references required')
    expanded=[];used=set()
    for point in points:
        if (not isinstance(point,dict) or set(point)!=(POINT-REFERENCE)|{'reference'} or
                type(point['reference']) is not int or not 0<=point['reference']<len(refs)):
            raise ValueError('original compact point reference required')
        used.add(point['reference'])
        expanded.append({**{k:v for k,v in point.items() if k!='reference'},**refs[point['reference']]})
    if used!=set(range(len(refs))):raise ValueError('unused production references refused')
    return {**{k:v for k,v in value.items() if k!='references'},'schema':'earthship-selected-weather-model-lineage/v1','points':expanded}


def origin_contexts_from_weather(weather):
    """Reuse the validated cycle's receipt and acquisition-complete clock.

    The acquisition clock is the retained native input-collection completion,
    not a sensor measurement time or this adapter's later invocation time.
    """
    from .weather_context import PreparedWeatherContext
    from weather_learning.probabilistic_issue import temperature_context
    if not isinstance(weather,PreparedWeatherContext):raise ValueError('validated original cycle weather required')
    capture=weather.original_capture;role=capture['inputs']['origin_temperatures']['roles']['outdoor']
    sampled,metadata=role['grid'][-1]
    context=temperature_context(metadata,sampled_at=clock(sampled),acquired_at=clock(capture['inputs_available_at']),sensor_epoch=role['identity']['sensor_epoch'])
    return {'temperature':context},capture['inputs_available_at']


def _pin(value):
    if not isinstance(value,str) or not DIGEST.fullmatch(value):raise ValueError('production weather identity required')


def build_production_lineage(product,*,provider,detail,inputs_available_at,compact=False):
    from weather_learning.production_forecast import _original,MPH
    from weather_learning.production_scoring import _procedure
    body=_original(product,provider,clock(provider.to_dict()['decision_at']))
    models={}
    for row in body['rows']:
        p=row['prediction']
        if p is None:continue
        bundle=body['model_originals'][p['bundle_sha256']];admission=body['admissions'][p['bundle_sha256']]
        if admission['admission_sha256']!=p['admission_sha256'] or admission['model_sha256']!=p['model_sha256']:
            raise ValueError('production weather admission differs')
        model=dict(kind=row['kind'],model_id=p['model_sha256'],bundle_id=p['bundle_sha256'],admission_id=p['admission_sha256'],
            procedure_id=_procedure(body,None,p)['procedure_sha256'],fit_completed_at=bundle['actual_completed_at'],
            admitted_at=admission['admitted_at'],valid_until=min(clock(bundle['expires_at']),clock(admission['valid_until'])).isoformat(),
            method_family=p['method_family'],support={k:bundle['support'][k] for k in ('targets','local_dates')})
        if model['model_id'] in models and models[model['model_id']]!=model:raise ValueError('ambiguous production weather model')
        models[model['model_id']]=model
    contexts={}
    for kind,c in body['origin_contexts'].items():
        if kind not in ('temperature','wind') or c['context_sha256']!=identity({k:v for k,v in c.items() if k!='context_sha256'}):
            raise ValueError('original production origin context required')
        if kind=='wind' and c['original']!='fixed_existing_numeric_mph_reader_no_health_claim':raise ValueError('declared wind policy context required')
        contexts[kind]=dict(context_id=c['context_sha256'],semantics='native_temperature_metadata' if kind=='temperature' else 'fixed_wind_reader_policy',
            sampled_at=c['sampled_at'],available_at=c['acquired_at'])
    rows={(r['profile'],r['kind'],clock(r['at'])):r for r in body['rows']};points=[]
    for day in detail['days']:
        for hour in day['hours']:
            for kind in ('temperature','wind'):
                if kind=='wind' and 'windMeanMph' not in hour:continue
                profile=hour.get('forecastProfile','extended');row=rows[(profile,kind,clock(hour['at']))];p=row['prediction']
                shown=hour['tempF' if kind=='temperature' else 'windMeanMph']
                expected=row['raw_presentation_value'] if p is None else p['point_estimate']*9/5+32 if kind=='temperature' else p['point_estimate']*MPH
                if shown!=expected:raise ValueError('projected production weather value differs')
                frame=row['forecast'];baseline=row['raw_presentation_value']
                if baseline is not None:baseline=(baseline-32)*5/9 if kind=='temperature' else baseline/MPH
                raw=dict(mean=baseline if frame is None else frame['baseline'],p10=None if frame is None else frame['p10'],
                    p50=None if frame is None else frame['p50'],p90=None if frame is None else frame['p90'],
                    statistic='native_point' if kind=='temperature' else 'native_boundary_mean_hour_approximation')
                local=None if p is None else dict(point_estimate=p['point_estimate'],point_estimate_kind=p['point_estimate_kind'],quantiles=p['local_quantiles'])
                points.append(dict(kind='temperature_point' if kind=='temperature' else 'wind_hour_mean',at=hour['at'],profile=profile,
                    source_id=row['source_sha256'],model_id=None if p is None else p['model_sha256'],admission_id=None if p is None else p['admission_sha256'],
                    value=shown,reason=row['reason'],raw=raw,local=local))
    result=dict(schema='earthship-selected-weather-model-lineage/v1',issue_id=body['issue_sha256'],provider_id=body['provider_snapshot_sha256'],
        inputs_available_at=inputs_available_at,contexts=contexts,models=sorted(models.values(),key=lambda m:m['model_id']),points=points,
        selected_row_count=sum(r['prediction'] is not None for r in body['rows']),total_row_count=len(body['rows']),
        issued=False,local_coverage_qualified=False,probability_claim=False,automatic_actuation=False)
    return compact_production_lineage(result) if compact else result


def production_parents(value):
    return {value['issue_id'],*[c['context_id'] for c in value['contexts'].values()],
        *[m[k] for m in value['models'] for k in ('model_id','bundle_id','admission_id','procedure_id')]}


def validate_production_lineage(value,*,detail,origin,known_at,valid_until):
    original=value;value=expand_production_lineage(value)
    if (not isinstance(value,dict) or set(value)!=FIELDS or value['schema']!='earthship-selected-weather-model-lineage/v1' or
            any(value[k] is not False for k in ('issued','local_coverage_qualified','probability_claim','automatic_actuation'))):
        raise ValueError('closed unissued production weather lineage required')
    _pin(value['issue_id']);_pin(value['provider_id'])
    available=clock(value['inputs_available_at'])
    if not known_at<=available<=origin:raise ValueError('original production input cutoff required')
    if not isinstance(value['contexts'],dict) or not set(value['contexts'])<={'temperature','wind'}:raise ValueError('bounded production contexts required')
    for kind,c in value['contexts'].items():
        if not isinstance(c,dict) or set(c)!=CONTEXT:raise ValueError('closed production context required')
        _pin(c['context_id']);sampled,acquired=map(clock,(c['sampled_at'],c['available_at']))
        if kind=='temperature':
            if c['semantics']!='native_temperature_metadata' or not sampled<=acquired<=available or sampled>origin:raise ValueError('original temperature acquisition required')
        elif c['semantics']!='fixed_wind_reader_policy' or sampled!=origin or acquired!=origin:raise ValueError('wind policy is not measured wind')
    for key in ('selected_row_count','total_row_count'):
        if type(value[key]) is not int or not 0<=value[key]<=1344:raise ValueError('bounded production row counts required')
    if value['selected_row_count']>value['total_row_count']:raise ValueError('production counts differ')
    pm=detail['productionModel'];used=value['selected_row_count'];total=value['total_row_count']
    expected='ACTIVE' if used==total and used else 'MIXED_WITH_RAW_FALLBACK' if used else 'RAW_FALLBACK'
    if (not isinstance(pm,dict) or set(pm)!=set('issueSha256 status localCoverageQualified probabilityClaim temperatureStatistic windStatistic'.split()) or
            pm['issueSha256']!=value['issue_id'] or detail['providerSnapshotSha256']!=value['provider_id'] or pm['status']!=expected or
            pm['localCoverageQualified'] is not False or pm['probabilityClaim'] is not False or
            pm['temperatureStatistic']!='model_point_with_declared_raw_fallback' or pm['windStatistic']!='native_instantaneous_with_separate_local_hour_mean'):
        raise ValueError('production detail semantics differ')
    if not isinstance(value['models'],list) or len(value['models'])>12:raise ValueError('bounded production models required')
    models={}
    for m in value['models']:
        if not isinstance(m,dict) or set(m)!=MODEL or m['kind'] not in ('temperature','wind'):raise ValueError('closed production model required')
        for key in ('model_id','bundle_id','admission_id','procedure_id'):_pin(m[key])
        if not isinstance(m['method_family'],str) or not re.fullmatch('[a-z][a-z0-9_]{0,127}',m['method_family']):raise ValueError('declared production method required')
        if not isinstance(m['support'],dict) or set(m['support'])!={'targets','local_dates'} or any(type(n) is not int or not 1<=n<=10**9 for n in m['support'].values()):raise ValueError('bounded original training support required')
        if m['model_id'] in models:raise ValueError('unique production model required')
        if not clock(m['fit_completed_at'])<=clock(m['admitted_at'])<=available<=origin<valid_until<=clock(m['valid_until']):raise ValueError('original fitted weather validity required')
        if m['kind'] not in value['contexts']:raise ValueError('production model origin context missing')
        if m['kind']=='temperature' and origin>clock(value['contexts']['temperature']['sampled_at'])+timedelta(seconds=120):raise ValueError('temperature origin metadata expired')
        models[m['model_id']]=m
    if value['models']!=sorted(models.values(),key=lambda m:m['model_id']) or bool(models)!=bool(used):raise ValueError('production model selection differs')
    if not isinstance(value['points'],list) or len(value['points'])>500:raise ValueError('bounded displayed production points required')
    expected_points=[]
    for day in detail['days']:
        for h in day['hours']:
            expected_points.append(('temperature_point',h['at'],h.get('forecastProfile','extended'),h['tempF']))
            if 'windMeanMph' in h:expected_points.append(('wind_hour_mean',h['at'],h.get('forecastProfile','extended'),h['windMeanMph']))
    if len(value['points'])!=len(expected_points):raise ValueError('production display membership differs')
    for point,expected in zip(value['points'],expected_points):
        if not isinstance(point,dict) or set(point)!=POINT or tuple(point[k] for k in ('kind','at','profile','value'))!=expected:raise ValueError('original displayed production point differs')
        _pin(point['source_id'])
        source=detail['profiles'][point['profile']]['source']
        if source is None or source['snapshot_sha256']!=point['source_id']:raise ValueError('production point source differs')
        if point['value'] is not None and (type(point['value']) not in (int,float) or not isfinite(point['value'])):raise ValueError('finite production point required')
        raw=point['raw'];local=point['local']
        if not isinstance(raw,dict) or set(raw)!={'mean','p10','p50','p90','statistic'} or raw['statistic']!=('native_point' if point['kind']=='temperature_point' else 'native_boundary_mean_hour_approximation'):
            raise ValueError('native production target semantics differ')
        if any(n is not None and (type(n) not in (int,float) or not isfinite(n)) for k,n in raw.items() if k!='statistic'):raise ValueError('finite native weather ranges required')
        quantiles=[raw[k] for k in ('p10','p50','p90') if raw[k] is not None]
        if quantiles!=sorted(quantiles):raise ValueError('native weather ranges reversed')
        if point['model_id'] is None:
            if local is not None or point['kind']!='temperature_point' or point['admission_id'] is not None or not isinstance(point['reason'],str) or not re.fullmatch('[a-z][a-z0-9_]{0,127}',point['reason']):raise ValueError('explicit raw temperature fallback required')
        else:
            model=models.get(point['model_id'])
            if model is None or model['kind']!=('temperature' if point['kind']=='temperature_point' else 'wind') or point['admission_id']!=model['admission_id'] or point['reason'] is not None:raise ValueError('production point model differs')
            if (not isinstance(local,dict) or set(local)!={'point_estimate','point_estimate_kind','quantiles'} or
                    local['point_estimate_kind'] not in ('model_mean','model_median') or type(local['point_estimate']) not in (int,float) or not isfinite(local['point_estimate']) or
                    not isinstance(local['quantiles'],list) or len(local['quantiles'])!=5 or
                    any(type(n) not in (int,float) or not isfinite(n) for n in local['quantiles']) or local['quantiles']!=sorted(local['quantiles'])):
                raise ValueError('original local weather point and ranges required')
            displayed=local['point_estimate']*9/5+32 if point['kind']=='temperature_point' else local['point_estimate']*(3600/1609.344)
            if displayed!=point['value']:raise ValueError('displayed weather estimate differs')
            if point['kind']=='wind_hour_mean' and clock(point['at'])-timedelta(hours=1)<origin:raise ValueError('partial wind mean interval claimed')
    return original
