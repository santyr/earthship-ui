"""Original cycle candidate custody without pretending retention or selection."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import identity
from household.multiday_receipt import prepare,replay,runtime_manifest
from household.state_fields import clock
from test_household_state_horizons import case


def newer_snapshot_state(state):
    from household.state_fields import build_household_snapshot
    value=deepcopy(state);old=value['snapshot'];at=clock(old['as_of'])+timedelta(seconds=1)
    value['snapshot']=build_household_snapshot(observations=list(old['fields'].values()),estimates=[],
        entity_registry=old['entity_registry'],operating_context=old['operating_context'],as_of=at.isoformat(),known_at=at.isoformat(),
        temporal_policy=old['temporal_policy'],code_revision=old['code_revision'],config_revision=old['config_revision']).to_dict()
    value['state_id']=identity({k:v for k,v in value.items() if k!='state_id'})
    return value


def test_v2_retains_original_forecast_snapshot_and_current_root_separately(tmp_path):
    from household.multiday_receipt import retain,validate_retention
    from household.codec import canonical,loads
    from household.state_archive_multiday import bind_multiday_candidates
    from pathlib import Path
    from hashlib import sha256
    state,source=case();current=newer_snapshot_state(state);at=clock(current['published_at'])
    legacy=prepare(state=current,load_source=source,clock=lambda:at)
    assert legacy['candidate']['reason']=='selected_baseline_unavailable'
    original=prepare(state=state,load_source=source,clock=lambda:at)
    value=prepare(state=current,load_source=source,forecast_snapshot=state['snapshot'],clock=lambda:at)
    assert value['schema']=='earthship-multiday-energy-receipt/v2'
    assert value['candidate']['schema']=='earthship-multiday-energy-candidate/v2'
    assert value['candidate']['snapshot_id']==current['snapshot']['snapshot_id']
    assert value['candidate']['forecast_input_snapshot_id']==state['snapshot']['snapshot_id']
    assert value['candidate']['storage']==original['candidate']['storage']
    assert value['candidate']['near_term_parity_verified'] and replay(value)==value
    owner=tmp_path/'retained';marker=retain(value,store=owner,clock=lambda:at,reserve=lambda n:None)
    assert marker['receipt_path'].endswith('.multiday-energy-v2.json')
    package=loads(Path(marker['runtime_source_path']).read_bytes())
    assert validate_retention(marker,receipt=value,package=package,store=owner)==marker
    path=owner/'forecasts'/(marker['receipt_id']+'.multiday-retention-v2.json')
    bound=bind_multiday_candidates(owner_store=owner,markers=[dict(path=str(path),bytes_sha256=sha256(canonical(marker)).hexdigest())])
    assert bound['original_bytes_verified']
    for change in ('foreign','missing','bank'):
        modified=deepcopy(value)
        if change=='foreign':
            snap=modified['inputs']['forecast_snapshot'];snap['operating_context']['original_snapshot_id']='f'*64
            snap['snapshot_id']=identity({k:v for k,v in snap.items() if k!='snapshot_id'})
        elif change=='missing':modified['inputs']['forecast_snapshot']=None
        else:
            s=modified['inputs']['state'];snap=s['snapshot'];snap['operating_context']['bank_configuration']['source_ref']='f'*64
            snap['snapshot_id']=identity({k:v for k,v in snap.items() if k!='snapshot_id'});s['state_id']=identity({k:v for k,v in s.items() if k!='state_id'})
        modified['receipt_id']=identity({k:v for k,v in modified.items() if k!='receipt_id'})
        with pytest.raises(ValueError):replay(modified)


def receipt(hours=72):
    state,source=case(hours=hours);at=clock(state['published_at'])
    times=iter([at,at+timedelta(seconds=1)])
    return prepare(state=state,load_source=source,clock=lambda:next(times),cutoff_soc_pct=10.)


def test_same_state_receipt_preserves_full_originals_and_old_clocks():
    value=receipt();before=deepcopy(value)
    assert replay(value)==before
    assert value['candidate']['state_id']==value['inputs']['state']['state_id']
    assert value['candidate']['runtime_id']==identity(value['runtime_manifest'])
    assert value['candidate']['near_term_parity_verified']
    assert len(value['candidate']['storage']['trajectory'])==72
    assert value['prospective_available_at'] is None and value['issued'] is False
    assert not value['promotion_allowed'] and not value['automatic_actuation']
    assert 'openhab/scripts/household/multiday_receipt.py' in runtime_manifest()


def test_new_receipts_remember_owner_cutoff_after_recovery():
    state,source=case(initial=15.,pv=[0.]*12+[3.]*60)
    at=clock(state['published_at'])
    opts=dict(state=state,load_source=source,clock=lambda:at,forecast_snapshot=state['snapshot'])
    issued=prepare(**opts)
    assert issued['inputs']['cutoff_soc_pct']==issued['candidate']['cutoff_soc_pct']==10.
    storage=issued['candidate']['storage']
    first=next(row['at'] for row in storage['trajectory'] if row['nominal_soc_pct']<=10.)
    for horizon in issued['candidate']['horizons'].values():
        assert horizon['first_cutoff_at']==first and horizon['final_soc_pct']>10.
    assert replay(issued)==issued
    unspecified=prepare(**opts,cutoff_soc_pct=None)
    assert unspecified['candidate']['storage']==storage
    assert all(h['first_cutoff_at'] is None for h in unspecified['candidate']['horizons'].values())
    assert replay(unspecified)==unspecified


@pytest.mark.parametrize('damage',['candidate','load','state','runtime','completion','issued','availability'])
def test_resealed_changes_cannot_change_original_computation_or_authority(damage):
    value=receipt()
    if damage=='candidate':value['candidate']['storage']['trajectory'][-1]['nominal_soc_pct']=99.
    elif damage=='load':value['inputs']['load_source']['forecast']['total_ac_kwh']=0.
    elif damage=='state':value['inputs']['state']['state_id']='f'*64
    elif damage=='runtime':value['runtime_manifest']['runtime/python-version']='f'*64
    elif damage=='completion':value['inputs']['completed_at']=(clock(value['inputs']['evaluated_at'])+timedelta(seconds=86)).isoformat()
    elif damage=='issued':value['issued']=True
    else:value['prospective_available_at']=value['inputs']['completed_at']
    value['receipt_id']=identity({k:v for k,v in value.items() if k!='receipt_id'})
    with pytest.raises((ValueError,KeyError)):replay(value)


def test_missing_future_support_is_retained_without_fabricated_trajectory():
    value=receipt(24)
    assert value['candidate']['status']=='unavailable'
    assert value['candidate']['reason']=='selected_pv_horizon_incomplete'
    assert value['candidate']['storage'] is None
    assert replay(value)==value


def test_retention_binds_source_bytes_before_actual_availability(tmp_path):
    from pathlib import Path
    from hashlib import sha256
    from household.codec import loads
    from household.multiday_receipt import retain
    value=receipt();when=clock(value['inputs']['completed_at'])+timedelta(seconds=2);reservations=[]
    marker=retain(value,store=tmp_path/'retained',clock=lambda:when,reserve=reservations.append)
    assert marker['available_at']==when.isoformat() and marker['available_while_fresh']
    assert not marker['operationally_selected'] and not marker['automatic_actuation']
    raw=Path(marker['receipt_path']).read_bytes();assert sha256(raw).hexdigest()==marker['receipt_bytes_sha256']
    assert loads(raw)==value
    package=loads(Path(marker['runtime_source_path']).read_bytes())
    for name,text in package['sources'].items():assert sha256(text.encode()).hexdigest()==value['runtime_manifest'][name]
    assert len(reservations)==2 and all(n>16384 for n in reservations)


def test_archive_admission_refusal_precedes_any_retention(tmp_path):
    from household.multiday_receipt import retain
    value=receipt();store=tmp_path/'refused'
    def refuse(_):raise ValueError('archive budget exhausted')
    with pytest.raises(ValueError,match='archive budget'):
        retain(value,store=store,clock=lambda:clock(value['inputs']['completed_at']),reserve=refuse)
    assert not store.exists()


def test_late_retention_preserves_actual_clock_without_claiming_freshness(tmp_path):
    from household.multiday_receipt import retain
    value=receipt();when=clock(value['candidate']['valid_until'])+timedelta(seconds=1)
    marker=retain(value,store=tmp_path/'late',clock=lambda:when,reserve=lambda _:None)
    assert marker['available_at']==when.isoformat() and not marker['available_while_fresh']
    assert not marker['operationally_selected']


def test_cycle_adapter_uses_exact_original_plan_profile_and_shared_parents():
    from household.multiday_receipt import prepare_from_cycle
    from household.forecast_contracts import seal_product,seal_bundle
    state,source=case();legacy='a'*64
    plan=dict(inputs=dict(snapshot=dict(snapshot_id=legacy),source_contexts={legacy:dict(energy_configuration=source['configuration'])}))
    plan['receipt_sha256']=identity(plan)
    profile=dict(inputs=dict(plan_receipt_sha256=plan['receipt_sha256'],load_source=dict(artifact=dict(profile=source['profile']))),output=dict(load_forecast=source['forecast']))
    profile['receipt_sha256']=identity(profile)
    state['forecast']['products']=[seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},'parent_ids':[plan['receipt_sha256'],profile['receipt_sha256']]}) for p in state['forecast']['products']]
    state['forecast']=seal_bundle({k:v for k,v in state['forecast'].items() if k not in ('schema','bundle_id')})
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    at=clock(state['published_at']);value=prepare_from_cycle(state=state,plan=plan,profiled=profile,clock=lambda:at)
    assert value['inputs']['load_source']==source and value['candidate']['near_term_parity_verified']
    assert value['inputs']['cutoff_soc_pct']==10.
    changed=deepcopy(profile);changed['inputs']['load_source']['artifact']['profile']['model_sha256']='f'*64
    changed['receipt_sha256']=identity({k:v for k,v in changed.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError,match='shared cycle parents'):
        prepare_from_cycle(state=state,plan=plan,profiled=changed,clock=lambda:at)


def test_retry_preserves_first_confirmed_availability_and_original_marker(tmp_path):
    from household.multiday_receipt import retain
    value=receipt();first=clock(value['inputs']['completed_at'])+timedelta(seconds=1)
    store=tmp_path/'retry';marker=retain(value,store=store,clock=lambda:first,reserve=lambda _:None)
    paths={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()}
    retried=retain(value,store=store,clock=lambda:first+timedelta(hours=1),reserve=lambda _:pytest.fail('retry requires no new archive bytes'))
    assert retried==marker and retried['available_at']==first.isoformat()
    assert paths=={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()}
