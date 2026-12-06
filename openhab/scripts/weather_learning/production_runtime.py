"""Bounded state-only publication runtime; release admission remains external.

No CLI, timer, fitted-model selection, legacy state, network forecast retrieval
or equipment command is installed here. The cutover coordinator must supply its
release/ownership admission and existing resource guard on every run.
"""
from datetime import datetime,timedelta,timezone
import json,pathlib,re,shutil
from urllib.request import Request,build_opener,ProxyHandler
from openhab_runtime_io import SharedScoreLock,BASES,ReadBudget,_NoRedirect
from weather_source_files import _directory,_read,_write
from .archive import Archive
from .config import Site
from .contracts import canonical,identity,instant
from .evidence import utc
from .provider import load_production_forecast,load_publication_forecast,publication_sources
from .production_publish import DETAIL,production_states,publish_cycle

ITEM_TYPES={
 'Forecast_Hourly_JSON':'String','Forecast_Daily_JSON':'String','Forecast_10Day_JSON':'String',
 'Forecast_Temp':'Number:Temperature','Forecast_Cloudiness':'Number:Dimensionless',
 'Forecast_Radiation':'Number:Intensity','Forecast_Daily_High':'Number:Temperature',
 'Forecast_Daily_Low':'Number:Temperature','Forecast_Daily_PrecipSum':'Number:Length',
 'Forecast_Tomorrow_High':'Number','Forecast_Tomorrow_Low':'Number',
}
MAX_RESPONSE_BYTES=262144
MAX_TRANSFER_BYTES=8*1024*1024
MAX_RECORD_BYTES=512*1024
MAX_EVIDENCE_BYTES=2*1024**3
MAX_RECORDS=10000


class OwnershipRefused(ValueError):
    def __init__(self,item,kind):
        if item not in ITEM_TYPES or kind not in ('ITEM_TYPE_OR_OWNER','CHANNEL_LINK_PRESENT'):
            raise ValueError('fixed ownership refusal required')
        super().__init__(kind);self.item=item;self.kind=kind


class ProductionTransport:
    """Only the eleven retained forecast Item states, with bounded readbacks."""
    def __init__(self,*,base,token_reader,budget,opener=None):
        if base not in BASES or not callable(token_reader) or not isinstance(budget,ReadBudget):
            raise ValueError('bounded existing loopback state transport required')
        self.base=base;self.token_reader=token_reader;self.budget=budget
        self.opener=opener or build_opener(ProxyHandler({}),_NoRedirect()).open
        self.total=0;self.checked=set()

    def _request(self,path,*,method='GET',raw=None,before_request):
        if not callable(before_request):raise ValueError('held writer admission required')
        remaining_bytes=MAX_TRANSFER_BYTES-self.total
        if remaining_bytes<=0:raise ValueError('forecast transfer budget exhausted')
        token=self.token_reader()
        if not isinstance(token,str) or not 1<=len(token)<=4096 or any(ord(c)<32 for c in token):
            raise ValueError('bounded existing token required')
        url=self.base+path;headers={'Authorization':'Bearer '+token}
        if raw is not None:headers['Content-Type']='text/plain'
        request=Request(url,method=method,headers=headers,data=None if raw is None else raw.encode())
        timeout=self.budget.begin()
        # Pacing can outlive source/ownership checks; admit after that wait.
        before_request();timeout=min(timeout,self.budget.remaining())
        with self.opener(request,timeout=timeout) as response:
            if hasattr(response,'geturl') and response.geturl()!=url:raise ValueError('forecast transport redirect refused')
            status=getattr(response,'status',200)
            if not 200<=status<300:raise ValueError('forecast state endpoint refused')
            value=response.read(min(MAX_RESPONSE_BYTES,remaining_bytes)+1)
        self.total+=len(value)
        if len(value)>MAX_RESPONSE_BYTES or self.total>MAX_TRANSFER_BYTES:raise ValueError('forecast transfer budget exceeded')
        self.budget.remaining();return value

    def preflight(self,*,before_request):
        self.checked.clear();metadata=[]
        for item,kind in ITEM_TYPES.items():
            value=json.loads(self._request('/items/'+item,before_request=before_request))
            if (not isinstance(value,dict) or value.get('name')!=item or value.get('type')!=kind or
                    value.get('editable') is not False):
                raise OwnershipRefused(item,'ITEM_TYPE_OR_OWNER')
            metadata.append(dict(name=item,type=kind,editable=False))
        links=json.loads(self._request('/links',before_request=before_request))
        if (not isinstance(links,list) or len(links)>10000 or
                any(not isinstance(row,dict) or not isinstance(row.get('itemName'),str) or
                    not isinstance(row.get('channelUID'),str) for row in links)):
            raise ValueError('bounded complete channel-link inventory required')
        for row in links:
            if row['itemName'] in ITEM_TYPES:raise OwnershipRefused(row['itemName'],'CHANNEL_LINK_PRESENT')
        self.checked=set(ITEM_TYPES)
        return identity(dict(items=metadata,channel_linked=False))

    def put(self,item,raw,*,before_request):
        if (item not in ITEM_TYPES or item not in self.checked or not isinstance(raw,str) or
                len(raw.encode())>=65536):raise ValueError('bounded preflighted forecast state required')
        self._request('/items/'+item+'/state',method='PUT',raw=raw,before_request=before_request)

    def read_state(self,item,*,before_request):
        if item not in self.checked:raise ValueError('preflighted forecast state required')
        return self._request('/items/'+item+'/state',before_request=before_request).decode()


def _persist(root,body,kind):
    field='attempt_sha256' if kind=='attempt' else 'result_sha256'
    record=dict(body);record[field]=identity(record);raw=canonical(record)
    if len(raw)>MAX_RECORD_BYTES:raise ValueError('bounded publication evidence required')
    path=_write(root,record[field]+'.publication-'+kind+'-v1.json',raw)
    if _read(path,MAX_RECORD_BYTES)!=raw:raise ValueError('original publication evidence readback differs')
    return path,record


def _capacity(root,check):
    used=0
    for index,path in enumerate(root.glob('*.publication-*-v1.json')):
        if index>=MAX_RECORDS-2:raise ValueError('publication evidence object capacity exhausted')
        used+=path.stat().st_size
        if index%128==0:check()
    if used+2*MAX_RECORD_BYTES>MAX_EVIDENCE_BYTES or shutil.disk_usage(root).free<16*1024**2:
        raise ValueError('insufficient bounded publication evidence capacity')


def deliver_compatibility_offer(*,offer_path,offer_pin,store,site,evidence_directory,transport,
        authorize,guard,clock,admission_sha256):
    """Install a pinned shared offer under the existing publisher's writer lock."""
    from hashlib import sha256
    from .compatibility_wire import MAX_BYTES, read_offer
    from .production_publish import publish_prepared_states
    from .contracts import digest
    from household_job_budget import AdmissionDeferred

    started=utc(clock())
    path=pathlib.Path(offer_path)
    if not path.is_absolute() or not pathlib.Path(store).is_absolute():
        raise ValueError('absolute compatibility inputs required')
    raw=_read(path,MAX_BYTES+1)
    if sha256(raw).hexdigest()!=digest(offer_pin):raise ValueError('compatibility offer bytes differ from selection')
    offer=read_offer(raw.removesuffix(b'\n'),now=started)
    if offer['site']!=site.__dict__:raise ValueError('compatibility offer site differs from writer site')
    source=offer['source']
    detail=json.loads(offer['states'][DETAIL])
    provider_pin=digest(detail['providerSnapshotSha256'])
    provider_status=detail.get('providerStatus')
    if provider_status not in ('AVAILABLE','UNAVAILABLE'):
        raise ValueError('original compatibility provider status required')
    root=_directory(pathlib.Path(store))
    state_path=_directory(root/'objects')/(source['state_id']+'.json')
    marker_path=_directory(root/'state-emissions')/(source['state_id']+'.json')

    def bound_state(raw_state):
        state=json.loads(raw_state)
        if (not isinstance(state,dict) or state.get('schema')!='earthship-household-state/v1'
                or state.get('automatic_actuation') is not False or canonical(state)!=raw_state
                or state.get('state_id')!=identity({k:v for k,v in state.items() if k!='state_id'})):
            raise ValueError('exact shared state required for compatibility delivery')
        bundle=state.get('forecast')
        weather=bundle.get('weather') if isinstance(bundle,dict) else None
        if (not isinstance(weather,dict) or bundle.get('bundle_id')!=source['bundle_id']
                or weather.get('weather_id')!=source['weather_id']
                or weather.get('production',{}).get('issue_id')!=source['production_issue_id']
                or weather.get('production',{}).get('provider_id')!=provider_pin
                or weather.get('origin')!=source['issued_at']
                or weather.get('available_at')!=source['available_at']
                or min(map(instant,(bundle['valid_until'],weather['valid_until'])))!=instant(source['valid_until'])):
            raise ValueError('confirmed shared forecast differs from compatibility offer')
        return state

    state_bytes=_read(state_path,512*1024)
    state=bound_state(state_bytes)
    marker_raw=_read(marker_path,4096)
    marker=json.loads(marker_raw)
    if (not isinstance(marker,dict) or marker.get('schema')!='earthship-confirmed-shared-state/v1'
            or marker.get('confirmation_id')!=identity({k:v for k,v in marker.items() if k!='confirmation_id'})
            or marker.get('issued') is not True or marker.get('root_readback_verified') is not True
            or marker.get('automatic_actuation') is not False or marker.get('state_id')!=source['state_id']
            or state['state_id']!=source['state_id'] or marker.get('bundle_id')!=source['bundle_id']
            or marker.get('root_published_at')!=state['published_at']
            or instant(marker['confirmed_at'])<instant(state['published_at'])
            or marker.get('state_bytes_sha256')!=sha256(state_bytes).hexdigest()):
        raise ValueError('original shared publication confirmation required')

    current_bytes=None

    def check_clock():
        now=utc(clock())
        if (not started<=now<=started+timedelta(seconds=85)
                or not instant(marker['confirmed_at'])<=now<instant(source['valid_until'])):
            raise ValueError('compatibility delivery lease elapsed')

    def check():
        nonlocal current_bytes
        guard()
        check_clock()
        if _read(path,MAX_BYTES+1)!=raw or _read(marker_path,4096)!=marker_raw:
            raise ValueError('compatibility delivery originals changed')
        latest=_read(root/'current.json',512*1024)
        if latest!=current_bytes:
            bound_state(latest)
            current_bytes=latest
        transport.budget.remaining()
        if authorize() is not True:raise ValueError('qualified writer admission refused')
        check_clock()

    check()
    parent=_directory(pathlib.Path(evidence_directory))
    receipts=parent/'shared-compatibility'
    receipts.mkdir(mode=0o700,exist_ok=True)
    _directory(receipts)
    _capacity(receipts,check)
    ownership=transport.preflight(before_request=check)
    _,attempt=_persist(receipts,dict(schema='earthship-shared-forecast-delivery-attempt/v1',
        source=source,offer_sha256=offer['offer_sha256'],started_at=started.isoformat(),
        admission_sha256=admission_sha256,ownership_sha256=ownership,automatic_actuation=False),'attempt')
    publication=publish_prepared_states(offer['states'],provider_snapshot_sha256=provider_pin,
        provider_available=provider_status=='AVAILABLE',production_issue_sha256=source['production_issue_id'],
        put_state=lambda item,raw:transport.put(item,raw,before_request=check),
        read_state=lambda item:transport.read_state(item,before_request=check))
    status=publication['status']
    if status=='PUBLISHED':
        try:check()
        except (OSError,ValueError,AdmissionDeferred):status='UNCONFIRMED'
    _,result=_persist(receipts,dict(schema='earthship-shared-forecast-delivery/v1',
        attempt_sha256=attempt['attempt_sha256'],source=source,completed_at=utc(clock()).isoformat(),
        status=status,publication=publication,automatic_actuation=False),'result')
    return dict(status=status,delivery_sha256=result['result_sha256'],compatibility_delivery=True,
        automatic_actuation=False)


def run_publication(*,archive,site,evidence_directory,shared_lock,code_revision,transport,
        authorize=None,guard,clock=lambda:datetime.now(timezone.utc),
        required_horizon=timedelta(hours=336),astro_source=None,admission_sha256=None,
        near_term_preparer=None,refresh_retainer=None,production_preparer=None,production_retainer=None,production_guard=None):
    """Publish only after held-lock, release, source and Item-owner admission.

    The result records state readbacks, not a JDBC delivery receipt or scientific
    release assessment. Missing admission has no HTTP or evidence side effects.
    """
    if (not isinstance(archive,Archive) or getattr(archive,'readonly',False) is not True or
            not isinstance(site,Site) or type(transport) is not ProductionTransport or
            not callable(authorize) or not callable(guard) or not callable(clock) or
            not isinstance(code_revision,str) or re.fullmatch('[a-f0-9]{40}',code_revision) is None):
        raise ValueError('explicit Google runtime and release admission required')
    if admission_sha256 is not None and (not isinstance(admission_sha256,str) or re.fullmatch('[a-f0-9]{64}',admission_sha256) is None):
        raise ValueError('original production admission digest required')
    optional=near_term_preparer is not None or refresh_retainer is not None
    if optional and (not callable(near_term_preparer) or not callable(refresh_retainer)):
        raise ValueError('paired optional near24 preparation/retention required')
    selected=any(value is not None for value in (production_preparer,production_retainer,production_guard))
    if selected and (not all(callable(value) for value in (production_preparer,production_retainer,production_guard)) or optional):
        raise ValueError('paired selected production preparation/retention/current owner required without parallel shadow')
    root=_directory(pathlib.Path(evidence_directory));decision=utc(clock());production=None
    with SharedScoreLock(shared_lock) as held:
        guard();held.verify()
        if required_horizon==timedelta(hours=336):
            provider=load_publication_forecast(archive,decision_at=decision,site=site,astro_source=astro_source)
        else:
            provider=load_production_forecast(archive,decision_at=decision,required_horizon=required_horizon,site=site,astro_source=astro_source)
        def check():
            guard();held.verify();now=utc(clock());transport.budget.remaining()
            if not decision<=now<=decision+timedelta(seconds=85):raise ValueError('publication lifetime elapsed')
            if authorize(provider) is not True:raise ValueError('qualified writer admission refused')
            if production is not None and production_guard(production) is not True:
                raise ValueError('current selected production owner admission refused')
        check()
        if selected:
            production=production_preparer(decision,provider)
            from .production_forecast import ProductionForecast,_original
            if not isinstance(production,ProductionForecast):raise ValueError('original prepared production forecast required')
            _original(production,provider,decision);check()
        states=production_states(provider,now=decision,production=production);_capacity(root,check)
        near=None;near_status='NOT_REQUESTED'
        if optional:
            try:
                near=near_term_preparer(decision,provider)
                from .refresh_evaluation import RefreshRecord
                if not isinstance(near,RefreshRecord) or near.to_dict()['decision_at']!=decision.isoformat():
                    raise ValueError('exact decision-bound near24 preparation required')
                near_status='PREPARED'
            except Exception:near=None;near_status='UNAVAILABLE'
        attempt_path,attempt=_persist(root,dict(schema='earthship-weather-publication-attempt/v1',
            started_at=decision.isoformat(),code_revision=code_revision,admission_sha256=admission_sha256,provider=provider.to_dict(),
            states=states,states_sha256=identity(states),release_authorized=False,automatic_actuation=False),'attempt')
        if selected:
            retained=production_retainer(production,provider,attempt,None)
            if retained!=production.to_dict()['issue_sha256']:raise ValueError('exact prepublication production retention required')
            check()
        ownership=None;publication=None;failure=None;failed_item=None;status='REFUSED'
        def put(item,raw):
            withdrawal=(raw in ('UNDEF','[]') or (item==DETAIL and json.loads(raw).get('providerStatus')=='UNAVAILABLE'))
            def before():
                check()
                if not withdrawal:
                    sources=publication_sources(provider)
                    if not sources:raise ValueError('no original Google source to serve')
                    for source in sources:
                        archive.read(source['snapshot_sha256'])
                        if utc(clock())-instant(source['initialized_at'])>timedelta(hours=24):
                            raise ValueError('original Google source expired')
            transport.put(item,raw,before_request=before)
        try:
            ownership=transport.preflight(before_request=check)
            publication=publish_cycle(provider,now=decision,put_state=put,
                read_state=lambda item:transport.read_state(item,before_request=check),
                authorize=lambda original:check() is None,production=production)
            status=publication['status']
        except Exception as error:
            # Arbitrary guard/transport errors can contain private inputs.
            failure=error.kind if type(error) is OwnershipRefused else type(error).__name__
            failed_item=error.item if type(error) is OwnershipRefused else None
        result_path,result=_persist(root,dict(schema='earthship-weather-publication-run/v1',
            attempt_sha256=attempt['attempt_sha256'],status=status,completed_at=utc(clock()).isoformat(),
            ownership_sha256=ownership,publication=publication,failure_kind=failure,failed_item=failed_item,
            release_authorized=False,automatic_actuation=False),'result')
        production_retention='NOT_PUBLISHED';production_emission=None
        if selected and status=='PUBLISHED':
            try:
                emitted=production_retainer(production,provider,attempt,result)
                if (not isinstance(emitted,dict) or emitted.get('issue_sha256')!=production.to_dict()['issue_sha256'] or
                        emitted.get('result_sha256')!=result['result_sha256'] or emitted.get('issued') is not True or
                        emitted.get('emission_sha256')!=identity({k:v for k,v in emitted.items() if k!='emission_sha256'})):
                    raise ValueError('original durable confirmed production emission required')
                production_retention='CONFIRMED';production_emission=emitted['emission_sha256']
            except Exception:production_retention='FAILED_AFTER_PUBLICATION'
        refresh_status='NOT_PUBLISHED'
        if optional and status=='PUBLISHED':
            try:
                refresh_status=refresh_retainer(attempt,result,near)
                if refresh_status not in ('retained_candidate','retained_raw_only','retained_historical_only'):
                    raise ValueError('explicit optional refresh retention result required')
            except Exception:refresh_status='UNAVAILABLE'
    outcome=dict(status=status,attempt_path=str(attempt_path),result_path=str(result_path),
        attempt_sha256=attempt['attempt_sha256'],result_sha256=result['result_sha256'],
        release_authorized=False,automatic_actuation=False)
    if selected:outcome.update(production_issue_sha256=production.to_dict()['issue_sha256'],
        production_retention_status=production_retention,production_emission_sha256=production_emission)
    if optional:outcome.update(refresh_status=refresh_status,near_term_preparation_status=near_status)
    return outcome
