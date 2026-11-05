"""Validate the fixed observational Item at use time, without acquiring inputs.

Identities detect inconsistent content, not sender authentication. The existing
OpenHAB owner/transport supplies that boundary. This reader grants no authority.
"""
from math import isfinite
from .codec import loads,canonical,identity
from .state_fields import clock,DIGEST

FIELDS=set('schema state_id snapshot_id bundle_id scenario_id issued_at valid_until status storage_available minimum_soc_pct minimum_at automatic_actuation product_id published_at evaluated_at advice_available advisory_id advice_valid_until advice projection_id'.split())
ADVICE_FIELDS=set('schema advisory_id bundle_id input_snapshot_id scenario_id outlook evaluated_at policy_id suggestions reasons valid_until automatic_actuation'.split())


def read_openhab_projection(raw,*,now):
    if not isinstance(raw,(str,bytes)) or len(raw.encode() if isinstance(raw,str) else raw)>16384:
        raise ValueError('bounded original projection required')
    p=loads(raw);at=clock(now)
    if (set(p)!=FIELDS or p['schema']!='earthship-household-state-projection/v2' or
            p['automatic_actuation'] is not False or
            identity({k:v for k,v in p.items() if k!='projection_id'})!=p['projection_id']):
        raise ValueError('closed identified observational projection required')
    for key in ('state_id','snapshot_id','projection_id'):
        if not isinstance(p[key],str) or not DIGEST.fullmatch(p[key]):raise ValueError('original projection identity required')
    for key in ('bundle_id','product_id','advisory_id'):
        if p[key] is not None and (not isinstance(p[key],str) or not DIGEST.fullmatch(p[key])):raise ValueError('original parent identity required')
    if not clock(p['published_at'])<=clock(p['evaluated_at'])<=at:raise ValueError('future projection unavailable')
    if p['status'] not in ('available','unavailable') or any(type(p[k]) is not bool for k in ('storage_available','advice_available')):
        raise ValueError('explicit projection availability required')
    if p['bundle_id'] is None:
        if any(p[k] is not None for k in ('scenario_id','issued_at','valid_until')) or p['status']!='unavailable':raise ValueError('missing bundle is unavailable')
    elif (not isinstance(p['scenario_id'],str) or not 1<=len(p['scenario_id'])<=64 or
            not clock(p['issued_at'])<=clock(p['published_at']) or clock(p['valid_until'])<=clock(p['issued_at'])):
        raise ValueError('original forecast scope/clocks required')
    if p['storage_available']:
        value=p['minimum_soc_pct']
        if (p['bundle_id'] is None or p['product_id'] is None or type(value) not in (int,float) or
                not isfinite(value) or not 0<=value<=100 or clock(p['minimum_at'])<clock(p['issued_at'])):
            raise ValueError('source-bound storage minimum required')
    elif any(p[k] is not None for k in ('product_id','minimum_soc_pct','minimum_at')):
        raise ValueError('unavailable storage is not zero')
    if (p['advisory_id'] is None)!=(p['advice_valid_until'] is None):
        raise ValueError('original advice identity and expiry must remain paired')
    advice=p['advice']
    if p['advice_available']:
        if (not isinstance(advice,dict) or set(advice)!=ADVICE_FIELDS or advice['schema']!='earthship-household-advisory/v1' or
                advice['automatic_actuation'] is not False or advice['bundle_id']!=p['bundle_id'] or
                advice['advisory_id']!=p['advisory_id'] or advice['scenario_id'] not in (None,p['scenario_id']) or
                advice['valid_until']!=p['advice_valid_until'] or
                identity({k:v for k,v in advice.items() if k!='advisory_id'})!=advice['advisory_id']):
            raise ValueError('same-bundle as-issued advice required')
        if not clock(advice['evaluated_at'])<=clock(p['published_at']) or clock(advice['valid_until'])>clock(p['valid_until']):
            raise ValueError('advice cannot renew original clocks')
    elif advice is not None:raise ValueError('unavailable advice must be withheld')
    if p['advice_valid_until'] is not None:clock(p['advice_valid_until'])
    available=p['status']=='available' and p['valid_until'] is not None and at<clock(p['valid_until'])
    advice_available=available and p['advice_available'] and at<clock(p['advice_valid_until'])
    return dict(projection=loads(canonical(p)),available=available,
        storage_available=available and p['storage_available'],advice_available=advice_available,
        reason=None if available else 'original_projection_expired_or_unavailable',automatic_actuation=False)
