"""Closed physical-receipt replay under the producer's original global imports."""
from pathlib import Path
from hashlib import sha256
import json, re, sys

MAX_BYTES=1048576
REQUEST='earthship-original-power-replay-request/v1'
REPLY='earthship-original-power-replay-reply/v1'


def main():
    raw=sys.stdin.buffer.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('bounded original power request required')
    request=json.loads(raw)
    if (not isinstance(request,dict) or set(request)!={'schema','producer','interpreter','code_revision','receipt','adapter_sha256','nonce'}
            or request['schema']!=REQUEST or not re.fullmatch('[0-9a-f]{32}',request['nonce'])):
        raise ValueError('closed original power request required')
    if sha256(Path(__file__).read_bytes()).hexdigest()!=request['adapter_sha256']:
        raise ValueError('fixed physical replay adapter differs')
    producer=request['producer'];interpreter=request['interpreter']
    if (not isinstance(producer,dict) or set(producer)!={'stage','deployment_sha256'}
            or not isinstance(interpreter,dict) or set(interpreter)!={'path','sha256'}
            or sys.executable!=interpreter['path']
            or sha256(Path(sys.executable).resolve().read_bytes()).hexdigest()!=interpreter['sha256']):
        raise ValueError('original interpreter or producer differs')
    stage=Path(producer['stage'])
    if not stage.is_absolute() or stage.resolve()!=stage:raise ValueError('resolved original stage required')
    def no_acquisition(event,args):
        if event.startswith('socket.') or event=='subprocess.Popen' or event in ('os.system','os.fork','os.posix_spawn'):
            raise ValueError('physical replay cannot acquire data or launch workers')
    sys.addaudithook(no_acquisition)
    from household.codec import canonical,loads,identity
    from household_observation import _private_file
    from household_pipeline import pipeline_runtime_manifest
    from household.power_snapshot import replay_power_snapshot
    import household.power_snapshot,household.snapshot,household_pipeline,household_snapshot
    modules=(household.power_snapshot,household.snapshot,household_pipeline,household_snapshot)
    if any(not Path(m.__file__).resolve().is_relative_to(stage/'sources') for m in modules):
        raise ValueError('original physical global imports required')
    deployment=_private_file(stage/'deployment.json',262144)
    owner=loads(deployment[0])
    if (sha256(deployment[0]).hexdigest()!=producer['deployment_sha256']
            or owner['stage']!=str(stage) or owner['code_revision']!=request['code_revision']):
        raise ValueError('original source deployment differs')
    runtime=pipeline_runtime_manifest(expanded=True,configured=True,measured=True)
    if runtime!=request['receipt']['runtime_manifest']:raise ValueError('original physical execution closure differs')
    receipt=replay_power_snapshot(request['receipt'],runtime_manifest=runtime)
    if canonical(receipt)!=canonical(request['receipt']):raise ValueError('original physical replay differs')
    if (receipt['snapshot']['code_revision']!=request['code_revision']
            or _private_file(stage/'deployment.json',262144)!=deployment
            or pipeline_runtime_manifest(expanded=True,configured=True,measured=True)!=runtime):
        raise ValueError('physical replay originals changed')
    reply=dict(schema=REPLY,request_sha256=identity(request),nonce=request['nonce'],producer=producer,
        interpreter=interpreter,adapter_sha256=request['adapter_sha256'],runtime_manifest=runtime,
        module_paths={m.__name__:str(Path(m.__file__).resolve()) for m in modules},
        python_version=sys.version,receipt=receipt,automatic_actuation=False)
    reply['reply_sha256']=identity(reply);encoded=canonical(reply)
    if len(encoded)>MAX_BYTES:raise ValueError('bounded original power reply required')
    sys.stdout.buffer.write(encoded+b'\n')


if __name__=='__main__':
    try:main()
    except Exception as error:
        sys.stderr.write(json.dumps({'status':'original_power_replay_refused','reason':type(error).__name__})+'\n')
        raise SystemExit(1)
