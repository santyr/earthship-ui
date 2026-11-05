import unittest
import test_household_state_publication as fixtures
from household.state_monitoring import audit_household_state
class Monitoring(unittest.TestCase):
    def test_unavailable_forecast_not_healthy_or_qualified(self):
        s=fixtures.Publication().state();r=audit_household_state(s,now=s['published_at'])
        self.assertFalse(r['forecast_available']);self.assertEqual(r['scientific_performance'],'requires_matched_mature_outcomes')


def observation_state(*,previous=None,field_spec=None,raw=None):
    from test_household_state_contracts import spec,receipt,snapshot,NOW
    from household.state_fields import normalize_observation
    from household.state_publication import assemble_household_state
    fields=[] if field_spec is False else [normalize_observation(
        receipt() if raw is None else raw,field_spec=spec() if field_spec is None else field_spec,available_at=NOW)]
    return assemble_household_state(snapshot=snapshot(fields).to_dict(),forecast=None,
        advisories=None,history={},applicability={},previous_state=previous,now=NOW)


def test_source_age_keeps_original_clocks_and_does_not_refresh_expiry():
    from copy import deepcopy
    state=observation_state();before=deepcopy(state)
    result=audit_household_state(state,now='2026-10-31T12:05:00+00:00')
    field=next(iter(result['fields'].values()));original=next(iter(state['snapshot']['fields'].values()))
    assert not field['available'] and field['reason']=='original_validity_expired'
    assert field['age_seconds']==300
    for key in ('observed_at','received_at','available_at','valid_until','source_ref'):
        assert field[key]==original[key]
    assert state==before


def test_native_max_age_is_distinct_from_original_validity_expiry():
    from test_household_state_contracts import spec
    state=observation_state(field_spec={**spec(),'max_age_seconds':30})
    result=audit_household_state(state,now='2026-10-31T12:00:31+00:00')
    field=next(iter(result['fields'].values()))
    assert not field['available'] and field['reason']=='native_max_age_exceeded'
    at_limit=audit_household_state(state,now='2026-10-31T12:00:30+00:00')
    assert next(iter(at_limit['fields'].values()))['available']


def test_missing_native_clocks_keep_unknown_age_and_original_reason():
    from test_household_state_contracts import receipt
    raw={**receipt(None), 'observed_at':None,'received_at':None,'valid_until':None,'reason':'clock_unknown'}
    state=observation_state(raw=raw);result=audit_household_state(state,now=state['published_at'])
    field=next(iter(result['fields'].values()))
    assert field['age_seconds'] is None and field['reason']=='clock_unknown'
    assert not field['available']


def test_observation_epoch_change_reports_each_original_dimension():
    from test_household_state_contracts import spec
    old=observation_state()
    new=observation_state(previous=old,field_spec={**spec(),'source_epoch':'s2','hardware_epoch':'h2','mapping_epoch':'m2'})
    result=audit_household_state(new,now=new['published_at'],previous_state=old)
    lineage=result['observation_lineage']
    assert lineage['status']=='compared_adjacent_states' and lineage['previous_state_id']==old['state_id']
    assert {c['change']:c['after'] for c in lineage['changes']}=={
        'source_epoch':'s2','hardware_epoch':'h2','mapping_epoch':'m2'}


def test_unknown_epoch_is_a_change_without_inventing_a_replacement():
    from test_household_state_contracts import spec
    old=observation_state();new=observation_state(previous=old,field_spec={**spec(),'mapping_epoch':None})
    result=audit_household_state(new,now=new['published_at'],previous_state=old)
    assert result['observation_lineage']['changes'][0]['after'] is None


def test_lineage_requires_the_exact_adjacent_state():
    import pytest
    old=observation_state();middle=observation_state(previous=old);new=observation_state(previous=middle)
    with pytest.raises(ValueError,match='exact preceding state'):
        audit_household_state(new,now=new['published_at'],previous_state=old)
    assert audit_household_state(new,now=new['published_at'])['observation_lineage']['changes'] is None


def test_field_removal_is_explicit_and_empty_inventory_is_not_full_coverage():
    old=observation_state();new=observation_state(previous=old,field_spec=False)
    result=audit_household_state(new,now=new['published_at'],previous_state=old)
    assert result['observation_lineage']['changes']==[
        {'key':next(iter(old['snapshot']['fields'])),'change':'field_removed'}]
    assert result['field_availability']['fraction'] is None
    assert result['field_availability']['qualified_prediction_coverage'] is None


def test_field_addition_and_unchanged_epochs_are_distinct():
    old=observation_state(field_spec=False);new=observation_state(previous=old)
    result=audit_household_state(new,now=new['published_at'],previous_state=old)
    assert result['observation_lineage']['changes'][0]['change']=='field_added'
    next_state=observation_state(previous=new)
    assert audit_household_state(next_state,now=new['published_at'],previous_state=new)['observation_lineage']['changes']==[]


def test_field_availability_is_not_scientific_prediction_coverage():
    state=observation_state();result=audit_household_state(state,now=state['published_at'])
    assert result['field_availability']==dict(total=1,available=1,unavailable=0,fraction=1,
        scope='registered_current_fields_only',qualified_prediction_coverage=None)
    assert result['automatic_actuation'] is False
    assert result['scientific_performance']=='requires_matched_mature_outcomes'
