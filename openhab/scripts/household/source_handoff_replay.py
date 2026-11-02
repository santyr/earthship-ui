"""One bounded original-producer physical replay; no forecast or source fallback."""
from pathlib import Path
from hashlib import sha256
import os, subprocess, time, uuid
from .codec import canonical,loads,identity
from .source_handoff import validate,producer_runtime,verify_runtime_files

REQUEST='earthship-original-power-replay-request/v1'
REPLY='earthship-original-power-replay-reply/v1'
MAX_BYTES=1048576
_SEAL=object()


class OriginalPowerReplay:
    __slots__=('_content','_handoff_id','_seal')
    def __init__(self,*a,**kw):raise TypeError('prepare a verified original power replay')
    def __setattr__(self,*a):raise AttributeError('original power replay is immutable')
    def receipt_for(self,document):
        if getattr(self,'_seal',None) is not _SEAL:raise ValueError('sealed original power replay required')
        value=loads(self._content)
        if (self._handoff_id is None or document['handoff_id']!=self._handoff_id or value['producer']!=document['producer']
                or canonical(value['receipt'])!=canonical(document['sources']['power_receipt'])):
            raise ValueError('original power replay input differs')
        return value['receipt']
    def receipt_copy(self):
        if getattr(self,'_seal',None) is not _SEAL:raise ValueError('sealed original power replay required')
        return loads(self._content)['receipt']
    def evidence(self):
        if getattr(self,'_seal',None) is not _SEAL:raise ValueError('sealed original power replay required')
        v=loads(self._content)
        return {**{k:x for k,x in v.items() if k!='receipt'},'receipt_sha256':v['receipt']['receipt_sha256'],
            'handoff_id':self._handoff_id}


def prepare(document,*,guard,deadline=None):
    document=validate(document)
    return _replay_receipt(producer=document['producer'],code_revision=document['code_revision'],
        receipt=document['sources']['power_receipt'],handoff_id=document['handoff_id'],guard=guard,deadline=deadline)


def replay_receipt(*,producer,code_revision,receipt,guard,deadline=None):
    """Retrospective receipt qualification; cannot authorize a live handoff."""
    return _replay_receipt(producer=producer,code_revision=code_revision,receipt=receipt,
        handoff_id=None,guard=guard,deadline=deadline)


def _replay_receipt(*,producer,code_revision,receipt,handoff_id,guard,deadline):
    from household_cycle_deploy import verify_stage
    from household_native_family import selected_interpreter
    producer=loads(canonical(producer));receipt=loads(canonical(receipt));stage=Path(producer['stage'])
    document=dict(producer=producer,code_revision=code_revision,sources={'power_receipt':receipt})
    verify_stage(stage,expected_deployment_sha256=producer['deployment_sha256']);guard()
    runtime=producer_runtime(document,stage=stage)
    interpreter=selected_interpreter(stage,deployment_sha256=producer['deployment_sha256'],guard=guard)
    if interpreter is None:raise ValueError('explicit pinned original interpreter required')
    entry=Path(__file__).resolve().parents[1]/'household_source_replay_child.py'
    entry_raw=entry.read_bytes()
    if not 1<=len(entry_raw)<=65536:raise ValueError('bounded fixed physical adapter required')
    request=dict(schema=REQUEST,producer=producer,interpreter=interpreter,code_revision=document['code_revision'],
        receipt=document['sources']['power_receipt'],adapter_sha256=sha256(entry_raw).hexdigest(),nonce=uuid.uuid4().hex)
    encoded=canonical(request)
    if len(encoded)>MAX_BYTES:raise ValueError('bounded original power request required')
    guard();left=min(25.,25. if deadline is None else deadline-time.monotonic())
    if left<=0:raise TimeoutError('original physical replay opportunity elapsed')
    import earthship_energy.power_evidence as companion
    env={**os.environ,'PYTHONPATH':str(stage/'sources/openhab/scripts')+':'+str(Path(companion.__file__).resolve().parents[1]),
        'PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
    bootstrap="import sys,runpy;sys.path.insert(0,sys.argv[1]);runpy.run_path(sys.argv[2],run_name='__main__')"
    run=subprocess.run([interpreter['path'],'-B','-c',bootstrap,str(stage/'sources/openhab/scripts'),str(entry)],
        cwd=stage,env=env,input=encoded,capture_output=True,timeout=left)
    guard()
    if len(run.stdout)>MAX_BYTES or len(run.stderr)>4096 or run.returncode:
        raise ValueError('original physical producer process refused')
    reply=loads(run.stdout)
    fields={'schema','request_sha256','nonce','producer','interpreter','adapter_sha256','runtime_manifest',
        'module_paths','python_version','receipt','automatic_actuation','reply_sha256'}
    if (not isinstance(reply,dict) or set(reply)!=fields or reply['schema']!=REPLY
            or reply['request_sha256']!=identity(request) or reply['nonce']!=request['nonce']
            or reply['producer']!=producer or reply['interpreter']!=interpreter
            or reply['adapter_sha256']!=request['adapter_sha256'] or reply['runtime_manifest']!=runtime
            or reply['automatic_actuation'] is not False
            or reply['reply_sha256']!=identity({k:v for k,v in reply.items() if k!='reply_sha256'})
            or canonical(reply['receipt'])!=canonical(request['receipt'])):
        raise ValueError('original physical reply binding differs')
    modules=reply['module_paths']
    expected={'household.power_snapshot':'household/power_snapshot.py','household.snapshot':'household/snapshot.py',
        'household_pipeline':'household_pipeline.py','household_snapshot':'household_snapshot.py'}
    if modules!={k:str(stage/'sources/openhab/scripts'/v) for k,v in expected.items()}:
        raise ValueError('original physical imports differ')
    if entry.read_bytes()!=entry_raw:raise ValueError('physical replay adapter changed')
    verify_stage(stage,expected_deployment_sha256=producer['deployment_sha256'])
    if selected_interpreter(stage,deployment_sha256=producer['deployment_sha256'],guard=guard)!=interpreter:
        raise ValueError('original interpreter selection changed')
    verify_runtime_files(runtime,stage=stage,deployment_sha256=producer['deployment_sha256']);guard()
    value=object.__new__(OriginalPowerReplay)
    object.__setattr__(value,'_content',canonical(reply));object.__setattr__(value,'_handoff_id',handoff_id)
    object.__setattr__(value,'_seal',_SEAL)
    return value
