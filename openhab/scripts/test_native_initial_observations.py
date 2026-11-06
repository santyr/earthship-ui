"""Initial managed observation ownership must precede every timer pause."""
from pathlib import Path
import subprocess,sys
import pytest


CASES=[(False,unit,'cached') for unit in (
    'household-observation-capture.service','household-observation-delivery.service',
    'household-observation-capture.timer','household-observation-delivery.path')]
CASES += [(True,unit,damage) for unit in (
    'household-observation-capture.service','household-observation-delivery.service',
    'household-observation-capture.timer','household-observation-delivery.path')
    for damage in ('dropin','fragment')]
CASES += [(True,unit,damage) for unit in (
    'household-observation-capture.service','household-observation-delivery.service')
    for damage in ('command','cpu')]
CASES += [(True,'household-observation-capture.timer','calendar'),
          (True,'household-observation-delivery.path','path')]


@pytest.mark.parametrize('existing,unit,damage',CASES)
def test_managed_watch_refuses_foreign_initial_definition_before_status_or_pause(tmp_path,existing,unit,damage):
    code='''from pathlib import Path
from types import SimpleNamespace
import os,sys
from test_native_activation_reservation import manager_fixture
from test_native_observation_lifecycle import setup,configure
import household_native_lifecycle as life
root,_=manager_fixture(Path(sys.argv[1]),SimpleNamespace(pid=os.getpid()))
existing=sys.argv[2]=='True';setup(root,existing=existing);configure(root)
unit,damage=sys.argv[3:];rows=life.read(root/'timers.json');override={}
if damage=='cached':override=dict(LoadState='loaded',FragmentPath=str(root/'units'/unit))
elif damage=='dropin':override=dict(DropInPaths='/operator.conf')
elif damage=='fragment':override=dict(FragmentPath='/foreign/observer.service')
elif damage=='command':override=dict(ExecStart='/foreign/python /foreign/worker.py')
elif damage=='cpu':override=dict(CPUQuotaPerSecUSec='100ms')
elif damage=='calendar':override=dict(TimersCalendar=['hourly'])
elif damage=='path':override=dict(Paths='/foreign (PathExists)')
rows[unit]['overrides']=override;life.save(root/'timers.json',rows)
def forbidden(*a,**kw):raise AssertionError('foreign original reached family preflight after status creation')
life._verify_family=forbidden
before=(root/'timers.json').read_bytes()
try:life.watch(root/'reservation')
except (ValueError,OSError):pass
else:raise AssertionError('foreign initial observation definition accepted')
assert (root/'timers.json').read_bytes()==before and not (root/'reservation/status.json').exists()
'''
    result=subprocess.run([sys.executable,'-B','-c',code,str(tmp_path),str(existing),unit,damage],
        capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr
