"""Bounded original Astro capture; no live network, telemetry or publication."""
from datetime import timedelta
from urllib.error import URLError

import pytest

from astro_forecast_context import ITEM,MAX_BYTES
from astro_serving_fixtures import astro_source
from learning_fixtures import T,SITE
from household.codec import canonical
from household.weather_astro import capture_astro_source


def acquire(*,source=None,metadata=None,raw=None,error=None,guard=lambda:None,token_reader=lambda:'synthetic',url=None):
    source=astro_source(T) if source is None else source
    item=dict(name=ITEM,type='String',state=source['raw'],lastStateUpdate=int((T-timedelta(seconds=1)).timestamp()*1000))
    item.update(metadata or {})
    requests=[]
    class Response:
        status=200
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def geturl(self):return url or 'http://127.0.0.1:8080/rest/items/'+ITEM
        def read(self,maximum):
            data=canonical(item) if raw is None else raw
            return data[:maximum]
    def opener(request,timeout):
        requests.append(request)
        assert 0<timeout<=2
        if error is not None:raise error
        return Response()
    result=capture_astro_source(base='http://127.0.0.1:8080/rest',token_reader=token_reader,
        clock=lambda:T,guard=guard,opener=opener)
    return result,requests


def test_capture_reads_only_fixed_item_and_keeps_literal_raw_and_acquisition_time():
    source=astro_source(T);result,requests=acquire(source=source)
    assert result==dict(raw=source['raw'],available_at=T)
    assert len(requests)==1 and requests[0].get_method()=='GET'
    assert requests[0].full_url=='http://127.0.0.1:8080/rest/items/'+ITEM


@pytest.mark.parametrize('metadata',[
    {'name':'Other_Item'},{'type':'Number'},{'state':'UNDEF'},
    {'state':None},{'state':'x'*(MAX_BYTES+1)},
    {'lastStateUpdate':True},{'lastStateUpdate':-1},
    {'lastStateUpdate':int((T+timedelta(seconds=1)).timestamp()*1000)},
])
def test_invalid_metadata_does_not_invent_daylight(metadata):
    result,requests=acquire(metadata=metadata)
    # UNDEF is retained literally here, then rejected by the context validator.
    assert result is None if metadata.get('state')!='UNDEF' else result['raw']=='UNDEF'
    assert len(requests)==1


@pytest.mark.parametrize('raw',[b'[]',b'{',b'{"name":1,"name":2}',b'x'*262145])
def test_invalid_or_oversize_response_remains_optional(raw):
    assert acquire(raw=raw)[0] is None


@pytest.mark.parametrize('error',[URLError('synthetic unavailable'),TimeoutError('timeout'),ConnectionError('closed')])
def test_network_outage_is_optional_and_has_no_retry(error):
    result,requests=acquire(error=error)
    assert result is None and len(requests)==1


def test_redirect_is_refused_without_a_second_request():
    result,requests=acquire(url='http://example.invalid/items/'+ITEM)
    assert result is None and len(requests)==1


@pytest.mark.parametrize('after',[1,2,3,4,5])
def test_guard_failure_cannot_be_downgraded_to_missing_astro(after):
    calls=[]
    def guard():
        calls.append(1)
        if len(calls)==after:raise ValueError('source lease refused')
    with pytest.raises(ValueError,match='source lease refused'):acquire(guard=guard)


def test_private_token_failure_remains_fatal():
    def token_reader():raise OSError('private token changed')
    with pytest.raises(OSError,match='private token changed'):acquire(token_reader=token_reader)
    with pytest.raises(ValueError,match='token required'):acquire(token_reader=lambda:'')


@pytest.mark.parametrize('weather_selected',[False,True])
def test_preselection_captures_astro_once_only_for_selected_weather_and_pins_token(tmp_path,monkeypatch,weather_selected):
    from hashlib import sha256
    from types import SimpleNamespace
    from household.source_handoff_worker import select_capture_inputs
    import household.cycle_weather as weather
    import household.weather_astro as astro
    import weather_learning.native_backend as backend
    import weather_learning.production_pv_runtime as pv
    stage=tmp_path/'stage';stage.mkdir(mode=0o700)
    token=tmp_path/'token';token.write_bytes(b'synthetic');token.chmod(0o600)
    def write(name,value):
        raw=canonical(value);path=stage/name;path.write_bytes(raw);path.chmod(0o600)
        return path,sha256(raw).hexdigest()
    settings,settings_pin=write('settings.json',dict(weather_source={},token_file=str(token),openhab_base='http://127.0.0.1:8080/rest'))
    _,cycle_pin=write('cycle.json',dict(forecast_config=str(settings)))
    _,deployment_pin=write('deployment.json',dict(cycle_sha256=cycle_pin,original_bindings={str(settings):settings_pin}))
    owner=SimpleNamespace(config={'archive':str(tmp_path/'archive')},owner=SimpleNamespace(site=SITE))
    monkeypatch.setattr(weather,'CycleWeather',lambda *a,**kw:owner)
    monkeypatch.setattr(backend,'native_source',lambda raw:(tmp_path/'archive',SITE))
    def missing(*a,**kw):raise OSError('no optional component')
    monkeypatch.setattr(pv,'ComponentOwner',missing)
    source=astro_source(T);calls=[]
    def capture(**kwargs):
        kwargs['guard']();calls.append(kwargs['clock']())
        assert kwargs['token_reader']()=='synthetic'
        assert kwargs['base']=='http://127.0.0.1:8080/rest'
        return source
    monkeypatch.setattr(astro,'capture_astro_source',capture)
    owners=select_capture_inputs(selected=dict(stage=str(stage),deployment_sha256=deployment_pin),origin=T,
        profile_path=tmp_path/'missing-profile',profile_sha256='a'*64,
        weather_config=tmp_path/'weather.json' if weather_selected else None,
        clock_now=lambda:T-timedelta(seconds=40),guard=lambda:None)
    assert calls==([T-timedelta(seconds=40)] if weather_selected else [])
    assert owners.astro_source==(source if weather_selected else None)
    owners.verify_bindings()
    token.write_bytes(b'changed')
    if weather_selected:
        with pytest.raises(ValueError,match='configuration changed'):owners.verify_bindings()
    else:owners.verify_bindings()
