"""Bounded dispatch to a retained candidate's exact source and interpreter.

No observation/provider acquisition, model selection, registry mutation or archive
write. The caller supplies an explicit original marker pin and private scratch.
"""
from pathlib import Path
from hashlib import sha256
import os,stat,subprocess,tempfile
from .codec import canonical,loads,identity
from .state_archive_multiday import bind_multiday_candidates
from household_observation import _private_file,_directory
from household_snapshot import _read

# Allow both child source trees on disk during nested replay.
MAX_FORECAST_SCRATCH=16*1024**2
MAX_SCRATCH=2*MAX_FORECAST_SCRATCH
# Both retained child entry points set RLIMIT_FSIZE to this per-file limit.
CHILD_STREAM_FILE_BYTES = 2 * 1024**2
CHILD=r'''
from pathlib import Path
from hashlib import sha256
import sys,json,resource
resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
root=Path(sys.argv[1]);sys.path[:0]=[str(root/'openhab/scripts'),str(root/'companion')]
from household.codec import loads,canonical,identity
from household.multiday_receipt import replay
raw=(root/'RECEIPT.json').read_bytes();receipt=loads(raw);result=replay(receipt)
if canonical(result)!=raw:raise ValueError('original receipt canonical bytes differ')
manifest=receipt['runtime_manifest'];loaded=[]
names={Path(k).parts[2].removesuffix('.py') for k in manifest if k.startswith('openhab/scripts/')}
names.add('earthship_energy')
for name,module in list(sys.modules.items()):
 path=getattr(module,'__file__',None)
 if path and name.split('.')[0] in names:
  path=Path(path).resolve()
  if not path.is_relative_to(root):raise ValueError('project import outside retained source')
  key=path.relative_to(root).as_posix()
  if key not in manifest or sha256(path.read_bytes()).hexdigest()!=manifest[key]:raise ValueError('unbound retained project import')
  loaded.append(key)
print(canonical(dict(receipt_id=receipt['receipt_id'],candidate_id=receipt['candidate']['candidate_id'],runtime_id=identity(manifest),
 receipt_bytes_sha256=sha256(raw).hexdigest(),original_clocks_and_bytes_equal=True,loaded_project_modules=sorted(set(loaded)))).decode())
'''


def replay_retained_candidate(*,owner_store,marker_path,marker_sha256,interpreter,scratch,timeout_seconds=15,guard=lambda:None):
    if type(timeout_seconds) is not int or not 1<=timeout_seconds<=20:raise ValueError('bounded retained replay deadline required')
    workspace=Path(scratch)
    if not workspace.is_absolute() or workspace.resolve()!=workspace:raise ValueError('resolved private replay scratch required')
    _directory(workspace);guard()
    refs=[dict(path=str(marker_path),bytes_sha256=marker_sha256)]
    binding=bind_multiday_candidates(owner_store=owner_store,markers=refs,guard=guard)
    marker=loads(_private_file(Path(marker_path),32768)[0])
    receipt_raw=_private_file(Path(marker['receipt_path']),2*1024**2)[0]
    package=loads(_private_file(Path(marker['runtime_source_path']),16*1024**2)[0])
    def verify_custody():
        repeated=bind_multiday_candidates(owner_store=owner_store,markers=refs,guard=guard)
        if canonical(repeated)!=canonical(binding):raise ValueError('original replay custody changed')
    return _replay_candidate_bytes(receipt_raw=receipt_raw,package=package,marker=marker,binding=binding,
        interpreter=interpreter,workspace=workspace,timeout_seconds=timeout_seconds,guard=guard,
        verify_custody=verify_custody)


def _replay_candidate_bytes(*,receipt_raw,package,marker,binding,interpreter,workspace,timeout_seconds,guard,verify_custody):
    receipt=loads(receipt_raw)
    manifest=package['runtime_manifest'];binary=Path(interpreter)
    if not binary.is_absolute():raise ValueError('absolute pinned replay interpreter required')
    binary=binary.resolve();info=binary.stat()
    if (not stat.S_ISREG(info.st_mode) or info.st_mode&0o022 or not info.st_mode&0o111
            or sha256(_read(binary,64*1024**2)).hexdigest()!=manifest['runtime/python-executable']):
        raise ValueError('original replay interpreter differs')
    if sha256(_read(Path('/usr/share/zoneinfo/America/Denver'),262144)).hexdigest()!=manifest['runtime/America-Denver-zoneinfo']:
        raise ValueError('original replay timezone runtime differs')
    total=len(receipt_raw)+sum(len(v.encode()) for v in package['sources'].values())+4*1024**2
    if total>MAX_FORECAST_SCRATCH:raise ValueError('retained replay scratch budget exhausted')
    with tempfile.TemporaryDirectory(prefix='.multiday-replay-',dir=workspace) as temporary:
        root=Path(temporary);(root/'RECEIPT.json').write_bytes(receipt_raw);(root/'RECEIPT.json').chmod(0o600)
        for name,text in package['sources'].items():
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True,mode=0o700);path.write_bytes(text.encode());path.chmod(0o600)
        stdout=root/'STDOUT';stderr=root/'STDERR';guard()
        with stdout.open('xb') as output,stderr.open('xb') as errors:
            try:
                completed=subprocess.run([str(binary),'-I','-B','-c',CHILD,str(root)],stdin=subprocess.DEVNULL,stdout=output,stderr=errors,
                    cwd=root,env={'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},timeout=timeout_seconds,check=False)
            except subprocess.TimeoutExpired:raise ValueError('retained replay deadline elapsed') from None
        if completed.returncode!=0:raise ValueError('original retained numerical replay failed')
        result=loads(_read(stdout,32768))
        expected=dict(receipt_id=receipt['receipt_id'],candidate_id=receipt['candidate']['candidate_id'],runtime_id=identity(manifest),receipt_bytes_sha256=marker['receipt_bytes_sha256'],original_clocks_and_bytes_equal=True)
        if set(result)!=set(expected)|{'loaded_project_modules'} or any(result[k]!=v for k,v in expected.items()):raise ValueError('retained replay result binding differs')
        if not isinstance(result['loaded_project_modules'],list) or not result['loaded_project_modules'] or any(k not in package['sources'] for k in result['loaded_project_modules']):raise ValueError('retained replay import binding differs')
    guard()
    verify_custody()
    if sha256(_read(binary,64*1024**2)).hexdigest()!=manifest['runtime/python-executable']:raise ValueError('replay interpreter changed')
    return dict(schema='earthship-retained-multiday-replay/v1',**result,retention_id=marker['retention_id'],binding_id=binding['binding_id'],
        interpreter=str(binary),scratch_cleaned=True,observation_acquisition=False,operational_selection_changed=False,automatic_actuation=False)


SCORE_CHILD=r'''
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import sys,json,gzip,resource
resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
root=Path(sys.argv[1]);sys.path[:0]=[str(root/'openhab/scripts'),str(root/'companion')]
from household.codec import loads,canonical
from household.multiday_outcome_dispatch import replay_retained_outcomes
with gzip.GzipFile(fileobj=BytesIO((root/'REPORT.gz').read_bytes())) as stream:raw=stream.read(8650753)
if len(raw)>8650752:raise ValueError('bounded original score required')
report=loads(raw);scratch=root/'nested-scratch';scratch.mkdir(mode=0o700)
result=replay_retained_outcomes(report,scratch=scratch)
if canonical(result)!=raw or list(scratch.iterdir()):raise ValueError('original outcome replay differs')
pins=loads((root/'SOURCE_PINS.json').read_bytes());names={Path(k).parts[2].removesuffix('.py') for k in pins if k.startswith('openhab/scripts/')};names.add('earthship_energy');loaded=[]
for name,module in list(sys.modules.items()):
 path=getattr(module,'__file__',None)
 if path and name.split('.')[0] in names:
  path=Path(path).resolve()
  if not path.is_relative_to(root):raise ValueError('score import outside retained source')
  key=path.relative_to(root).as_posix()
  if key not in pins or sha256(path.read_bytes()).hexdigest()!=pins[key]:raise ValueError('unbound score project import')
  loaded.append(key)
print(canonical(dict(report_id=report['report_id'],report_bytes_sha256=sha256(raw).hexdigest(),original_clocks_and_bytes_equal=True,loaded_project_modules=sorted(set(loaded)))).decode())
'''


# Keep the historical score modules unchanged. Only the file transport for the
# one verified candidate receipt and its single-marker custody binding is
# supplied by the current archive reader during a packed replay.
PACKED_SCORE_TRANSPORT = r'''
from household import multiday_outcome_dispatch as dispatch
from household import multiday_replay as candidate_replay
from household.state_archive_catalog import signature
original_read=dispatch._private_file
length=int.from_bytes(sys.stdin.buffer.read(4),'big')
if not 1<=length<=256*1024:
    raise ValueError('bounded original receipt binding required')
binding_raw=sys.stdin.buffer.read(length)
if len(binding_raw)!=length:
    raise ValueError('complete original receipt binding required')
binding=loads(binding_raw)
receipt_row,=(row for row in binding['objects'] if 'original_multiday_candidate_receipt' in row['roles'])
receipt_path=Path(receipt_row['path'])
receipt_raw=sys.stdin.buffer.read(2*1024**2+1)
if len(receipt_raw)!=receipt_row['bytes'] or sha256(receipt_raw).hexdigest()!=receipt_row['bytes_sha256']:
    raise ValueError('staged original receipt bytes differ')
declared=receipt_row['signature']
receipt_read=(receipt_raw,tuple(declared[i] for i in (0,1,2,5,6,7)))
def transport_read(path, maximum):
    if path!=receipt_path:
        return original_read(path, maximum)
    if len(receipt_raw)>maximum:
        raise ValueError('bounded packed receipt required')
    return receipt_read
def transport_binding(*,owner_store,markers,guard=lambda:None):
    if str(owner_store)!=binding['owner_store'] or markers!=binding['markers']:
        raise ValueError('exact original retained candidate required')
    for row in binding['objects']:
        guard()
        path=Path(row['path'])
        if path==receipt_path:
            continue
        raw,_=original_read(path,row['bytes'])
        if signature(path)!=row['signature'] or sha256(raw).hexdigest()!=row['bytes_sha256']:
            raise ValueError('retained candidate companion bytes differ')
    return loads(binding_raw)
dispatch._private_file=candidate_replay._private_file=transport_read
dispatch.bind_multiday_candidates=candidate_replay.bind_multiday_candidates=transport_binding
'''


def replay_retained_score(*,owner_store,report_path,report_sha256,interpreter,scratch,timeout_seconds=20,guard=lambda:None):
    """Reproduce one original score through its complete saved execution bundle."""
    from .state_archive_multiday import bind_multiday_score
    return _replay_score_bytes(owner_store=owner_store,report_path=report_path,report_sha256=report_sha256,
        interpreter=interpreter,scratch=scratch,timeout_seconds=timeout_seconds,guard=guard,bind_score=bind_multiday_score)


def _replay_score_bytes(*,owner_store,report_path,report_sha256,interpreter,scratch,timeout_seconds,guard,
                        bind_score,packed_candidate=None):
    from io import BytesIO
    import gzip
    if type(timeout_seconds) is not int or not 1<=timeout_seconds<=20:raise ValueError('bounded score replay deadline required')
    workspace=Path(scratch)
    if not workspace.is_absolute() or workspace.resolve()!=workspace:raise ValueError('resolved private score replay scratch required')
    _directory(workspace);guard()
    binding=bind_score(owner_store=owner_store,report_path=report_path,report_sha256=report_sha256,guard=guard)
    compressed=_private_file(Path(report_path),8*1024**2+327680)[0]
    with gzip.GzipFile(fileobj=BytesIO(compressed)) as stream:raw=stream.read(8*1024**2+262145)
    if len(raw)>8*1024**2+262144:raise ValueError('bounded original score required')
    report=loads(raw);manifest=report['dispatch_runtime_manifest'];source_path=Path(owner_store)/'packages'/(identity(manifest)+'.multiday-outcome-source-v1.json')
    package=loads(_private_file(source_path,16*1024**2)[0])
    if package['schema']!='earthship-multiday-outcome-runtime/v2':raise ValueError('complete retained score execution bundle required')
    binary=Path(interpreter)
    if not binary.is_absolute():raise ValueError('absolute original score interpreter required')
    binary=binary.resolve();info=binary.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode&0o022 or not info.st_mode&0o111 or sha256(_read(binary,64*1024**2)).hexdigest()!=manifest['runtime/python-executable']:
        raise ValueError('original score interpreter differs')
    forecast_marker=loads(_private_file(Path(report['inputs']['marker_path']),32768)[0])
    child=SCORE_CHILD
    source_input=dict(stdin=subprocess.DEVNULL)
    if packed_candidate is None:
        forecast_raw=_private_file(Path(forecast_marker['receipt_path']),2*1024**2)[0]
    else:
        forecast_raw, candidate_binding = packed_candidate
        binding_raw=canonical(candidate_binding)
        if len(forecast_raw)>2*1024**2 or not 1<=len(binding_raw)<=256*1024:
            raise ValueError('bounded original score replay transport required')
        source_input=dict(input=len(binding_raw).to_bytes(4,'big')+binding_raw+forecast_raw)
        entry='with gzip.GzipFile(fileobj=BytesIO'
        child=child.replace(entry,PACKED_SCORE_TRANSPORT+'\n'+entry,1)
    forecast_package=loads(_private_file(Path(forecast_marker['runtime_source_path']),16*1024**2)[0])
    # The retained forecast runtime can spool both output streams. The outer
    # score process only consumes stdout, so its stderr needs no scratch file.
    nested_size = (len(forecast_raw) + sum(len(v.encode()) for v in forecast_package['sources'].values())
                   + 2 * CHILD_STREAM_FILE_BYTES)
    pins = {name: sha256(text.encode()).hexdigest() for name, text in package['sources'].items()}
    pin_bytes = canonical(pins)
    size = (len(compressed) + sum(len(v.encode()) for v in package['sources'].values())
            + len(pin_bytes) + CHILD_STREAM_FILE_BYTES + nested_size)
    if nested_size>MAX_FORECAST_SCRATCH or size>MAX_SCRATCH:raise ValueError('score replay scratch budget exhausted')
    with tempfile.TemporaryDirectory(prefix='.multiday-score-replay-',dir=workspace) as temporary:
        root=Path(temporary);(root/'REPORT.gz').write_bytes(compressed);(root/'REPORT.gz').chmod(0o600)
        for name,text in package['sources'].items():
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True,mode=0o700);path.write_bytes(text.encode());path.chmod(0o600)
        (root/'SOURCE_PINS.json').write_bytes(pin_bytes);(root/'SOURCE_PINS.json').chmod(0o600)
        stdout=root/'STDOUT';guard()
        with stdout.open('xb') as output:
            try:completed=subprocess.run([str(binary),'-I','-B','-c',child,str(root)],stdout=output,stderr=subprocess.DEVNULL,cwd=root,
                **source_input,env={'PATH':'/usr/bin:/bin','PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},timeout=timeout_seconds,check=False)
            except subprocess.TimeoutExpired:raise ValueError('retained score replay deadline elapsed') from None
        if completed.returncode!=0:raise ValueError('original retained score replay failed')
        result=loads(_read(stdout,32768))
        if (result.get('report_id')!=report['report_id'] or result.get('report_bytes_sha256')!=sha256(raw).hexdigest()
                or result.get('original_clocks_and_bytes_equal') is not True or not result.get('loaded_project_modules')
                or any(name not in pins for name in result['loaded_project_modules'])):raise ValueError('retained score replay result differs')
    guard()
    repeated=bind_score(owner_store=owner_store,report_path=report_path,report_sha256=report_sha256,guard=guard)
    if canonical(repeated)!=canonical(binding) or sha256(_read(binary,64*1024**2)).hexdigest()!=manifest['runtime/python-executable']:
        raise ValueError('original score replay custody changed')
    return dict(schema='earthship-retained-multiday-score-replay/v1',**result,binding_id=binding['binding_id'],interpreter=str(binary),scratch_cleaned=True,
        observation_acquisition=False,operational_selection_changed=False,automatic_actuation=False)
