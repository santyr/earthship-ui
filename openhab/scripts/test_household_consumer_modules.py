from pathlib import Path
from io import BytesIO
import struct,zipfile
import pytest
from household.consumer_modules import capture_js_bundle,class_utf8_pool,MAX_ENTRY


def archive(path,extra=()):
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('META-INF/MANIFEST.MF','Manifest-Version: 1.0\r\nBundle-SymbolicName: org.openhab.automation.\r\n jsscripting\r\nBundle-Version: fixture\r\n\r\n')
        z.writestr('node_modules/openhab.js','throw new Error("must never execute");')
        for name,raw in extra:z.writestr(name,raw)
    path.chmod(0o644);return path


def test_capture_keeps_literal_sources_without_evaluating_them(tmp_path):
    p=archive(tmp_path/'bundle.jar');r,raw=capture_js_bundle(p)
    assert raw==p.read_bytes() and r['manifest']['Bundle-SymbolicName']=='org.openhab.automation.jsscripting'
    assert 'must never execute' in r['javascript']['node_modules/openhab.js']['source']
    assert not r['source_execution'] and not r['loaded_bundle_qualified'] and not r['module_resolution_qualified']


def test_constant_pool_strings_are_diagnostic_only():
    text=b'@runtime/items';raw=b'\xca\xfe\xba\xbe'+struct.pack('>HHH',0,65,2)+b'\x01'+struct.pack('>H',len(text))+text
    r=class_utf8_pool(raw);assert r['utf8_strings']==['@runtime/items'] and not r['control_flow_qualified']
    with pytest.raises(ValueError):class_utf8_pool(raw[:-1])


@pytest.mark.parametrize('damage',['escape','oversize','alias','changed','wrong_bundle','invalid_class'])
def test_unqualified_bundle_sources_are_refused(tmp_path,damage):
    p=tmp_path/'bundle.jar';extra=[]
    if damage=='escape':extra=[('../escape.js',b'no')]
    elif damage=='oversize':extra=[('large.js',b'x'*(MAX_ENTRY+1))]
    elif damage=='invalid_class':extra=[('Bad.class',b'bad')]
    archive(p,extra)
    if damage=='alias':alias=tmp_path/'alias.jar';alias.symlink_to(p.name);p=alias
    elif damage=='wrong_bundle':
        with zipfile.ZipFile(p,'w') as z:z.writestr('META-INF/MANIFEST.MF','Bundle-SymbolicName: other\n')
    checks=[]
    def guard():
        checks.append(1)
        if damage=='changed' and len(checks)==2:p.write_bytes(p.read_bytes()+b'changed')
    with pytest.raises(ValueError):capture_js_bundle(p,guard=guard)
