"""Phase exclusion preserves forecast serialization and observation access."""
import fcntl,os,subprocess,sys
import pytest
from component_household_worker import _StateOwnerExclusion
from weather_learning.worker import collector_lock


def probe(path):
    script="""import fcntl,os,sys
fd=os.open(sys.argv[1],os.O_RDWR)
try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:sys.exit(75)
finally:os.close(fd)
"""
    return subprocess.run([sys.executable,'-B','-c',script,str(path)],timeout=5).returncode


def test_only_short_owner_exclusion_is_released_during_numerics(tmp_path):
    global_lock=tmp_path/'worker.lock';owner_lock=tmp_path/'state-owner.lock'
    with collector_lock(global_lock),_StateOwnerExclusion(owner_lock) as owner:
        assert probe(global_lock)==probe(owner_lock)==75
        with owner.numerical(guard=lambda:None):
            owner.verify()
            assert probe(owner_lock)==0 and probe(global_lock)==75
            with pytest.raises(ValueError,match='exclusive state owner phase'):owner.require_held()
            with pytest.raises(ValueError):
                with owner.numerical(guard=lambda:None):pytest.fail('nested numerical scope admitted')
        owner.require_held()
        assert probe(owner_lock)==probe(global_lock)==75
    assert probe(owner_lock)==probe(global_lock)==0
    with pytest.raises(ValueError):owner.require_held()


def test_body_failure_reacquires_owner_before_returning_to_caller(tmp_path):
    path=tmp_path/'state-owner.lock'
    with _StateOwnerExclusion(path) as owner:
        with pytest.raises(RuntimeError,match='kernel failed'):
            with owner.numerical(guard=lambda:None):raise RuntimeError('kernel failed')
        owner.require_held();assert probe(path)==75


def test_reacquisition_obeys_original_guard_and_failure_is_sticky(tmp_path,monkeypatch):
    import component_household_worker as worker
    path=tmp_path/'state-owner.lock';calls=[];other=None
    monkeypatch.setattr(worker.time,'sleep',lambda seconds:None)
    def guard():
        calls.append(True)
        if len(calls)>=3:raise TimeoutError('original worker deadline')
    with _StateOwnerExclusion(path) as owner:
        try:
            with pytest.raises(TimeoutError,match='original worker deadline'):
                with owner.numerical(guard=guard):
                    other=os.open(path,os.O_RDWR);fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with pytest.raises(TimeoutError):owner.verify()
            with pytest.raises(TimeoutError):owner.require_held()
        finally:
            if other is not None:os.close(other)


def test_changed_lock_identity_cannot_resume_owner_authority(tmp_path):
    path=tmp_path/'state-owner.lock'
    with _StateOwnerExclusion(path) as owner:
        with pytest.raises(ValueError,match='same private state owner lock'):
            with owner.numerical(guard=lambda:None):
                path.rename(tmp_path/'original.lock');path.write_bytes(b'');path.chmod(0o600)
        with pytest.raises(ValueError):owner.require_held()


def test_actual_forecast_and_observation_share_short_owner_with_no_extra_models(restart_case,monkeypatch,tmp_path):
    import weather_learning.production_pv_runtime as pv
    from household.state_publication import read_current
    from household.forecast_opportunity import read_head
    from test_household_forecast_newer_observations import newer_observation
    case=restart_case;project=pv.ComponentOwner.project;updates=[]
    global_lock=tmp_path/'worker.lock';owner_lock=tmp_path/'state-owner.lock'
    with collector_lock(global_lock),_StateOwnerExclusion(owner_lock) as owner:
        session=case.session()
        session._numerical_scope=lambda:owner.numerical(guard=lambda:session.publication_owner.verify())
        session._publication_guard=owner.require_held
        def concurrent(self,*args,**kwargs):
            result=project(self,*args,**kwargs)
            assert read_head(case.c.store)[1]['phase']=='preparing'
            assert probe(global_lock)==75
            if not updates:
                with collector_lock(owner_lock):updates.append(newer_observation(case,monkeypatch,captured=False,soc=11)[0])
            return result
        monkeypatch.setattr(pv.ComponentOwner,'project',concurrent)
        result=case.run(session)
        owner.require_held()
        assert result['independent_forecast_preparation']['status']=='published'
        assert read_current(case.c.store)['snapshot']==updates[0]['snapshot']
        assert case.counts['pv']==case.counts['load']==1


def test_failed_scope_exit_cannot_publish_completed_in_memory_numerics(restart_case):
    from contextlib import contextmanager
    from household.state_publication import read_current
    case=restart_case;session=case.session()
    @contextmanager
    def expired():
        yield
        raise TimeoutError('owner reacquisition expired')
    session._numerical_scope=expired
    session._publication_guard=lambda:None
    result=case.run(session);physical=read_current(case.c.store)
    assert result['independent_forecast_preparation']['status']=='failed_after_source_publication'
    assert session._prepared is not None and physical['forecast'] is None
    before=dict(case.counts)
    with pytest.raises(TimeoutError,match='owner reacquisition expired'):
        session.publish(physical_state=physical,store=case.c.store,maximum_store_bytes=16*1024**2)
    assert case.counts==before and read_current(case.c.store)==physical


def test_completed_numerics_cannot_publish_until_owner_is_reacquired(restart_case,tmp_path):
    from contextlib import contextmanager
    from household.state_publication import read_current
    case=restart_case;session=case.session();checked=[]
    with collector_lock(tmp_path/'worker.lock'),_StateOwnerExclusion(tmp_path/'state-owner.lock') as owner:
        @contextmanager
        def scope():
            with owner.numerical(guard=lambda:session.publication_owner.verify()):
                yield
                physical=read_current(case.c.store)
                assert session._prepared is not None and physical['forecast'] is None
                with pytest.raises(ValueError,match='exclusive state owner phase'):
                    session.publish(physical_state=physical,store=case.c.store,maximum_store_bytes=16*1024**2)
                assert read_current(case.c.store)==physical;checked.append(True)
        session._numerical_scope=scope;session._publication_guard=owner.require_held
        result=case.run(session)
        assert result['independent_forecast_preparation']['status']=='published' and checked==[True]
        assert case.counts['pv']==case.counts['load']==1


# The fixture retains the original source/clock boundaries of forecast tests.
from test_household_forecast_restart import restart_case,supported_inputs,owner_files
