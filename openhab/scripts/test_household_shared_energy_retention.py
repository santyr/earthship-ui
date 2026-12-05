from datetime import timedelta
import json
import pytest
from test_household_forecast_preparation import energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake
from test_household_shared_energy_schedule import setup
from household.shared_energy_schedule import run
from household.shared_energy_retention import capture,revalidate
from household.state_archive_catalog import capture as catalog_capture,protected_plan
from household.state_fields import clock
from household_native_training import save


def test_pending_index_resolves_to_actual_custody_nodes_without_writes(energy_case,monkeypatch,tmp_path):
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    now=clock(source['publication_confirmed_at']);run(**dict(args,clock_now=lambda:now))
    catalog=catalog_capture(energy_case.c.store)
    before={p:p.read_bytes() for root in (owner,energy_case.c.store) for p in root.rglob('*') if p.is_file()}
    proof=capture(owner,catalog=catalog,now=now.isoformat())
    assert proof['indexed_origins']==1 and proof['retained_score_revisions']==0
    assert len(proof['roots']['pending_outcome'])==2 and proof['roots']['score']==[]
    assert proof['referenced_state_ids']==[state['state_id']]
    plan=protected_plan(catalog,now=now.isoformat(),shared_score_owner=owner)
    assert plan['shared_score_consumer_proof_id']==proof['proof_id']
    assert set(proof['roots']['pending_outcome'])<=set(plan['retained'])
    assert not plan['execution_authorized'] and not plan['external_consumer_inventory_qualified']
    assert all(p.read_bytes()==raw for p,raw in before.items())


def test_old_unindexed_score_revision_keeps_its_original_archive(energy_case,monkeypatch,tmp_path):
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    from household.state_outcome_checkpoint import encode_checkpoint, read_archived_owner_score, read_owner_reference
    from test_household_state_outcome_checkpoint import write_blobs

    run(**args);index_path=store/'shared-index.json';index=json.loads(index_path.read_bytes())
    row=next(iter(index['origins'].values()))
    report=read_owner_reference(energy_case.c.store,store,'shared_energy',row,guard=lambda:None)
    checkpoint,pages=encode_checkpoint([report],captured_at=obs['assessed_at'].isoformat())
    write_blobs(energy_case.c.store,checkpoint,pages)
    index['origins']={};save(index_path,index)
    score=read_archived_owner_score(energy_case.c.store,store,report,guard=lambda:None)
    assert score['inputs']['forecast_origin']['origin_id']==report['origin_id']
    catalog=catalog_capture(energy_case.c.store);now=obs['assessed_at']+timedelta(days=8)
    proof=capture(owner,catalog=catalog,now=now.isoformat())
    assert proof['indexed_origins']==0 and proof['retained_score_revisions']==1
    assert len(proof['roots']['score'])==2 and proof['roots']['pending_outcome']==[]
    assert proof['referenced_state_ids']==[state['state_id']]
    assert proof['consumer_inventory_complete'] and not proof['global_consumer_roots_qualified']
    with pytest.raises(ValueError,match='require their original score owner'):
        protected_plan(catalog,now=now.isoformat())
    plan=protected_plan(catalog,now=now.isoformat(),shared_score_owner=owner)
    assert 'outcome_reference_custody_id' in plan
    assert set(proof['roots']['score'])<=set(plan['retained'])
    from household.state_archive_exclusion import archive_owner_exclusion
    with archive_owner_exclusion(energy_case.c.store,owner_locks=[store/'worker.lock']) as exclusion:
        locked=protected_plan(catalog,now=now.isoformat(),shared_score_owner=owner,owner_exclusion=exclusion)
    assert locked['outcome_reference_custody_id']==plan['outcome_reference_custody_id']
    # A real score digest cannot authorize a different snapshot binding.
    forged,pages=encode_checkpoint([dict(report,snapshot_id='f'*64)],captured_at=obs['assessed_at'].isoformat())
    write_blobs(energy_case.c.store,forged,pages)
    with pytest.raises(ValueError,match='lacks exact original score custody'):
        protected_plan(catalog_capture(energy_case.c.store),now=now.isoformat(),shared_score_owner=owner)


@pytest.mark.parametrize('damage',['missing_score','changed_score','missing_confirmation','index_binding'])
def test_missing_or_changed_originals_refuse_consumer_inventory(energy_case,monkeypatch,tmp_path,damage):
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    run(**args);catalog=catalog_capture(energy_case.c.store)
    score=next(store.glob('*.shared-energy-outcome-v1.json.gz'))
    if damage=='missing_score':score.unlink()
    elif damage=='changed_score':score.write_bytes(score.read_bytes()+b'changed')
    elif damage=='missing_confirmation':(energy_case.c.store/'state-emissions'/(state['state_id']+'.json')).unlink()
    else:
        path=store/'shared-index.json';index=json.loads(path.read_bytes())
        next(iter(index['origins'].values()))['origin_id']='f'*64;save(path,index)
    with pytest.raises((ValueError,FileNotFoundError)):capture(owner,catalog=catalog,now=obs['assessed_at'].isoformat())


@pytest.mark.parametrize('change',['new_file','index_rewrite','owner_mode'])
def test_consumer_proof_cannot_survive_a_concurrent_change(energy_case,monkeypatch,tmp_path,change):
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    run(**dict(args,clock_now=lambda:clock(source['publication_confirmed_at'])))
    catalog=catalog_capture(energy_case.c.store);proof=capture(owner,catalog=catalog,now=obs['assessed_at'].isoformat())
    if change=='new_file':save(store/'later.json',{})
    elif change=='owner_mode':owner.chmod(0o750)
    else:
        path=store/'shared-index.json';raw=path.read_bytes();path.write_bytes(raw+b' ')
    with pytest.raises(ValueError):revalidate(proof,catalog=catalog)


def test_existing_audit_cli_exports_shared_consumer_proof_without_live_writes(energy_case,monkeypatch,tmp_path,capsys):
    from household_state_audit import main
    state,source,obs,owner,store,calls,reserved,args=setup(energy_case,monkeypatch,tmp_path)
    run(**dict(args,clock_now=lambda:clock(source['publication_confirmed_at'])))
    before={p:p.read_bytes() for root in (owner,energy_case.c.store) for p in root.rglob('*') if p.is_file()}
    report=tmp_path/'audit-report'
    assert main(['--retention-store',str(energy_case.c.store),'--shared-score-owner',str(owner),'--retention-report-dir',str(report)])==0
    summary=json.loads(capsys.readouterr().out)
    assert summary['schema']=='earthship-state-retention-audit/v2'
    assert summary['shared_score_indexed_origins']==1 and not summary['global_consumer_inventory_qualified']
    assert {p.name for p in report.iterdir()}=={'CATALOG.json','PLAN.json','SHARED_SCORE_ROOTS.json'}
    assert json.loads((report/'PLAN.json').read_bytes())['shared_score_consumer_proof_id']==summary['shared_score_proof_id']
    assert all(p.read_bytes()==raw for p,raw in before.items())
    with pytest.raises(ValueError,match='isolated'):
        main(['--retention-store',str(energy_case.c.store),'--shared-score-owner',str(owner),'--retention-report-dir',str(owner/'audit-report')])
    assert not (owner/'audit-report').exists()


def test_shared_owner_audit_requires_explicit_retention_mode(monkeypatch):
    from household_state_audit import main
    with pytest.raises(SystemExit) as error:main(['--shared-score-owner','/tmp/no-owner'])
    assert error.value.code==2
