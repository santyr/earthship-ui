#!/usr/bin/env python3
"""Run the current score kernel against a matching retained forecast producer."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime
from uuid import uuid4
import argparse,json,os,stat,subprocess,sys,time


def select_source_root(forecast,roots):
    manifest=forecast['runtime_manifest'];required={k:v for k,v in manifest.items() if k.startswith(('openhab/','scripts/'))}
    component=forecast.get('schema')=='earthship-household-calibrated-energy-receipt/v2'
    entry='component_household_receipt.py' if component else 'household_calibrated_energy.py'
    if 'openhab/scripts/'+entry not in required:raise ValueError('original calibrated producer manifest required')
    adapter=None
    if component:
        try:adapter=forecast['inputs']['context']['adapter_source_sha256']
        except (KeyError,TypeError):raise ValueError('original component producer adapter identity required') from None
        if not isinstance(adapter,str) or len(adapter)!=64 or any(c not in '0123456789abcdef' for c in adapter):
            raise ValueError('original component producer adapter identity required')
    for selected in roots:
        root=Path(selected['root'] if isinstance(selected,dict) else selected)
        try:
            info=root.lstat()
            if not root.is_absolute() or root.resolve()!=root or not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o022:continue
            matched=True
            for name,digest in required.items():
                if '..' in Path(name).parts:raise ValueError('resolved producer source required')
                path=root/name;info=path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o022 or info.st_size>2*1024**2 or path.resolve()!=path or sha256(path.read_bytes()).hexdigest()!=digest:
                    matched=False;break
            if matched and component:
                # A small numerical manifest can match multiple releases while
                # the frozen context binds a different complete adapter package.
                from weather_learning.source_bundle import capture_sources
                from household.codec import identity
                try:actual=identity({name:sha256(raw).hexdigest() for name,raw in capture_sources(root).items()})
                except (OSError,ValueError):continue
                if actual!=adapter:continue
            if matched:return root
        except FileNotFoundError:continue
    raise ValueError('matching retained numerical producer unavailable')


def require_producer_binding(replay,root,*,component=False):
    actual=Path(replay.__globals__['__file__']).resolve()
    if actual!=Path(root)/'openhab/scripts'/('component_household_receipt.py' if component else 'household_calibrated_energy.py'):raise ValueError('numerical replay bound to a different producer')


def equivalent_root_identity(root):
    """Exact bounded full-file closure, including configuration, without imports."""
    from household.codec import identity
    root=Path(root);pending=[root];manifest={};directories=[];files=[];entries=0;total=0
    def signature(info):return (info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError('resolved original equivalent root required')
    private_root=stat.S_IMODE(root.lstat().st_mode)&0o077==0
    while pending:
        directory=pending.pop();info=directory.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or
            info.st_mode&0o022 and (directory==root or not private_root)):
            raise ValueError('owned protected equivalent root required')
        directories.append((directory,signature(info)))
        with os.scandir(directory) as stream:
            for entry in stream:
                entries+=1
                if entries>1000:raise ValueError('bounded equivalent source closure required')
                path=Path(entry.path);before=path.lstat()
                if stat.S_ISDIR(before.st_mode):pending.append(path);continue
                if (not stat.S_ISREG(before.st_mode) or before.st_uid!=os.getuid() or before.st_mode&0o022 or
                    not 0<=before.st_size<=1024**2 or path.resolve()!=path):
                    raise ValueError('original equivalent source/configuration file required')
                fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
                try:
                    opened=os.fstat(fd)
                    if signature(opened)!=signature(before):raise ValueError('equivalent source changed before read')
                    with os.fdopen(fd,'rb',closefd=False) as f:raw=f.read(1024**2+1)
                    if len(raw)!=before.st_size or signature(os.fstat(fd))!=signature(before) or signature(path.lstat())!=signature(before):
                        raise ValueError('equivalent source changed during read')
                finally:os.close(fd)
                total+=len(raw)
                if total>16*1024**2:raise ValueError('bounded equivalent source bytes required')
                manifest[str(path.relative_to(root))]=sha256(raw).hexdigest();files.append((path,signature(before)))
    if not manifest or any(signature(p.lstat())!=sig for p,sig in directories+files):
        raise ValueError('original equivalent closure changed')
    return identity(manifest)


def _registry_config():return Path.home()/'.config/earthship-weather'


def _producer_records():
    from household_observation import _private_file
    result=[];aliases={};config=_registry_config();original=None
    try:
        registry=config/'calibrated-producers.json';original=_private_file(registry,32768);value=json.loads(original[0])
        version=value.get('schema') if isinstance(value,dict) else None
        if (not isinstance(value,dict) or set(value)!={'schema','roots'} or version not in tuple('earthship-calibrated-producers/v'+str(i) for i in (1,2,3)) or
            not isinstance(value['roots'],list) or len(value['roots'])>32):raise ValueError('bounded explicit producer registry required')
        if version=='earthship-calibrated-producers/v1' and any(not isinstance(r,str) for r in value['roots']):raise ValueError('original v1 producer roots required')
        names=set();alias_rows=[]
        for row in value['roots']:
            if version!='earthship-calibrated-producers/v3':result.append(row);continue
            fields={'root','python_path','python_sha256'}
            if not isinstance(row,dict) or set(row) not in (fields,fields|{'equivalent_roots','source_identity'}):
                raise ValueError('closed equivalent producer authority required')
            ref={k:row[k] for k in fields};name=row['root']
            if not isinstance(name,str) or name in names:raise ValueError('unique canonical producer root required')
            names.add(name);result.append(ref)
            if 'equivalent_roots' in row:
                extra=row['equivalent_roots'];pin=row['source_identity']
                if (not isinstance(extra,list) or not 1<=len(extra)<=32 or any(not isinstance(n,str) for n in extra) or
                    not isinstance(pin,str) or len(pin)!=64 or any(c not in '0123456789abcdef' for c in pin)):
                    raise ValueError('bounded identified equivalent roots required')
                alias_rows.append((ref,extra,pin))
        for ref,extra,pin in alias_rows:
            if equivalent_root_identity(ref['root'])!=pin:raise ValueError('canonical equivalent source changed')
            for alias in extra:
                if alias in names or len(aliases)>=32:raise ValueError('unique bounded interpreter aliases required')
                if equivalent_root_identity(alias)!=pin:raise ValueError('alias source/configuration differs from canonical authority')
                names.add(alias);aliases[alias]=ref
        if _private_file(registry,32768)!=original:raise ValueError('producer registry changed during read')
    except FileNotFoundError:
        if original is not None:raise ValueError('registered equivalent source or registry disappeared') from None
    try:
        text=_private_file(config/'calibrated-energy.env',16384)[0].decode()
        for line in text.splitlines():
            key,sep,value=line.partition('=')
            if key=='EARTHSHIP_CALIBRATED_ENERGY_ROOT':result.append(value.strip().strip('"\''))
    except FileNotFoundError:pass
    result.append(str(Path(__file__).resolve().parents[2]));paths=[]
    for value in result:
        if isinstance(value,dict):
            if set(value)!={'root','python_path','python_sha256'}:raise ValueError('closed retained producer environment required')
            p=Path(value['root'])
        else:p=Path(value)
        if not p.is_absolute() or p.resolve()!=p:raise ValueError('resolved retained producer root required')
        if not any(p==Path(r['root'] if isinstance(r,dict) else r) for r in paths):paths.append(value)
    return paths,aliases


def producer_roots():
    """At most 32 canonical registry authorities; aliases add no numerical search."""
    return _producer_records()[0]


def producer_interpreter(root,*,roots=None):
    root=Path(root)
    if roots is None:records,aliases=_producer_records()
    else:records,aliases=roots,{}
    selected=next((ref for ref in records if isinstance(ref,dict) and Path(ref['root'])==root),None)
    if selected is None:selected=aliases.get(str(root))
    if selected is not None:
        ref=selected
        if set(ref)!={'root','python_path','python_sha256'}:raise ValueError('closed original producer interpreter required')
        path=Path(ref['python_path'])
        if not path.is_absolute() or path.parent.resolve()!=path.parent:raise ValueError('resolved original producer interpreter required')
        binary=path.resolve()
        if binary.stat().st_size>128*1024**2 or sha256(binary.read_bytes()).hexdigest()!=ref['python_sha256']:
            raise ValueError('original producer interpreter bytes differ')
        return str(path)
    return '/usr/bin/python3'



def model_operation(*,producer_root,mode,inputs,state,deadline,guard):
    from household_native_training import save,directory
    from household_observation import _private_file
    state=directory(state);nonce=uuid4().hex;request=state/('.model-request-'+nonce+'.json');result=state/('.model-result-'+nonce+'.json')
    body=dict(inputs)
    if 'assessed_at' in body:body['assessed_at']=body['assessed_at'].isoformat()
    request_bytes=len(json.dumps(body,allow_nan=False).encode())
    if request_bytes>16*1024**2:raise ValueError('bounded model operation request required')
    guard()
    interpreter=producer_interpreter(producer_root)
    if inputs['forecast'].get('schema')=='earthship-household-calibrated-energy-receipt/v2' and interpreter=='/usr/bin/python3':raise ValueError('supported explicitly pinned component producer environment required')
    from component_household_worker import capacity
    # Admit request, bounded result plus atomic staging/diagnostic headroom
    # against the existing owner quota before allocating operation scratch.
    capacity(state.parent,request_bytes+10*1024**2+65536,guard=guard,write_buckets=('outcomes',))
    guard();left=deadline-time.monotonic()-5
    if left<1:raise TimeoutError('retained model operation deadline elapsed')
    save(request,body)
    try:
        guard();left=deadline-time.monotonic()-5
        if left<1:raise TimeoutError('retained model operation deadline elapsed')
    except BaseException:
        # No child has started; only this operation's new request is scratch.
        request.unlink(missing_ok=True)
        raise
    args=[interpreter,str(Path(__file__).resolve()),'--child','--producer-root',str(producer_root),'--outcomes',str(Path(__file__).with_name('household_calibrated_outcomes.py')),'--mode',mode,'--request',str(request),'--result',str(result)]
    completed=None
    try:
        completed=subprocess.run(args,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,timeout=left)
        if len(completed.stdout)+len(completed.stderr)>32768:raise ValueError('bounded model operation diagnostics required')
        guard()
        if completed.returncode:raise ValueError('retained numerical producer operation refused')
        value=json.loads(_private_file(result,5*1024**2)[0])
    except Exception as error:
        try:_retain_operation_failure(state=state,request=request,result=result,producer_root=producer_root,interpreter=interpreter,mode=mode,error=error,completed=completed)
        except Exception as evidence_error:error.add_note('Failure evidence could not be retained: '+type(evidence_error).__name__)
        raise
    request.unlink();result.unlink();return value


def _retain_operation_failure(*,state,request,result,producer_root,interpreter,mode,error,completed):
    """Pin bounded failure originals; no TTL, replay or collection authority."""
    from datetime import timezone
    from household.codec import canonical,identity
    from household_observation import _private_file
    from household_ac_load_store import _immutable
    from household_native_training import save
    raw=_private_file(request,16*1024**2)[0]
    result_ref=None
    try:
        info=result.lstat()
        if info.st_size<=5*1024**2:
            result_raw=_private_file(result,5*1024**2)[0]
            result_ref=dict(path=str(result),bytes=len(result_raw),bytes_sha256=sha256(result_raw).hexdigest(),status='retained_original')
        else:result_ref=dict(path=str(result),bytes=info.st_size,bytes_sha256=None,status='unqualified_oversized_original')
    except FileNotFoundError:pass
    stderr=b'' if completed is None else completed.stderr
    record=dict(schema='earthship-model-operation-failure/v1',recorded_at=datetime.now(timezone.utc).isoformat(),mode=mode,
        producer_root=str(producer_root),interpreter=interpreter,error_type=type(error).__name__,
        returncode=None if completed is None else completed.returncode,request_path=str(request),request_bytes=len(raw),request_sha256=sha256(raw).hexdigest(),
        result=result_ref,diagnostic=stderr.decode(errors='replace')[-8192:],lifecycle_qualified=False,execution_authorized=False,automatic_actuation=False)
    record['failure_id']=identity(record);encoded=canonical(record)
    if len(encoded)>32768:raise ValueError('bounded model failure evidence required')
    pin=sha256(encoded).hexdigest();path=state/(pin+'.model-operation-failure-v1.json');_immutable(path,encoded)
    if _private_file(path,32768)[0]!=encoded:raise ValueError('failure evidence readback differs')
    save(state/'last-model-operation-error.json',dict(record,failure_path=str(path),failure_sha256=pin))



def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--child',action='store_true',required=True)
    for name in ('producer-root','outcomes','request','result'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--mode',choices=('origin','score'),required=True);a=p.parse_args(argv)
    # Insert the producer before any model imports. run_path executes the
    # current outside-model score kernel, whose numerical imports then bind
    # to the original immutable producer. No fitting or action API is called.
    sys.path.insert(0,str(a.producer_root/'openhab/scripts'))
    from household_observation import _private_file
    from household_native_training import save
    import runpy
    data=json.loads(_private_file(a.request,16*1024**2)[0]);select_source_root(data['forecast'],[a.producer_root])
    kernel=runpy.run_path(str(a.outcomes),run_name='earthship_current_calibrated_score')
    component=data['forecast'].get('schema')=='earthship-household-calibrated-energy-receipt/v2'
    if component:
        from component_household_receipt import replay as numerical_replay
        require_producer_binding(numerical_replay,a.producer_root,component=True)
    else:require_producer_binding(kernel['replay'],a.producer_root)
    if a.mode=='origin':
        original=kernel['replay_original'](data['forecast'],energy=data['energy'],plan=data['plan'],profiled=data['profiled'])
        value=kernel['_predictions'](original,data['plan'],data['profiled'])
    else:
        data['assessed_at']=datetime.fromisoformat(data['assessed_at']);value=kernel['seal_outcomes'](**data)
    save(a.result,value);return 0

if __name__=='__main__':raise SystemExit(main())
