import pytest
from household.state_projection_reader import read_openhab_projection
from household.state_views import openhab_projection
from household.codec import canonical,identity
from test_household_state_openhab_views import forecast_state


def original():
    state=forecast_state();now=state['published_at']
    from household.advisories import coordinate_advice
    state['advisories']=coordinate_advice(snapshot=state['snapshot'],forecast_bundle=state['forecast'],policy={'approved':False},candidate_scenarios=[],capability_registry={},previous_report=None,now=now)
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    return openhab_projection(state,now=now,version=2)


def reseal(p):p['projection_id']=identity({k:v for k,v in p.items() if k!='projection_id'});return canonical(p)


def test_reader_preserves_as_issued_body_and_expires_without_source_update():
    p=original();raw=canonical(p)
    fresh=read_openhab_projection(raw,now=p['evaluated_at'])
    assert fresh['available'] and fresh['storage_available'] and fresh['advice_available']
    expired=read_openhab_projection(raw,now=p['valid_until'])
    assert not expired['available'] and not expired['storage_available'] and not expired['advice_available']
    assert expired['projection']==p and canonical(p)==raw
    assert expired['automatic_actuation'] is False


@pytest.mark.parametrize('damage',['identity','future','mixed_advice','renewed_advice','unavailable_zero','authority','bool_minimum','unknown_field'])
def test_reader_refuses_inconsistent_originals(damage):
    p=original()
    if damage=='identity':
        p['minimum_soc_pct']=1
        with pytest.raises(ValueError):read_openhab_projection(canonical(p),now=p['evaluated_at'])
        return
    if damage=='future':p['evaluated_at']='2099-01-01T00:00:00Z'
    elif damage=='mixed_advice':p['advice']['bundle_id']='f'*64
    elif damage=='renewed_advice':p['advice']['valid_until']='2099-01-01T00:00:00Z'
    elif damage=='unavailable_zero':p['storage_available']=False;p['minimum_soc_pct']=0
    elif damage=='authority':p['automatic_actuation']=True
    elif damage=='bool_minimum':p['minimum_soc_pct']=True
    else:p['command']='ON'
    if damage in ('mixed_advice','renewed_advice'):
        p['advice']['advisory_id']=identity({k:v for k,v in p['advice'].items() if k!='advisory_id'})
        p['advisory_id']=p['advice']['advisory_id']
        p['advice_valid_until']=p['advice']['valid_until']
    with pytest.raises(ValueError):read_openhab_projection(reseal(p),now='2026-10-31T12:02:00Z')


def test_reader_rejects_oversize_and_old_scalar_views():
    for raw in ('x'*16385,'42','{}'):
        with pytest.raises(ValueError):read_openhab_projection(raw,now='2026-10-31T12:02:00Z')


def test_advice_expiry_does_not_erase_independently_valid_storage():
    from datetime import timedelta
    from household.state_fields import clock
    p=original();early=(clock(p['published_at'])+timedelta(minutes=1)).isoformat()
    p['advice']['valid_until']=early;p['advice']['outlook']['valid_until']=early
    p['advice']['advisory_id']=identity({k:v for k,v in p['advice'].items() if k!='advisory_id'})
    p['advisory_id']=p['advice']['advisory_id'];p['advice_valid_until']=early
    result=read_openhab_projection(reseal(p),now=early)
    assert result['storage_available'] and not result['advice_available']
    assert result['projection']['advice']['valid_until']==early


def storage_state(**changes):
    from household.forecast_contracts import seal_bundle, seal_product

    state = forecast_state()
    bundle = state['forecast']
    storage = next(p for p in bundle['products'] if p['target'] == 'reported_soc')
    product = {k: v for k, v in storage.items() if k not in ('schema', 'product_id')}
    product.update(changes)
    bundle['products'][bundle['products'].index(storage)] = seal_product(product)
    state['forecast'] = seal_bundle({k: v for k, v in bundle.items() if k not in ('schema', 'bundle_id')})
    state['advisories'] = None
    state['state_id'] = identity({k: v for k, v in state.items() if k != 'state_id'})
    return state


@pytest.mark.parametrize('changes', [
    dict(entity_id='other_bank'), dict(physical_scope='experimental'),
    dict(temporal_kind='interval_mean'), dict(unit='fraction'),
    dict(available_at='2026-10-31T12:01:00Z'),
    dict(valid_until='2026-10-31T12:10:00Z'),
    dict(initial_value=None), dict(initial_value=-1), dict(initial_value=101), dict(intervals=[]),
    dict(horizon_end='2026-11-01T13:00:00Z'),
])
def test_v2_does_not_expose_unsupported_storage_as_a_household_minimum(changes):
    state = storage_state(**changes)
    now = state['published_at']
    item = openhab_projection(state, now=now, version=2)
    assert item['valid_until'] == state['forecast']['valid_until']
    assert all(item[k] is None for k in ('minimum_at', 'minimum_soc_pct', 'product_id'))
    retained = read_openhab_projection(canonical(item), now='2026-10-31T12:11:00Z')
    assert retained['available'] and not retained['storage_available']


def test_projection_cannot_hide_a_bad_later_value_behind_a_valid_low():
    intervals = next(p['intervals'] for p in forecast_state()['forecast']['products']
                     if p['target'] == 'reported_soc')
    intervals[-1]['value'] = 101
    state = storage_state(intervals=intervals)
    assert not openhab_projection(state, now=state['published_at'], version=2)['storage_available']


def test_distinct_spellings_of_same_deadline_still_allow_storage():
    state = storage_state(valid_until='2026-10-31T06:15:00-06:00')
    item = openhab_projection(state, now=state['published_at'], version=2)
    assert item['storage_available'] and item["minimum_soc_pct"] == 9


@pytest.mark.parametrize('eligibility', [None, {}, {'available': False}])
def test_explicit_but_unconfirmed_bank_applicability_withholds_minimum(eligibility):
    state = storage_state()
    state['applicability']['products'] = {'reported_soc': eligibility}
    state['state_id'] = identity({k: v for k, v in state.items() if k != 'state_id'})
    item = openhab_projection(state, now=state['published_at'], version=2)
    assert item['status'] == 'available' and not item['storage_available']


def test_shorter_storage_does_not_erase_independently_expiring_advice():
    from household.advisories import coordinate_advice

    state = storage_state(valid_until='2026-10-31T12:10:00Z')
    now = state['published_at']
    state['advisories'] = coordinate_advice(snapshot=state['snapshot'], forecast_bundle=state['forecast'],
        policy={'approved': False}, candidate_scenarios=[], capability_registry={}, previous_report=None, now=now)
    state['state_id'] = identity({k: v for k, v in state.items() if k != 'state_id'})
    item = openhab_projection(state, now=now, version=2)
    assert not item['storage_available'] and item['advice'] == state['advisories']
    result = read_openhab_projection(canonical(item), now='2026-10-31T12:10:00Z')
    assert result['available'] and not result['advice_available'] and not result['storage_available']
