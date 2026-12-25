"""Closed bounded household-state read model. Derived availability never mutates originals."""
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
import re
from math import isfinite
from .state_fields import restore_shared_snapshot
from .state_outcome_checkpoint import MAX_REPORTS, STATUS as OUTCOME_STATUS
MAX_STATE_BYTES=512*1024
SCHEMA='earthship-household-state/v1'
STATE_KEYS={'schema','state_id','previous_state_id','generation_sequence','published_at','assembled_at','producer_revision',
 'snapshot','forecast','advisories','applicability','history','learning_status','component_status','model_actuation_authority','automatic_actuation'}

def seal(value,id_key):return {**value,id_key:identity(value)}
def validate_household_state(value,*,now):
    raw=canonical(value)
    if len(raw)>MAX_STATE_BYTES:raise ValueError('household state exceeds 512 KiB')
    v=loads(raw)
    if set(v)!=STATE_KEYS or v['schema']!=SCHEMA or v['model_actuation_authority']!='none' or v['automatic_actuation'] is not False:raise ValueError('closed read-only state required')
    if identity({k:x for k,x in v.items() if k!='state_id'})!=v['state_id']:raise ValueError('root integrity differs')
    if v['previous_state_id'] is not None and not DIGEST.fullmatch(v['previous_state_id']):raise ValueError('predecessor identity required')
    if type(v['generation_sequence']) is not int or v['generation_sequence']<1:raise ValueError('generation required')
    if clock(v['assembled_at'])>clock(v['published_at']) or clock(v['published_at'])>clock(now):raise ValueError('state clocks inconsistent')
    if not isinstance(v['producer_revision'],str) or not re.fullmatch('[0-9a-f]{40}',v['producer_revision']):raise ValueError('producer revision required')
    # Existing model snapshots require retained private source contexts. Verify their
    # content identity here; original source closure is checked by the cycle owner.
    snap=v['snapshot']
    if identity({k:x for k,x in snap.items() if k!='snapshot_id'})!=snap.get('snapshot_id') or snap.get('planner_authority')!='none':raise ValueError('snapshot integrity required')
    if snap.get('schema')!='earthship-household-snapshot/v7':raise ValueError('public typed snapshot required')
    restore_shared_snapshot(snap)
    if max(clock(snap['known_at']), clock(snap['as_of'])) > clock(v['assembled_at']):
        raise ValueError('snapshot clocks must precede or equal state assembly')
    if set(snap['entity_registry'])!={'epoch'} or not isinstance(snap['entity_registry']['epoch'],str):raise ValueError('public registry epoch only')
    if set(snap['operating_context'])-{'original_snapshot_id','bank_configuration'}:raise ValueError('public operating context must use bounded references')
    context = snap['operating_context']
    if 'original_snapshot_id' in context:
        reference = context['original_snapshot_id']
        if not isinstance(reference, str) or not DIGEST.fullmatch(reference):
            raise ValueError('public original snapshot reference must be a SHA-256 digest')
    bank=context.get('bank_configuration')
    if bank is not None:
        if bank.get('status')=='declared':
            if set(bank)!={'status','epoch_id','nominal_bank_kwh','source_ref','available_at'} or not isinstance(bank['epoch_id'],str) or len(bank['epoch_id'])>128 or type(bank['nominal_bank_kwh']) not in (int,float) or not 0<bank['nominal_bank_kwh']<=10000 or not DIGEST.fullmatch(bank['source_ref']):raise ValueError('closed declared bank configuration required')
            if clock(bank['available_at'])>clock(snap['known_at']):raise ValueError('future bank configuration')
        elif set(bank)!={'status','reason'} or bank['status']!='unavailable':raise ValueError('explicit bank configuration availability required')
    if v['forecast'] is not None:
        from .forecast_contracts import validate_forecast_bundle
        validate_forecast_bundle(v['forecast'])
        # A newer observation can accompany a frozen issue. Both references
        # must describe their actual parents, even on a freshly sealed root.
        links = v['applicability']
        issued = v['forecast']['input_snapshot_id']
        current = snap['snapshot_id']
        if (not isinstance(links, dict)
                or links.get('forecast_input_snapshot_id') != issued
                or links.get('current_snapshot_id') != current
                or links.get('same_snapshot') is not (issued == current)):
            raise ValueError('forecast snapshot binding differs')
        if clock(v['forecast']['available_at'])>clock(v['published_at']):raise ValueError('state precedes forecast availability')
    if v['advisories'] is not None:
        a=v['advisories']
        expected={'schema','advisory_id','bundle_id','input_snapshot_id','scenario_id','outlook','evaluated_at','policy_id','suggestions','reasons','valid_until','automatic_actuation'}
        if not DIGEST.fullmatch(a.get('policy_id','')) or clock(a.get('evaluated_at'))>clock(v['published_at']):raise ValueError('original advisory policy and evaluation clock required')
        if set(a)!=expected or a['schema']!='earthship-household-advisory/v1':raise ValueError('closed advisory required')
        if v['forecast'] is None or a['input_snapshot_id']!=v['forecast']['input_snapshot_id'] or a['scenario_id'] not in (None,v['forecast']['scenario_id']):raise ValueError('advisory parents differ')
        if not isinstance(a['suggestions'],list) or len(a['suggestions'])>8:raise ValueError('bounded suggestions required')
        for suggestion in a['suggestions']:
            if set(suggestion)!={'text','domains'} or not isinstance(suggestion['text'],str) or len(suggestion['text'])>512 or not isinstance(suggestion['domains'],list) or any(d not in ('energy','thermal','ventilation','shades') for d in suggestion['domains']):raise ValueError('closed human suggestion required')
        if not isinstance(a['reasons'],list) or len(a['reasons'])>32 or any(not re.fullmatch('[a-z][a-z0-9_]{0,95}',r) for r in a['reasons']):raise ValueError('stable advisory reasons required')
        outlook=a['outlook']
        if set(outlook)!={'status','reason','minimum_soc_pct','minimum_at','first_cutoff_at','valid_until','improvement_started_at','improvement_issues','last_valid_status','last_valid_issue_id'}:raise ValueError('closed outlook required')
        if outlook['status'] not in ('unavailable','on_track','plan_ahead','conserve','cutoff_risk','actual_critical'):raise ValueError('outlook status required')
        if not isinstance(outlook['reason'],str) or not re.fullmatch('[a-z][a-z0-9_]{0,95}',outlook['reason']):raise ValueError('stable outlook reason required')
        minimum=outlook['minimum_soc_pct']
        if minimum is not None and (type(minimum) not in (int,float) or not isfinite(minimum) or not 0<=minimum<=100):raise ValueError('bounded numerical outlook minimum required')
        for key in ('minimum_at','first_cutoff_at','improvement_started_at'):
            if outlook[key] is not None:clock(outlook[key])
        issues=outlook['improvement_issues']
        if not isinstance(issues,list) or len(issues)>2 or any(not isinstance(ref,str) or not 1<=len(ref)<=128 for ref in issues):raise ValueError('bounded original outlook issue references required')
        if outlook['last_valid_status'] is not None and outlook['last_valid_status'] not in ('unavailable','on_track','plan_ahead','conserve','cutoff_risk','actual_critical'):raise ValueError('original outlook status required')
        if outlook['last_valid_issue_id'] is not None and (not isinstance(outlook['last_valid_issue_id'],str) or not 1<=len(outlook['last_valid_issue_id'])<=128):raise ValueError('original outlook issue required')
        if clock(a['valid_until'])>clock(v['forecast']['valid_until']) or outlook['valid_until']!=a['valid_until']:raise ValueError('advice cannot renew original expiry')
        if a.get('automatic_actuation') is not False or v['forecast'] is None or a.get('bundle_id')!=v['forecast']['bundle_id'] or identity({k:x for k,x in a.items() if k!='advisory_id'})!=a.get('advisory_id'):raise ValueError('advice must bind selected bundle')
    if set(v['history'])-{'event_count','outcome_count','event_watermark','outcome_watermark'}:raise ValueError('bounded public history summary required')
    for key,value in v['history'].items():
        if key.endswith('_count') and (type(value) is not int or value<0):raise ValueError('nonnegative history count required')
        if key.endswith('_watermark') and value is not None and (not isinstance(value,str) or not DIGEST.fullmatch(value)):raise ValueError('history watermark identity required')
    if set(v['learning_status'])!={'promotion_allowed','reason'} or v['learning_status']['promotion_allowed'] is not False:raise ValueError('read model cannot grant promotion')
    if set(v['applicability'])-{'forecast_input_snapshot_id','current_snapshot_id','same_snapshot','products'}:raise ValueError('closed applicability required')
    for section in v['component_status'].values():
        if set(section)!={'available','reason'} or type(section['available']) is not bool:raise ValueError('closed component availability required')
    if 'history_checkpoint' in v['component_status']:
        if (v['component_status']['history_checkpoint']!=dict(available=True,reason=None)
                or set(v['history'])!={'event_count','event_watermark','outcome_count','outcome_watermark'}
                or v['history']['event_watermark'] is None):
            raise ValueError('explicit retained history checkpoint required')
    if OUTCOME_STATUS in v['component_status']:
        if (v['component_status'][OUTCOME_STATUS]!=dict(available=True,reason=None)
                or 'history_checkpoint' not in v['component_status']
                or not 1<=v['history']['outcome_count']<=MAX_REPORTS
                or v['history']['outcome_watermark'] is None):
            raise ValueError('explicit retained outcome checkpoint required')
    elif v['history'].get('outcome_count',0)!=0 or v['history'].get('outcome_watermark') is not None:
        raise ValueError('outcome history requires an explicit checkpoint')
    if ('observation_original' in v['component_status']
            and v['component_status']['observation_original']!=dict(available=True,reason=None)):
        raise ValueError('explicit retained observation original dependency required')
    for name in ('applicability','history','learning_status','component_status'):
        if not isinstance(v[name],dict):raise ValueError('explicit component status required')
    return v
