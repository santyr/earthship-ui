"""A prepared model waits outside the original forecast's reserved warm slot."""
from datetime import datetime,timedelta,timezone
import pytest

def call(*,at,pids=lambda:['0']*3,guard=lambda:None,limit=240,minimum_lead=150,qualify=None,protected_issue=None):
 import household_native_training as training
 state={'at':at,'seconds':0.,'sleeps':[]}
 def sleep(seconds):
  state['sleeps'].append(seconds);state['seconds']+=seconds;state['at']+=timedelta(seconds=seconds)
 issue=training.wait_for_handoff_window(guard=guard,read_pids=pids,clock=lambda:state['at'],
     monotonic=lambda:state['seconds'],sleep=sleep,seconds=limit,minimum_lead=minimum_lead,qualify=qualify,
     protected_issue=protected_issue)
 return issue,state

def test_prepared_model_waits_through_forecast_reservation_then_rechecks_idle_workers():
 import household_native_training as training
 assert hasattr(training,'wait_for_handoff_window')
 at=datetime(2026,10,23,1,24,11,tzinfo=timezone.utc);reads=[];checks=[]
 def pids():
  reads.append(True)
  # Preserve the natural worker after the :25:15 publication boundary too.
  return ['123','0','0'] if len(reads)<=67 else ['0']*3
 issue,state=call(at=at,pids=pids,guard=lambda:checks.append(True))
 assert issue==datetime(2026,10,23,1,30,15,tzinfo=timezone.utc)
 assert state['seconds']>=67 and len(reads)==len(checks)
 assert all(s==1 for s in state['sleeps'])

def test_idle_safe_window_does_not_wait_or_renew_any_model_clock():
 at=datetime(2026,10,23,1,26,tzinfo=timezone.utc)
 issue,state=call(at=at)
 assert state['seconds']==0 and issue==datetime(2026,10,23,1,30,15,tzinfo=timezone.utc)


def test_paused_managed_handoff_keeps_its_protected_issue():
    protected = datetime(2026, 12, 5, 18, 55, 15, tzinfo=timezone.utc)
    at = protected - timedelta(seconds=195, milliseconds=25)
    issue, state = call(at=at, minimum_lead=195, protected_issue=protected)
    assert issue == protected
    assert not state['sleeps']

    checks = []
    with pytest.raises(TimeoutError, match='protected serving window elapsed'):
        call(at=at, minimum_lead=195, protected_issue=protected,
             pids=lambda: ['123', '0', '0'], guard=lambda: checks.append(True))
    assert len(checks) == 2

    with pytest.raises(TimeoutError, match='protected serving window elapsed'):
        call(at=protected, minimum_lead=195, protected_issue=protected)

def test_busy_workers_and_resource_failure_never_bypass_the_existing_deadline():
 with pytest.raises(TimeoutError):
  call(at=datetime(2026,10,23,1,26,tzinfo=timezone.utc),pids=lambda:['123','0','0'],limit=3)
 def refused():raise ValueError('synthetic changed resource counters')
 with pytest.raises(ValueError,match='resource'):call(at=datetime(2026,10,23,1,24,11,tzinfo=timezone.utc),guard=refused)


def test_deferred_qualification_rechecks_original_window_before_reusing_candidate():
    from household_job_budget import AdmissionDeferred

    checks = []
    qualified_after = []

    def qualify():
        if not qualified_after:
            qualified_after.append(len(checks))
            raise AdmissionDeferred('resource_admission_deferred')
        qualified_after.append(len(checks))

    issue, state = call(at=datetime(2026, 10, 23, 1, 27, tzinfo=timezone.utc),
                        guard=lambda: checks.append(True), minimum_lead=195, qualify=qualify)
    assert issue == datetime(2026, 10, 23, 1, 35, 15, tzinfo=timezone.utc)
    assert qualified_after == [1, len(checks)]
    assert 195 <= state['seconds'] < 240


def test_resource_deferral_does_not_extend_wait_or_retry_a_permanent_refusal():
    from household_job_budget import AdmissionDeferred
    from household_native_daily import failure_details

    at = datetime(2026, 10, 23, 1, 26, tzinfo=timezone.utc)
    attempts = []

    def qualify():
        attempts.append(True)
        raise AdmissionDeferred('resource_admission_deferred')

    with pytest.raises(AdmissionDeferred) as result:
        call(at=at, limit=3, minimum_lead=195, qualify=qualify)
    assert len(attempts) == 3
    assert failure_details(result.value) == dict(error='AdmissionDeferred', reason='resource_admission_deferred')

    def refusal():
        attempts.append(False)
        raise ValueError('wrong recorded model')

    with pytest.raises(ValueError, match='wrong recorded model'):
        call(at=at, limit=3, minimum_lead=195, qualify=refusal)
    assert attempts.count(False) == 1


def test_source_install_leaves_room_for_managed_restoration_before_common_capture():
    from household_native_common_capture import WARM_LEAD_SECONDS, wait_for_capture_window
    from household_native_source_upgrade import source_install_deadline

    issue=datetime(2026,12,5,12,0,15,tzinfo=timezone.utc)
    warm_start=issue-timedelta(seconds=WARM_LEAD_SECONDS)
    cutoff=source_install_deadline(issue,common_capture={'path':'pinned'})
    measured_restore=timedelta(seconds=36.187)
    assert cutoff+measured_restore<warm_start
    assert source_install_deadline(issue,common_capture=None)==issue-timedelta(seconds=35)
    with pytest.raises(ValueError,match='bounded common capture warm window'):
        wait_for_capture_window(guard=lambda:None,clock=lambda:issue-timedelta(seconds=31))
    wait_for_capture_window(guard=lambda:None,clock=lambda:issue-timedelta(seconds=52))
