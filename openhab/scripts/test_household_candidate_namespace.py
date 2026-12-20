from pathlib import Path
import pytest
from household.state_archive_schedule import bind_candidate_namespace
from test_household_multiday_schedule import scheduled


def test_unsampled_candidate_remains_a_pending_root(scheduled):
    args,data,calls=scheduled
    assert not (args['owner_store']/'outcomes/multiday-index.json').exists()
    proof=bind_candidate_namespace(owner_store=args['owner_store'])
    assert len(proof['marker_names'])==1 and len(proof['objects'])==3 and calls==[]
    assert proof['candidate_marker_namespace_inventory_complete']
    assert not proof['owner_namespace_inventory_complete'] and not proof['lifecycle_qualified']


def test_empty_namespace_is_honest_and_bounded(tmp_path):
    owner=tmp_path/'owner';owner.mkdir(mode=0o700);(owner/'forecasts').mkdir(mode=0o700)
    proof=bind_candidate_namespace(owner_store=owner)
    assert proof['objects']==[] and proof['roots']['pending_outcome']==[]


def test_unknown_marker_version_is_not_silently_omitted(scheduled):
    args,data,calls=scheduled
    p=args['owner_store']/'forecasts'/('a'*64+'.multiday-retention-v3.json');p.write_text('{}');p.chmod(0o600)
    with pytest.raises(ValueError,match='unrecognized candidate marker'):bind_candidate_namespace(owner_store=args['owner_store'])


def test_publication_during_traversal_invalidates_census(scheduled,monkeypatch):
    import household.state_archive_schedule as roots
    args,data,calls=scheduled;original=roots.bind_multiday_candidates
    def publish(**kw):
        proof=original(**kw)
        p=args['owner_store']/'forecasts'/('b'*64+'.multiday-retention-v2.json');p.write_text('{}');p.chmod(0o600)
        return proof
    monkeypatch.setattr(roots,'bind_multiday_candidates',publish)
    with pytest.raises(ValueError,match='namespace changed'):bind_candidate_namespace(owner_store=args['owner_store'])


def test_missing_retained_source_refuses_inventory(scheduled):
    import json
    args,data,calls=scheduled
    marker=next((args['owner_store']/'forecasts').glob('*.multiday-retention-v2.json'))
    Path(json.loads(marker.read_text())['runtime_source_path']).unlink()
    with pytest.raises(FileNotFoundError):bind_candidate_namespace(owner_store=args['owner_store'])


def test_namespace_protects_unsampled_originals_and_rejects_detached_proof(scheduled):
    from household.state_archive_schedule import protected_candidate_namespace_plan
    from household.codec import canonical,loads,identity
    args,data,calls=scheduled;proof=bind_candidate_namespace(owner_store=args['owner_store'])
    plan=protected_candidate_namespace_plan(proof,now=data['assessed_at'].isoformat())
    assert len(plan['retained'])==3 and plan['collection_candidates']==[]
    detached=loads(canonical(proof));detached['roots']['pending_outcome']=[];detached['binding_id']=identity({k:v for k,v in detached.items() if k!='binding_id'})
    with pytest.raises(ValueError,match='proof differs'):protected_candidate_namespace_plan(detached,now=data['assessed_at'].isoformat())


def test_namespace_entry_budget_is_enforced(scheduled,monkeypatch):
    import household.state_archive_schedule as roots
    args,data,calls=scheduled
    monkeypatch.setattr(roots,'reader_entry_limit',lambda name:1 if name=='forecasts' else pytest.fail(name))
    with pytest.raises(ValueError,match='entry budget'):bind_candidate_namespace(owner_store=args['owner_store'])


def test_namespace_graph_budget_is_independent(scheduled,monkeypatch):
    import household.state_archive_schedule as roots
    args,data,calls=scheduled;monkeypatch.setattr(roots,'MAX_OBJECTS',1)
    with pytest.raises(ValueError,match='graph budget'):bind_candidate_namespace(owner_store=args['owner_store'])


def test_namespace_protects_packed_unsampled_receipt_and_refuses_missing_marker(scheduled,tmp_path):
    from hashlib import sha256
    from household.calibrated_multiday_pack import write_receipt_pack
    from household.calibrated_receipt_selection import write_receipt_selection
    from household.codec import loads
    from household.state_archive_schedule import protected_candidate_namespace_plan

    args,data,calls=scheduled
    owner=args['owner_store']
    original=bind_candidate_namespace(owner_store=owner)
    marker=owner/'forecasts'/original['marker_names'][0]
    receipt=Path(loads(marker.read_bytes())['receipt_path'])
    packed=tmp_path/'pack'
    result=write_receipt_pack(owner_store=owner,directory=packed,markers=[
        dict(path=str(marker),bytes_sha256=sha256(marker.read_bytes()).hexdigest())])
    selected=tmp_path/'selection'
    info=write_receipt_selection(owner_store=owner,path=selected,packs=[
        dict(directory=str(packed),manifest_sha256=result['manifest_sha256'])])
    receipt.rename(tmp_path/'saved')
    options=dict(owner_store=owner,receipt_selection=dict(path=str(selected),sha256=info['manifest_sha256']))
    proof=bind_candidate_namespace(**options)
    from household.candidate_inventory import inspect_candidate_inventory
    report=inspect_candidate_inventory(**options,now=data['assessed_at'].isoformat())
    assert report['packed']==1 and report['loose']==0 and report['retained']==len(proof['objects'])
    assert proof['resolved']==original['resolved']
    assert proof['receipt_selection_id']==info['selection_id']
    plan=protected_candidate_namespace_plan(proof,now=data['assessed_at'].isoformat())
    assert len(plan['retained'])==len(proof['objects'])
    assert not plan['collection_candidates'] and not plan['execution_authorized']
    assert not calls
    marker.rename(tmp_path/'moved')
    with pytest.raises(ValueError,match='packed marker missing'):
        bind_candidate_namespace(**options)


def test_inventory_tracks_arrivals_without_claiming_live_coverage(scheduled,monkeypatch):
    from household import candidate_inventory as inventory
    args,data,calls=scheduled
    owner=args['owner_store']
    original=inventory._candidate_batches

    def adding(*args):
        yield from original(*args)
        marker=owner/'forecasts'/('b'*64+'.multiday-retention-v2.json')
        marker.write_bytes(b'{}')

    monkeypatch.setattr(inventory,'_candidate_batches',adding)
    report=inventory.inspect_candidate_inventory(owner_store=owner,now=data['assessed_at'].isoformat())
    assert report['markers']==report['loose']==report['later_markers']==1
    assert report['physical_files']==report['retained']==3
    assert not report['namespace_unchanged'] and not report['execution_authorized']
    assert not report['collection_candidates'] and not calls


def test_inventory_rejects_changed_dependency(scheduled,monkeypatch):
    from household import candidate_inventory as inventory
    args,data,_=scheduled
    original=inventory._candidate_batches

    def changing(*args):
        for proof in original(*args):
            yield proof
            source,=(row for row in proof['objects'] if 'original_multiday_numerical_sources' in row['roles'])
            Path(source['path']).write_bytes(b'{}')

    monkeypatch.setattr(inventory,'_candidate_batches',changing)
    with pytest.raises(ValueError,match='dependency changed'):
        inventory.inspect_candidate_inventory(owner_store=args['owner_store'],now=data['assessed_at'].isoformat())


def test_inventory_cli_is_separate_and_requires_both_selection_fields(tmp_path,capsys):
    from household_state_audit import main
    from household.codec import loads
    (tmp_path/'forecasts').mkdir(mode=0o700)
    options=['--candidate-inventory-store',str(tmp_path)]
    for conflict in (['--confirmed-health',str(tmp_path)], ['--candidate-schedule-receipt-selection','unused']):
        with pytest.raises(SystemExit):
            main(options+conflict)
    assert main(options)==0
    result=loads(capsys.readouterr().out)
    assert result['markers']==result['retained']==result['later_markers']==0


def test_inventory_partitions_share_one_numerical_package(scheduled,monkeypatch):
    from datetime import timedelta
    from household import candidate_inventory as inventory
    from household.multiday_receipt import prepare,retain
    from household.state_fields import clock
    import test_household_multiday_outcomes as outcomes
    import test_household_state_horizons as forecasts

    args,_,calls=scheduled
    owner=args['owner_store']
    origin=forecasts.ORIGIN+timedelta(hours=1)
    monkeypatch.setattr(forecasts,'ORIGIN',origin)
    monkeypatch.setattr(outcomes,'ORIGIN',origin)
    data=outcomes.setup(hours=6)
    issued=clock(data['state']['published_at'])
    receipt=prepare(state=data['state'],load_source=data['load_source'],clock=lambda:issued)
    retain(receipt,store=owner,clock=lambda:issued+timedelta(seconds=1),reserve=lambda _:None)
    flat=bind_candidate_namespace(owner_store=owner)
    original=inventory._candidate_batches

    def separate(owner,names,selection,guard):
        for name in names:
            yield from original(owner,[name],selection,guard)

    monkeypatch.setattr(inventory,'PAGE_MARKERS',1)
    monkeypatch.setattr(inventory,'_candidate_batches',separate)
    report=inventory.inspect_candidate_inventory(owner_store=owner,now=data['assessed_at'].isoformat())
    assert report['partitions']==report['markers']==2
    assert report['retained']==len(flat['objects'])==5
    assert report['retained_bytes']==flat['total_bytes']
    assert not calls and report['namespace_unchanged']


def test_unmarked_original_remains_protected_and_unissued(scheduled,tmp_path,capsys):
    from household.codec import loads
    from household_state_audit import main
    args,_,calls=scheduled
    owner=args['owner_store']
    options=['--unmarked-receipt-store',str(owner)]
    assert main(options)==0
    assert loads(capsys.readouterr().out)['unmarked']==0
    marker,=(owner/'forecasts').glob('*.multiday-retention-v2.json')
    receipt=Path(loads(marker.read_bytes())['receipt_path'])
    marker.rename(tmp_path/'original-marker')
    original=receipt.read_bytes()
    assert main(options)==0
    report=loads(capsys.readouterr().out)
    assert report['unmarked']==report['source_packages']==1
    assert not report['without_matching_manifest']
    assert not report['availability_established'] and not report['execution_authorized']
    assert report['retained']==2 and not report['collection_candidates']
    assert not calls and not marker.exists() and receipt.read_bytes()==original
    receipt.write_bytes(original+b'\n')
    with pytest.raises(ValueError,match='unissued multiday receipt'):
        main(options)
