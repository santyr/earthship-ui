"""Receipt-family handoff/owned-file installation; no real unit manager calls."""
from pathlib import Path
import json
import pytest
from test_native_serving_selection import stage
from test_household_cycle_deploy import write


def fixture(tmp_path,monkeypatch,*,cycle_options=None):
    deploy,args,settings,helper,libraries,pin=stage(tmp_path,monkeypatch,cycle_options=cycle_options)
    import household_native_family as family,household_native_handoff as handoff
    output=tmp_path/'family';family.prepare(args['stage'],libraries,output,guard=lambda:None,deployment_sha256=pin)
    previous=tmp_path/'legacy';config=args['service_forecast_config']
    root=args['service_file'].parent
    old_forecast=(previous/'service.conf').read_bytes();old_score=handoff._score_override(previous,config)
    write(root/'thermal-provisional-forecast.service.d/zzzz-household-cycle.conf',old_forecast)
    write(root/'thermal-provisional-score.service.d/zzzz-household-score.conf',old_score)
    for name in ('thermal-provisional-forecast.service.d','thermal-provisional-score.service.d'):(root/name).chmod(0o700)
    caps='\n'.join(k+'='+('60' if k=='TimeoutStartSec' else v) for k,v in deploy.LIMITS.items())
    write(root/'thermal-provisional-score.service',('[Service]\n'+caps+'\n').encode(),0o644)
    write(root/'thermal-provisional-forecast.timer',b'[Timer]\nOnCalendar=*-*-* *:04/5:45 UTC\n',0o644)
    write(root/'thermal-provisional-score.timer',('[Timer]\n'+''.join('OnCalendar=*-*-* *:'+v+'/5:10 UTC\n' for v in ('00','01','02','03'))).encode(),0o644)
    def definition(path):return {'FragmentPath':str(path),'DropInPaths':' '.join(str(p) for p in (root/(path.name+'.d')).glob('*.conf'))}
    monkeypatch.setattr(handoff,'_unit_definition',definition)
    def state(path):
        raw=old_forecast if path.name=='thermal-provisional-forecast.service' else old_score
        command=[line[10:] for line in raw.decode().splitlines() if line.startswith('ExecStart=') and line!='ExecStart='][0]
        return dict(deploy.EFFECTIVE_LIMITS,ExecStart=command,ActiveState='inactive',MainPID='0')
    monkeypatch.setattr(deploy,'_service_state',state)
    return deploy,handoff,args,previous,output,tmp_path/'handoff',pin,old_forecast,old_score


def test_handoff_uses_detached_baseline_and_pinned_google_family_forecast(tmp_path,monkeypatch):
    deploy,handoff,args,previous,family,output,pin,old_forecast,old_score=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=output,guard=lambda:None)
    record=handoff.verify(output,guard=lambda:None)
    assert record['deployment_sha256']==pin
    assert record['model_verification']['receipt']['sha256']==args['model_receipt_sha256']
    assert record['score_dispatch']['sha256']==args['score_dispatch_sha256']
    desired=record['changes']['forecast']['desired']['path']
    assert desired==str(family/'forecast.conf') and ('--deployment-sha256 '+pin).encode() in Path(desired).read_bytes()
    assert '--deployment-sha256' not in (args['stage']/'service.conf').read_text()


def test_receipt_file_installation_keeps_all_five_owned_changes_and_no_reload(tmp_path,monkeypatch):
    deploy,handoff,args,previous,family,output,pin,old_forecast,old_score=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=output,guard=lambda:None)
    import household_native_install as install
    result=install._install_files(output,guard=lambda:None)
    assert result['file_count']==5 and result['unit_manager_reloaded'] is False and result['service_restarted'] is False
    actual=args['service_file'].parent/'thermal-provisional-forecast.service.d/zzzz-household-cycle.conf'
    assert actual.read_bytes()==(family/'forecast.conf').read_bytes()


def test_final_historical_verification_failure_restores_all_unit_bytes(tmp_path,monkeypatch):
    from contextlib import contextmanager
    import household_dispatch_validation as validation
    import household_native_install as install
    deploy,handoff,args,previous,family,output,pin,_,_=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=output,guard=lambda:None)
    root=args['service_file'].parent
    before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    @contextmanager
    def scope(guard):
        def final():
            assert {str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}!=before
            raise ValueError('final original verification refused')
        yield final
    monkeypatch.setattr(validation,'installation_dispatch_validation',scope)
    with pytest.raises(ValueError,match='final original verification'):
        install._install_files(output,guard=lambda:None)
    assert {str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}==before


@pytest.mark.parametrize('drift_after_first_write',[False,True])
def test_installer_refuses_unpaired_common_writer_and_undoes_partial_files(tmp_path,monkeypatch,drift_after_first_write):
    deploy,handoff,args,previous,family,output,pin,old_forecast,old_score=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=output,guard=lambda:None)
    import household_native_install as install
    record=handoff.verify(output,guard=lambda:None)
    selected=install.family_api.verify(family,guard=lambda:None)
    from hashlib import sha256
    from household_native_common_capture import PATHS, SCHEMA
    capture = dict(schema=SCHEMA, profile_sha256='c'*64, maximum_store_bytes=1024, extended_pv=False)
    capture.update({key:str(tmp_path/key) for key in PATHS})
    capture_path = tmp_path/'capture.json'
    raw = json.dumps(capture).encode()
    write(capture_path, raw, 0o600)
    selected=dict(selected,common_capture={'path':str(capture_path),'sha256':sha256(raw).hexdigest()})
    monkeypatch.setattr(install.handoff_api,'verify',lambda *a,**kw:record)
    monkeypatch.setattr(install.family_api,'verify',lambda *a,**kw:selected)
    revision=deploy.verify_stage(args['stage'],expected_deployment_sha256=pin)['code_revision']
    paired=[drift_after_first_write]
    original_state=deploy._service_state
    def state(path):
        if path.name!='household-calibrated-energy.service':return original_state(path)
        command = ('{ path=/python ; argv[]=/python worker --shared-common-prepare --shared-independent-capture '
                   '--shared-weather-config '+capture['weather_config']+' --shared-state-revision '
                   +(revision if paired[0] else '0'*40)+' ; }')
        return {'ExecStart':command}
    monkeypatch.setattr(deploy,'_service_state',state)
    replace=deploy._replace_owned
    writes=[]
    def change(*a,**kw):
        value=replace(*a,**kw);writes.append(a[0]);paired[0]=False;return value
    monkeypatch.setattr(deploy,'_replace_owned',change)
    root=args['service_file'].parent
    before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    with pytest.raises(ValueError,match='paired common writer revision'):
        install._install_files(output,guard=lambda:None)
    assert {str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}==before
    assert bool(writes)==drift_after_first_write


def test_receipt_partial_file_install_restores_original_owned_overrides(tmp_path,monkeypatch):
    deploy,handoff,args,previous,family,output,pin,old_forecast,old_score=fixture(tmp_path,monkeypatch)
    handoff.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=output,guard=lambda:None)
    import household_native_install as install
    original=deploy._replace_owned;calls=[]
    def fail_second(target,expected,replacement):
        calls.append(target)
        if len(calls)==2:raise ValueError('fixture partial replacement refusal')
        return original(target,expected,replacement)
    monkeypatch.setattr(deploy,'_replace_owned',fail_second)
    with pytest.raises(ValueError,match='fixture partial replacement refusal'):install._install_files(output,guard=lambda:None)
    root=args['service_file'].parent
    assert (root/'thermal-provisional-forecast.service.d/zzzz-household-cycle.conf').read_bytes()==old_forecast
    assert (root/'thermal-provisional-score.service.d/zzzz-household-score.conf').read_bytes()==old_score
    assert not (root/'thermal-native-geometry-prepare.service').exists()


def test_google_reset_handoff_accepts_independently_verified_new_runtime_sources(tmp_path,monkeypatch):
    deploy,handoff,args,previous,family,output,pin,_,_=fixture(tmp_path,monkeypatch)
    original_verify=deploy.verify_stage
    def verified_stage(path,**kwargs):
        record=original_verify(path,**kwargs)
        if Path(path)==args['stage']:
            record['protected_runtime_sources']={**record['protected_runtime_sources'],'new-versioned-selector.py':'d'*64}
        return record
    # Package/source admission is tested separately. Supply verified differing
    # source headers to exercise the Google reset's owned handoff boundary.
    monkeypatch.setattr(deploy,'verify_stage',verified_stage)
    handoff.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,output=output,guard=lambda:None)
    assert handoff.verify(output,guard=lambda:None)['automatic_actuation'] is False
