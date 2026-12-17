"""Historical revisions remain separate roots without inference or deletion."""
from pathlib import Path
from hashlib import sha256
from datetime import timedelta
import pytest
from household.codec import canonical,loads,identity
from household.control_contracts import instant
from household_calibrated_outcomes import summarize_score
from household.state_archive_score_history import capture_score_history,resolve_retained_samples
from household.state_archive_scores import SAMPLE_SUFFIX
from test_household_state_archive_scores import indexed,originals,write


def selections(v):
    index=loads(v['index'].read_bytes());stage=Path(index['origins'][v['pin']]['stage'])
    manifest=write(stage/'deployment.json',dict(schema='synthetic-retained-deployment/v1',stage=str(stage)))
    return [dict(stage=str(stage),deployment_sha256=sha256(manifest.read_bytes()).hexdigest())]


def test_retained_score_without_current_index_keeps_every_original_parent(indexed):
    v=indexed;refs=selections(v);catalog=capture_score_history(v['owner']);v['index'].unlink()
    r=resolve_retained_samples(catalog,sample_ids=list(catalog['samples']),native_selections=refs)
    assert len(r['roots']['score'])==1 and r['snapshot_samples_complete']
    nodes={row['id']:row for row in [*r['objects'],*r['groups']]}
    assert all(dep in nodes for row in nodes.values() for dep in row['dependencies'])
    assert any(row['path'].endswith('.household-model-plan-v6.json') for row in r['objects'])
    assert all(row['retain_until'] is None for row in nodes.values())
    assert not r['execution_authorized'] and not r['global_consumer_roots_qualified'] and not r['current_inventory_revalidated']
    assert not next(iter(r['resolved'].values()))['legacy_parent_path_qualified']
    assert any(v['kind']=='retained_native_copy' and not v['original_producer_path_qualified'] for v in r['source_frontier'])


def test_repeated_samples_keep_separate_roots_and_do_not_require_newer_membership(indexed):
    v=indexed;refs=selections(v);sample=loads(v['sample'].read_bytes());catalog=capture_score_history(v['owner'])
    import gzip
    score=loads(gzip.decompress(v['score'].read_bytes()));later=summarize_score(score,verified_at=instant(sample['verified_at'])+timedelta(seconds=1),score_file_sha256=sample['score_file_sha256'])
    write(v['sample'].parent/(identity(later)+SAMPLE_SUFFIX),later)
    prior=resolve_retained_samples(catalog,sample_ids=list(catalog['samples']),native_selections=refs)
    assert not prior['current_inventory_revalidated'] and len(prior['roots']['score'])==1
    current=capture_score_history(v['owner']);r=resolve_retained_samples(current,sample_ids=list(current['samples']),native_selections=refs)
    assert len(r['roots']['score'])==2 and len({v['score_id'] for v in r['resolved'].values()})==1


@pytest.mark.parametrize('damage',['score','sample','manifest','native_parent','unknown_native_stage'])
def test_changed_historical_originals_are_not_substituted(indexed,damage):
    v=indexed;refs=selections(v);catalog=capture_score_history(v['owner'])
    if damage in ('score','sample'):write(v[damage],v[damage].read_bytes()+b'changed')
    elif damage=='manifest':write(Path(refs[0]['stage'])/'deployment.json',dict(changed=True))
    elif damage=='native_parent':next((Path(refs[0]['stage'])/'evidence').glob('*.household-model-plan-v6.json')).unlink()
    else:refs=[]
    with pytest.raises((ValueError,FileNotFoundError)):resolve_retained_samples(catalog,sample_ids=list(catalog['samples']),native_selections=refs)


def test_unclassified_evidence_is_preserved_and_catalog_drift_refused(indexed):
    v=indexed;write(v['owner']/'outcomes'/'.model-request-interrupted.json',b'partial original bytes')
    catalog=capture_score_history(v['owner']);assert len(catalog['unclassified_evidence'])==1
    assert catalog['unclassified_evidence'][0]['retain_until'] is None
    catalog['samples'].clear()
    with pytest.raises(ValueError,match='catalog identity'):resolve_retained_samples(catalog,sample_ids=['f'*64])


def test_component_reference_protocol_needs_no_legacy_stage_search(indexed):
    # Synthetic receipt rebinding exercises custody only, not valid inference.
    import gzip
    from component_household_receipt import file_reference
    v=indexed;forecast=loads(v['forecast'].read_bytes());score=loads(gzip.decompress(v['score'].read_bytes()))
    stage=Path(loads(v['index'].read_bytes())['origins'][v['pin']]['stage']);evidence=stage/'evidence'
    refs={role:file_reference(next(evidence.glob('*'+suffix)),limit=16*1024**2) for role,suffix in [('energy','.household-energy-forecast-v1.json'),('plan','.household-model-plan-v6.json'),('profiled','.household-profiled-energy-v1.json')]}
    forecast['schema']='earthship-household-calibrated-energy-receipt/v2'
    forecast['inputs']=dict(context=dict(original_references=refs,producer=dict(stage=str(stage),deployment_sha256='a'*64),native_environment=dict(synthetic=True),native_binary_files={}),outcome_cohort_id=score['inputs']['origin']['cohort_id'])
    forecast['receipt_sha256']=identity({k:x for k,x in forecast.items() if k!='receipt_sha256'});forecast_pin=identity(forecast)
    write(v['owner']/'forecasts'/(forecast_pin+'.component-energy-v2.json'),forecast)
    score['inputs'].update(forecast_document_sha256=forecast_pin,forecast_receipt_sha256=forecast['receipt_sha256']);score['receipt_sha256']=identity({k:x for k,x in score.items() if k!='receipt_sha256'})
    compressed=gzip.compress(canonical(score),mtime=0);score_pin=sha256(compressed).hexdigest();write(v['score'].parent/(score_pin+'.calibrated-score-v1.json.gz'),compressed)
    sample=summarize_score(score,verified_at=instant(score['inputs']['assessed_at']),score_file_sha256=score_pin);sample_pin=identity(sample);write(v['sample'].parent/(sample_pin+SAMPLE_SUFFIX),sample)
    catalog=capture_score_history(v['owner']);r=resolve_retained_samples(catalog,sample_ids=[sample_pin])
    assert not r['snapshot_samples_complete'] and r['resolved'][sample_pin]['legacy_native_copy'] is None
    assert all(str(ref['path']) in {row['path'] for row in r['objects']} for ref in refs.values())
