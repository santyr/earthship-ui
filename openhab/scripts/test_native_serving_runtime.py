"""Runtime qualification routes v3 through the owned reader under old caps."""
import thermal_model.native_operational_io as native_io
import inspect,json
from datetime import timedelta
from pathlib import Path
import pytest
from test_native_serving_selection import stage


def test_receipt_runtime_probe_uses_external_selection_and_unchanged_headroom(tmp_path,monkeypatch):
    import household_cycle_deploy as deploy
    assert 'deployment_sha256' in inspect.signature(deploy.verify_runtime).parameters,'runtime selection pin missing'
    deploy,args,settings,helper,libraries,pin=stage(tmp_path,monkeypatch)
    import native_thermal_live as native,native_thermal_artifact as artifact
    import native_inference_pressure as pressure
    import thermal_model.serial_publication_caps as installed,household_cycle_sources as collection
    import native_model_serving_receipt as serving
    candidate=json.loads(Path(settings['candidate_path']).read_bytes());calls=[];selection=object()
    monkeypatch.setattr(deploy,'__file__',str(args['stage']/'sources/openhab/scripts/household_cycle_deploy.py'))
    monkeypatch.setattr(installed,'_resource_preflight',lambda:None)
    monkeypatch.setattr(native_io,'_next_issue',lambda now:now+timedelta(minutes=5))
    monkeypatch.setattr(native,'load_settings',lambda path:settings)
    class Headroom:
        def preflight(self):calls.append('quiet')
        def check(self):calls.append('pressure')
    monkeypatch.setattr(pressure,'NativeInferenceHeadroom',Headroom)
    monkeypatch.setattr(artifact,'current_native_runtime',lambda *,guard:(guard(),candidate['runtime'])[1])
    monkeypatch.setattr(artifact,'read_native_candidate',lambda *a,**kw:pytest.fail('receipt probe repeated numerical admission'))
    def selected(actual,*,expected_deployment_sha256,assessed_at,guard):
        assert actual==args['stage'] and expected_deployment_sha256==pin;guard();calls.append('selected');return selection
    class Model:
        runtime=candidate['runtime']
        def verify_bindings(self,*,assessed_at,guard):guard();calls.append('fresh')
    def read(actual,*,assessed_at,guard):assert actual is selection;guard();calls.append('read');return Model()
    monkeypatch.setattr(serving,'load_serving_selection',selected);monkeypatch.setattr(serving,'read_serving_model',read)
    class Collector:
        def __init__(self,**kw):assert kw['code_revision']==args['code_revision'];calls.append('collector')
        def verify_unchanged(self):calls.append('collector_verified')
    monkeypatch.setattr(collection,'CycleSourceCollector',Collector)
    result=deploy.verify_runtime(args['stage'],deployment_sha256=pin)
    assert result['status']=='runtime_verified' and result['deployment_sha256']==pin
    assert calls.count('read')==1 and calls.index('quiet')<calls.index('selected') and 'fresh' in calls


def test_capped_qualification_command_pins_receipt_stage_without_new_limits(tmp_path,monkeypatch):
    import household_cycle_deploy as deploy
    assert 'deployment_sha256' in inspect.signature(deploy._qualify).parameters,'capped verifier pin missing'
    deploy,args,settings,helper,libraries,pin=stage(tmp_path,monkeypatch);seen=[]
    def execute(command,*,timeout):
        seen.append(command);assert timeout==55
        return json.dumps({'status':'runtime_verified','deployment_sha256':pin,'automatic_actuation':False}).encode()
    monkeypatch.setattr(deploy.subprocess,'check_output',execute)
    deploy._qualify(args['stage'],deployment_sha256=pin)
    command=seen[0]
    assert command[-2:]==['--deployment-sha256',pin]
    for cap in ('CPUQuota=20%','MemoryMax=256M','MemorySwapMax=0','TasksMax=24','IOWeight=10'):assert cap in command
    assert '45s' in command


@pytest.mark.parametrize('exit_status', [1, 75])
def test_capped_verifier_preserves_transient_and_permanent_exit_classes(tmp_path, monkeypatch, exit_status):
    import subprocess
    from household_job_budget import AdmissionDeferred

    deploy, args, _, _, _, pin = stage(tmp_path, monkeypatch)

    def execute(command, **options):
        raise subprocess.CalledProcessError(exit_status, command)

    monkeypatch.setattr(deploy.subprocess, 'check_output', execute)
    expected = AdmissionDeferred if exit_status == 75 else subprocess.CalledProcessError
    with pytest.raises(expected):
        deploy._qualify(args['stage'], deployment_sha256=pin)


@pytest.mark.parametrize('limits', [{}, {'cpu.max': '30001 100000'}, {'memory.max': '268435457'},
                                    {'pids.max': '25'}, {'io.weight': 'default 11'},
                                    {'memory': 'some avg10=0.51'}])
def test_cold_qualification_keeps_strict_memory_tasks_and_pressure(tmp_path, monkeypatch, limits):
    import household_cycle_deploy as deploy
    import household_cycle_resources as resources
    from thermal_model import capture_guard

    values = {'cpu.max': '30000 100000', 'memory.max': '268435456', 'pids.max': '24',
              'io.weight': 'default 10', 'memory': 'some avg10=0.49\nfull avg10=0.00'}
    values.update(limits)
    calls = []
    monkeypatch.setattr(resources, '_leaf', lambda: tmp_path)
    monkeypatch.setattr(resources, '_shared_pool_limit', lambda leaf: 6 * 1024**3)
    monkeypatch.setattr(resources, 'publication_resource_preflight',
                        lambda *, leaf: calls.append(leaf))
    monkeypatch.setattr(capture_guard, '_small_text', lambda path: values[Path(path).name])

    if limits:
        with pytest.raises(ValueError):
            deploy._qualification_resource_preflight()
    else:
        deploy._qualification_resource_preflight()

    assert calls == [tmp_path]
