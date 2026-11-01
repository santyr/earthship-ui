"""Bounded literal JavaScript add-on custody, without loading target code."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from io import BytesIO
import os,stat,struct,zipfile
from .codec import canonical,loads,identity
from .state_archive_catalog import signature,MAX_FILE

MAX_ENTRIES=2048
MAX_EXPANDED=2*1024**2
MAX_ENTRY=512*1024
SYMBOLIC_NAME='org.openhab.automation.jsscripting'


def class_utf8_pool(raw):
    """Read class constant-pool UTF8 entries; this is not bytecode execution."""
    if len(raw)>MAX_ENTRY or len(raw)<10 or raw[:4]!=b'\xca\xfe\xba\xbe':raise ValueError('bounded class constant-pool input required')
    minor,major,count=struct.unpack('>HHH',raw[4:10]);offset=10;slot=1;strings=[];unsupported=0
    def take(size):
        nonlocal offset
        if offset+size>len(raw):raise ValueError('truncated class constant pool')
        value=raw[offset:offset+size];offset+=size;return value
    while slot<count:
        tag=take(1)[0]
        if tag==1:
            value=take(struct.unpack('>H',take(2))[0])
            try:strings.append(value.decode('utf-8'))
            except UnicodeDecodeError:unsupported+=1
        elif tag in (3,4,9,10,11,12,17,18):take(4)
        elif tag in (5,6):take(8);slot+=1
        elif tag in (7,8,16,19,20):take(2)
        elif tag==15:take(3)
        else:raise ValueError('unsupported class constant-pool tag')
        slot+=1
    return dict(major=major,minor=minor,utf8_strings=strings,unsupported_modified_utf8_entries=unsupported,constant_pool_only=True,control_flow_qualified=False)


def _manifest(raw):
    if len(raw)>64*1024:raise ValueError('bounded bundle manifest required')
    text=raw.decode('utf-8').replace('\r\n','\n').split('\n\n',1)[0];lines=[]
    for line in text.splitlines():
        if line.startswith(' '):
            if not lines:raise ValueError('orphan manifest continuation')
            lines[-1]+=line[1:]
        else:lines.append(line)
    result={}
    for line in lines:
        key,sep,value=line.partition(': ')
        if not sep or not key or key in result:raise ValueError('closed main bundle manifest required')
        result[key]=value
    return result


def capture_js_bundle(path,*,guard=lambda:None):
    """Return (detached metadata/source capture, exact archive bytes)."""
    path=Path(path);guard()
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('literal installed bundle path required')
    before=signature(path)
    if not stat.S_ISREG(before[2]) or before[2]&0o002 or before[5]>MAX_FILE:raise ValueError('bounded regular installed bundle required')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    def sig(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
    try:
        if sig(os.fstat(fd))!=before:raise ValueError('opened bundle identity differs')
        with os.fdopen(fd,'rb',closefd=False) as stream:raw=stream.read(MAX_FILE+1)
        if len(raw)!=before[5] or len(raw)>MAX_FILE or sig(os.fstat(fd))!=before or signature(path)!=before:raise ValueError('installed bundle changed during capture')
    finally:os.close(fd)
    javascript={};classes={};entries=[];seen=set();expanded=0;manifest=None
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        members=archive.infolist()
        if len(members)>MAX_ENTRIES:raise ValueError('bundle entry count exceeds bound')
        for info in members:
            guard();name=info.filename;relative=PurePosixPath(name.rstrip('/'))
            if (not name or relative.is_absolute() or '..' in relative.parts or relative.as_posix()!=name.rstrip('/') or name in seen
                    or stat.S_ISLNK(info.external_attr>>16) or info.flag_bits&1):raise ValueError('literal unique non-link bundle entry required')
            seen.add(name)
            if info.is_dir():continue
            if not 0<=info.file_size<=MAX_ENTRY:raise ValueError('bundle entry byte bound exceeded')
            with archive.open(info) as stream:body=stream.read(MAX_ENTRY+1)
            expanded+=len(body)
            if len(body)!=info.file_size or len(body)>MAX_ENTRY or expanded>MAX_EXPANDED:raise ValueError('bundle expansion budget exhausted')
            pin=sha256(body).hexdigest();entries.append(dict(name=name,bytes=len(body),sha256=pin))
            if name=='META-INF/MANIFEST.MF':manifest=_manifest(body)
            elif name.endswith('.js'):javascript[name]=dict(bytes=len(body),sha256=pin,source=body.decode('utf-8'))
            elif name.endswith('.class'):classes[name]=dict(bytes=len(body),sha256=pin,**class_utf8_pool(body))
    if manifest is None or manifest.get('Bundle-SymbolicName','').split(';',1)[0]!=SYMBOLIC_NAME or 'node_modules/openhab.js' not in javascript:raise ValueError('explicit JavaScript scripting bundle required')
    guard()
    if signature(path)!=before:raise ValueError('installed bundle changed after entry capture')
    result=dict(schema='earthship-installed-javascript-module-capture/v1',archive_path=str(path),archive_bytes=len(raw),archive_sha256=sha256(raw).hexdigest(),signature=before,
        manifest=manifest,entries=entries,expanded_bytes=expanded,javascript=javascript,classes=classes,source_execution=False,equipment_commands_sent=False,
        loaded_bundle_qualified=False,module_resolution_qualified=False,complete_consumer_inventory=False)
    result['capture_id']=identity(result);encoded=canonical(result)
    if len(encoded)>MAX_FILE:raise ValueError('module capture metadata budget exhausted')
    return loads(encoded),raw
