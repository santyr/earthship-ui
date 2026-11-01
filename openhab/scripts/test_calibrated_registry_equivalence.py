"""Source/interpreter aliases consolidate exact authorities, not model versions."""
from pathlib import Path
from hashlib import sha256
import json,sys
import pytest
from household.codec import canonical
import calibrated_score_runtime as m


def fixture(tmp_path,monkeypatch):
    config=tmp_path/'config';config.mkdir(mode=0o700)
    roots=[]
    for name in ('canonical','alias'):
        root=tmp_path/name;root.mkdir(mode=0o700)
        for n,raw in [('openhab/scripts/household_calibrated_energy.py',b'exact original kernel'),('docs/policy.json',b'{"old_policy":true}')]:
            p=root/n;p.parent.mkdir(parents=True,exist_ok=True,mode=0o700);p.write_bytes(raw);p.chmod(0o600)
        for directory in [root,*[p for p in root.rglob('*') if p.is_dir()]]:directory.chmod(0o700)
        roots.append(root)
    ref=dict(root=str(roots[0]),python_path=sys.executable,python_sha256=sha256(Path(sys.executable).resolve().read_bytes()).hexdigest(),
        equivalent_roots=[str(roots[1])],source_identity=m.equivalent_root_identity(roots[0]))
    value=dict(schema='earthship-calibrated-producers/v3',roots=[ref]);path=config/'calibrated-producers.json'
    def save():path.write_bytes(canonical(value));path.chmod(0o600)
    save();monkeypatch.setattr(m,'_registry_config',lambda:config)
    return value,path,roots,save


def test_canonical_search_and_every_original_interpreter_are_preserved(tmp_path,monkeypatch):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch);before=path.read_bytes()
    records=m.producer_roots()
    assert any(isinstance(r,dict) and r['root']==str(root) for r in records)
    assert not any(Path(r['root'] if isinstance(r,dict) else r)==alias for r in records)
    assert m.producer_interpreter(root)==sys.executable and m.producer_interpreter(alias)==sys.executable
    forecast=dict(runtime_manifest={'openhab/scripts/household_calibrated_energy.py':sha256(b'exact original kernel').hexdigest(),'docs/policy.json':sha256(b'{"old_policy":true}').hexdigest()})
    assert m.select_source_root(forecast,records)==root and path.read_bytes()==before


@pytest.mark.parametrize('damage',['source','configuration','missing_file','missing_root','extra_file','writable_file','wrong_pin','duplicate_alias','canonical_as_alias','alias_as_canonical'])
def test_changed_missing_or_ambiguous_equivalence_withholds_the_registry(tmp_path,monkeypatch,damage):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch)
    if damage=='source':(alias/'openhab/scripts/household_calibrated_energy.py').write_bytes(b'different kernel')
    elif damage=='configuration':(alias/'docs/policy.json').write_bytes(b'{"old_policy":false}')
    elif damage=='missing_file':(alias/'docs/policy.json').unlink()
    elif damage=='missing_root':value['roots'][0]['equivalent_roots']=[str(tmp_path/'absent')];save()
    elif damage=='extra_file':(alias/'extra').write_bytes(b'not identical')
    elif damage=='writable_file':(alias/'docs/policy.json').chmod(0o666)
    elif damage=='wrong_pin':value['roots'][0]['source_identity']='f'*64;save()
    elif damage=='duplicate_alias':value['roots'][0]['equivalent_roots']*=2;save()
    elif damage=='canonical_as_alias':value['roots'][0]['equivalent_roots']=[str(root)];save()
    elif damage=='alias_as_canonical':value['roots'].append({k:(str(alias) if k=='root' else v) for k,v in value['roots'][0].items() if k in ('root','python_path','python_sha256')});save()
    with pytest.raises(ValueError):m.producer_roots()
    with pytest.raises(ValueError):m.producer_interpreter(alias)


def test_alias_preserves_binary_pin_and_original_unknown_root_default(tmp_path,monkeypatch):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch)
    assert m.producer_interpreter(tmp_path/'unregistered')=='/usr/bin/python3'
    value['roots'][0]['python_sha256']='f'*64;save()
    with pytest.raises(ValueError,match='interpreter'):m.producer_interpreter(alias)


def test_v2_registry_result_and_exact_interpreter_unchanged(tmp_path,monkeypatch):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch)
    ref={k:v for k,v in value['roots'][0].items() if k in ('root','python_path','python_sha256')}
    value.update(schema='earthship-calibrated-producers/v2',roots=[ref,{**ref,'root':str(alias)}]);save()
    assert m.producer_roots()[:2]==value['roots']
    assert m.producer_interpreter(alias)==sys.executable


def test_v1_registry_and_unknown_binary_default_are_preserved(tmp_path,monkeypatch):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch)
    value.update(schema='earthship-calibrated-producers/v1',roots=[str(root),str(alias)]);save()
    assert m.producer_roots()[:2]==value['roots'] and m.producer_interpreter(alias)=='/usr/bin/python3'


def test_canonical_authority_limit_is_not_increased(tmp_path,monkeypatch):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch)
    value['roots']*=33;save()
    with pytest.raises(ValueError,match='bounded'):m.producer_roots()


def test_equivalence_includes_all_original_configuration_not_only_python(tmp_path,monkeypatch):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch)
    assert m.equivalent_root_identity(root)==m.equivalent_root_identity(alias)
    (alias/'docs/policy.json').write_bytes(b'{"new_policy":true}')
    assert m.equivalent_root_identity(root)!=m.equivalent_root_identity(alias)


def test_owned_internal_directory_modes_do_not_rewrite_private_historical_root(tmp_path,monkeypatch):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch)
    (alias/'openhab').chmod(0o775)
    assert m.producer_interpreter(alias)==sys.executable
    assert (alias/'openhab').stat().st_mode&0o777==0o775


def test_group_writable_descendant_requires_private_root_boundary(tmp_path,monkeypatch):
    value,path,(root,alias),save=fixture(tmp_path,monkeypatch)
    alias.chmod(0o755);(alias/'openhab').chmod(0o775)
    with pytest.raises(ValueError):m.producer_roots()
