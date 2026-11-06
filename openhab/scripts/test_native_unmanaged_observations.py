"""Unmanaged cached actors must refuse before a native reservation can mutate."""
from copy import deepcopy
from pathlib import Path
import subprocess,sys
import pytest
import household_native_family as family
import household_native_install as install
import household_native_lifecycle as life


ABSENT=dict(LoadState='not-found',ActiveState='inactive',FragmentPath='',DropInPaths='',MainPID='0')


@pytest.mark.parametrize('unit',list(family.OBSERVATION_FILES.values()))
@pytest.mark.parametrize('change',[
    {'LoadState':'loaded'}, {'ActiveState':'active'},
    {'FragmentPath':'/cached/observer.service'}, {'DropInPaths':'/operator.conf'},
])
def test_unmanaged_manager_actor_refuses_even_without_files(tmp_path,monkeypatch,unit,change):
    def state(name):return dict(ABSENT,**change) if name==unit else deepcopy(ABSENT)
    monkeypatch.setattr(install,'_effective_state',state)
    with pytest.raises(ValueError,match='explicit external ownership'):
        life._unmanaged_observations(tmp_path,{})
    assert list(tmp_path.iterdir())==[]


def test_absent_unmanaged_namespace_reads_all_four_definitions(tmp_path,monkeypatch):
    calls=[]
    def state(name):calls.append(name);return deepcopy(ABSENT)
    monkeypatch.setattr(install,'_effective_state',state)
    life._unmanaged_observations(tmp_path,{})
    assert calls==list(family.OBSERVATION_FILES.values()) and list(tmp_path.iterdir())==[]


def test_managed_namespace_keeps_its_existing_explicit_verification_path(tmp_path,monkeypatch):
    def forbidden(*a):pytest.fail('managed actor entered unmanaged discovery')
    monkeypatch.setattr(install,'_effective_state',forbidden)
    life._unmanaged_observations(tmp_path,dict(manage_observations=True))


def test_unmanaged_manager_read_failure_is_not_absence(tmp_path,monkeypatch):
    def failed(*a):raise OSError('manager read unavailable')
    monkeypatch.setattr(install,'_effective_state',failed)
    with pytest.raises(OSError,match='manager read unavailable'):
        life._unmanaged_observations(tmp_path,{})


def test_cached_actor_stops_actual_watch_entry_before_status_or_timer_mutation(tmp_path):
    code='''from pathlib import Path
from types import SimpleNamespace
import os,sys
from test_native_activation_reservation import manager_fixture
from test_native_activation_manager_fixture import configure
import household_native_lifecycle as life
import household_native_install as install
root,_=manager_fixture(Path(sys.argv[1]),SimpleNamespace(pid=os.getpid()));configure(root)
install._effective_state=lambda unit:dict(LoadState='loaded',ActiveState='inactive',FragmentPath='/cached/observer.service',DropInPaths='')
def forbidden(*a,**kw):raise AssertionError('cached actor reached verification after reservation status creation')
life._verify_family=forbidden
before=(root/'timers.json').read_bytes()
try:life.watch(root/'reservation')
except ValueError as error:assert 'explicit external ownership' in str(error)
else:raise AssertionError('unmanaged cached actor accepted')
assert (root/'timers.json').read_bytes()==before and not (root/'reservation/status.json').exists()
'''
    result=subprocess.run([sys.executable,'-B','-c',code,str(tmp_path)],capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr
