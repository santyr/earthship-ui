"""Read-only compatibility projections of a committed state. No Item writes."""
from .state_contracts import validate_household_state
from .codec import canonical,loads,identity
from .state_fields import clock


def _projection_storage(state, now):
    """Only expose a complete bank trajectory for the projection's whole lifetime."""
    from .advisories import _storage_selection

    bundle = state['forecast']
    if bundle is None or clock(now) >= clock(bundle['valid_until']):
        return None
    applicability = state['applicability'].get('products', {})
    if 'reported_soc' in applicability and (
            not isinstance(applicability['reported_soc'], dict)
            or applicability['reported_soc'].get('available') is not True):
        return None
    storage, _ = _storage_selection(bundle, now)
    # Neither Item schema carries an independent storage deadline. A shorter
    # product could otherwise remain available after its own expiry in silence.
    if storage is None or clock(storage['valid_until']) < clock(bundle['valid_until']):
        return None
    rows = storage['intervals']
    if (not rows or clock(rows[0]['start']) != clock(storage['origin'])
            or clock(rows[-1]['end']) != clock(storage['horizon_end'])):
        return None
    # Product validation already enforces a finite, contiguous grid.
    initial = storage['initial_value']
    if initial is None or not 0 <= initial <= 100 or any(not 0 <= r['value'] <= 100 for r in rows):
        return None
    return storage


def openhab_projection(state,*,now,version=1):
    if type(version) is not int or version not in (1,2):raise ValueError("known OpenHAB projection version required")
    s=validate_household_state(state,now=now);bundle=s['forecast'];valid=bundle is not None and clock(now)<clock(bundle['valid_until'])
    storage=_projection_storage(s, now)
    points=[] if storage is None else storage['intervals']
    minimum=min(points,key=lambda r:r['value']) if points else None
    result=dict(schema='earthship-household-state-projection/v1',state_id=s['state_id'],snapshot_id=s['snapshot']['snapshot_id'],
      bundle_id=None if bundle is None else bundle['bundle_id'],scenario_id=None if bundle is None else bundle['scenario_id'],
      issued_at=None if bundle is None else bundle['origin'],valid_until=None if bundle is None else bundle['valid_until'],
      status='available' if valid else 'unavailable',storage_available=storage is not None,minimum_soc_pct=None if minimum is None else minimum['value'],
      minimum_at=None if minimum is None else minimum['end'],automatic_actuation=False)
    if version==2:
        # A scalar compatibility Item is not an atomic decision input. Carry the
        # identified advice from this exact committed state, without evaluation.
        initial=[] if storage is None or storage['initial_value'] is None else [{'value':storage['initial_value'],'end':storage['origin']}]
        minimum=min(initial+points,key=lambda r:r['value']) if initial or points else None
        advice=s['advisories']
        applicability = s['applicability'].get('products', {})
        advice_applies = 'advisories' not in applicability or (
            isinstance(applicability['advisories'], dict)
            and applicability['advisories'].get('available') is True
        )
        advice_available = (advice is not None and advice_applies
            and clock(advice['evaluated_at']) <= clock(now) < clock(advice['valid_until']))
        result.update(schema='earthship-household-state-projection/v2',
            minimum_soc_pct=None if minimum is None else minimum['value'],minimum_at=None if minimum is None else minimum['end'],
            product_id=None if storage is None else storage['product_id'],
            published_at=s['published_at'],evaluated_at=now,
            advice_available=advice_available,advisory_id=None if advice is None else advice['advisory_id'],
            advice_valid_until=None if advice is None else advice['valid_until'],
            advice=None if not advice_available else loads(canonical(advice)))
        result['projection_id']=identity(result)
    if len(canonical(result))>16384:raise ValueError('bounded OpenHAB projection required')
    return result
