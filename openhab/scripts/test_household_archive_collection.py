"""Actual filesystem/process-loss checks over synthetic disposable authority.

No real approval, lifecycle or consumer completeness is manufactured. The
qualified metadata below is a test fixture; production plans remain ineligible.
"""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
import os
import pytest
from household.codec import canonical,loads,identity
from household.state_archive_catalog import capture,protected_plan,revalidate
from household.state_archive_exclusion import archive_owner_exclusion
from household.state_fields import clock
from test_household_archive_lifecycle import archive,policy


class Stop(Exception):pass


@pytest.fixture
def case(archive,tmp_path_factory):
    from household import state_archive_collection as engine
    root,catalog,a,b,at,old,current=archive;now=at+timedelta(days=30)
    configured=policy(a['published_at'])
    unqualified=protected_plan(catalog,now=now.isoformat(),lifecycle_policy=configured)
    plan=deepcopy(unqualified)
    for key in engine.QUALIFICATIONS:plan[key]=True
    plan['plan_id']=identity({k:v for k,v in plan.items() if k!='plan_id'})
    separate=tmp_path_factory.mktemp('collection');journal=separate/'journal';journal.mkdir(mode=0o700)
    approval=dict(schema=engine.AUTH_SCHEMA,catalog_id=catalog['catalog_id'],plan_id=plan['plan_id'],
        roots_id=plan['roots_id'],lifecycle_policy_id=plan['lifecycle_policy_id'],approved=True,
        approved_at=now.isoformat(),valid_until=(now+timedelta(minutes=5)).isoformat(),
        owner_locks=[str(root/'publication.lock')],maximum_objects=128,maximum_bytes=64*1024**2)
    approval['authorization_id']=identity(approval);authorization=separate/'approval.json'
    authorization.write_bytes(canonical(approval));authorization.chmod(0o600)
    expected={k:approval[k] for k in ('catalog_id','plan_id','roots_id','authorization_id')}
    return SimpleNamespace(root=root,catalog=catalog,plan=plan,unqualified=unqualified,ids=sorted(old),
        journal=journal,approval=approval,authorization=authorization,now=now,expected=expected,
        engine=engine,configured=configured,originals={r['path']:(root/r['path']).read_bytes() for r in catalog['objects']},current=current)


def run(c,lease,**kw):
    args=dict(catalog=c.catalog,plan=c.plan,object_ids=c.ids,authorization_path=c.authorization,
        journal_root=c.journal,owner_exclusion=lease,clock_now=lambda:c.now,
        verify_selection=lambda:dict(c.expected))
    args.update(kw);return c.engine.collect(**args)


def transaction(c):
    rows=list(c.journal.iterdir());assert len(rows)==1;return rows[0]


def restore(c,**kw):
    with archive_owner_exclusion(c.root) as lease:
        return c.engine.recover(transaction(c),store=c.root,owner_exclusion=lease,clock_now=lambda:c.now,**kw)


def stop_before_commit(phase,row):
    if phase=='before_commit':raise Stop()


def test_current_planner_is_refused_before_any_archive_or_journal_change(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(ValueError,match='qualified authorized'):run(c,lease,plan=c.unqualified)
    assert list(c.journal.iterdir())==[]
    assert c.originals=={r['path']:(c.root/r['path']).read_bytes() for r in c.catalog['objects']}


def test_commit_collects_only_selected_originals_and_keeps_current_controls(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:result=run(c,lease)
    assert result['status']=='committed' and set(result['collected_ids'])==set(c.ids)
    for row in c.catalog['objects']:
        if row['id'] in c.ids:assert not (c.root/row['path']).exists()
        else:assert (c.root/row['path']).read_bytes()==c.originals[row['path']]
    assert not list((transaction(c)/'data').iterdir())
    assert restore(c)==result
    assert capture(c.root)['current_id']==c.catalog['current_id']


@pytest.mark.parametrize('index',[0,1])
def test_custody_pair_or_surviving_dependent_cannot_be_split(case,index):
    c=case
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(ValueError,match='dependent|custody'):run(c,lease,object_ids=[c.ids[index]])
    assert list(c.journal.iterdir())==[]


@pytest.mark.parametrize('change',['expired','approval','catalog','roots','object_budget','byte_budget','locks'])
def test_unapproved_expired_wrong_or_over_budget_selection_does_not_mutate(case,change):
    c=case;a=c.approval
    if change=='expired':a['valid_until']=c.now.isoformat()
    elif change=='approval':a['approved']=False
    elif change=='catalog':a['catalog_id']='a'*64
    elif change=='roots':a['roots_id']='a'*64
    elif change=='object_budget':a['maximum_objects']=1
    elif change=='byte_budget':a['maximum_bytes']=1
    else:a['owner_locks']=[]
    a['authorization_id']=identity({k:v for k,v in a.items() if k!='authorization_id'})
    c.authorization.write_bytes(canonical(a))
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(ValueError):run(c,lease)
    assert list(c.journal.iterdir())==[]


def test_ended_owner_exclusion_is_not_a_collection_capability(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:pass
    with pytest.raises(ValueError,match='ended'):run(c,lease)
    assert list(c.journal.iterdir())==[]


def test_fresh_selection_refusal_precedes_any_journal_setup(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(ValueError,match='fresh complete'):run(c,lease,verify_selection=lambda:{})
    assert list(c.journal.iterdir())==[]


def test_changed_source_after_capture_is_refused(case):
    c=case;row=next(r for r in c.catalog['objects'] if r['id'] in c.ids);path=c.root/row['path']
    path.write_bytes(path.read_bytes()+b' ')
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(ValueError,match='changed'):run(c,lease)
    assert list(c.journal.iterdir())==[]


def test_uncommitted_restore_preserves_every_original_byte_and_is_idempotent(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(Stop):run(c,lease,hook=stop_before_commit)
    assert len(list((transaction(c)/'data').iterdir()))==2
    result=restore(c);assert result['status']=='rolled_back' and result['original_bytes_restored']
    assert c.originals=={r['path']:(c.root/r['path']).read_bytes() for r in c.catalog['objects']}
    assert restore(c)==result
    with pytest.raises(ValueError,match='changed'):revalidate(c.catalog)
    capture(c.root)


@pytest.mark.parametrize('kind',['expiry','approval_change','selection_change'])
def test_precommit_guard_change_leaves_recoverable_uncommitted_intent(case,kind):
    c=case;changed=[]
    def hook(phase,row):
        if phase=='file_staged' and not changed:
            changed.append(True)
            if kind=='expiry':c.now+=timedelta(minutes=6)
            elif kind=='approval_change':c.authorization.write_bytes(b'{}')
    def selection():return {} if kind=='selection_change' and changed else dict(c.expected)
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(ValueError):run(c,lease,hook=hook,verify_selection=selection)
    assert not (transaction(c)/'COMMIT.json').exists()
    assert restore(c)['status']=='rolled_back'


def test_callback_cannot_rewrite_detached_catalog_or_plan(case):
    c=case
    def selection():
        c.catalog['objects']=[];c.plan['collection_candidates']=[]
        return dict(c.expected)
    with archive_owner_exclusion(c.root) as lease:result=run(c,lease,verify_selection=selection)
    assert result['status']=='committed' and set(result['collected_ids'])==set(c.ids)


def test_conflicting_restore_destination_never_overwrites_new_bytes(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(Stop):run(c,lease,hook=stop_before_commit)
    intent=loads((transaction(c)/'INTENT.json').read_bytes());row=intent['rows'][0]
    path=c.root/row['path'];path.write_bytes(b'new conflicting original');path.chmod(0o600)
    staged={p.name:p.read_bytes() for p in (transaction(c)/'data').iterdir()}
    with pytest.raises(ValueError,match='conflicting'):restore(c)
    assert path.read_bytes()==b'new conflicting original'
    assert staged=={p.name:p.read_bytes() for p in (transaction(c)/'data').iterdir()}


def test_changed_quarantined_bytes_refuse_entire_recovery_batch(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(Stop):run(c,lease,hook=stop_before_commit)
    files=list((transaction(c)/'data').iterdir());files[-1].write_bytes(b'damaged')
    with pytest.raises(ValueError,match='changed'):restore(c)
    assert len(list((transaction(c)/'data').iterdir()))==2
    assert not (transaction(c)/'RESULT.json').exists()


def _child_status(pid):
    _,status=os.waitpid(pid,0)
    assert os.waitstatus_to_exitcode(status)==77


@pytest.mark.parametrize('phase',['intent_durable','file_staged','commit_durable','file_deleted'])
def test_real_process_loss_releases_lease_and_recovers_exact_decision(case,phase):
    c=case;pid=os.fork()
    if pid==0:
        try:
            def kill(at,row):
                if at==phase:os._exit(77)
            with archive_owner_exclusion(c.root) as lease:run(c,lease,hook=kill)
        except BaseException:os._exit(78)
        os._exit(79)
    _child_status(pid)
    result=restore(c)
    assert result['status']==('committed' if phase in ('commit_durable','file_deleted') else 'rolled_back')
    if result['status']=='rolled_back':
        assert c.originals=={r['path']:(c.root/r['path']).read_bytes() for r in c.catalog['objects']}
    assert restore(c)==result


@pytest.mark.parametrize('phase',['before_restore','file_restored'])
def test_recovery_itself_survives_real_process_loss(case,phase):
    c=case
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(Stop):run(c,lease,hook=stop_before_commit)
    pid=os.fork()
    if pid==0:
        try:
            def kill(at,row):
                if at==phase:os._exit(77)
            restore(c,hook=kill)
        except BaseException:os._exit(78)
        os._exit(79)
    _child_status(pid);assert restore(c)['status']=='rolled_back'
    assert c.originals=={r['path']:(c.root/r['path']).read_bytes() for r in c.catalog['objects']}


@pytest.mark.parametrize('fsync_number',[3,5])
def test_process_loss_during_metadata_write_or_rename_keeps_originals_recoverable(case,fsync_number):
    c=case;pid=os.fork()
    if pid==0:
        try:
            original=os.fsync;count=[0]
            def kill(fd):
                count[0]+=1
                if count[0]==fsync_number:os._exit(77)
                original(fd)
            os.fsync=kill
            with archive_owner_exclusion(c.root) as lease:run(c,lease)
        except BaseException:os._exit(78)
        os._exit(79)
    _child_status(pid);result=restore(c)
    assert result['status']==('setup_aborted' if fsync_number==3 else 'rolled_back')
    assert c.originals=={r['path']:(c.root/r['path']).read_bytes() for r in c.catalog['objects']}
    assert restore(c)==result


def test_committed_decision_recovers_after_authorization_expiry(case):
    c=case
    def stop(phase,row):
        if phase=='commit_durable':raise Stop()
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(Stop):run(c,lease,hook=stop)
    c.now+=timedelta(days=1)
    assert restore(c)['status']=='committed'


def test_terminal_result_cannot_replace_missing_commit_proof(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:run(c,lease)
    (transaction(c)/'COMMIT.json').unlink()
    with pytest.raises(ValueError,match='terminal'):restore(c)


def test_old_rollback_receipt_survives_later_authorized_collection(case):
    c=case
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(Stop):run(c,lease,hook=stop_before_commit)
    first=transaction(c);old=restore(c)
    c.catalog=capture(c.root)
    c.plan=protected_plan(c.catalog,now=c.now.isoformat(),lifecycle_policy=c.configured)
    for key in c.engine.QUALIFICATIONS:c.plan[key]=True
    c.plan['plan_id']=identity({k:v for k,v in c.plan.items() if k!='plan_id'})
    for key in ('catalog_id','plan_id','roots_id'):c.approval[key]=c.plan[key]
    c.approval['authorization_id']=identity({k:v for k,v in c.approval.items() if k!='authorization_id'})
    c.authorization.write_bytes(canonical(c.approval))
    c.expected={k:c.approval[k] for k in ('catalog_id','plan_id','roots_id','authorization_id')}
    with archive_owner_exclusion(c.root) as lease:
        assert run(c,lease)['status']=='committed'
        assert c.engine.recover(first,store=c.root,owner_exclusion=lease,clock_now=lambda:c.now)==old


def test_altered_staged_original_cannot_gain_a_durable_commit(case):
    c=case
    def corrupt(phase,row):
        if phase=='before_commit':next((transaction(c)/'data').iterdir()).write_bytes(b'corrupted original')
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(ValueError,match='changed'):run(c,lease,hook=corrupt)
    assert not (transaction(c)/'COMMIT.json').exists()


@pytest.mark.parametrize('change',['nested','unknown_entry','pending','unknown_quarantine'])
def test_unsafe_or_pending_journal_cannot_begin_a_new_transaction(case,change):
    c=case
    if change=='nested':
        c.journal=c.root/'journal';c.journal.mkdir(mode=0o700)
    elif change=='unknown_entry':(c.journal/'unrecognized').write_bytes(b'preserve this')
    else:
        def stop_after_intent(phase,row):
            if phase=='intent_durable':raise Stop()
        with archive_owner_exclusion(c.root) as lease:
            with pytest.raises(Stop):run(c,lease,hook=stop_after_intent)
        if change=='unknown_quarantine':(transaction(c)/'data/unrecognized').write_bytes(b'preserve this')
    with archive_owner_exclusion(c.root) as lease:
        reason={'nested':'separate','unknown_entry':'recognized','pending':'pending collection','unknown_quarantine':'bounded collection quarantine'}[change]
        with pytest.raises(ValueError,match=reason):run(c,lease)


def test_current_or_control_object_cannot_be_collected_even_in_bad_qualified_metadata(case):
    c=case;control=c.catalog['current_id']
    c.plan['collection_candidates'].append(control);c.plan['retained'].remove(control)
    c.plan['plan_id']=identity({k:v for k,v in c.plan.items() if k!='plan_id'})
    c.approval['plan_id']=c.plan['plan_id']
    c.approval['authorization_id']=identity({k:v for k,v in c.approval.items() if k!='authorization_id'})
    c.authorization.write_bytes(canonical(c.approval))
    c.expected={k:c.approval[k] for k in ('catalog_id','plan_id','roots_id','authorization_id')}
    with archive_owner_exclusion(c.root) as lease:
        with pytest.raises(ValueError,match='dependent|namespace'):run(c,lease,object_ids=[control])
    assert list(c.journal.iterdir())==[]
