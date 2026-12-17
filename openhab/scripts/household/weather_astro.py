"""Original optional Astro input for the common pre-issue weather capture.

Read only the existing local Astro Item. No astronomy calculation, forecast
selection, publication or equipment authority belongs to this adapter.
"""
from urllib.error import URLError

from astro_forecast_context import ITEM, MAX_BYTES
from openhab_runtime_io import ReadBudget
from weather_learning.config import Site
from weather_learning.evidence import utc
from weather_learning.production_runtime import ProductionTransport
from weather_learning.provider import _solar_schedule
from .codec import loads
from .state_fields import clock as instant


def capture_astro_source(*,base,token_reader,clock,guard,opener=None):
    """One bounded GET before native acquisition; source refusal remains fatal."""
    refusal=[]
    def check():
        try:guard()
        except Exception as error:
            refusal.append(error)
            raise
    check()
    # Resolve private configuration outside the optional network-data boundary.
    token=token_reader()
    if not isinstance(token,str) or not 1<=len(token)<=4096 or any(ord(c)<32 for c in token):
        raise ValueError('bounded existing Astro token required')
    transport=ProductionTransport(base=base,token_reader=lambda:token,
        budget=ReadBudget(2,max_requests=1,guard=check),opener=opener)
    try:
        raw=transport._request('/items/'+ITEM,before_request=check)
    except (URLError,OSError,ValueError):
        if refusal:raise refusal[0]
        check()
        return None
    check();available=utc(clock())
    try:
        item=loads(raw)
        if (not isinstance(item,dict) or item.get('name')!=ITEM or item.get('type')!='String' or
                not isinstance(item.get('state'),str) or not 1<=len(item['state'].encode())<=MAX_BYTES or
                type(item.get('lastStateUpdate')) is not int or
                not 0<=item['lastStateUpdate']<=available.timestamp()*1000):
            return None
    except (ValueError,TypeError,OverflowError):return None
    return dict(raw=item['state'],available_at=available)


def serialize_astro_source(source,*,native_forecast):
    """Qualify the original bytes and clocks without replacing a late source."""
    if not isinstance(source,dict) or set(source)!={'raw','available_at'}:
        raise ValueError('closed original Astro source required')
    known=instant(native_forecast['available_by'])
    if utc(source['available_at'])>known:raise ValueError('Astro source unavailable at native acquisition')
    _solar_schedule(source,decision=instant(native_forecast['origin']),site=Site(**native_forecast['site']))
    return dict(raw=source['raw'],available_at=utc(source['available_at']).isoformat())


def restore_astro_source(source,*,native_forecast):
    """Restore only a qualified retained source; never consult a current Item."""
    if not isinstance(source,dict) or set(source)!={'raw','available_at'}:
        raise ValueError('closed retained Astro source required')
    restored=dict(raw=source['raw'],available_at=instant(source['available_at']))
    if serialize_astro_source(restored,native_forecast=native_forecast)!=source:
        raise ValueError('retained original Astro source differs')
    return restored
