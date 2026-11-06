"""Complete original-clock assessments across interrupted admitted workers."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.state_fields import clock
from household.state_archive_lifecycle import assess_lifecycle
from household.state_archive_lifecycle_segments import begin_assessment,assess_segment,finish_assessment
from test_household_archive_lifecycle import archive,policy
from test_household_weather_lifecycle import emitted,custody,selected,serving


def prepared(archive):
    root,catalog,a,b,at,old,current=archive
    now=(at+timedelta(days=1)).isoformat();configured=policy(a['published_at'])
    index=begin_assessment(catalog,policy=configured,now=now)
    parts=[assess_segment(index,catalog=catalog,start=i,stop=i+1) for i in range(len(index['eligible_ids']))]
    return root,catalog,configured,now,index,parts


def repin(value,key):
    value[key]=identity({k:v for k,v in value.items() if k!=key});return value


def test_complete_reordered_segments_equal_original_monolithic_assessment(archive):
    root,catalog,configured,now,index,parts=prepared(archive)
    before=canonical(dict(index=index,parts=parts));raws={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
    assert finish_assessment(index,catalog=catalog,segments=list(reversed(parts)))==assess_lifecycle(catalog,policy=configured,now=now)
    assert canonical(dict(index=index,parts=parts))==before
    assert raws=={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_empty_policy_requires_complete_empty_assessment(archive):
    root,catalog,a,b,at,old,current=archive;now=at.isoformat();configured=policy(a['published_at']);configured['rules']=[];repin(configured,'policy_id')
    index=begin_assessment(catalog,policy=configured,now=now)
    assert not index['eligible_ids']
    assert finish_assessment(index,catalog=catalog,segments=[])==assess_lifecycle(catalog,policy=configured,now=now)


@pytest.mark.parametrize('damage',['gap','duplicate','wrong-index','wrong-bytes','wrong-clock','wrong-deadline','omission','extra-field'])
def test_incomplete_or_resealed_wrong_result_cannot_assemble(archive,damage):
    root,catalog,configured,now,index,parts=prepared(archive);parts=deepcopy(parts)
    if damage=='gap':parts.pop()
    elif damage=='duplicate':parts.append(deepcopy(parts[0]))
    else:
        part=parts[0]
        if damage=='wrong-index':part['index_id']='b'*64
        elif damage=='omission':part['assignments']=[]
        else:
            row=part['assignments'][0]
            if damage=='wrong-bytes':row['original_bytes_sha256']='c'*64
            elif damage=='wrong-clock':row['anchor_at']=(clock(row['anchor_at'])+timedelta(seconds=1)).isoformat()
            elif damage=='wrong-deadline':row['retain_until']=(clock(row['retain_until'])+timedelta(seconds=1)).isoformat()
            else:row['execution_authorized']=True
        repin(part,'segment_id')
    with pytest.raises(ValueError):finish_assessment(index,catalog=catalog,segments=parts)


@pytest.mark.parametrize('damage',['bytes','same-bytes','namespace'])
@pytest.mark.parametrize('phase',['segment','finish'])
def test_original_or_namespace_drift_invalidates_all_work(archive,damage,phase):
    root,catalog,configured,now,index,parts=prepared(archive);target=root/'objects'/(archive[2]['state_id']+'.json')
    if damage=='namespace':(root/'unexpected').write_bytes(b'new')
    else:target.write_bytes(target.read_bytes()+(b' ' if damage=='bytes' else b''))
    with pytest.raises(ValueError):
        if phase=='segment':assess_segment(index,catalog=catalog,start=0,stop=1)
        else:finish_assessment(index,catalog=catalog,segments=parts)


@pytest.mark.parametrize('start,stop',[(-1,1),(True,1),(0,0),(0,99999),(0,1.5)])
def test_invalid_segment_bounds_refuse_before_callbacks(archive,start,stop):
    root,catalog,a,b,at,old,current=archive;index=begin_assessment(catalog,policy=policy(a['published_at']),now=at.isoformat())
    def forbidden():pytest.fail('callback before bounds validation')
    with pytest.raises(ValueError):assess_segment(index,catalog=catalog,start=start,stop=stop,guard=forbidden)


def test_changed_validator_sources_invalidate_old_segments(archive,monkeypatch):
    import household.state_archive_lifecycle_segments as segmented
    root,catalog,configured,now,index,parts=prepared(archive)
    monkeypatch.setattr(segmented,'_sources',lambda guard:{'changed':{}})
    with pytest.raises(ValueError,match='validation sources'):finish_assessment(index,catalog=catalog,segments=parts)


def test_callbacks_cannot_change_supplied_index_or_parts(archive):
    root,catalog,configured,now,index,parts=prepared(archive)
    expected=assess_lifecycle(catalog,policy=configured,now=now)
    def mutate():index['eligible_ids'].clear();parts.clear()
    assert finish_assessment(index,catalog=catalog,segments=parts,guard=mutate)==expected


def test_explicit_segment_limit_remains_bounded(archive,monkeypatch):
    import household.state_archive_lifecycle_segments as segmented
    root,catalog,a,b,at,old,current=archive;index=begin_assessment(catalog,policy=policy(a['published_at']),now=at.isoformat())
    monkeypatch.setattr(segmented,'MAX_SEGMENT_OBJECTS',1)
    with pytest.raises(ValueError,match='bounded explicit'):assess_segment(index,catalog=catalog,start=0,stop=2)


@pytest.mark.parametrize('damage',['omitted-original','extra-original','changed-policy'])
def test_resealed_index_cannot_change_original_coverage_or_policy(archive,damage):
    root,catalog,configured,now,index,parts=prepared(archive)
    if damage=='omitted-original':index['eligible_ids'].pop()
    elif damage=='extra-original':index['eligible_ids']=sorted([*index['eligible_ids'],'a'*64])
    else:
        index['policy']['rules'][0]['minimum_retention_seconds']+=1;repin(index['policy'],'policy_id')
    repin(index,'index_id')
    with pytest.raises(ValueError):finish_assessment(index,catalog=catalog,segments=parts)


@pytest.mark.parametrize('emitted',[1,2],indirect=True)
def test_weather_segments_preserve_full_original_validation_and_result(emitted):
    from household.state_archive_catalog import capture
    store,state,receipt,configured=emitted;catalog=capture(store)
    now=(clock(receipt['confirmed_at'])+timedelta(seconds=60)).isoformat()
    index=begin_assessment(catalog,policy=configured,now=now)
    part=assess_segment(index,catalog=catalog,start=0,stop=1)
    assert finish_assessment(index,catalog=catalog,segments=[part])==assess_lifecycle(catalog,policy=configured,now=now)


def test_worker_retains_full_weather_lineage_refusal(emitted):
    from household.state_archive_catalog import capture
    store,state,receipt,configured=emitted
    path=store/'weather-emissions'/(receipt['emission_id']+'.json');path.unlink()
    receipt['confirmed_at']=state['forecast']['weather']['valid_until']
    repin(receipt,'emission_id');target=store/'weather-emissions'/(receipt['emission_id']+'.json')
    target.write_bytes(canonical(receipt));target.chmod(0o600)
    catalog=capture(store);index=begin_assessment(catalog,policy=configured,now=receipt['confirmed_at'])
    with pytest.raises(ValueError,match='lineage or clocks'):
        assess_segment(index,catalog=catalog,start=0,stop=1)


@pytest.mark.parametrize('partition_rows',[None,2])
def test_protected_plan_consumes_complete_batches_without_repeating_domain_validation(archive,monkeypatch,partition_rows):
    from household.state_archive_catalog import protected_plan
    import household.state_archive_lifecycle as lifecycle
    root,catalog,configured,now,index,parts=prepared(archive)
    expected=protected_plan(catalog,now=now,lifecycle_policy=configured,partition_rows=partition_rows)
    original=lifecycle._original_assignment
    def assembly_only(*args,**kw):
        assert kw.get('validate') is False,'planner repeated worker lineage validation'
        return original(*args,**kw)
    monkeypatch.setattr(lifecycle,'_original_assignment',assembly_only)
    proof=dict(index=index,segments=parts)
    assert protected_plan(catalog,now=now,lifecycle_policy=configured,partition_rows=partition_rows,lifecycle_segments=proof)==expected


@pytest.mark.parametrize('damage',['missing-policy','changed-policy','changed-time','incomplete'])
def test_protected_plan_refuses_unbound_or_incomplete_lifetime_batches(archive,damage):
    from household.state_archive_catalog import protected_plan
    root,catalog,configured,now,index,parts=prepared(archive)
    if damage=='missing-policy':configured=None
    elif damage=='changed-policy':configured['rules'][0]['minimum_retention_seconds']+=1;repin(configured,'policy_id')
    elif damage=='changed-time':now=(clock(now)+timedelta(seconds=1)).isoformat()
    else:parts.pop()
    with pytest.raises(ValueError):protected_plan(catalog,now=now,lifecycle_policy=configured,lifecycle_segments=dict(index=index,segments=parts))


def test_planner_snapshots_lifetime_proof_before_callbacks(archive):
    from household.state_archive_catalog import protected_plan
    root,catalog,configured,now,index,parts=prepared(archive)
    expected=protected_plan(catalog,now=now,lifecycle_policy=configured)
    proof=dict(index=index,segments=parts)
    def mutate():proof.clear();index['eligible_ids'].clear();parts.clear()
    assert protected_plan(catalog,now=now,lifecycle_policy=configured,lifecycle_segments=proof,guard=mutate)==expected
