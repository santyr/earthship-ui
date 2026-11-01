"""Literal file custody fixtures; numerical/domain replay is explicitly absent."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
import pytest
from household.codec import canonical,identity
from household.state_archive_catalog import capture
from household.state_archive_lineage import resolve_forecast_parents,CustodyReader
from household.state_publication import publish_household_state
from household.forecast_contracts import seal_product,seal_bundle
from component_household_receipt import file_reference
from household.pv_original_capsule import encode
from test_household_state_calendar_pv import state_at


def write(path,value,mode=0o600):
    raw=value if isinstance(value,bytes) else canonical(value);path.write_bytes(raw);path.chmod(mode);return path


def receipt(schema,**fields):
    v=dict(schema=schema,**fields);return {**v,'receipt_sha256':identity(v)}


@pytest.fixture
def originals(tmp_path):
    tmp_path.chmod(0o700);owner=tmp_path/'owner';owner.mkdir(mode=0o700);forecasts=owner/'forecasts';forecasts.mkdir(mode=0o700)
    originals={};docs={}
    plan=receipt('earthship-household-model-plan-receipt/v7',synthetic_custody=True,role='plan')
    energy=receipt('earthship-household-energy-forecast-receipt/v1',synthetic_custody=True,inputs=dict(plan_document_sha256=identity(plan),plan_receipt_sha256=plan['receipt_sha256']))
    profiled=receipt('earthship-household-profiled-energy-receipt/v1',synthetic_custody=True,inputs=dict(original_energy_document_sha256=identity(energy),original_energy_receipt_sha256=energy['receipt_sha256']))
    for role,v,suffix in [('plan',plan,'.household-model-plan-v6.json'),('energy',energy,'.household-energy-forecast-v1.json'),('profiled',profiled,'.household-profiled-energy-v1.json')]:
        raw=canonical(v);p=write(tmp_path/(sha256(raw).hexdigest()+suffix),raw);docs[role]=v;originals[role]=file_reference(p,limit=16384)
    package=write(tmp_path/'package.json',{'synthetic.py':'retained literal source bytes'})
    configs={k:write(tmp_path/(k+'.json'),dict(synthetic=k),0o644) for k in ('system','horizon','power_policy')}
    model=write(tmp_path/'model.json',dict(schema='synthetic-selected-fit/v1',calibration_sha256='a'*64,context={k+'_sha256':sha256(p.read_bytes()).hexdigest() for k,p in configs.items()}))
    profile=write(tmp_path/'profile.json',dict(schema='earthship-component-pv-production-profile/v1',model_path=str(model),model_file_sha256=sha256(model.read_bytes()).hexdigest(),calibration_sha256='a'*64,**{k+'_path':str(p) for k,p in configs.items()}))
    component=receipt('earthship-household-calibrated-energy-receipt/v2',inputs=dict(original_energy_receipt_sha256=docs['energy']['receipt_sha256'],plan_receipt_sha256=docs['plan']['receipt_sha256'],owner_profile=file_reference(profile,limit=16384),context=dict(original_references=originals,source_package=file_reference(package,limit=16384),producer=dict(stage=str(tmp_path/'unexpanded-native-stage'),deployment_sha256='b'*64),native_environment=dict(scope='synthetic-unqualified'),native_binary_files={})))
    raw=canonical(component);path=write(forecasts/(sha256(raw).hexdigest()+'.component-energy-v2.json'),raw)
    state=state_at('2026-11-02T07:00:00+00:00',24);b=state['forecast'];p=b['products'][0]
    p=seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},'parent_ids':[component['receipt_sha256'],*[v['receipt_sha256'] for v in docs.values()]]})
    state['forecast']=seal_bundle({**{k:v for k,v in b.items() if k not in ('schema','bundle_id')},'products':[p]});state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    store=tmp_path/'shared';publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None)
    return dict(owner=owner,path=path,component=component,docs=docs,store=store,profile=profile,model=model,configs=configs)


def test_real_file_reference_protocol_resolves_four_parent_ids_and_protects_model_inputs(originals):
    o=originals;catalog=capture(o['store']);r=resolve_forecast_parents(catalog,owner_store=o['owner'])
    assert len(r['resolved'])==4 and r['unresolved']==[]
    paths={v['path'] for v in r['objects']}
    assert str(o['model']) in paths and all(str(p) in paths for p in o['configs'].values())
    assert len(r['source_frontier'])==2
    assert not r['execution_authorized'] and not r['domain_original_replay_qualified'] and not r['global_consumer_roots_qualified']
    assert all(v['retain_until'] is None for v in r['objects'])


@pytest.mark.parametrize('damage',['parent_bytes','missing_parent','profile_bytes','model_bytes','config_bytes','config_mode','wrong_filename','owner_change'])
def test_missing_changed_or_unqualified_original_is_not_repaired(originals,damage):
    o=originals;catalog=capture(o['store'])
    if damage in ('parent_bytes','missing_parent'):
        p=Path(o['component']['inputs']['context']['original_references']['plan']['path'])
        if damage=='missing_parent':p.unlink()
        else:write(p,p.read_bytes()+b' ')
    elif damage=='profile_bytes':write(o['profile'],o['profile'].read_bytes()+b' ')
    elif damage=='model_bytes':write(o['model'],o['model'].read_bytes()+b' ')
    elif damage=='config_bytes':write(o['configs']['system'],b'{}',0o644)
    elif damage=='config_mode':o['configs']['system'].chmod(0o666)
    elif damage=='wrong_filename':o['path'].rename(o['path'].with_name('f'*64+'.component-energy-v2.json'))
    else:
        checks=[]
        def guard():
            checks.append(1)
            if len(checks)==15:write(o['owner']/'forecasts'/'new.json',b'{}')
        with pytest.raises(ValueError,match='changed'):resolve_forecast_parents(catalog,owner_store=o['owner'],guard=guard)
        return
    with pytest.raises((ValueError,FileNotFoundError)):resolve_forecast_parents(catalog,owner_store=o['owner'])


def test_encoded_extension_follows_original_backbone_and_calendar_packet(originals):
    o=originals;calendar=write(o['owner']/'calendar.json',dict(schema='synthetic-original-calendar/v1'))
    body=dict(schema='earthship-selected-future-pv-backbone/v1',profile=file_reference(o['profile'],limit=16384));body['backbone_id']=identity(body)
    backbone=write(o['owner']/'backbone.json',encode(body))
    extension=receipt('earthship-selected-extended-pv-receipt/v2',inputs=dict(component=file_reference(o['path'],limit=16384),backbone=file_reference(backbone,limit=16384),calendar_source=dict(packets=[dict(path=str(calendar),original_file_sha256=sha256(calendar.read_bytes()).hexdigest())])))
    raw=encode(extension);path=write(o['owner']/'forecasts'/(sha256(raw).hexdigest()+'.extended-pv-v2.json'),raw)
    reader=CustodyReader(lambda:None);row=reader.read(path);reader.verify()
    assert row['binding']['receipt_sha256']==extension['receipt_sha256']
    assert str(backbone) in reader.rows and str(calendar) in reader.rows
    assert len(row['dependencies'])==3


def test_conflicting_pins_for_one_path_are_refused(originals):
    o=originals;r=CustodyReader(lambda:None);r.read(o['profile'])
    with pytest.raises(ValueError):r.read(o['profile'],pin='f'*64)


def test_pending_component_issue_resolves_only_from_explicit_original_native_stage(originals,tmp_path):
    o=originals
    # Move the original native documents together, preserving their original
    # hash-based names and the derived native parent protocol.
    stage=tmp_path/'retained-stage';stage.mkdir(mode=0o700);evidence=stage/'evidence';evidence.mkdir(mode=0o700)
    native_refs=o['component']['inputs']['context']['original_references']
    for ref in native_refs.values():
        p=Path(ref['path']);write(evidence/p.name,p.read_bytes())
    manifest=write(stage/'deployment.json',dict(schema='synthetic-deployment/v1',retained=True));selection=dict(stage=str(stage),deployment_sha256=sha256(manifest.read_bytes()).hexdigest())
    o['path'].unlink()
    # A historical shared issue can have only native parents while component
    # PV/storage is pending; it must not be rebound to a later component.
    from household.codec import loads
    state=loads((o['store']/'current.json').read_bytes());bundle=state['forecast'];p=bundle['products'][0]
    p=seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},'parent_ids':[pin for pin in p['parent_ids'] if pin!=o['component']['receipt_sha256']]})
    state['forecast']=seal_bundle({**{k:v for k,v in bundle.items() if k not in ('schema','bundle_id')},'products':[p]});state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    native_store=tmp_path/'native-shared';publish_household_state(state,store=native_store,expected_current_id=None,guard=lambda:None);catalog=capture(native_store)
    before=resolve_forecast_parents(catalog,owner_store=o['owner']);assert len(before['unresolved'])==3
    r=resolve_forecast_parents(catalog,owner_store=o['owner'],native_selections=[selection])
    assert r['unresolved']==[] and len(r['resolved'])==3 and r['native_discovery'][0]['matched']
    assert all(any(p['path'].startswith(str(evidence)) for p in r['objects'] if p['id'] in ids) for ids in r['resolved'].values())
    bad=dict(selection,deployment_sha256='f'*64)
    with pytest.raises(ValueError,match='manifest pin'):resolve_forecast_parents(catalog,owner_store=o['owner'],native_selections=[bad])
    before=canonical(r);selection['deployment_sha256']='c'*64
    assert canonical(r)==before
