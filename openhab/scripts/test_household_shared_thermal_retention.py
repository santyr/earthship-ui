from datetime import timedelta
import pytest
from test_household_shared_thermal_schedule import setup,case,source_context,originals
from household.shared_thermal_schedule import run,SUFFIX
from household.shared_thermal_retention import capture,revalidate
from household.state_archive_catalog import capture as catalog_capture,protected_plan
from household.state_fields import clock
from household.codec import loads,canonical
from household_native_training import save


def prepared(case,tmp_path,monkeypatch,originals,*,scored=False):
    state,data,owner,calls,reserved,args=setup(case,tmp_path,monkeypatch,originals)
    now=data['assessed_at'] if scored else clock(state['published_at'])+timedelta(seconds=1)
    run(**dict(args,clock_now=lambda:now))
    lock=owner/'native.lock';lock.write_bytes(b'');lock.chmod(0o600)
    config=owner/'native.json';save(config,dict(schema='earthship-weathernext-thermal-live-config/v2',evidence_directory=str(owner),shared_lock=str(lock)))
    return state,data,owner,args,config,now


def test_pending_forecast_roots_and_revalidation_without_writes(case,tmp_path,monkeypatch,originals):
    state,data,owner,args,config,now=prepared(case,tmp_path,monkeypatch,originals)
    catalog=catalog_capture(case[1].store)
    before={p:p.read_bytes() for root in (owner,case[1].store) for p in root.rglob('*') if p.is_file()}
    proof=capture(config,catalog=catalog,now=now.isoformat())
    assert proof['indexed_origins']==1 and proof['retained_score_revisions']==0
    assert len(proof['roots']['pending_outcome'])==2 and not proof['external_query_files']
    plan=protected_plan(catalog,now=now.isoformat(),shared_thermal_config=config)
    assert plan['shared_thermal_consumer_proof_id']==proof['proof_id']
    assert set(proof['roots']['pending_outcome'])<=set(plan['retained'])
    assert not plan['execution_authorized'] and not plan['external_consumer_inventory_qualified']
    assert all(p.read_bytes()==raw for p,raw in before.items())
    path=owner/'shared-thermal-outcomes/index.json';path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='changed'):revalidate(proof,catalog=catalog)


def test_unindexed_old_score_protects_forecast_and_native_queries(case,tmp_path,monkeypatch,originals):
    state,data,owner,args,config,now=prepared(case,tmp_path,monkeypatch,originals,scored=True)
    from household.state_outcome_checkpoint import encode_checkpoint
    from household.state_outcome_store import read_archived_owner_score, read_owner_reference
    from test_household_state_outcome_checkpoint import write_blobs

    folder=owner/'shared-thermal-outcomes'
    path=folder/'index.json';index=loads(path.read_bytes())
    row=next(iter(index['origins'].values()))
    horizon=next(int(h) for h,job in row['horizons'].items() if job['score_file_sha256'] is not None)
    report=read_owner_reference(case[1].store,folder,'shared_thermal',row,horizon_hours=horizon,guard=lambda:None)
    checkpoint,pages=encode_checkpoint([report],captured_at=now.isoformat())
    write_blobs(case[1].store,checkpoint,pages)
    index['origins']={};save(path,index)
    score=read_archived_owner_score(case[1].store,folder,report,guard=lambda:None)
    assert score['inputs']['horizon_hours']==horizon
    catalog=catalog_capture(case[1].store)
    proof=capture(config,catalog=catalog,now=(now+timedelta(days=8)).isoformat())
    assert proof['indexed_origins']==0 and proof['retained_score_revisions']==1
    assert len(proof['roots']['score'])==2 and proof['roots']['pending_outcome']==[]
    assert set(proof['external_query_files'])==set(data['source_paths'])
    assert proof['consumer_inventory_complete'] and not proof['global_consumer_roots_qualified']
    assert not proof['numerical_replay_performed'] and not proof['external_query_collection_authorized']
    plan=protected_plan(catalog,now=(now+timedelta(days=8)).isoformat(),shared_thermal_config=config)
    assert 'outcome_reference_custody_id' in plan
    assert set(proof['roots']['score'])<=set(plan['retained'])
    from pathlib import Path
    query=Path(data['source_paths'][0]);query.write_bytes(query.read_bytes()+b'changed')
    with pytest.raises(ValueError,match='query original changed'):revalidate(proof,catalog=catalog)


@pytest.mark.parametrize('damage',['score','query','origin','lock'])
def test_missing_or_changed_original_dependencies_refuse_inventory(case,tmp_path,monkeypatch,originals,damage):
    state,data,owner,args,config,now=prepared(case,tmp_path,monkeypatch,originals,scored=True)
    catalog=catalog_capture(case[1].store)
    if damage=='score':next((owner/'shared-thermal-outcomes').glob('*'+SUFFIX)).unlink()
    elif damage=='query':
        from pathlib import Path
        p=Path(data['source_paths'][0]);p.write_bytes(p.read_bytes()+b'changed')
    elif damage=='origin':
        path=owner/'shared-thermal-outcomes/index.json';index=loads(path.read_bytes())
        next(iter(index['origins'].values()))['origin_id']='f'*64;save(path,index)
    else:(owner/'native.lock').unlink()
    with pytest.raises((ValueError,FileNotFoundError,OSError)):capture(config,catalog=catalog,now=now.isoformat())
    if damage=='lock':assert not (owner/'native.lock').exists()


def test_audit_cli_exports_proof_and_refuses_owner_report_location(case,tmp_path,monkeypatch,originals,capsys):
    from household_state_audit import main
    state,data,owner,args,config,now=prepared(case,tmp_path,monkeypatch,originals)
    report=tmp_path/'audit'
    base=['--retention-store',str(case[1].store),'--shared-thermal-config',str(config)]
    assert main(base+['--retention-report-dir',str(report)])==0
    summary=loads(capsys.readouterr().out)
    assert summary['schema']=='earthship-state-retention-audit/v3'
    assert summary['shared_thermal_indexed_origins']==1 and summary['production_changed'] is False
    assert {p.name for p in report.iterdir()}=={'CATALOG.json','PLAN.json','SHARED_THERMAL_ROOTS.json'}
    with pytest.raises(ValueError,match='isolated'):main(base+['--retention-report-dir',str(owner/'report')])
    assert not (owner/'report').exists()
    with pytest.raises(SystemExit):main(['--shared-thermal-config',str(config)])
