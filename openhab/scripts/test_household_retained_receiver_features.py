"""Original-input context is not a backdated ledger fact or a measured label."""
from copy import deepcopy
import pytest
from household.codec import canonical,identity
from test_household_receiver_temperature_context import original,base,NOW,LATER

def run(raw=None,snapshot=None,roles=None,**kw):
    from household.features import build_retained_receiver_features
    raw=original() if raw is None else raw;snapshot=base(raw).to_dict() if snapshot is None else snapshot
    return build_retained_receiver_features(snapshot=snapshot,original_snapshot=raw,
        roles=['air','mass_proxy','outdoor'] if roles is None else roles,
        origin=kw.get('origin',NOW),known_at=kw.get('known_at',NOW),interpreted_at=kw.get('interpreted_at',LATER))

def test_three_receiver_scopes_keep_original_clocks_and_interpretation_separate():
    raw=original();snapshot=base(raw).to_dict();before=(canonical(raw),canonical(snapshot));r=run(raw,snapshot)
    assert r['snapshot_id']==snapshot['snapshot_id'] and r['context_snapshot_id']!=snapshot['snapshot_id']
    assert {k:v['value'] for k,v in r['values'].items()}==dict(air=70,mass_proxy=68,outdoor=40)
    assert r['interpreted_at']==LATER and not r['as_served'] and not r['history_fact_created']
    for value in r['values'].values():
        assert value['source_available_at']==NOW and value['physical_observed_at'] is None
        assert value['receiver_observed_at']=='2026-11-04T10:59:50+00:00'
        assert value['source_valid_until']=='2026-11-04T11:01:50+00:00'
        assert value['kind']=='derived_estimate' and value['contains_estimate']
    assert (canonical(raw),canonical(snapshot))==before
    assert r==run(raw,snapshot)


def test_late_history_interpretation_is_not_backdated_by_reconstruction(tmp_path):
    from household.state_history import HistoryStore
    from household.action_history import record_snapshot_facts
    raw=original();snapshot=base(raw).to_dict();store=HistoryStore(tmp_path/'history')
    record_snapshot_facts(snapshot,original_snapshot=raw,store=store,available_at=LATER,guard=lambda:None)
    keys=['thermal/hallway/air_temperature/receiver_proxy','thermal/mass_proxy/temperature/receiver_proxy','weather/outdoor/air_temperature/receiver_proxy']
    before=store.references();assert store.read_as_known(keys=keys,as_of=NOW,known_at=NOW)==[]
    result=run(raw,snapshot)
    assert result['values']['air']['value']==70
    assert store.read_as_known(keys=keys,as_of=NOW,known_at=NOW)==[] and store.references()==before


def test_expiry_is_assessed_at_original_origin_without_refresh():
    r=run(origin='2026-11-04T11:01:50+00:00',interpreted_at='2026-11-04T12:00:00+00:00')
    assert all(v['value'] is None and v['reason']=='original_context_expired' for v in r['values'].values())
    assert all(v['source_valid_until']=='2026-11-04T11:01:50+00:00' for v in r['values'].values())


@pytest.mark.parametrize('kwargs',[dict(known_at='2026-11-04T10:59:00Z'),dict(known_at=LATER),dict(interpreted_at='2026-11-04T10:00:00Z')])
def test_context_cannot_cross_original_information_clocks(kwargs):
    with pytest.raises(ValueError):run(**kwargs)


def test_a_different_original_snapshot_cannot_supply_a_context():
    raw=original();snapshot=base(raw).to_dict();changed=deepcopy(raw)
    changed['domains']['thermal']['air_temperature']['value']=99;changed['snapshot_id']=identity({k:v for k,v in changed.items() if k!='snapshot_id'})
    with pytest.raises(ValueError):run(changed,snapshot)


def test_measured_temperature_does_not_silently_create_a_second_proxy_owner():
    raw=original(lambda role,row:row['evidence'].update(observed_at='2026-11-04T10:59:50+00:00'))
    r=run(raw)
    assert all(v['value'] is None and v['reason']=='receiver_context_not_in_original' for v in r['values'].values())


def test_new_sensor_epoch_changes_cohort_but_value_changes_do_not():
    a=run();b=run(original(lambda role,row:row.update(value=71)))
    c=run(original(lambda role,row:row['evidence'].update(hardware_epoch='moved-sensor')))
    assert a['cohort_id']==b['cohort_id'] and a['feature_set_id']!=b['feature_set_id']
    assert a['cohort_id']!=c['cohort_id']


@pytest.mark.parametrize('roles',[['shade_open'],['vent_open'],['air','air']])
def test_receiver_context_never_becomes_physical_position_or_duplicate_owner(roles):
    with pytest.raises(ValueError):run(roles=roles)
