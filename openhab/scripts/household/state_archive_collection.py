"""Bounded archive collection transactions, after separate authority qualification.

Current protected plans are intentionally ineligible. No policy approval, live
consumer completeness, database drain or operating collector is supplied here.
Callers must keep the existing complete owner exclusion through this protocol.
"""
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
import ctypes,os,re
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_archive_catalog import snapshot_catalog,catalog_rows,revalidate,signature,BUCKETS,NAME,MAX_FILE
from .state_archive_exclusion import OwnerExclusion
from household_observation import _directory,_private_file
from household_ac_load_store import _immutable

MAX_BATCH=128
MAX_BATCH_BYTES=64*1024**2
MAX_METADATA=262144
MAX_TRANSACTIONS=128
MAX_JOURNAL_BYTES=16*1024**2
DISK_RESERVE=32*1024**2
AUTH_SCHEMA='earthship-archive-collection-authorization/v1'
INTENT_SCHEMA='earthship-archive-collection-intent/v1'
DECISION_SCHEMA='earthship-archive-collection-decision/v1'
RESULT_SCHEMA='earthship-archive-collection-result/v1'
QUALIFICATIONS=('execution_authorized','live_root_inventory_qualified',
    'external_consumer_inventory_qualified','lifecycle_qualified','lifecycle_policy_operationally_selected')


def _now():return datetime.now(timezone.utc)
def _sealed(body,key):return {**body,key:identity(body)}
def _copy(value):
    raw=canonical(value)
    if len(raw)>MAX_FILE:raise ValueError('bounded detached collection metadata required')
    return loads(raw)
def _instant(value):return clock(value.isoformat() if isinstance(value,datetime) else value)


def _read_metadata(path,schema,key):
    raw,_=_private_file(path,MAX_METADATA);value=loads(raw)
    if (canonical(value)!=raw or value.get('schema')!=schema
            or value.get(key)!=identity({k:v for k,v in value.items() if k!=key})):
        raise ValueError('original collection metadata required')
    return value


def _write(path,value):
    raw=canonical(value)
    if len(raw)>MAX_METADATA:raise ValueError('collection metadata budget exhausted')
    _immutable(path,raw)


def _fsync(directory):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def _rename(source,destination):
    """Atomic two-directory rename with no destination replacement."""
    rename=getattr(ctypes.CDLL(None,use_errno=True),'renameat2',None)
    if rename is None:raise ValueError('no-clobber collection rename unavailable')
    rename.argtypes=(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint)
    rename.restype=ctypes.c_int
    left=os.open(source.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        right=os.open(destination.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            if rename(left,os.fsencode(source.name),right,os.fsencode(destination.name),1):
                code=ctypes.get_errno();raise OSError(code,os.strerror(code))
            os.fsync(left);os.fsync(right)
        finally:os.close(right)
    finally:os.close(left)


def _original(path,row,*,exact=False):
    before=signature(path)
    # Rename may change ctime; the original inode, owner, mode, single link,
    # size, mtime and every byte must survive quarantine and restoration.
    if before[:7]!=row['signature'][:7] or exact and before!=row['signature']:
        raise ValueError('collection original signature changed')
    raw,_=_private_file(path,MAX_FILE)
    if signature(path)!=before or len(raw)!=row['bytes'] or sha256(raw).hexdigest()!=row['bytes_sha256']:
        raise ValueError('collection original bytes changed')
    return before


def _exists(path):return path.exists() or path.is_symlink()


def _exclusion(lease,store,locks):
    if type(lease) is not OwnerExclusion:raise ValueError('live archive owner exclusion required')
    lease.require(store/'publication.lock')
    for name in locks:lease.require(Path(name))


def _journal_location(root,store):
    if not store.is_absolute() or store.resolve()!=store:raise ValueError('literal original collection store required')
    if (not root.is_absolute() or root.resolve()!=root or root==store
            or root.is_relative_to(store) or store.is_relative_to(root)):
        raise ValueError('separate literal collection journal required')
    root_id=_directory(root)
    if root_id[0]!=_directory(store)[0]:raise ValueError('same-filesystem collection journal required')
    return root_id


def _journal(root,store,guard):
    root_id=_journal_location(root,store)
    directories=[];total=0
    for path in root.iterdir():
        guard()
        if len(directories)>=MAX_TRANSACTIONS or not re.fullmatch('[a-f0-9]{32}',path.name):
            raise ValueError('bounded recognized collection journal required')
        _directory(path);directories.append(path)
        for number,child in enumerate(path.iterdir()):
            guard()
            if number>=16:raise ValueError('collection transaction entry budget exhausted')
            if child.name=='data':
                _directory(child)
                for n,p in enumerate(child.iterdir()):
                    guard()
                    if n>=MAX_BATCH or not re.fullmatch('[a-f0-9]{64}\\.bin',p.name):
                        raise ValueError('bounded collection quarantine required')
            elif child.name in ('INTENT.json','COMMIT.json','RESULT.json') or re.fullmatch(r'\.load-original-[a-f0-9]{32}',child.name):
                raw,_=_private_file(child,MAX_METADATA);total+=len(raw)
            else:raise ValueError('unknown collection journal entry')
    if total+3*MAX_METADATA>MAX_JOURNAL_BYTES:raise ValueError('collection journal byte budget exhausted')
    return root_id,directories


def _authorization(path,plan,catalog,now):
    raw,sig=_private_file(path,16384);value=loads(raw)
    fields={'schema','authorization_id','catalog_id','plan_id','roots_id','lifecycle_policy_id',
        'approved','approved_at','valid_until','owner_locks','maximum_objects','maximum_bytes'}
    if (set(value)!=fields or canonical(value)!=raw or value['schema']!=AUTH_SCHEMA
            or value['authorization_id']!=identity({k:v for k,v in value.items() if k!='authorization_id'})
            or value['approved'] is not True):raise ValueError('explicit original collection approval required')
    for key in ('plan_id','roots_id','lifecycle_policy_id'):
        if (not isinstance(value[key],str) or not DIGEST.fullmatch(value[key])
                or value[key]!=plan.get(key)):raise ValueError('same approved collection selection required')
    if value['catalog_id']!=catalog['catalog_id']:raise ValueError('same approved archive catalog required')
    start,end=_instant(value['approved_at']),_instant(value['valid_until'])
    if (not _instant(plan['assessed_at'])<=start<=now<end
            or not 0<(end-start).total_seconds()<=3600):raise ValueError('current bounded collection approval required')
    for key,maximum in [('maximum_objects',MAX_BATCH),('maximum_bytes',MAX_BATCH_BYTES)]:
        if type(value[key]) is not int or not 1<=value[key]<=maximum:raise ValueError('bounded collection approval required')
    locks=value['owner_locks']
    if (not isinstance(locks,list) or not 1<=len(locks)<=16 or len(set(locks))!=len(locks)
            or locks!=sorted(locks) or any(not isinstance(p,str) or not Path(p).is_absolute() or Path(p).resolve()!=Path(p) for p in locks)
            or str(Path(catalog['store'])/'publication.lock') not in locks):
        raise ValueError('explicit complete original owner locks required')
    return value,raw,sig


def collect(*,catalog,plan,object_ids,authorization_path,journal_root,owner_exclusion,
            verify_selection,clock_now=_now,guard=lambda:None,hook=lambda phase,row:None):
    """Commit one qualified, dependency-closed batch; leave recoverable intent on failure.

    verify_selection must freshly verify all external consumer/lifecycle approval
    proofs while the existing exclusion remains live, returning their exact
    catalog/plan/roots/authorization IDs. This engine does not discover those roots.
    """
    catalog=snapshot_catalog(catalog);plan=_copy(plan)
    if not isinstance(object_ids,list) or not 1<=len(object_ids)<=MAX_BATCH:
        raise ValueError('explicit eligible bounded collection batch required')
    ids=list(object_ids)
    if (plan.get('plan_id')!=identity({k:v for k,v in plan.items() if k!='plan_id'})
            or plan.get('catalog_id')!=catalog['catalog_id'] or plan.get('automatic_actuation') is not False
            or any(plan.get(k) is not True for k in QUALIFICATIONS)):
        raise ValueError('qualified authorized collection selection required')
    if (not 1<=len(ids)<=MAX_BATCH or len(set(ids))!=len(ids)
            or any(not isinstance(i,str) or not DIGEST.fullmatch(i) for i in ids)
            or not set(ids)<=set(plan['collection_candidates']) or set(ids)&set(plan['retained'])):
        raise ValueError('explicit eligible bounded collection batch required')
    store=Path(catalog['store']);journal_root=Path(journal_root);authorization_path=Path(authorization_path)
    _journal_location(journal_root,store)
    if not authorization_path.is_absolute() or authorization_path.resolve()!=authorization_path:
        raise ValueError('literal private collection approval required')
    approval,approval_raw,approval_sig=_authorization(authorization_path,plan,catalog,_instant(clock_now()))
    if len(ids)>approval['maximum_objects']:raise ValueError('approved collection object budget exceeded')
    expected={k:approval[k] for k in ('catalog_id','plan_id','roots_id','authorization_id')}
    def verify():
        guard();_exclusion(owner_exclusion,store,approval['owner_locks'])
        if not _instant(approval['approved_at'])<=_instant(clock_now())<_instant(approval['valid_until']):
            raise ValueError('collection approval expired')
        if _private_file(authorization_path,16384)!=(approval_raw,approval_sig):raise ValueError('collection approval changed')
        if verify_selection()!=expected:raise ValueError('fresh complete collection selection differs')
        _exclusion(owner_exclusion,store,approval['owner_locks'])
    verify();revalidate(catalog,guard=verify)
    chosen={};wanted=set(ids)
    for row in catalog_rows(catalog,guard=verify):
        if row['id'] in wanted:chosen[row['id']]=row
        if set(row['dependencies'])&wanted and row['id'] not in wanted:
            raise ValueError('collection batch leaves a surviving dependent')
    if set(chosen)!=wanted:raise ValueError('complete original collection rows required')
    for pair in plan.get('confirmation_custody_pairs',[]):
        members={pair['state_object_id'],pair['confirmation_object_id']}
        if members&wanted and not members<=wanted:raise ValueError('whole confirmation custody batch required')
    rows=[]
    for row in sorted(chosen.values(),key=lambda r:r['path']):
        path=Path(row['path'])
        if (len(path.parts)!=2 or path.parts[0] not in BUCKETS or not NAME.fullmatch(path.name)
                or row['signature'][4]!=1):
            raise ValueError('immutable collection namespace required, never current/control files')
        _original(store/path,row,exact=True)
        rows.append({k:row[k] for k in ('id','path','bytes','bytes_sha256','signature')})
    if sum(r['bytes'] for r in rows)>approval['maximum_bytes']:raise ValueError('approved collection byte budget exceeded')
    root_id,existing=_journal(journal_root,store,verify)
    if len(existing)>=MAX_TRANSACTIONS:raise ValueError('collection transaction count budget exhausted')
    for path in existing:
        if not _exists(path/'RESULT.json'):raise ValueError('pending collection requires recovery first')
        result=_read_metadata(path/'RESULT.json',RESULT_SCHEMA,'result_id')
        if result['status'] not in ('rolled_back','committed','setup_aborted') or any((path/'data').iterdir()):
            raise ValueError('collection journal not terminal')
        if result['status']=='setup_aborted':
            if result['store']!=str(store):raise ValueError('one original store per collection journal required')
        elif _read_metadata(path/'INTENT.json',INTENT_SCHEMA,'intent_id')['store']!=str(store):
            raise ValueError('one original store per collection journal required')
    free=os.statvfs(journal_root);available=free.f_bavail*free.f_frsize
    if available<DISK_RESERVE+3*MAX_METADATA:raise ValueError('collection journal disk reserve unavailable')
    verify();revalidate(catalog,guard=verify)
    transaction=journal_root/uuid4().hex;transaction.mkdir(mode=0o700);(transaction/'data').mkdir(mode=0o700)
    _fsync(transaction);_fsync(journal_root)
    intent=_sealed(dict(schema=INTENT_SCHEMA,transaction_id=transaction.name,store=str(store),
        store_identity=list(_directory(store)),journal_identity=list(root_id),
        transaction_identity=list(_directory(transaction)),data_identity=list(_directory(transaction/'data')),
        created_at=_instant(clock_now()).isoformat(),authorization=approval,rows=rows), 'intent_id')
    _write(transaction/'INTENT.json',intent);hook('intent_durable',None)
    def guarded():
        verify();_locations(transaction,intent,store)
    for row in rows:
        guarded();hook('before_stage',_copy(row));guarded()
        source=store/row['path'];_original(source,row,exact=True)
        _rename(source,transaction/'data'/(row['id']+'.bin'));hook('file_staged',_copy(row))
    guarded()
    for row in rows:
        if _exists(store/row['path']):raise ValueError('staged original unexpectedly reappeared')
        _original(transaction/'data'/(row['id']+'.bin'),row)
    hook('before_commit',None);guarded()
    # No callback runs between this final bounded byte check and the decision.
    # The complete owner exclusion remains held throughout.
    for row in rows:
        if _exists(store/row['path']):raise ValueError('staged original unexpectedly reappeared')
        _original(transaction/'data'/(row['id']+'.bin'),row)
    committed_at=_instant(clock_now())
    if not _instant(approval['approved_at'])<=committed_at<_instant(approval['valid_until']):
        raise ValueError('collection approval expired before decision')
    decision=_sealed(dict(schema=DECISION_SCHEMA,intent_id=intent['intent_id'],decision='commit',
        committed_at=committed_at.isoformat()),'decision_id')
    _write(transaction/'COMMIT.json',decision);hook('commit_durable',None)
    return recover(transaction,store=store,owner_exclusion=owner_exclusion,clock_now=clock_now,guard=guard,hook=hook)


def _locations(transaction,intent,store):
    if (str(store)!=intent['store'] or transaction.name!=intent['transaction_id']
            or list(_directory(store))!=intent['store_identity']
            or list(_directory(transaction.parent))!=intent['journal_identity']
            or list(_directory(transaction))!=intent['transaction_identity']
            or list(_directory(transaction/'data'))!=intent['data_identity']):
        raise ValueError('collection directory identity changed')
    allowed={r['id']+'.bin' for r in intent['rows']}
    if any(p.name not in allowed for p in (transaction/'data').iterdir()):raise ValueError('unexpected quarantine original')


def recover(transaction,*,store,owner_exclusion,clock_now=_now,guard=lambda:None,hook=lambda phase,row:None):
    """Restore precommit moves or finish a durable commit under renewed exclusion.

    A committed decision survives approval expiry. Never turn an uncommitted
    expired approval into a new commit. Recovery does not claim a current census.
    """
    transaction=Path(transaction);store=Path(store)
    if (not transaction.is_absolute() or transaction.resolve()!=transaction
            or not re.fullmatch('[a-f0-9]{32}',transaction.name)):
        raise ValueError('literal collection transaction required')
    if not _exists(transaction/'INTENT.json'):
        # Setup cannot move originals before the durable intent. Preserve any
        # interrupted immutable metadata writes; never infer a missing intent
        # from a directory that contains a decision or quarantined original.
        _exclusion(owner_exclusion,store,[]);_journal(transaction.parent,store,guard)
        if _exists(transaction/'RESULT.json'):
            result=_read_metadata(transaction/'RESULT.json',RESULT_SCHEMA,'result_id')
            if result['status']!='setup_aborted' or result['store']!=str(store):raise ValueError('missing collection intent')
            return result
        if (_exists(transaction/'COMMIT.json') or any((transaction/'data').iterdir())
                or any(p.name!='data' and not re.fullmatch(r'\.load-original-[a-f0-9]{32}',p.name) for p in transaction.iterdir())):
            raise ValueError('missing collection intent with possible archive mutation')
        result=_sealed(dict(schema=RESULT_SCHEMA,intent_id=None,transaction_id=transaction.name,store=str(store),
            status='setup_aborted',completed_at=_instant(clock_now()).isoformat(),automatic_actuation=False),'result_id')
        _write(transaction/'RESULT.json',result);return result
    intent=_read_metadata(transaction/'INTENT.json',INTENT_SCHEMA,'intent_id')
    approval=intent['authorization'];rows=intent['rows']
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_BATCH or len({r['id'] for r in rows})!=len(rows):
        raise ValueError('bounded distinct recovery originals required')
    # Do not trust path/row text merely because a metadata digest is consistent.
    for row in rows:
        path=Path(row['path'])
        if (set(row)!={'id','path','bytes','bytes_sha256','signature'} or len(path.parts)!=2
                or path.parts[0] not in BUCKETS or not NAME.fullmatch(path.name)
                or not isinstance(row['id'],str) or not DIGEST.fullmatch(row['id'])
                or not isinstance(row['bytes_sha256'],str) or not DIGEST.fullmatch(row['bytes_sha256'])
                or type(row['bytes']) is not int or not 0<=row['bytes']<=MAX_FILE
                or not isinstance(row['signature'],list) or len(row['signature'])!=8 or row['signature'][4]!=1):
            raise ValueError('original closed recovery row required')
    if sum(r['bytes'] for r in rows)>MAX_BATCH_BYTES:raise ValueError('bounded recovery byte budget required')
    def verify():
        guard();_exclusion(owner_exclusion,store,approval['owner_locks']);_locations(transaction,intent,store)
    verify()
    committed=_exists(transaction/'COMMIT.json');decision=None
    if committed:
        decision=_read_metadata(transaction/'COMMIT.json',DECISION_SCHEMA,'decision_id')
        if (decision['intent_id']!=intent['intent_id'] or decision['decision']!='commit'
                or not _instant(intent['created_at'])<=_instant(decision['committed_at'])<_instant(approval['valid_until'])):
            raise ValueError('original durable collection decision required')
    if _exists(transaction/'RESULT.json'):
        result=_read_metadata(transaction/'RESULT.json',RESULT_SCHEMA,'result_id')
        if (result['intent_id']!=intent['intent_id'] or any((transaction/'data').iterdir())
                or result['status']!=('committed' if committed else 'rolled_back')
                or result['decision_id']!=(None if decision is None else decision['decision_id'])
                or result['collected_ids']!=([r['id'] for r in rows] if committed else [])):
            raise ValueError('terminal collection result differs')
        # This is the dated immutable transaction receipt. A subsequent valid
        # transaction may collect restored files, or a writer may recreate an
        # original later. Neither makes this old transaction pending again.
        return result
    # Verify the entire batch before any recovery mutation. Conflict or changed
    # bytes leave every remaining original for explicit investigation.
    for row in rows:
        verify();source=store/row['path'];staged=transaction/'data'/(row['id']+'.bin')
        if _exists(source) and _exists(staged):raise ValueError('conflicting recovery original; never overwrite')
        if committed:
            if _exists(source):raise ValueError('committed original unexpectedly reappeared')
            if _exists(staged):_original(staged,row)
        else:
            if not _exists(source) and not _exists(staged):raise ValueError('uncommitted original missing')
            _original(staged if _exists(staged) else source,row)
    restored={}
    for row in rows:
        verify();staged=transaction/'data'/(row['id']+'.bin');source=store/row['path']
        if _exists(staged):
            _original(staged,row);hook('before_delete' if committed else 'before_restore',_copy(row));verify();_original(staged,row)
            if _exists(source):raise ValueError('recovery destination unexpectedly exists')
            if committed:staged.unlink();_fsync(staged.parent);hook('file_deleted',_copy(row))
            else:_rename(staged,source);hook('file_restored',_copy(row))
        if not committed:restored[row['id']]=_original(source,row)
    verify()
    result=_sealed(dict(schema=RESULT_SCHEMA,intent_id=intent['intent_id'],
        decision_id=None if decision is None else decision['decision_id'],
        status='committed' if committed else 'rolled_back',completed_at=_instant(clock_now()).isoformat(),
        collected_ids=[r['id'] for r in rows] if committed else [],restored_signatures=restored,
        original_bytes_restored=not committed,catalog_requires_recapture=True,
        qualification='completed_transaction_not_current_archive_inventory',
        automatic_actuation=False),'result_id')
    _write(transaction/'RESULT.json',result);return result
