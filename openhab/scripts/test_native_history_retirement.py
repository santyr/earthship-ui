"""Retirement must preserve every consumer's still eligible original."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import pytest
from household_native_training import save, directory


def test_auxiliary_index_equal_boundary_retains_its_stage(tmp_path):
    import household_native_history as history
    now=datetime(2026,10,25,8,tzinfo=timezone.utc)
    stage=directory(tmp_path/'stage'); evidence=directory(stage/'evidence')
    store=directory(tmp_path/'state'/'energy-outcomes')
    ref=dict(forecast_path=str(evidence/('a'*64+'.household-energy-forecast-v1.json')),
        forecast_sha256='a'*64,forecast_receipt_sha256='b'*64,issued_at=(now-timedelta(days=7)).isoformat(),
        cohort_id='c'*64,score_path=None,retry_after=None)
    index=dict(schema='earthship-household-solar-storage-samples/v1',samples={ref['issued_at']:ref})
    save(store/'samples.json',index)
    raw=(store/'samples.json').read_bytes()
    assert history.index_dependencies(index,store=store,now=now)=={str(stage)}
    assert history.index_dependencies(index,store=store,now=now+timedelta(seconds=1))==set()
    assert (store/'samples.json').read_bytes()==raw


@pytest.mark.parametrize('hour',['2026-10-25T09:00:00+00:00','2026-10-25T08:01:00+00:00','garbage'])
def test_index_future_nonhour_and_malformed_refuse(tmp_path,hour):
    import household_native_history as history
    index=dict(schema='earthship-household-battery-sample-index/v1',samples={hour:{}})
    with pytest.raises(ValueError):
        history.index_dependencies(index,store=tmp_path/'battery-outcomes',now=datetime(2026,10,25,8,tzinfo=timezone.utc))


def test_expired_solar_row_still_requires_closed_schema_for_pv_import(tmp_path):
    import household_native_history as history
    index=dict(schema='earthship-household-solar-storage-samples/v1',samples={'2026-10-01T00:00:00+00:00':{}})
    with pytest.raises(ValueError,match='closed'):
        history.index_dependencies(index,store=tmp_path/'energy-outcomes',now=datetime(2026,10,25,8,tzinfo=timezone.utc))


def test_final_revalidation_refuses_changed_original_and_new_retired_binding(monkeypatch):
    import household_native_history as history
    from copy import deepcopy
    now=datetime(2026,10,25,8,tzinfo=timezone.utc)
    proof=dict(schema=history.SCHEMA,assessed_at=now.isoformat(),references=[],retained=[],policies={},
        files={'original':{'sha256':'a'}},directories={},state_root='/private',retired=[],absent=[],archives_modified=False,automatic_actuation=False)
    current=deepcopy(proof);current['files']['original']['sha256']='b'
    monkeypatch.setattr(history,'assess',lambda *a,**kw:current)
    with pytest.raises(ValueError,match='changed'):history.revalidate(proof,now=now,guard=lambda:None)
    current=deepcopy(proof);current['retained']=[{'stage':'new-needed'}]
    with pytest.raises(ValueError,match='retired'):history.revalidate(proof,now=now,guard=lambda:None)


def test_known_policy_retirement_revalidates_additive_retained_binding_and_refuses_removal(tmp_path,monkeypatch):
    from test_native_active_score_history import fixture
    import household_native_history as history
    backend,refs,path,now=fixture(tmp_path,monkeypatch)
    proof=history.assess(refs,now=now,guard=lambda:None)
    assert proof['retired']==[refs[0]] and proof['retained']==refs[1:]
    assert history.revalidate(proof,now=now,guard=lambda:None)['retained']==refs[1:]
    original=path.read_bytes();value=json.loads(original);value['capture_sha256']='e'*64
    from household.codec import identity
    value['binding_sha256']=identity({k:v for k,v in value.items() if k!='binding_sha256'})
    new=path.parent/('e'*64+'.native-serving-model-binding-v1.json');save(new,value)
    assert history.revalidate(proof,now=now,guard=lambda:None)['retained']==refs[1:]
    path.unlink()
    with pytest.raises(ValueError,match='changed or missing'):history.revalidate(proof,now=now,guard=lambda:None)


@pytest.mark.parametrize('damage',['symlink','permissions','future','date'])
def test_original_native_binding_unsafe_or_wrong_date_refuses(tmp_path,monkeypatch,damage):
    from test_native_active_score_history import fixture
    import household_native_history as history
    from household.codec import identity
    backend,refs,path,now=fixture(tmp_path,monkeypatch)
    if damage=='symlink':
        other=path.with_suffix('.original');path.rename(other);path.symlink_to(other)
    elif damage=='permissions':path.chmod(0o644)
    else:
        value=json.loads(path.read_bytes());value['issued_at']=(now+timedelta(days=1) if damage=='future' else now-timedelta(days=1)).isoformat()
        value['binding_sha256']=identity({k:v for k,v in value.items() if k!='binding_sha256'});save(path,value)
    with pytest.raises(ValueError):history.assess(refs,now=now,guard=lambda:None)


def test_final_snapshot_guard_detects_directory_addition_and_file_replacement(tmp_path,monkeypatch):
    from test_native_active_score_history import fixture
    import household_native_history as history
    backend,refs,path,now=fixture(tmp_path,monkeypatch)
    proof=history.assess(refs,now=now,guard=lambda:None)
    guard=history.snapshot_guard(proof);guard()
    save(path.parent/'extra.json',{})
    with pytest.raises(ValueError,match='directory changed'):guard()


@pytest.mark.parametrize('store_name',['battery-outcomes','energy-outcomes','profiled-energy-outcomes','captured-pv-outcomes'])
def test_each_auxiliary_consumer_keeps_complete_and_pending_boundary_rows(tmp_path,store_name):
    import household_native_history as history
    now=datetime(2026,10,25,8,tzinfo=timezone.utc);schema,kind,suffix,compact=history.STORES[store_name]
    store=tmp_path/store_name;stage=tmp_path/'stage'
    ref={kind+'_path':str(stage/'evidence'/('a'*64+suffix)),kind+'_sha256':'a'*64,kind+'_receipt_sha256':'b'*64,
         'issued_at':(now-timedelta(days=7)).isoformat(),'cohort_id':'c'*64,'retry_after':None}
    ref.update({'sample_sha256':'d'*64,'score_file_sha256':'e'*64} if compact else {'score_path':str(store/'existing-score.json')})
    index={'schema':schema,'samples':{ref['issued_at']:ref}}
    assert history.index_dependencies(index,store=store,now=now)=={str(stage)}
    assert history.index_dependencies(index,store=store,now=now+timedelta(microseconds=1))==set()


@pytest.mark.parametrize('offset,retained',[(0,True),(-1,False)])
def test_candidate_only_dependency_uses_inclusive_seven_day_boundary(tmp_path,monkeypatch,offset,retained):
    from test_native_active_score_history import fixture
    import household_native_history as history
    import os
    from hashlib import sha256
    backend,refs,path,now=fixture(tmp_path,monkeypatch)
    at=now-timedelta(days=7)+timedelta(seconds=offset)
    value={'schema':'earthship-household-model-plan-receipt/v6','inputs':{'snapshot':{'as_of':at.isoformat()}}}
    raw=json.dumps(value).encode();candidate=Path(refs[0]['stage'])/'evidence'/(sha256(raw).hexdigest()+'.household-model-plan-v6.json')
    candidate.write_bytes(raw);candidate.chmod(0o600);os.utime(candidate,(at.timestamp(),at.timestamp()))
    proof=history.assess(refs,now=now,guard=lambda:None)
    assert (refs[0] in proof['retained']) is retained
    assert candidate.read_bytes()==raw


def test_valid_new_binding_to_retired_stage_refuses_sealed_dispatch(tmp_path,monkeypatch):
    from test_native_active_score_history import fixture
    import household_native_history as history
    from household.codec import identity
    backend,refs,path,now=fixture(tmp_path,monkeypatch)
    proof=history.assess(refs,now=now,guard=lambda:None)
    value=json.loads(path.read_bytes());value.update(stage=refs[0]['stage'],deployment_sha256=refs[0]['deployment_sha256'],capture_sha256='f'*64)
    value['binding_sha256']=identity({k:v for k,v in value.items() if k!='binding_sha256'})
    save(path.parent/('f'*64+'.native-serving-model-binding-v1.json'),value)
    with pytest.raises(ValueError,match='retired selection'):history.revalidate(proof,now=now,guard=lambda:None)


from test_household_energy_forecast import originals


def completed_compact_history(tmp_path,monkeypatch,originals,kind,*,pending=False):
    """Run the original private scorer to produce real compact/raw contracts."""
    import household_native_history as history
    import household_cycle_deploy as deploy
    from hashlib import sha256
    if kind=='pv':
        from test_household_pv_score import setup
        import household_pv_score as scorer
        args,stage,state,_=setup(tmp_path,monkeypatch,originals)
        kwargs=dict(stage=stage,historical=[],guard=lambda:None,deadline=100.,clock=lambda:args['assessed_at'],
            monotonic=lambda:0.,state_root=state,hour_reader=lambda **kw:args['hour_sources']['1'])
        store=state/'captured-pv-outcomes'
    else:
        from test_household_profiled_score import staged
        scorer,kwargs,_,args=staged(tmp_path,monkeypatch,originals)
        stage=kwargs['stage'];state=kwargs['state_root'];store=state/'profiled-energy-outcomes'
    initial_kwargs=dict(kwargs,hour_reader=lambda **kw:None) if pending else kwargs
    scorer.run(**initial_kwargs)
    def advance():
        later=args['assessed_at']+timedelta(minutes=11)
        scorer.run(**dict(kwargs,clock=lambda:later))
        return later
    stage.chmod(0o700)
    native=directory(tmp_path/'native-history');config=tmp_path/'history-config.json';save(config,dict(evidence_directory=str(native)))
    save(stage/'cycle.json',dict(forecast_config=str(config)))
    record={'source_manifest':{name:sha256((Path(__file__).resolve().parents[2]/name).read_bytes()).hexdigest() for name in history.POLICIES}}
    save(stage/'deployment.json',record);reference=dict(stage=str(stage),deployment_sha256=sha256((stage/'deployment.json').read_bytes()).hexdigest())
    monkeypatch.setattr(deploy,'verify_stage',lambda *a,**kw:record)
    return history,reference,state,store,args['assessed_at'],advance


@pytest.mark.parametrize('kind',['pv','profiled'])
def test_assess_accepts_real_completed_compact_sample_and_pinned_compressed_score(tmp_path,monkeypatch,originals,kind):
    history,reference,state,store,now,_=completed_compact_history(tmp_path,monkeypatch,originals,kind)
    from hashlib import sha256
    index=json.loads((store/'samples.json').read_bytes());row=next(iter(index['samples'].values()))
    suffix='.captured-pv-verified-v1.json' if kind=='pv' else '.profiled-energy-sample-v1.json'
    sample=store/(row['sample_sha256']+suffix);value=json.loads(sample.read_bytes())
    assert (sha256(sample.read_bytes()).hexdigest()==row['sample_sha256']) is (kind=='profiled')
    if kind=='pv':assert value['sample_sha256']==row['sample_sha256']
    before={p:p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    proof=history.assess([reference],now=now,guard=lambda:None,state_root=state)
    assert proof['retained']==[reference] and not proof['retired']
    assert all(p.read_bytes()==raw for p,raw in before.items())


@pytest.mark.parametrize('kind',['pv','profiled'])
@pytest.mark.parametrize('damage',['sample_binding','raw_score','cohort'])
def test_assess_refuses_changed_compact_original_bindings(tmp_path,monkeypatch,originals,kind,damage):
    history,reference,state,store,now,_=completed_compact_history(tmp_path,monkeypatch,originals,kind)
    from household.codec import canonical,identity
    from hashlib import sha256
    index_path=store/'samples.json';index=json.loads(index_path.read_bytes());row=next(iter(index['samples'].values()))
    if damage=='raw_score':
        suffix='.captured-pv-outcome-v1.json.gz' if kind=='pv' else '.profiled-energy-outcome-v1.json.gz'
        path=store/(row['score_file_sha256']+suffix);path.write_bytes(path.read_bytes()+b'changed')
    elif damage=='cohort':row['cohort_id']='f'*64;save(index_path,index)
    else:
        suffix='.captured-pv-verified-v1.json' if kind=='pv' else '.profiled-energy-sample-v1.json'
        sample=json.loads((store/(row['sample_sha256']+suffix)).read_bytes())
        if kind=='pv':sample['inputs']['energy_receipt_sha256']='f'*64
        else:sample['profiled_receipt_sha256']='f'*64
        sample['sample_sha256']=identity({k:v for k,v in sample.items() if k!='sample_sha256'})
        raw=canonical(sample);pin=sample['sample_sha256'] if kind=='pv' else sha256(raw).hexdigest()
        save(store/(pin+suffix),sample);row['sample_sha256']=pin;save(index_path,index)
    with pytest.raises(ValueError,match='compact|sample|score'):history.assess([reference],now=now,guard=lambda:None,state_root=state)


def mutable_history_case(tmp_path,monkeypatch,store_name='battery-outcomes'):
    """A real pending index advances while every original dependency remains."""
    from test_native_active_score_history import fixture
    from hashlib import sha256
    from types import SimpleNamespace
    import os
    import household_native_history as history
    backend,refs,binding,now=fixture(tmp_path,monkeypatch)
    evidence=Path(refs[1]['stage'])/'evidence';at=now-timedelta(hours=1)
    def original(value,suffix):
        raw=json.dumps(value,sort_keys=True,separators=(',',':')).encode()
        path=evidence/(sha256(raw).hexdigest()+suffix)
        path.write_bytes(raw);path.chmod(0o600);os.utime(path,(at.timestamp(),at.timestamp()))
        return path,sha256(raw).hexdigest()
    plan,plan_pin=original({'inputs':{'snapshot':{'as_of':at.isoformat()}},'receipt_sha256':'a'*64},'.household-model-plan-v6.json')
    energy,energy_pin=original({'inputs':{'plan_document_sha256':plan_pin},'output':{'array_pv':{'origin':at.isoformat()}},'receipt_sha256':'b'*64},'.household-energy-forecast-v1.json')
    profile,profile_pin=original({'inputs':{'original_energy_document_sha256':energy_pin,'original_energy_receipt_sha256':'b'*64},'receipt_sha256':'c'*64},'.household-profiled-energy-v1.json')
    state=tmp_path/'.local/state/household-intel';store=directory(state/store_name)
    schema,kind,suffix,compact=history.STORES[store_name]
    source,pin,receipt=(plan,plan_pin,'a'*64) if store_name=='battery-outcomes' else (profile,profile_pin,'c'*64) if store_name=='profiled-energy-outcomes' else (energy,energy_pin,'b'*64)
    row={kind+'_path':str(source),kind+'_sha256':pin,kind+'_receipt_sha256':receipt,
        'issued_at':at.isoformat(),'cohort_id':'d'*64,'retry_after':None}
    row.update({'sample_sha256':None,'score_file_sha256':None} if compact else {'score_path':None})
    index=store/'samples.json';save(index,dict(schema=schema,samples={at.isoformat():row}))
    proof=history.assess(refs,now=now,guard=lambda:None,state_root=state)
    def advance():
        value=json.loads(index.read_bytes());value['samples'][at.isoformat()]['retry_after']=(now+timedelta(minutes=1)).isoformat();save(index,value)
    return SimpleNamespace(history=history,backend=backend,refs=refs,binding=binding,now=now,
        index=index,proof=proof,advance=advance,plan=plan,source=source)


@pytest.mark.parametrize('store_name',['battery-outcomes','energy-outcomes','profiled-energy-outcomes','captured-pv-outcomes'])
def test_retry_history_qualifies_normal_index_advance_without_changing_sealed_proof(tmp_path,monkeypatch,store_name):
    from copy import deepcopy
    case=mutable_history_case(tmp_path,monkeypatch,store_name);original=deepcopy(case.proof)
    case.advance()
    # This is the sufficient14:12 blocker in the original retained package.
    with pytest.raises(ValueError,match='dependency changed or missing'):
        case.history.revalidate(case.proof,now=case.now,guard=lambda:None)
    fresh=case.history.refresh(case.proof,now=case.now,guard=lambda:None)
    assert case.proof==original
    assert fresh['files'][str(case.index)]!=original['files'][str(case.index)]
    assert fresh['retained']==case.refs[1:]
    assert case.history.revalidate(fresh,now=case.now,guard=lambda:None)==fresh
    case.advance()
    with pytest.raises(ValueError,match='dependency changed or missing'):
        case.history.revalidate(fresh,now=case.now,guard=lambda:None)


@pytest.mark.parametrize('damage',['immutable','removed','membership','malformed_index','unowned_index','partition','policy'])
def test_retry_history_cannot_refresh_unsafe_originals_or_partition(tmp_path,monkeypatch,damage):
    case=mutable_history_case(tmp_path,monkeypatch);case.advance()
    if damage=='immutable':case.plan.write_bytes(case.plan.read_bytes()+b' ')
    elif damage=='removed':case.binding.unlink()
    elif damage=='membership':
        path=case.binding.parent/'unparsed-original.txt';path.write_bytes(b'original')
        case.proof=case.history.assess(case.refs,now=case.now,guard=lambda:None)
        path.unlink()
    elif damage=='malformed_index':save(case.index,{'schema':'wrong','samples':{}})
    elif damage=='unowned_index':case.index.chmod(0o644)
    elif damage=='partition':case.proof['retained'].append(case.proof['retired'][0])
    else:
        import household_cycle_deploy as deploy
        original=deploy.verify_stage
        def policy(*args,**kwargs):
            record=original(*args,**kwargs)
            return dict(record,source_manifest={**record['source_manifest'],'openhab/scripts/household_battery_score.py':'f'*64})
        monkeypatch.setattr(deploy,'verify_stage',policy)
    with pytest.raises((ValueError,OSError)):
        case.history.refresh(case.proof,now=case.now,guard=lambda:None)


def test_retry_history_still_refuses_new_dependency_on_originally_retired_selection(tmp_path,monkeypatch):
    from household.codec import identity
    case=mutable_history_case(tmp_path,monkeypatch);case.advance()
    value=json.loads(case.binding.read_bytes())
    value.update(stage=case.refs[0]['stage'],deployment_sha256=case.refs[0]['deployment_sha256'],capture_sha256='e'*64)
    value['binding_sha256']=identity({k:v for k,v in value.items() if k!='binding_sha256'})
    save(case.binding.parent/('e'*64+'.native-serving-model-binding-v1.json'),value)
    with pytest.raises(ValueError,match='retired selection'):
        case.history.refresh(case.proof,now=case.now,guard=lambda:None)


@pytest.mark.parametrize('store_name',['battery-outcomes','energy-outcomes'])
def test_retry_history_validates_superseded_immutable_scores_after_index_progress(tmp_path,monkeypatch,store_name):
    case=mutable_history_case(tmp_path,monkeypatch,store_name)
    old=case.index.parent/'previous-score.json';save(old,{'score_fixture':'first mature horizon'})
    index=json.loads(case.index.read_bytes());row=next(iter(index['samples'].values()));row['score_path']=str(old);save(case.index,index)
    proof=case.history.assess(case.refs,now=case.now,guard=lambda:None)
    advanced=case.index.parent/'advanced-score.json';save(advanced,{'score_fixture':'next mature horizon'})
    row['score_path']=str(advanced);save(case.index,index)
    fresh=case.history.refresh(proof,now=case.now,guard=lambda:None)
    assert str(advanced) in fresh['files']
    final=case.history.revalidate(fresh,now=case.now,guard=lambda:None)
    assert final==fresh
    case.history.snapshot_guard(final)()
    old.write_bytes(old.read_bytes()+b' ')
    with pytest.raises(ValueError,match='dependency changed or missing'):
        case.history.refresh(proof,now=case.now,guard=lambda:None)


@pytest.mark.parametrize('kind',['pv','profiled'])
def test_retry_history_accepts_actual_compact_scorer_progress_and_checks_superseded_originals(tmp_path,monkeypatch,originals,kind):
    history,reference,state,store,now,advance=completed_compact_history(tmp_path,monkeypatch,originals,kind,pending=True)
    proof=history.assess([reference],now=now,guard=lambda:None,state_root=state)
    old={Path(path):Path(path).read_bytes() for path in proof['files'] if Path(path).parent==store and Path(path).name!='samples.json'}
    later=advance();assert later.date()==now.date()
    fresh=history.refresh(proof,now=later,guard=lambda:None)
    assert fresh['retained']==[reference] and all(path.read_bytes()==raw for path,raw in old.items())
    superseded=[path for path in old if str(path) not in fresh['files']]
    assert len(superseded)==2
    final=history.revalidate(fresh,now=later,guard=lambda:None)
    assert final==fresh
    check=history.snapshot_guard(final);check()
    # Exercise both real compact contracts without re-refreshing the old proof.
    path=next(path for path in superseded if (path.suffix=='.gz') is (kind=='pv'))
    path.write_bytes(old[path]+b' ')
    with pytest.raises(ValueError,match='dependency changed or missing'):
        history.revalidate(fresh,now=later,guard=lambda:None)
    with pytest.raises(ValueError,match='dependency changed'):
        check()


@pytest.mark.parametrize('store_name',['battery-outcomes','energy-outcomes'])
@pytest.mark.parametrize('damage',['rewrite','delete'])
@pytest.mark.parametrize('phase',['revalidate','snapshot'])
def test_final_history_rejects_superseded_score_change(tmp_path,monkeypatch,store_name,damage,phase):
    """Dropping an original pin at refresh must not admit later score damage."""
    case=mutable_history_case(tmp_path,monkeypatch,store_name)
    old=case.index.parent/'old-partial-score.json';save(old,{'horizon':'partial'})
    index=json.loads(case.index.read_bytes());row=next(iter(index['samples'].values()))
    row['score_path']=str(old);save(case.index,index)
    original=case.history.assess(case.refs,now=case.now,guard=lambda:None)
    advanced=case.index.parent/'completed-score.json';save(advanced,{'horizon':'completed'})
    row['score_path']=str(advanced);save(case.index,index)
    fresh=case.history.refresh(original,now=case.now,guard=lambda:None)
    # The actual installer composes these two production consumers in this order.
    final=case.history.revalidate(fresh,now=case.now,guard=lambda:None)
    check=case.history.snapshot_guard(final);check()
    parent_before=old.parent.stat()
    if damage=='delete':old.unlink()
    else:
        raw=old.read_bytes();old.write_bytes(raw.replace(b'partial',b'changed'))
        parent_after=old.parent.stat()
        assert (parent_after.st_mtime_ns,parent_after.st_ctime_ns)==(parent_before.st_mtime_ns,parent_before.st_ctime_ns)
    with pytest.raises((ValueError,OSError)):
        if phase=='revalidate':case.history.revalidate(fresh,now=case.now,guard=lambda:None)
        else:check()


@pytest.mark.parametrize('issue_offset,mtime_offset',[(0,1),(60,0),(60,1)])
def test_candidate_newer_than_assessment_retains_stage_without_renewing_clock(tmp_path,monkeypatch,issue_offset,mtime_offset):
    from test_native_active_score_history import fixture
    import household_native_history as history
    import os
    from hashlib import sha256
    _,refs,_,now=fixture(tmp_path,monkeypatch)
    issue=now+timedelta(seconds=issue_offset)
    stamp=now+timedelta(seconds=mtime_offset)
    value={'inputs':{'snapshot':{'as_of':issue.isoformat()}}}
    raw=json.dumps(value).encode()
    path=Path(refs[0]['stage'])/'evidence'/(sha256(raw).hexdigest()+'.household-model-plan-v6.json')
    path.write_bytes(raw);path.chmod(0o600);os.utime(path,(stamp.timestamp(),stamp.timestamp()))
    proof=history.assess(refs,now=now,guard=lambda:None)
    assert refs[0] in proof['retained'] and refs[0] not in proof['retired']
    assert proof['assessed_at']==now.isoformat()
    assert path.read_bytes()==raw
    assert proof['files'][str(path)]['identity'][6]==path.stat().st_mtime_ns
    history.validate_partition(proof)
    history.snapshot_guard(proof)()


def test_future_energy_candidate_still_requires_original_plan(tmp_path,monkeypatch):
    from test_native_active_score_history import fixture
    import household_native_history as history
    from hashlib import sha256
    _,refs,_,now=fixture(tmp_path,monkeypatch)
    value={'output':{'array_pv':{'origin':(now+timedelta(seconds=60)).isoformat()}},
           'inputs':{'plan_document_sha256':'f'*64}}
    raw=json.dumps(value).encode()
    path=Path(refs[0]['stage'])/'evidence'/(sha256(raw).hexdigest()+'.household-energy-forecast-v1.json')
    path.write_bytes(raw);path.chmod(0o600)
    with pytest.raises((ValueError,FileNotFoundError)):
        history.assess(refs,now=now,guard=lambda:None)


def test_inventory_reuses_only_json_validation_and_rereads_changed_bytes(tmp_path,monkeypatch):
    import household_native_history as history
    path=tmp_path/'original.json';save(path,{'original':True})
    inv=history.Inventory(lambda:None);calls=[];decode=history.loads
    def counted(raw):
        calls.append(raw)
        return decode(raw)
    monkeypatch.setattr(history,'loads',counted)
    assert inv.read(path)=={'original':True}
    first=dict(inv.files[str(path)])
    assert inv.read(path,validate_only=True) is None
    assert len(calls)==1 and inv.files[str(path)]==first
    path.write_bytes(b'{"changed":true}')
    assert inv.read(path,validate_only=True) is None
    assert len(calls)==2 and inv.files[str(path)]!=first
    path.write_bytes(b'{broken')
    with pytest.raises(ValueError):inv.read(path,validate_only=True)
    assert len(calls)==3
    path.chmod(0o666)
    with pytest.raises(ValueError):inv.read(path,validate_only=True)
    assert len(calls)==3


def test_json_validation_reuse_never_crosses_inventory_boundary(tmp_path,monkeypatch):
    import household_native_history as history
    path=tmp_path/'original.json';save(path,{'original':True})
    calls=[];decode=history.loads
    def counted(raw):calls.append(raw);return decode(raw)
    monkeypatch.setattr(history,'loads',counted)
    for _ in range(2):history.Inventory(lambda:None).read(path,validate_only=True)
    assert len(calls)==2


@pytest.fixture
def packed_policy_sources(monkeypatch):
    import household_native_history as history

    # Exact source pins from the reviewed 40f7ddbf7738 archive policy.
    sources={'openhab/scripts/'+name:pin for name,pin in {
        'thermal_model/native_operational_io.py': 'fadd6199e27f1eefd7029f93391f6507b5d9628792b09f96a68a8fe78851a4e8',
        'native_thermal_live.py': '28714d64f977cb9e7fd25eed7295336baa2870f2062a4ce17a86ad7a8f3c6cbc',
        'household_forecast_score.py': '9aedafbb6ef8fba94985d832ef9b2cacdc53768b139512dd105e8d93ff1b2e20',
        'household_retained_native_score.py': '86c69611de90d494a7d08be053609eeaa858b4add092e511bf3c615bea5d61bd',
        'household_battery_score.py': '6a21e0eba16552a2a7f0b3e78bb1ef8572a6def56e91a5e8bcb9d46c5f61455d',
        'household_solar_score.py': '71d6b27aa67f926802da73ae557465f1cb875b53530cd2e9ba68e5ec2b298a47',
        'household_profiled_score.py': 'e2ac0bcb0d2146b2f442f3cf34cb636ef2d0b7090ef3c87e4913bc1c13c7bab6',
        'household_pv_score.py': '16749393faf0157d30459e7a2b7c13992e738539ce7edb959c84961d6e681f08',
        'household_profiled_state.py': '4069d13144a2767d84b1496c0c17ed3840b67436f98bf9ef53aa996f58420e94',
        'household_energy_state.py': 'c189e4d16cbb7da4a2f4e07ab2d9daf65fb18f50362318231685ac2654be6133',
        'household_observation.py': 'ae25be2471747d337031ed6f0ccd68118eb58253ac6b59f22ccf88e03baf11b7',
    }.items()}
    monkeypatch.setattr(history,'_installed_policy_sources',lambda: sources)
    return sources


@pytest.mark.parametrize('scorer',[
    '6b52035c222e986513f1f5f74981610bec1adb2d0934498d185bcd97349a0f5e',
    'cec36311ba9faadab0c3e79768fb66651f6bbf86d86876667524d2abc0d79c0b'])
def test_reviewed_dispatch_policies_can_be_assessed_for_retirement(scorer, packed_policy_sources):
    import household_native_history as history

    manifest=dict(packed_policy_sources)
    manifest['openhab/scripts/household_forecast_score.py']=scorer
    manifest['openhab/scripts/household_retained_native_score.py']='9ae795e9b38e5147d4eb1250a73aea8b9675c666048e163e354ec48e0d1e57f7'
    assert history._policy({'source_manifest':manifest}) is True


@pytest.mark.parametrize('damage',['unknown_coordinator','other_policy','mixed_pair'])
def test_retirement_equivalence_does_not_cover_other_unknown_source_changes(damage):
    from hashlib import sha256
    import household_native_history as history
    root=Path(__file__).resolve().parents[2]
    manifest={name:sha256((root/name).read_bytes()).hexdigest() for name in history.POLICIES}
    manifest['openhab/scripts/household_forecast_score.py']='6b52035c222e986513f1f5f74981610bec1adb2d0934498d185bcd97349a0f5e'
    if damage!='mixed_pair':manifest['openhab/scripts/household_retained_native_score.py']='9ae795e9b38e5147d4eb1250a73aea8b9675c666048e163e354ec48e0d1e57f7'
    if damage=='unknown_coordinator':manifest['openhab/scripts/household_forecast_score.py']='f'*64
    elif damage=='other_policy':manifest['openhab/scripts/native_thermal_live.py']='f'*64
    assert history._policy({'source_manifest':manifest}) is False


def test_reviewed_retirement_pair_is_not_inherited_by_a_future_current_scorer(tmp_path,monkeypatch):
    from hashlib import sha256
    import household_native_history as history
    root=Path(__file__).resolve().parents[2];future=tmp_path/'future'
    manifest={}
    for name in history.POLICIES:
        raw=(root/name).read_bytes();manifest[name]=sha256(raw).hexdigest()
        target=future/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    scorer='openhab/scripts/household_forecast_score.py'
    manifest[scorer]='6b52035c222e986513f1f5f74981610bec1adb2d0934498d185bcd97349a0f5e'
    manifest['openhab/scripts/household_retained_native_score.py']='9ae795e9b38e5147d4eb1250a73aea8b9675c666048e163e354ec48e0d1e57f7'
    path=future/scorer;path.write_bytes(path.read_bytes()+b'\n# unknown future source\n')
    monkeypatch.setattr(history,'__file__',str(future/'openhab/scripts/household_native_history.py'))
    assert history._policy({'source_manifest':manifest}) is False


def test_compact_reader_assesses_its_exact_predecessor_pair(packed_policy_sources):
    import household_native_history as history

    manifest = dict(packed_policy_sources)
    manifest['openhab/scripts/household_forecast_score.py'] = '76391f122fa3cd72a70fc7188c6d7b6943e2fc82fb89d2261606d9d22ed7e16c'
    assert history._policy({'source_manifest': manifest})
    manifest['openhab/scripts/household_retained_native_score.py'] = '9ae795e9b38e5147d4eb1250a73aea8b9675c666048e163e354ec48e0d1e57f7'
    assert not history._policy({'source_manifest': manifest})


def test_full_dispatch_can_assess_incumbent_without_expanding_installed_limit(tmp_path, monkeypatch):
    from hashlib import sha256
    import household_cycle_deploy as deploy
    import household_native_history as history
    from household_dispatch_validation import MAX_HISTORICAL_SCORE_SELECTIONS
    from test_native_active_score_history import fixture

    _, references, _, now = fixture(tmp_path, monkeypatch)
    original_verify = deploy.verify_stage
    originals = {Path(ref['stage']): original_verify(Path(ref['stage']),
                 expected_deployment_sha256=ref['deployment_sha256']) for ref in references}
    template = Path(references[0]['stage'])
    for index in range(len(references), MAX_HISTORICAL_SCORE_SELECTIONS + 2):
        stage = directory(tmp_path / str(index))
        directory(stage / 'evidence')
        record = originals[template]
        save(stage / 'deployment.json', record)
        (stage / 'cycle.json').write_bytes((template / 'cycle.json').read_bytes())
        (stage / 'cycle.json').chmod(0o600)
        references.append({'stage': str(stage),
                           'deployment_sha256': sha256((stage / 'deployment.json').read_bytes()).hexdigest()})
        originals[stage] = record
    monkeypatch.setattr(deploy, 'verify_stage', lambda stage, **_: originals[stage])

    full_dispatch_and_incumbent = references[:-1]
    assert len(full_dispatch_and_incumbent) == MAX_HISTORICAL_SCORE_SELECTIONS + 1
    proof = history.assess(full_dispatch_and_incumbent, now=now, guard=lambda: None)
    assert proof['retained'] == references[1:3]
    history.validate_partition(proof)
    assert history.revalidate(proof, now=now, guard=lambda: None) == proof
    with pytest.raises(ValueError, match='bounded unique'):
        history.assess(references, now=now, guard=lambda: None)
    with pytest.raises(ValueError, match='bounded history partition'):
        history.validate_partition({**proof, 'references': references})


def test_packed_policy_recognizes_only_the_full_loose_policy_snapshot(monkeypatch, packed_policy_sources):
    from household.codec import identity
    import household_native_history as history

    current = packed_policy_sources
    assert identity(current) == history.PACKED_RETENTION_POLICY
    scorer = 'openhab/scripts/household_forecast_score.py'
    coordinator = 'openhab/scripts/household_retained_native_score.py'
    original = {**current, scorer: '5ee91d74d0f5f269a985829882535d00c5ff9085ca88b47ae1d4a22ca1429d66'}
    assert history._policy({'source_manifest': original})
    assert not history._policy({'source_manifest': {**original, coordinator: 'f' * 64}})

    other = next(name for name in current if name not in (scorer, coordinator))
    changed = {other: 'e' * 64}
    monkeypatch.setattr(history, '_installed_policy_sources', lambda: {**current, **changed})
    assert not history._policy({'source_manifest': {**original, **changed}})


@pytest.fixture
def reviewed_retirement_sources(monkeypatch):
    # The complete reviewed vector from d54e6b52. Later serving sources do
    # not inherit this permission to retire a historical scoring stage.
    import household_native_history as history
    from household.codec import identity
    current={
        'openhab/scripts/thermal_model/native_operational_io.py': 'fadd6199e27f1eefd7029f93391f6507b5d9628792b09f96a68a8fe78851a4e8',
        'openhab/scripts/native_thermal_live.py': '28714d64f977cb9e7fd25eed7295336baa2870f2062a4ce17a86ad7a8f3c6cbc',
        'openhab/scripts/household_forecast_score.py': '2685c1ded3518baf0803ef7807c4eb4e8375daeb4b671df0d09a921ad872b451',
        'openhab/scripts/household_retained_native_score.py': '2b781d223b1a7d0743e734c37f4a0ca35c03a77cd36ac0128746718a75238081',
        'openhab/scripts/household_battery_score.py': '6a21e0eba16552a2a7f0b3e78bb1ef8572a6def56e91a5e8bcb9d46c5f61455d',
        'openhab/scripts/household_solar_score.py': '71d6b27aa67f926802da73ae557465f1cb875b53530cd2e9ba68e5ec2b298a47',
        'openhab/scripts/household_profiled_score.py': 'e2ac0bcb0d2146b2f442f3cf34cb636ef2d0b7090ef3c87e4913bc1c13c7bab6',
        'openhab/scripts/household_pv_score.py': '16749393faf0157d30459e7a2b7c13992e738539ce7edb959c84961d6e681f08',
        'openhab/scripts/household_profiled_state.py': '4069d13144a2767d84b1496c0c17ed3840b67436f98bf9ef53aa996f58420e94',
        'openhab/scripts/household_energy_state.py': 'c189e4d16cbb7da4a2f4e07ab2d9daf65fb18f50362318231685ac2654be6133',
        'openhab/scripts/household_observation.py': 'ae25be2471747d337031ed6f0ccd68118eb58253ac6b59f22ccf88e03baf11b7',
    }
    assert set(current)==set(history.POLICIES)
    assert identity(current)==history.CURRENT_RETENTION_POLICY
    monkeypatch.setattr(history,'_installed_policy_sources',lambda:current)
    return current


def test_unreviewed_policy_does_not_inherit_earlier_retirements(monkeypatch):
    import household_native_history as history
    current=history._installed_policy_sources()
    unknown={**current,'openhab/scripts/household_forecast_score.py':'e'*64}
    monkeypatch.setattr(history,'_installed_policy_sources',lambda:unknown)
    assert history._policy({'source_manifest':unknown})
    assert not history._policy({'source_manifest':current})


def test_current_retirement_assessor_requires_the_reviewed_archive_and_current_pair(monkeypatch, reviewed_retirement_sources):
    from household.codec import identity
    import household_native_history as history

    current=history._installed_policy_sources()
    original={**current,
        'openhab/scripts/household_forecast_score.py': 'f071154bf3ffadc650779e06267e3c3b5d79bf0d96dc5b58e783b13857a2dba7',
        'openhab/scripts/household_retained_native_score.py': '86c69611de90d494a7d08be053609eeaa858b4add092e511bf3c615bea5d61bd',
    }
    assert identity(original)=='770776b0f24a442f75db5df9bba4fbda32016039ce7b2455008fb5661dca3919'
    assert history._policy({'source_manifest':original})
    different='openhab/scripts/household_observation.py'
    assert not history._policy({'source_manifest':{**original,different:'f'*64}})
    monkeypatch.setattr(history,'_installed_policy_sources',lambda: {**current,different:'f'*64})
    assert not history._policy({'source_manifest':original})


def test_packed_scorer_opens_both_pinned_retained_helpers(tmp_path):
    import importlib.util
    from hashlib import sha256
    import household_forecast_score as scorer
    import native_thermal_score as scores

    assert callable(scorer.production_retained_runner().run)
    # Both the hallway rule extension and its exact parent have reviewed
    # report and reader bodies. Other revisions still require full replay.
    raw=Path(scores.__file__).read_bytes()
    assert sha256(raw).hexdigest()=='3ae5050a4eddde11e4d53b6c6e87099490002d915d1cdfce43dc8f4180981c70'
    assert scorer.production_report_replay(scores).__wrapped__ is scores.reconcile_serving_source_report
    reviewed=raw.replace(b'from hallway_curves import RULE as CURVE_RULE\n',b'').replace(
        b'IRRADIANCE_RULE,CURVE_RULE)',b'IRRADIANCE_RULE)')
    assert sha256(reviewed).hexdigest()=='ffe0a643b44d2e48d5763c4cbe9c0192f0945d1d2983f8d496389b3c40becff8'
    path=tmp_path/'reviewed_scorer.py'
    path.write_bytes(reviewed)
    spec=importlib.util.spec_from_file_location('reviewed_scorer',path)
    prior=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    assert scorer.production_report_replay(prior).__wrapped__ is prior.reconcile_serving_source_report
    path.write_bytes(reviewed+b'\n# unreviewed source change\n')
    assert scorer.production_report_replay(prior) is prior.reconcile_serving_source_report


def test_frozen_november_score_policies_require_complete_reviewed_snapshots(reviewed_retirement_sources):
    import household_native_history as history
    current=reviewed_retirement_sources
    representatives = [
        ('9a37b1a7dcdc65c42acba95dc13d5989ee828e4488abc978fdaafd5a675ad73f',
         '9ae795e9b38e5147d4eb1250a73aea8b9675c666048e163e354ec48e0d1e57f7'),
        ('ecebffcc7658f8ac79969bbc0f6cb41a6ba79939b59b98c581d836648239a9ba',
         'a8bf2e95ccb58af7aea7f0efa3d448543de5309b38d037cdd0e29f3857741849'),
    ]
    profiled = 'openhab/scripts/household_profiled_score.py'
    scorer = 'openhab/scripts/household_forecast_score.py'
    retained = 'openhab/scripts/household_retained_native_score.py'
    prior_profiled = 'd742b98ab9e1018f2deb7412b05d7567a6b61dea1ecd223f85388b8bf26aebd3'
    for scorer_sha, retained_sha in representatives:
        manifest = {**current, profiled: prior_profiled, scorer: scorer_sha, retained: retained_sha}
        assert history._policy({'source_manifest': manifest})
        assert not history._policy({'source_manifest': {**manifest, profiled: current[profiled]}})
        assert not history._policy({'source_manifest': {**manifest, retained: current[retained]}})
