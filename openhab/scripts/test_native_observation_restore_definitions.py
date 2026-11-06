"""Recovery must not restore timers across changed original service definitions."""
import subprocess,sys
import pytest


SERVICES=('household-observation-capture.service','household-observation-delivery.service')
CASES=[(phase,True,unit,change) for phase in ('preparing','reserved','late')
       for unit in SERVICES for change in ('command','cpu')]
CASES += [(phase,False,unit,'cached') for phase in ('preparing','reserved') for unit in SERVICES]


@pytest.mark.parametrize('phase,existing,unit,change',CASES)
def test_recovery_revalidates_original_manager_definitions_before_restore(tmp_path,phase,existing,unit,change):
    code='''from pathlib import Path
from types import SimpleNamespace
import os,sys
from test_native_activation_reservation import manager_fixture
from test_native_observation_lifecycle import setup,configure
import household_native_lifecycle as life
import thermal_model.capture_guard as locks
root,_=manager_fixture(Path(sys.argv[1]),SimpleNamespace(pid=os.getpid()))
phase,existing,unit,change=sys.argv[2:];existing=existing=='True'
setup(root,existing=existing);configure(root)
class Boundary(Exception):pass
original_sleep=life.time.sleep
if phase=='preparing':
 def stop(*a,**kw):raise Boundary()
 life._verify_family=stop
else:
 def stop(seconds):
  status=root/'reservation/status.json'
  if status.exists() and life.read(status).get('phase')=='reserved':raise Boundary()
  return original_sleep(seconds)
 life.time.sleep=stop
try:life.watch(root/'reservation')
except Boundary:pass
finally:life.time.sleep=original_sleep
status=root/'reservation/status.json'
assert life.read(status)['phase']==('preparing' if phase=='preparing' else 'reserved')
def damage():
 rows=life.read(root/'timers.json')
 override={'ExecStart':'/foreign/python /foreign/worker.py'} if change=='command' else {'CPUQuotaPerSecUSec':'100ms'} if change=='cpu' else dict(LoadState='loaded',FragmentPath=str(root/'units'/unit))
 rows[unit]['overrides']=override;life.save(root/'timers.json',rows)
before=None
if phase=='late':
 original_lock=locks.SharedScoreLock
 class Lock:
  def __init__(self,*a,**kw):self.inner=original_lock(*a,**kw)
  def __enter__(self):
   value=self.inner.__enter__();damage();return value
  def __exit__(self,*a):return self.inner.__exit__(*a)
 locks.SharedScoreLock=Lock
else:damage()
request=root/'reservation/request.json';data=life.read(request);data['phase']='release';life.save(request,data)
before=life.read(root/'timers.json')
try:life.recover(root/'reservation')
except (ValueError,OSError):pass
else:raise AssertionError('changed original effective service accepted for restoration')
after=life.read(root/'timers.json')
assert life.read(status)['phase']=='reconciliation_required'
for name,row in before.items():
 if name!=unit:assert after[name]==row,'recovery changed a timer after lost ownership'
'''
    result=subprocess.run([sys.executable,'-B','-c',code,str(tmp_path),phase,str(existing),unit,change],
        capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr
