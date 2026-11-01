"""Indexed score custody uses genuine sealed fixture scores, without reacquisition."""
from pathlib import Path
from hashlib import sha256
import gzip
import pytest
from household.codec import canonical,identity,loads
from household.state_archive_scores import resolve_indexed_scores,SCORE_SUFFIX,SAMPLE_SUFFIX
from test_household_calibrated_outcomes import context,originals
from household_calibrated_outcomes import summarize_score
from household.control_contracts import instant


def write(path,raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True);path.write_bytes(raw if isinstance(raw,bytes) else canonical(raw));path.chmod(0o600);return path


@pytest.fixture
def indexed(tmp_path,monkeypatch,originals):
    seal,args=context(tmp_path,monkeypatch,originals);score=seal(**args)
    owner=tmp_path/'owner';owner.mkdir(mode=0o700);stage=tmp_path/'native';stage.mkdir(mode=0o700);evidence=stage/'evidence'
    for role,suffix in [('energy','.household-energy-forecast-v1.json'),('plan','.household-model-plan-v6.json'),('profiled','.household-profiled-energy-v1.json')]:write(evidence/(identity(args[role])+suffix),args[role])
    forecast=args['forecast'];pin=identity(forecast);f=write(owner/'forecasts'/(pin+'.calibrated-energy-v1.json'),forecast)
    raw=gzip.compress(canonical(score),mtime=0);score_pin=sha256(raw).hexdigest();s=write(owner/'outcomes'/(score_pin+SCORE_SUFFIX),raw)
    sample=summarize_score(score,verified_at=instant(score['inputs']['assessed_at']),score_file_sha256=score_pin);sample_pin=identity(sample);sample_path=write(owner/'outcomes'/(sample_pin+SAMPLE_SUFFIX),sample)
    origin=score['inputs']['origin'];ref=dict(forecast_path=str(f),stage=str(stage),issued_at=origin['issued_at'],cohort_id=origin['cohort_id'],calibration_model_sha256=origin['calibration_model_sha256'],calibration_policy_sha256=origin['cohort'].get('calibration_policy_sha256'),procedure_sha256=origin['cohort'].get('procedure_sha256'),score_file_sha256=score_pin,sample_sha256=sample_pin,retry_after=score['inputs']['assessed_at'])
    index=write(tmp_path/'retained-index.json',dict(schema='earthship-calibrated-outcome-index/v1',origins={pin:ref}))
    return dict(owner=owner,index=index,pin=pin,score=s,sample=sample_path,forecast=f)


def resolve(v,**kwargs):return resolve_indexed_scores(owner_store=v['owner'],index_path=v['index'],index_sha256=sha256(v['index'].read_bytes()).hexdigest(),origin_ids=[v['pin']],**kwargs)


def test_original_pending_score_preserves_complete_physical_parents(indexed):
    v=indexed;r=resolve(v)
    assert r['snapshot_claims_complete'] and len(r['roots']['pending_outcome'])==1
    paths={row['path'] for row in r['objects']}
    assert str(v['score']) in paths and str(v['sample']) in paths and str(v['forecast']) in paths
    assert any(p.endswith('.household-model-plan-v6.json') for p in paths)
    nodes={row['id']:row for row in [*r['objects'],*r['groups']]};forecast=next(row for row in r['objects'] if row['path']==str(v['forecast']))
    assert any(nodes[dep]['path'].endswith('.household-energy-forecast-v1.json') for dep in forecast['dependencies'])
    assert r['resolved'][v['pin']]['by_horizon']['1']['soc']=='scored'
    assert all(row['retain_until'] is None for row in [*r['objects'],*r['groups']])
    assert not r['execution_authorized'] and not r['global_consumer_roots_qualified'] and not r['numerical_original_replay_qualified']


@pytest.mark.parametrize('damage',['score','sample','forecast','missing','cohort','unpaired','retry'])
def test_changed_originals_and_cross_issue_index_bindings_are_refused(indexed,damage):
    v=indexed
    if damage in ('score','sample','forecast'):write(v[damage],v[damage].read_bytes()+b'changed')
    elif damage=='missing':v['score'].unlink()
    else:
        index=loads(v['index'].read_bytes());ref=index['origins'][v['pin']]
        if damage=='cohort':ref['cohort_id']='f'*64
        elif damage=='unpaired':ref['sample_sha256']=None
        else:ref['retry_after']='2020-01-01T00:00:00+00:00'
        write(v['index'],index)
    with pytest.raises((ValueError,FileNotFoundError)):resolve(v)


def test_pending_origin_without_any_score_and_unknown_origin(indexed):
    v=indexed;index=loads(v['index'].read_bytes());ref=index['origins'][v['pin']];ref.update(score_file_sha256=None,sample_sha256=None);write(v['index'],index)
    r=resolve(v);assert not r['resolved'][v['pin']]['score_present']
    with pytest.raises(ValueError):resolve_indexed_scores(owner_store=v['owner'],index_path=v['index'],index_sha256=sha256(v['index'].read_bytes()).hexdigest(),origin_ids=['f'*64])
