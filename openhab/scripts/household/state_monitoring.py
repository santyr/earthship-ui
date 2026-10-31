"""Bounded observational health, separate from prediction/effect qualification."""
from .state_contracts import validate_household_state
from .state_fields import clock

def audit_household_state(state,*,now,resource_observations=None):
    s=validate_household_state(state,now=now);t=clock(now);b=s['forecast']
    fields={k:{'age_seconds':None if f['observed_at'] is None else max(0,(t-clock(f['observed_at'])).total_seconds()),'available':f['status']=='available' and t<clock(f['valid_until']) and (t-clock(f['observed_at'])).total_seconds()<=f['max_age_seconds'],'source_ref':f['source_ref'],'hardware_epoch':f['hardware_epoch']} for k,f in s['snapshot']['fields'].items()}
    return dict(schema='earthship-household-state-health/v1',state_id=s['state_id'],snapshot_id=s['snapshot']['snapshot_id'],bundle_id=None if b is None else b['bundle_id'],
      evaluated_at=now,fields=fields,forecast_available=b is not None and t<clock(b['valid_until']),
      product_horizons_hours={} if b is None else {p['target']:(clock(p['horizon_end'])-clock(p['origin'])).total_seconds()/3600 for p in b['products']},
      resources=resource_observations or {'status':'not_measured'},scientific_performance='requires_matched_mature_outcomes',
      action_effect_qualification='separate_review_required',automatic_actuation=False)
