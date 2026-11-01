"""Private, closed human-advice preferences. Never grants equipment authority."""
from pathlib import Path
from .codec import identity,loads
from .state_fields import clock,DIGEST
from household_observation import _private_file
FIELDS={'schema','policy_id','approved_at','valid_until','approval_ref','reserve_soc_pct','plan_ahead_soc_pct','comfort_f','scenario_preference'}

def read_shared_policy(path,*,now):
    p=Path(path)
    try:original=_private_file(p,16384)
    except FileNotFoundError:
        def absent_guard():
            if p.exists() or p.is_symlink():raise ValueError('human-advice policy appeared after cutoff')
        return {'approved':False},absent_guard
    v=loads(original[0])
    if set(v)!=FIELDS or v['schema']!='earthship-shared-household-advice-policy/v1' or identity({k:x for k,x in v.items() if k!='policy_id'})!=v['policy_id'] or not DIGEST.fullmatch(v['approval_ref']):raise ValueError('closed approved human-advice policy required')
    if not clock(v['approved_at'])<clock(v['valid_until']):raise ValueError('bounded policy clock required')
    reserve=v['reserve_soc_pct'];ahead=v['plan_ahead_soc_pct']
    if reserve is not None and (type(reserve) not in (int,float) or not 10<reserve<=100):raise ValueError('explicit advisory reserve preference required')
    if ahead is not None and (type(ahead) not in (int,float) or reserve is None or not reserve<ahead<=100):raise ValueError('ordered advisory margin required')
    comfort=v['comfort_f']
    if comfort is not None and (set(comfort)!={'low','high'} or any(type(comfort[k]) not in (int,float) for k in comfort) or not -40<=comfort['low']<comfort['high']<=140):raise ValueError('explicit comfort preference required')
    if not isinstance(v['scenario_preference'],list) or len(v['scenario_preference'])>8 or any(not isinstance(x,str) or not 1<=len(x)<=64 for x in v['scenario_preference']):raise ValueError('bounded scenario preference required')
    def guard():
        if _private_file(p,16384)!=original:raise ValueError('human-advice policy changed')
    effective=dict(approved=clock(v['approved_at'])<=clock(now)<clock(v['valid_until']),policy_id=v['policy_id'],valid_until=v['valid_until'],
      energy={} if reserve is None else {'reserve_soc_pct':reserve,'plan_ahead_soc_pct':ahead},comfort_f=comfort,scenario_preference=v['scenario_preference'])
    return effective,guard


def read_effective_advice_policy(path,*,thermal_preferences_path,now):
    """Retain the existing thermal opt-in without approving another domain.

    Preferences are operator configuration, not a measurement or a fresh action
    request. No approval timestamp, expiry, reserve or task is invented.
    """
    from hashlib import sha256
    from .advice.provisional import validate_preferences
    shared,shared_guard=read_shared_policy(path,now=now)
    p=Path(thermal_preferences_path);clock(now)
    try:original=_private_file(p,4096)
    except FileNotFoundError:
        def thermal_guard():
            if p.exists() or p.is_symlink():raise ValueError('thermal preferences appeared after cutoff')
        thermal=None;status='not_configured'
    except (OSError,ValueError):
        thermal=None;status='unavailable'
        def thermal_guard():pass  # No preference value or authority was consumed.
    else:
        def thermal_guard():
            if _private_file(p,4096)!=original:raise ValueError('original thermal preferences changed')
        try:value=validate_preferences(loads(original[0]))
        except (ValueError,TypeError,KeyError):thermal=None;status='invalid'
        else:
            thermal=dict(enabled=value['enabled'],comfort_f={'low':value['comfort_min_f'],'high':value['comfort_max_f']},
                         timezone=value['timezone'],source_ref=sha256(original[0]).hexdigest(),
                         source_schema=value['schema'],available_at=now,
                         authority='existing_human_thermal_comparison_only',automatic_actuation=False)
            status='enabled' if value['enabled'] else 'disabled'
    result={**shared,'existing_thermal_preferences':thermal,'thermal_preference_status':status}
    result['policy_id']=identity(dict(shared_policy_id=shared.get('policy_id',identity(shared)),thermal=None if thermal is None else {k:v for k,v in thermal.items() if k!='available_at'},status=status))
    def guard():shared_guard();thermal_guard()
    return result,guard
