"""Read-only compatibility projections of a committed state. No Item writes."""
from .state_contracts import validate_household_state
from .codec import canonical
from .state_fields import clock

def openhab_projection(state,*,now):
    s=validate_household_state(state,now=now);bundle=s['forecast'];valid=bundle is not None and clock(now)<clock(bundle['valid_until'])
    from .forecast_views import select_state_product
    storage=select_state_product(s,target='reported_soc',now=now)
    points=[] if storage is None else storage['intervals']
    minimum=min(points,key=lambda r:r['value']) if points else None
    result=dict(schema='earthship-household-state-projection/v1',state_id=s['state_id'],snapshot_id=s['snapshot']['snapshot_id'],
      bundle_id=None if bundle is None else bundle['bundle_id'],scenario_id=None if bundle is None else bundle['scenario_id'],
      issued_at=None if bundle is None else bundle['origin'],valid_until=None if bundle is None else bundle['valid_until'],
      status='available' if valid else 'unavailable',storage_available=storage is not None,minimum_soc_pct=None if minimum is None else minimum['value'],
      minimum_at=None if minimum is None else minimum['end'],automatic_actuation=False)
    if len(canonical(result))>16384:raise ValueError('bounded OpenHAB projection required')
    return result
