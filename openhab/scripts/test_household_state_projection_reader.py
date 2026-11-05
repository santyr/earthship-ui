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


def test_available_storage_requires_its_original_product_identity():
    p=original();p['product_id']=None
    with pytest.raises(ValueError,match='storage minimum'):
        read_openhab_projection(reseal(p),now=p['evaluated_at'])


@pytest.mark.parametrize('missing',['advisory_id','advice_valid_until'])
def test_withheld_advice_retains_paired_original_identity_and_expiry(missing):
    p=original();p['advice_available']=False;p['advice']=None;p[missing]=None
    with pytest.raises(ValueError,match='advice identity and expiry'):
        read_openhab_projection(reseal(p),now=p['evaluated_at'])


def test_expired_withheld_advice_keeps_both_original_references():
    from datetime import timedelta
    from household.state_fields import clock
    p=original();early=(clock(p['published_at'])+timedelta(minutes=1)).isoformat()
    p['advice_available']=False;p['advice']=None;p['advice_valid_until']=early
    p['evaluated_at']=early
    result=read_openhab_projection(reseal(p),now=early)
    assert result['storage_available'] and not result['advice_available']
    assert result['projection']['advisory_id']==p['advisory_id']
    assert result['projection']['advice_valid_until']==early


def test_absent_advice_has_neither_identity_nor_expiry():
    p=original();p.update(advice_available=False,advice=None,advisory_id=None,advice_valid_until=None)
    result=read_openhab_projection(reseal(p),now=p['evaluated_at'])
    assert result['storage_available'] and not result['advice_available']
