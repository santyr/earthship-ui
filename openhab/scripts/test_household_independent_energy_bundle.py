"""Independent domain outputs share original source lineage and public contracts."""
from copy import deepcopy
from datetime import timedelta
import pytest
from test_production_pv_runtime import owner_files
from test_household_independent_component_energy import snapshot,run,ORIGIN
from household.codec import identity,canonical
from household.state_sources import snapshot_from_legacy
from household.state_cycle import bundle_from_independent_energy
from household.state_publication import assemble_household_state


def public(private):
    source=private.source_receipt['snapshot']
    return snapshot_from_legacy(source,known_at=source['created_at'],code_revision='e'*40,
        include_unavailable=True,source_only=True).to_dict()


def bundle(private,result,**changes):
    return bundle_from_independent_energy(**(dict(snapshot=public(private),energy_snapshot=private,
        energy=result,available_at=(ORIGIN+timedelta(seconds=2)).isoformat())|changes))


def test_partial_pv_uses_common_snapshot_and_existing_public_state_contract(owner_files,tmp_path):
    owner,*_=owner_files;private=snapshot();result=run(owner,snapshot=private)
    forecast=bundle(private,result)
    assert forecast['input_snapshot_id']==public(private)['snapshot_id']
    assert forecast['input_snapshot_id']!=private.snapshot_id
    products={p['target']:p for p in forecast['products']}
    assert 'potential_pv' in products and 'reported_soc' not in products and 'household_demand' not in products
    assert products['potential_pv']['intervals']==[dict(start=r['start'],end=r['end'],value=r['potential_pv_kwh']) for r in result['component']['steps']]
    assert forecast['component_status']['thermal']==dict(available=False,reason='thermal_preparation_unavailable')
    state=assemble_household_state(snapshot=public(private),forecast=forecast,advisories=None,history={},applicability={},previous_state=None,now=forecast['available_at'])
    assert state['forecast']==forecast and state['automatic_actuation'] is False
    assert len(canonical(state))<512*1024
    assert b'source_original' not in canonical(state) and b'original_source' not in canonical(state)
    from household.state_publication import publish_household_state,read_current
    root=tmp_path/'shared'
    publish_household_state(state,store=root,expected_current_id=None,guard=lambda:None)
    assert read_current(root)==state


def test_no_geometry_has_explicit_domain_status_without_invented_zero_products(owner_files):
    owner,*_=owner_files;private=snapshot();result=run(owner,snapshot=private,positions=None)
    forecast=bundle(private,result)
    assert forecast['products']==[]
    assert forecast['component_status']['pv']==dict(available=False,reason='native_geometry_unavailable')
    assert forecast['component_status']['load']==dict(available=False,reason='load_model_unavailable')


def test_pv_model_expiry_withdraws_that_domain_at_publication(owner_files):
    owner,*_=owner_files;private=snapshot();result=run(owner,snapshot=private)
    result['pv_valid_until']=(ORIGIN+timedelta(seconds=1)).isoformat()
    result['receipt_sha256']=identity({k:v for k,v in result.items() if k!='receipt_sha256'})
    forecast=bundle(private,result)
    assert forecast['products']==[]
    assert forecast['component_status']['pv']==dict(available=False,reason='independent_product_expired_before_publication')
    assert forecast['valid_until']==(ORIGIN+timedelta(minutes=15)).isoformat()


def test_reused_numerical_completion_and_original_expiry_are_not_renewed(owner_files):
    owner,*_=owner_files;private=snapshot();first=run(owner,snapshot=private)
    original=bundle(private,first)
    owner.clock=lambda:ORIGIN+timedelta(seconds=4)
    updated=snapshot(created=ORIGIN+timedelta(seconds=4));again=run(owner,snapshot=updated,now=ORIGIN+timedelta(seconds=4))
    later=bundle(updated,again,available_at=(ORIGIN+timedelta(seconds=5)).isoformat())
    assert first['numerical_completed_at']==again['numerical_completed_at']
    assert original['valid_until']==later['valid_until']
    assert original['products'][0]['computed_at']==later['products'][0]['computed_at']
    assert original['products'][0]['available_at']!=later['products'][0]['available_at']


@pytest.mark.parametrize('damage',['public_snapshot','future_known','private_snapshot','source','receipt','status','future_completion','late','before_assembly'])
def test_mixed_originals_clocks_and_status_are_refused(owner_files,damage):
    owner,*_=owner_files;private=snapshot();result=run(owner,snapshot=private);changes={}
    if damage=='public_snapshot':
        changed=public(private);changed['operating_context']['original_snapshot_id']='f'*64
        changed['snapshot_id']=identity({k:v for k,v in changed.items() if k!='snapshot_id'});changes['snapshot']=changed
    elif damage=='future_known':
        changed=public(private);changed['known_at']=(ORIGIN+timedelta(seconds=1)).isoformat()
        changed['snapshot_id']=identity({k:v for k,v in changed.items() if k!='snapshot_id'});changes['snapshot']=changed
    elif damage=='private_snapshot':changes['energy_snapshot']=snapshot(created=ORIGIN+timedelta(seconds=1))
    elif damage=='source':result['source_receipt_sha256']='f'*64
    elif damage=='receipt':result['receipt_sha256']='f'*64
    elif damage=='status':result['component_status']['pv']=dict(available=False,reason='missing')
    elif damage=='future_completion':result['numerical_completed_at']['pv']=(ORIGIN+timedelta(seconds=2)).isoformat()
    elif damage=='late':changes['available_at']=(ORIGIN+timedelta(seconds=86)).isoformat()
    else:changes['available_at']=(ORIGIN-timedelta(seconds=1)).isoformat()
    if damage!='receipt':result['receipt_sha256']=identity({k:v for k,v in result.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError):bundle(private,result,**changes)


@pytest.fixture
def selected_issue(owner_files,tmp_path):
    from learning_fixtures import full_snapshot,SITE
    from native_solar_fixtures import T
    from weather_learning.archive import Archive
    from weather_learning.native_forecast import make_native_component_forecast
    from weather_learning.selected_publication import load_selected_publication_forecast
    from household.weather_view import build_weather_view
    source=full_snapshot(T,hours=48)
    native=make_native_component_forecast(source,origin=ORIGIN,available_by=ORIGIN-timedelta(minutes=1),horizon_hours=24,site=SITE)
    archive=Archive(tmp_path/'weather');archive.store_snapshot(full_snapshot(T,hours=360))
    provider=load_selected_publication_forecast(archive,native_forecast=native)
    owner,*_=owner_files;private=snapshot();result=run(owner,snapshot=private,forecast=native)
    view=build_weather_view(provider=provider,native_forecast=native,input_snapshot_id=public(private)['snapshot_id'],
        computed_at=(ORIGIN+timedelta(seconds=1)).isoformat(),available_at=(ORIGIN+timedelta(seconds=2)).isoformat(),
        valid_until=(ORIGIN+timedelta(minutes=15)).isoformat())
    return private, result, view


def test_selected_weather_and_independent_pv_share_native_parent_and_common_snapshot(selected_issue,tmp_path):
    private, result, view = selected_issue
    forecast=bundle(private,result,weather_view=view)
    assert forecast['schema']=='earthship-forecast-bundle/v2'
    assert forecast['weather']==view and len(view['detail']['days'])==10
    assert forecast['component_status']['pv']['available'] and forecast['component_status']['weather_detail']['available']
    state=assemble_household_state(snapshot=public(private),forecast=forecast,advisories=None,history={},applicability={},previous_state=None,now=forecast['available_at'])
    (tmp_path/'common-weather-state.json').write_bytes(canonical(state))
    expired=deepcopy(result);expired['pv_valid_until']=(ORIGIN+timedelta(seconds=1)).isoformat()
    expired['receipt_sha256']=identity({k:v for k,v in expired.items() if k!='receipt_sha256'})
    partial=bundle(private,expired,weather_view=view)
    assert partial['weather']==view and partial['products']==[]
    assert partial['component_status']['weather_detail']['available']
    assert not partial['component_status']['pv']['available']
    mixed=deepcopy(view);mixed['native_forecast_id']='f'*64;mixed['parent_ids'][0]='f'*64
    mixed['weather_id']=identity({k:v for k,v in mixed.items() if k!='weather_id'})
    with pytest.raises(ValueError):bundle(private,result,weather_view=mixed)


def test_failed_thermal_keeps_weather_pv(selected_issue):
    private, result, view = selected_issue
    reference = bundle(private, result, weather_view=view)
    failure = dict(attempted=True, available=False, reason='selected_thermal_forcing_unavailable')
    partial = bundle(private, result, weather_view=view, thermal_status=failure)
    assert partial['component_status']['thermal'] == dict(available=False, reason=failure['reason'])
    assert partial['weather'] == view
    assert partial['products'] == reference['products']
    assert any(p['target'] == 'potential_pv' for p in partial['products'])


def test_partial_forecast_new_release(selected_issue):
    private, result, view = selected_issue
    early = bundle(private, result)
    original = canonical(early)
    late = bundle(private, result, weather_view=view, available_at=(ORIGIN+timedelta(seconds=3)).isoformat())
    assert early['bundle_id'] != late['bundle_id']
    assert early['selection_id'] != late['selection_id']
    assert early['origin'] == late['origin']
    assert early['input_snapshot_id'] == late['input_snapshot_id']
    assert early['valid_until'] == late['valid_until']
    assert not early['component_status']['weather_detail']['available']
    assert late['weather'] == view
    assert canonical(early) == original


def test_late_model_cannot_mutate_issue(selected_issue):
    private, result, view = selected_issue
    issued = bundle(private, result, weather_view=view)
    original = canonical(issued)
    view['detail']['days'].clear()
    result["component"]["calibration_model_sha256"] = "f" * 64
    result["component"]["steps"][0]["potential_pv_kwh"] = 999
    with pytest.raises(ValueError):
        bundle(private, result)
    assert canonical(issued) == original
