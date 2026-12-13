"""Custody reader for the already selected component view and its original parents.

This reads existing publication authorities; it does not choose a calibration,
run a model, scan telemetry, or update any live pointer.
"""
from pathlib import Path
from component_household_capacity import reader_entry_limit
from hashlib import sha256
from .codec import loads,identity
from household_observation import _private_file

def read_selected_component(directory,*,guard=lambda:None):
    root=Path(directory);view_path=root/'calibrated-energy-observation.json';originals=[]
    def read(path,limit):
        original=_private_file(path,limit);originals.append((path,original));return loads(original[0])
    view=read(view_path,32768)
    if view.get('schema')!='earthship-household-calibrated-energy-observation/v4' or view.get('automatic_actuation') is not False:raise ValueError('selected component view required')
    if identity({k:v for k,v in view.items() if k!='view_sha256'})!=view.get('view_sha256'):raise ValueError('selected view integrity differs')
    files=[]
    entry_limit=reader_entry_limit('forecasts')
    for i,path in enumerate((root/'calibrated-energy/forecasts').iterdir()):
        if i>=entry_limit:raise ValueError('bounded original component inventory required')
        if path.name.endswith('.component-energy-v2.json'):files.append((path.stat().st_mtime_ns,path))
    component=None
    for _,path in sorted(files,reverse=True)[:64]:
        guard();candidate=read(path,2097152)
        if path.name!=sha256(originals[-1][1][0]).hexdigest()+'.component-energy-v2.json':raise ValueError('original component filename differs')
        if candidate['receipt_sha256']==view['receipt_sha256']:component=candidate;break
    if component is None:raise ValueError('selected component original missing')
    refs=component['inputs']['context']['original_references'];parents={}
    for name,ref in refs.items():
        if ref is None:parents[name]=None;continue
        path=Path(ref['path']);value=read(path,2097152)
        if sha256(originals[-1][1][0]).hexdigest()!=ref['bytes_sha256'] or identity(value)!=ref['document_sha256']:raise ValueError('selected component parent custody differs')
        parents[name]=value
    def unchanged():
        guard()
        for path,original in originals:
            if _private_file(path,len(original[0])+1)!=original:raise ValueError('selected component source changed')
    unchanged()
    return dict(component=component,view=view,**parents,verify_unchanged=unchanged)
