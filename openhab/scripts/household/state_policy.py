"""Private, closed human-advice preferences. Never grants equipment authority."""
from pathlib import Path
from .codec import identity,loads
from .state_fields import clock,DIGEST
from household_observation import _private_file
FIELDS={'schema','policy_id','approved_at','valid_until','approval_ref','reserve_soc_pct','plan_ahead_soc_pct','comfort_f','scenario_preference'}

def _shared_from_raw(raw,*,now):
    if raw is None:return {'approved':False}
    v=loads(raw)
    if set(v)!=FIELDS or v['schema']!='earthship-shared-household-advice-policy/v1' or identity({k:x for k,x in v.items() if k!='policy_id'})!=v['policy_id'] or not isinstance(v['approval_ref'],str) or not DIGEST.fullmatch(v['approval_ref']):raise ValueError('closed approved human-advice policy required')
    if not clock(v['approved_at'])<clock(v['valid_until']):raise ValueError('bounded policy clock required')
    reserve=v['reserve_soc_pct'];ahead=v['plan_ahead_soc_pct']
    if reserve is not None and (type(reserve) not in (int,float) or not 10<reserve<=100):raise ValueError('explicit advisory reserve preference required')
    if ahead is not None and (type(ahead) not in (int,float) or reserve is None or not reserve<ahead<=100):raise ValueError('ordered advisory margin required')
    comfort=v['comfort_f']
    if comfort is not None and (not isinstance(comfort,dict) or set(comfort)!={'low','high'} or any(type(comfort[k]) not in (int,float) for k in comfort) or not -40<=comfort['low']<comfort['high']<=140):raise ValueError('explicit comfort preference required')
    if not isinstance(v['scenario_preference'],list) or len(v['scenario_preference'])>8 or any(not isinstance(x,str) or not 1<=len(x)<=64 for x in v['scenario_preference']):raise ValueError('bounded scenario preference required')
    effective=dict(approved=clock(v['approved_at'])<=clock(now)<clock(v['valid_until']),policy_id=v['policy_id'],valid_until=v['valid_until'],
      energy={} if reserve is None else {'reserve_soc_pct':reserve,'plan_ahead_soc_pct':ahead},comfort_f=comfort,scenario_preference=v['scenario_preference'])
    return effective


def _read_original(path,maximum):
    p=Path(path)
    try:original=_private_file(p,maximum)
    except FileNotFoundError:
        def guard():
            if p.exists() or p.is_symlink():raise ValueError('policy source appeared after cutoff')
        return None,guard
    def guard():
        if _private_file(p,maximum)!=original:raise ValueError('original policy source changed')
    return original[0],guard


def read_shared_policy(path,*,now):
    raw,guard=_read_original(path,16384)
    return _shared_from_raw(raw,now=now),guard


def _effective_from_originals(shared_raw,thermal_raw,*,thermal_access,now):
    from hashlib import sha256
    from .advice.provisional import validate_preferences
    shared=_shared_from_raw(shared_raw,now=now);clock(now)
    if thermal_raw is None:
        if thermal_access not in ('not_configured','unavailable'):raise ValueError('original thermal access status required')
        thermal=None;status=thermal_access
    else:
        if thermal_access!='read':raise ValueError('original thermal access differs')
        try:value=validate_preferences(loads(thermal_raw))
        except (ValueError,TypeError,KeyError,UnicodeError):thermal=None;status='invalid'
        else:
            thermal=dict(enabled=value['enabled'],comfort_f={'low':value['comfort_min_f'],'high':value['comfort_max_f']},
                         timezone=value['timezone'],source_ref=sha256(thermal_raw).hexdigest(),
                         source_schema=value['schema'],available_at=now,
                         authority='existing_human_thermal_comparison_only',automatic_actuation=False)
            status='enabled' if value['enabled'] else 'disabled'
    result={**shared,'existing_thermal_preferences':thermal,'thermal_preference_status':status}
    result['policy_id']=identity(dict(shared_policy_id=shared.get('policy_id',identity(shared)),thermal=None if thermal is None else {k:v for k,v in thermal.items() if k!='available_at'},status=status))
    return result


def _pack_original(raw):
    import base64
    from hashlib import sha256
    return None if raw is None else dict(bytes_sha256=sha256(raw).hexdigest(),base64=base64.b64encode(raw).decode())


def _unpack_original(value,maximum):
    import base64
    from hashlib import sha256
    if value is None:return None
    if not isinstance(value,dict) or set(value)!={'bytes_sha256','base64'} or not isinstance(value['base64'],str) or len(value['base64'])>4*((maximum+2)//3):
        raise ValueError('bounded original policy bytes required')
    try:raw=base64.b64decode(value['base64'],validate=True)
    except (TypeError,ValueError) as error:raise ValueError('original policy encoding differs') from error
    if len(raw)>maximum or sha256(raw).hexdigest()!=value['bytes_sha256']:raise ValueError('original policy bytes differ')
    return raw


def replay_effective_advice_policy(context):
    from .codec import canonical
    fields={'schema','read_at','shared_original','thermal_original','thermal_access','policy','automatic_actuation','context_id'}
    if (not isinstance(context,dict) or set(context)!=fields or context['schema']!='earthship-household-advice-policy-context/v1' or
        context['automatic_actuation'] is not False or len(canonical(context))>65536 or
        identity({k:v for k,v in context.items() if k!='context_id'})!=context['context_id']):
        raise ValueError('closed original advice policy context required')
    policy=_effective_from_originals(_unpack_original(context['shared_original'],16384),_unpack_original(context['thermal_original'],4096),thermal_access=context['thermal_access'],now=context['read_at'])
    if canonical(policy)!=canonical(context['policy']):raise ValueError('effective policy differs from original bytes')
    return policy


def read_effective_advice_policy_context(path,*,thermal_preferences_path,now):
    """Read exact originals once, with the same authority and source-change guards."""
    shared_raw,shared_guard=_read_original(path,16384)
    try:thermal_raw,thermal_guard=_read_original(thermal_preferences_path,4096)
    except (OSError,ValueError):
        thermal_raw=None;thermal_access='unavailable'
        def thermal_guard():pass  # No preference bytes or authority consumed.
    else:thermal_access='not_configured' if thermal_raw is None else 'read'
    policy=_effective_from_originals(shared_raw,thermal_raw,thermal_access=thermal_access,now=now)
    context=dict(schema='earthship-household-advice-policy-context/v1',read_at=now,shared_original=_pack_original(shared_raw),
                 thermal_original=_pack_original(thermal_raw),thermal_access=thermal_access,policy=policy,automatic_actuation=False)
    context['context_id']=identity(context);replay_effective_advice_policy(context)
    def guard():shared_guard();thermal_guard()
    return policy,context,guard


def read_effective_advice_policy(path,*,thermal_preferences_path,now):
    policy,context,guard=read_effective_advice_policy_context(path,thermal_preferences_path=thermal_preferences_path,now=now)
    return policy,guard
