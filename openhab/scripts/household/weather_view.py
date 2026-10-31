"""Bounded condition-rich view, identified inside the selected forecast bundle.

The complete originals remain private cycle evidence. This public projection
retains original source IDs/clocks without capsules, coordinates or source paths.
It grants no fitted-weather, probability, PV or equipment authority.
"""
from datetime import timedelta,date
from math import isfinite
from zoneinfo import ZoneInfo
from .codec import identity,canonical,loads
from .state_fields import clock,DIGEST

FIELDS=set('schema weather_id input_snapshot_id scenario_id origin known_at computed_at available_at valid_until native_forecast_id native_source_id parent_ids detail'.split())
DETAIL=set('version generatedAt timezone provider providerSnapshotSha256 providerStatus providerReason source issueSha256 solarSource learningNamespace model releaseAuthorized days profiles'.split())
SOURCE=set('snapshot_sha256 run_id initialized_at first_seen_at ingestion_completed_at'.split())
SUMMARY=set('highF lowF precipPct precipSumIn weatherCode pvKwh cloudPct daylightSeconds forecastProfile'.split())
REMAINING=set('precipitationScope precipitationFromAt precipitationThroughAt precipitationForecastProfile'.split())
HOUR=set('at isDay tempF precipPct precipIn cloudPct radiationWm2 windMph weatherCode'.split())


def _digest(value):
    if not isinstance(value,str) or not DIGEST.fullmatch(value):raise ValueError('weather dependency identity required')


def _number(value,low=None,high=None):
    if value is None:return
    if type(value) not in (int,float) or not isfinite(value) or low is not None and value<low or high is not None and value>high:
        raise ValueError('bounded finite nullable weather value required')


def _source(value,known,origin):
    if not isinstance(value,dict) or set(value)!=SOURCE:raise ValueError('closed weather source required')
    _digest(value['snapshot_sha256'])
    if not isinstance(value['run_id'],str) or not 1<=len(value['run_id'])<=128:raise ValueError('bounded weather run required')
    init,seen,completed=map(clock,(value['initialized_at'],value['first_seen_at'],value['ingestion_completed_at']))
    if not init<=seen<=completed<=known<=origin<=init+timedelta(hours=24):raise ValueError('original weather source clocks required')
    return value['snapshot_sha256']


def build_weather_view(*,provider,native_forecast,input_snapshot_id,scenario_id='baseline',computed_at,available_at,valid_until):
    from weather_learning.native_forecast import validate_native_forecast
    from weather_learning.provider import ProviderSnapshot,forecast_payloads
    validate_native_forecast(native_forecast)
    if not isinstance(provider,ProviderSnapshot):raise ValueError('prepared selected weather required')
    _,_,detail=forecast_payloads(provider,now=clock(native_forecast['origin']))
    value=dict(schema='earthship-selected-weather-view/v1',input_snapshot_id=input_snapshot_id,scenario_id=scenario_id,
        origin=native_forecast['origin'],known_at=native_forecast['available_by'],computed_at=computed_at,available_at=available_at,
        valid_until=valid_until,native_forecast_id=native_forecast['forecast_sha256'],native_source_id=native_forecast['snapshot_sha256'],detail=detail)
    value['parent_ids']=[value['native_forecast_id']]+sorted({p['source']['snapshot_sha256']
        for p in detail['profiles'].values() if p['source'] is not None})
    value['weather_id']=identity(value)
    return validate_weather_view(loads(canonical(value)))


def validate_weather_view(value):
    if (not isinstance(value,dict) or set(value)!=FIELDS or value['schema']!='earthship-selected-weather-view/v1' or
            identity({k:v for k,v in value.items() if k!='weather_id'})!=value['weather_id']):
        raise ValueError('closed identified selected weather required')
    for key in ('weather_id','input_snapshot_id','native_forecast_id','native_source_id'):_digest(value[key])
    if not isinstance(value['scenario_id'],str) or not 1<=len(value['scenario_id'])<=128:raise ValueError('bounded weather scenario required')
    known,origin,computed,available,until=map(clock,(value[k] for k in ('known_at','origin','computed_at','available_at','valid_until')))
    if not known<=origin<=computed<=available<until<=origin+timedelta(minutes=15):raise ValueError('original bounded weather view clocks required')
    d=value['detail']
    if (not isinstance(d,dict) or set(d)!=DETAIL or len(canonical(d))>65536 or d['version']!=1 or
            d['provider']!='weathernext3' or d['releaseAuthorized'] is not False or clock(d['generatedAt'])!=origin or
            d['learningNamespace']!='weathernext3-temperature-v1' or
            d['model']!={'status':'UNTRAINED','sha256':None,'parent_artifacts':[]}):
        raise ValueError('closed raw condition detail required')
    _digest(d['providerSnapshotSha256']);zone=ZoneInfo(d['timezone'])
    if not isinstance(d['profiles'],dict) or set(d['profiles'])!={'nearTerm','extended'}:raise ValueError('independent weather profiles required')
    parents=set()
    for name,p in d['profiles'].items():
        if not isinstance(p,dict) or set(p)!={'status','reason','source','issueSha256','requiredHorizonSeconds'}:raise ValueError('closed weather profile required')
        if p['requiredHorizonSeconds']!=(24 if name=='nearTerm' else 336)*3600:raise ValueError('weather profile horizon differs')
        if p['status']=='AVAILABLE':
            if p['reason'] is not None:raise ValueError('available weather reason differs')
            parent=_source(p['source'],known,origin);parents.add(parent);_digest(p['issueSha256'])
            if p['issueSha256']!=identity(dict(snapshot_sha256=parent,issued_at=origin.isoformat())):raise ValueError('weather issue differs')
            if name=='nearTerm' and parent!=value['native_source_id']:raise ValueError('near weather numerical parent differs')
        elif p['status']=='UNAVAILABLE':
            if p['reason'] not in ('NO_ELIGIBLE_SOURCE','INVALID_SOURCE','ARCHIVE_UNAVAILABLE') or p['source'] is not None or p['issueSha256'] is not None:
                raise ValueError('explicit weather unavailability required')
        else:raise ValueError('weather status differs')
    if value['parent_ids']!=[value['native_forecast_id']]+sorted(parents):raise ValueError('weather parents differ')
    ext=d['profiles']['extended'];near=d['profiles']['nearTerm']
    status='AVAILABLE' if any(p['status']=='AVAILABLE' for p in (near,ext)) else 'UNAVAILABLE'
    if d['providerStatus']!=status or d['providerReason']!=(None if status=='AVAILABLE' else ext['reason']) or d['source']!=ext['source'] or d['issueSha256']!=ext['issueSha256']:
        raise ValueError('composite weather selection differs')
    solar=d['solarSource']
    if not isinstance(solar,dict) or set(solar)!={'status','reason','sourceSha256','recordedAt','availableAt'}:raise ValueError('closed solar custody required')
    if solar['status']=='AVAILABLE':
        _digest(solar['sourceSha256'])
        if solar['reason'] is not None or not clock(solar['recordedAt'])<=clock(solar['availableAt'])<=known:raise ValueError('original solar clocks required')
    elif solar['status']!='UNAVAILABLE' or solar['reason'] not in ('NOT_PROVIDED','UNAVAILABLE_OR_INCOMPATIBLE') or any(solar[k] is not None for k in ('sourceSha256','recordedAt','availableAt')):
        raise ValueError('explicit solar unavailability required')
    if not isinstance(d['days'],list) or len(d['days'])>10 or (status=='UNAVAILABLE')!= (len(d['days'])==0):raise ValueError('bounded weather days required')
    near_end=origin+timedelta(hours=24)
    if near_end.minute or near_end.second or near_end.microsecond:near_end=near_end.replace(minute=0,second=0,microsecond=0)+timedelta(hours=1)
    previous_day=None;previous_hour=None
    for day in d['days']:
        if not isinstance(day,dict) or set(day)!={'date','label','summary','hours'}:raise ValueError('closed weather day required')
        at=date.fromisoformat(day['date'])
        if previous_day is not None and at!=previous_day+timedelta(days=1):raise ValueError('contiguous weather dates required')
        if not origin.astimezone(zone).date()<=at<=origin.astimezone(zone).date()+timedelta(days=10):raise ValueError('weather date outside view')
        if not isinstance(day['label'],str) or len(day['label'])>16:raise ValueError('bounded weather day label required')
        previous_day=at;s=day['summary']
        if not isinstance(s,dict) or set(s) not in (SUMMARY,SUMMARY|REMAINING):raise ValueError('closed weather summary required')
        if any(s[k] is not None for k in ('precipPct','weatherCode','pvKwh')):raise ValueError('unsupported weather estimate claimed')
        for key in ('highF','lowF'):_number(s[key])
        _number(s['precipSumIn'],0);_number(s['cloudPct'],0,100);_number(s['daylightSeconds'],0,86400)
        if s['highF'] is not None and s['lowF'] is not None and s['highF']<s['lowF']:raise ValueError('daily weather range reversed')
        if solar['status']=='UNAVAILABLE' and s['daylightSeconds'] is not None:raise ValueError('summary daylight custody required')
        if s['forecastProfile']!=('extended' if ext['status']=='AVAILABLE' else 'nearTerm'):raise ValueError('summary profile differs')
        if REMAINING<=set(s):
            if s['precipitationScope']!='remaining' or s['precipitationForecastProfile'] not in ('extended','nearTerm','mixed') or not origin<=clock(s['precipitationFromAt'])<clock(s['precipitationThroughAt']):raise ValueError('remaining precipitation scope differs')
        if not isinstance(day['hours'],list) or len(day['hours'])>25:raise ValueError('bounded native weather hours required')
        for hour in day['hours']:
            if not isinstance(hour,dict) or set(hour) not in (HOUR,HOUR|{'forecastProfile'}):raise ValueError('closed weather hour required')
            timestamp=clock(hour['at'])
            if timestamp<=origin or timestamp.astimezone(zone).date()!=at or previous_hour is not None and timestamp!=previous_hour+timedelta(hours=1):raise ValueError('contiguous original weather hours required')
            previous_hour=timestamp
            profile=hour.get('forecastProfile','extended')
            if profile not in ('nearTerm','extended') or d['profiles'][profile]['status']!='AVAILABLE':raise ValueError('hour source unavailable')
            if (profile=='nearTerm')!=(near['status']=='AVAILABLE' and timestamp<=near_end):raise ValueError('hour differs from selected near coverage')
            if hour['isDay'] is not None and type(hour['isDay']) is not bool or hour['isDay'] is not None and solar['status']!='AVAILABLE':raise ValueError('native daylight custody required')
            if hour['weatherCode'] is not None or hour['precipPct'] is not None:raise ValueError('unsupported weather code or probability')
            _number(hour['tempF']);_number(hour['precipIn'],0);_number(hour['cloudPct'],0,100);_number(hour['radiationWm2'],0);_number(hour['windMph'],0)
    return value
