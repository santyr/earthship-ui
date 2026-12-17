"""Paged physical and logical metadata for an explicitly selected packed archive."""
from hashlib import sha256
from itertools import islice
from pathlib import Path
import stat

from .codec import canonical, identity
from .packed_archive_catalog import _deadline, _directory_snapshot, _logical_path, _read_row
from .packed_archive_rollover import paired_packed_access
from .state_archive_index_pages import MAX_METADATA, PAGE_ROWS, _read
from .state_fields import DIGEST
from .state_storage import MAX_ARCHIVE_OBJECTS, _write_new, require_private_directory, signature
from .weather_blob_pack import DATA, MANIFEST, MAX_CUSTODY_PARTITIONS, MAX_ROUTED_BLOBS
from .weather_originals import MAX_ORIGINAL, _ordinary_archive_inventory, retained_input_reads

SCHEMA = 'earthship-packed-archive-inventory/v1'
PAGE_SCHEMA = 'earthship-packed-archive-inventory-page/v1'
FILE = 'PACKED-INVENTORY.json'
ROLES = ('ordinary', 'standby', 'pack', 'control', 'member')
MAX_ROWS = 2*MAX_ARCHIVE_OBJECTS + MAX_ROUTED_BLOBS


def _literal(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve()!=path:
        raise ValueError('literal packed archive inventory namespace required')
    return path


def _capture_files(root,index,*,guard):
    from .packed_archive_admission import packed_archive_files
    ordinary = _ordinary_archive_inventory(root,reserve=0)
    standby, packed = packed_archive_files(root,index,guard=guard)
    charged = {path for path,_ in ordinary}
    controls = []
    for path in root.iterdir():
        guard()
        if path.is_dir():
            continue
        if path not in charged:
            controls.append((path,path.lstat().st_size))
    return dict(ordinary=ordinary,standby=standby,pack=packed,control=controls)


def _rows(root, files, index, captured, *, guard):
    for role in ROLES[:-1]:
        for path,size in sorted(files[role],key=lambda entry:str(entry[0])):
            guard()
            observed = signature(path)
            if not stat.S_ISREG(observed[2]) or observed[5]!=size or path in captured:
                raise ValueError('distinct stable physical archive file required')
            captured[path] = observed
            relative = str(path if role=='pack' else path.relative_to(root))
            yield dict(role=role,path=relative,signature=observed)
    for ordinal,blob_id,original,digest,pack_id in index.member_inventory(root,guard=guard):
        yield dict(role='member',path='weather-blobs/'+blob_id+'.json',signature=original,
                   partition=ordinal,bytes_sha256=digest,pack_id=pack_id)


def _page(context,ordinal,rows):
    return dict(schema=PAGE_SCHEMA,context=context,ordinal=ordinal,rows=rows)


def capture_inventory(store,journal,*,intent_sha256,directory,guard=lambda:None):
    """Seal metadata pages only after the exact selected namespace is rechecked."""
    guard = _deadline(guard)
    root,journal,destination = map(_literal,(store,journal,directory))
    if any(a.is_relative_to(b) or b.is_relative_to(a) for a,b in ((root,destination),(journal,destination))):
        raise ValueError('separate packed inventory output required')
    require_private_directory(destination.parent)
    with paired_packed_access(root,journal,intent_sha256=intent_sha256,guard=guard) as (index,verify):
        snapshot = _directory_snapshot(root)
        if {p.name for p in root.iterdir() if p.is_dir()} != set(snapshot)-{'.'}:
            raise ValueError('unknown packed archive directory refused')
        files = _capture_files(root,index,guard=guard)
        if any(path.is_relative_to(destination)
               or path.name in (DATA,MANIFEST) and destination.is_relative_to(path.parent)
               for path,_ in files['pack']):
            raise ValueError('separate packed inventory output required')
        destination.mkdir(mode=0o700)
        pages = destination/'pages'
        pages.mkdir(mode=0o700)
        header = dict(schema=SCHEMA,store=str(root),intent_sha256=intent_sha256,
                      collection_authorized=False,logical_dependencies_decoded=False)
        context = identity(header)
        totals = {role:dict(objects=0,bytes=0) for role in ROLES}
        refs = []
        page_signatures = {}
        captured = {}
        source = _rows(root,files,index,captured,guard=guard)
        total_bytes = 0
        count = 0
        while part:=list(islice(source,PAGE_ROWS)):
            guard()
            count+=len(part)
            ordinal=len(refs)
            total_bytes+=len(raw:=canonical(_page(context,ordinal,part)))
            if count>MAX_ROWS or len(raw)>MAX_ORIGINAL or total_bytes>MAX_METADATA:
                raise ValueError('packed archive inventory metadata budget exhausted')
            for row in part:
                total=totals[row['role']]
                total['objects']+=1
                total['bytes']+=row['signature'][5]
            name=f'PAGE-{ordinal:04d}.json'
            _write_new(pages/name,raw)
            page_signatures[name] = signature(pages/name)
            refs.append(dict(name=name,rows=len(part),bytes=len(raw),sha256=sha256(raw).hexdigest()))
        if (sorted(index.storage_inventory(root,guard=guard))!=sorted(files['pack'])
                or _directory_snapshot(root)!=snapshot):
            raise ValueError('packed archive changed during inventory capture')
        for path,before in captured.items():
            guard()
            if signature(path)!=before:
                raise ValueError('packed archive file changed before inventory seal')
        verify()
        if _directory_snapshot(root)!=snapshot:
            raise ValueError('packed archive directory changed before inventory seal')
        result=dict(header,context=context,totals=totals,pages=refs)
        result['inventory_id']=identity(result)
        raw=canonical(result)
        if len(raw)>MAX_ORIGINAL or total_bytes+len(raw)>MAX_METADATA:
            raise ValueError('packed archive inventory manifest budget exhausted')
    guard()
    if ({path.name for path in pages.iterdir()}!=set(page_signatures)
            or any(signature(pages/name)!=saved for name,saved in page_signatures.items())):
        raise ValueError('packed archive inventory pages changed before seal')
    _write_new(destination/FILE,raw)
    return dict(path=str(destination/FILE),sha256=sha256(raw).hexdigest(),
                inventory_id=result['inventory_id'],totals=totals)


def _row_key(row):
    if not isinstance(row,dict) or row.get('role') not in ROLES:
        raise ValueError('known packed archive inventory role required')
    role=row['role']
    fields={'role','path','signature'}
    if role=='member':fields.update(('partition','bytes_sha256','pack_id'))
    if set(row)!=fields or not isinstance(row['path'],str):
        raise ValueError('closed packed archive inventory row required')
    path=Path(row['path'])
    bits=row['signature']
    if (path.is_absolute()!=(role=='pack') or '..' in path.parts or path.as_posix()!=row['path']
            or not isinstance(bits,list) or len(bits)!=8 or any(type(n) is not int or n<0 for n in bits)):
        raise ValueError('literal packed archive inventory row required')
    if role=='standby' and (len(path.parts)!=2 or path.parts[0]!='standby-weather-blobs'):
        raise ValueError('literal standby archive inventory row required')
    if role=='control' and len(path.parts)!=1:
        raise ValueError('literal archive control inventory row required')
    if role=='member':
        if (len(path.parts)!=2 or path.parts[0]!='weather-blobs' or path.suffix!='.json'
                or type(row['partition']) is not int or not 0<=row['partition']<MAX_CUSTODY_PARTITIONS
                or not all(isinstance(x,str) and DIGEST.fullmatch(x)
                           for x in (path.stem,row['bytes_sha256'],row['pack_id']))):
            raise ValueError('exact routed archive member metadata required')
    return ROLES.index(role),row.get('partition',-1),row['path']


def _open_inventory(path,manifest_sha256,metadata,guard):
    path=_literal(path)
    require_private_directory(path.parent)
    content,size=_read(path,manifest_sha256,metadata,guard)
    header={'schema','store','intent_sha256','collection_authorized','logical_dependencies_decoded'}
    if (not isinstance(content,dict) or set(content)!=header|{'context','totals','pages','inventory_id'}
            or content['schema']!=SCHEMA or content['collection_authorized'] is not False
            or content['logical_dependencies_decoded'] is not False
            or content['inventory_id']!=identity({k:v for k,v in content.items() if k!='inventory_id'})
            or content['context']!=identity({key:content[key] for key in header})
            or not isinstance(content['pages'],list) or not 1<=len(content['pages'])<=(MAX_ROWS+PAGE_ROWS-1)//PAGE_ROWS):
        raise ValueError('closed packed archive inventory manifest required')
    pages=path.parent/'pages'
    require_private_directory(pages)
    metadata[str(pages)]=signature(pages)
    return content,pages,size


def _open_page(content,pages,ordinal,metadata,guard):
    ref=content['pages'][ordinal]
    name=f'PAGE-{ordinal:04d}.json'
    if (not isinstance(ref,dict) or set(ref)!={'name','rows','bytes','sha256'} or ref['name']!=name
            or type(ref['rows']) is not int or not 1<=ref['rows']<=PAGE_ROWS
            or ordinal<len(content['pages'])-1 and ref['rows']!=PAGE_ROWS
            or type(ref['bytes']) is not int or not 1<=ref['bytes']<=MAX_ORIGINAL):
        raise ValueError('ordered bounded packed archive page reference required')
    value,length=_read(pages/name,ref['sha256'],metadata,guard)
    if (length!=ref['bytes'] or not isinstance(value,dict)
            or set(value)!={'schema','context','ordinal','rows'} or value['schema']!=PAGE_SCHEMA
            or value['context']!=content['context'] or type(value['ordinal']) is not int
            or value['ordinal']!=ordinal or not isinstance(value['rows'],list)
            or len(value['rows'])!=ref['rows']):
        raise ValueError('same complete packed archive inventory page required')
    previous=None
    for row in value['rows']:
        key=_row_key(row)
        if previous is not None and key<=previous:
            raise ValueError('ordered distinct packed archive inventory rows required')
        previous=key
    return value['rows'],ref


def inventory_rows(path,*,manifest_sha256,guard=lambda:None):
    """Read one bounded page at a time and validate the completed transport."""
    metadata={}
    content,pages,size=_open_inventory(path,manifest_sha256,metadata,guard)
    yield from _inventory_rows(content,pages,size,metadata,guard)


def _inventory_rows(content,pages,size,metadata,guard):
    expected=set()
    totals={role:dict(objects=0,bytes=0) for role in ROLES}
    previous=None
    seen=set()
    for ordinal in range(len(content['pages'])):
        rows,ref=_open_page(content,pages,ordinal,metadata,guard)
        size+=ref['bytes']
        if size>MAX_METADATA:
            raise ValueError('packed archive inventory metadata budget exhausted')
        expected.add(ref['name'])
        for row in rows:
            guard()
            key=_row_key(row)
            logical_key=(row['role']=='member',row['path'])
            if (previous is not None and key<=previous) or logical_key in seen or len(seen)>=MAX_ROWS:
                raise ValueError('ordered distinct packed archive inventory rows required')
            seen.add(logical_key)
            previous=key
            total=totals[row['role']]
            total['objects']+=1
            total['bytes']+=row['signature'][5]
            yield row
    if ({p.name for p in pages.iterdir()}!=expected or totals!=content['totals']
            or not _unchanged(metadata)):
        raise ValueError('packed archive inventory changed or incomplete')


def _unchanged(metadata):
    return all(signature(Path(name))==saved for name,saved in metadata.items())


def _logical_rows(rows,index,root,guard):
    for row in rows:
        guard()
        role,relative=row['role'],row['path']
        if role=='member' or relative=='current.json':
            yield row
        elif role=='ordinary':
            try:path,bucket=_logical_path(relative)
            except ValueError:continue  # Preserve interrupted files as physical inventory.
            if bucket!='weather-blobs' or not index.covers(root,path.stem):
                yield row


def decode_inventory_page(path,journal,*,manifest_sha256,ordinal,guard=lambda:None):
    """Decode the exact dated page and retain edges for the closing graph pass."""
    from .state_archive_scan import _sources
    guard=_deadline(guard)
    parser_pin=identity(_sources(guard))
    metadata={}
    content,pages,_=_open_inventory(path,manifest_sha256,metadata,guard)
    if type(ordinal) is not int or not 0<=ordinal<len(content['pages']):
        raise ValueError('existing packed archive inventory page required')
    rows,ref=_open_page(content,pages,ordinal,metadata,guard)
    root=Path(content['store'])
    objects=[]
    carriers={}
    size=0
    with paired_packed_access(root,journal,intent_sha256=content['intent_sha256'],guard=guard) as (index,verify):
        with retained_input_reads():
            for source in _logical_rows(rows,index,root,guard):
                path=source['path']
                row,carrier=_read_row(root,path,index,guard)
                if (row['signature']!=source['signature'] or
                        (carrier is not None)!=(source['role']=='member')):
                    raise ValueError('same indexed original required for packed archive page')
                if carrier is not None:
                    if row['bytes_sha256']!=source['bytes_sha256'] or carrier['pack_id']!=source['pack_id']:
                        raise ValueError('same indexed pack member required for packed archive page')
                    _,previous=carriers.setdefault(carrier['pack_id'],(Path(path).stem,carrier))
                    if previous['carrier']!=carrier['carrier']:
                        raise ValueError('packed archive carrier changed during page decode')
                size+=len(canonical(row))
                if size>MAX_ORIGINAL:
                    raise ValueError('packed archive decoded page exceeds metadata budget')
                objects.append(row)
        for row in objects:
            guard()
            if row['custody']['kind']=='loose' and signature(root/row['path'])!=row['signature']:
                raise ValueError('loose original changed during packed archive page decode')
        for blob_id,carrier in carriers.values():
            guard()
            if index.original_metadata(root,blob_id)!=carrier:
                raise ValueError('packed archive carrier changed during page decode')
        verify()
        if not _unchanged(metadata):
            raise ValueError('packed archive inventory changed during page decode')
        if identity(_sources(guard))!=parser_pin:
            raise ValueError('packed archive parser sources changed during page decode')
        result=dict(schema='earthship-packed-archive-decoded-page/v2',inventory_id=content['inventory_id'],
                    parser_manifest_sha256=parser_pin,ordinal=ordinal,source_page_sha256=ref['sha256'],objects=objects,
                    required_paths_closed=False,collection_authorized=False)
        if len(canonical(result))>MAX_ORIGINAL:
            raise ValueError('packed archive decoded page exceeds metadata budget')
        result['page_id']=identity(result)
        return result
