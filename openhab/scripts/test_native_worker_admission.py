from household_native_lifecycle import _admit_owner_memory
import pytest
from household_job_budget import AdmissionDeferred


def test_collection_admission_deferral_preserves_status_without_private_output(monkeypatch):
    from household_native_training import NativeTraining
    import thermal_model.training_pressure_guard as workers
    monkeypatch.setattr(workers,'run_training_worker',lambda *a,**kw:(75,b'private worker details'))
    backend=NativeTraining.__new__(NativeTraining);backend.guard=lambda:None
    with pytest.raises(AdmissionDeferred) as error:backend.worker(['/usr/bin/python3','-c','pass'])
    assert 'private worker details' not in str(error.value)


def test_other_worker_failure_keeps_existing_failure_path(monkeypatch):
    from household_native_training import NativeTraining
    import thermal_model.training_pressure_guard as workers
    monkeypatch.setattr(workers,'run_training_worker',lambda *a,**kw:(1,b'failed'))
    backend=NativeTraining.__new__(NativeTraining);backend.guard=lambda:None
    with pytest.raises(RuntimeError) as error:backend.worker(['/usr/bin/python3','-c','pass'])
    assert not isinstance(error.value,AdmissionDeferred)


@pytest.mark.parametrize('cause', ['unclassified', 'host_budget'])
def test_normal_learner_reports_deferred_exit_without_private_worker_text(tmp_path,monkeypatch,capsys,cause):
    import json
    from types import SimpleNamespace
    import household_native_training as training
    import household_native_daily as daily
    config=tmp_path/'config.json';config.write_text('{"timezone":"UTC"}');config.chmod(0o600)
    backend=SimpleNamespace(state=tmp_path)
    monkeypatch.setattr(training,'NativeTraining',lambda config:backend)
    def deferred(*a, **kw):
        if cause == 'unclassified':
            raise AdmissionDeferred('private scheduler details')
        from household_job_budget import MiB
        _admit_owner_memory(available_bytes=7024*MiB, pool_limit_bytes=6144*MiB,
                     pool_used_bytes=0, jobs={'private scheduler details': dict(used_bytes=0, limit_bytes=3456*MiB)},
                     minimum_bytes=512*MiB, preferred_bytes=512*MiB, reserve_bytes=3072*MiB)
    monkeypatch.setattr(daily,'run_daily',deferred)
    assert daily.main(['--config',str(config)])==75
    result=json.loads(capsys.readouterr().out)
    assert result['status']=='daily_native_refresh_deferred'
    assert result['reason']=='resource_admission_deferred'
    assert result['admission_code']==cause
    assert 'private scheduler details' not in str(result)
    assert json.loads((tmp_path/'last-result.json').read_text())==result


@pytest.mark.parametrize('available,pool,expected', [
    (7024, 6144, 'host_budget'),
    (7040, 3967, 'pool_budget'),
    (7039, 3967, 'host_and_pool_budget'),
    (7040, 3968, None),
])
def test_owner_admission_classifies_original_snapshot(available, pool, expected):
    from household_job_budget import MiB
    from household_native_daily import admission_code
    request = dict(available_bytes=available*MiB, pool_limit_bytes=pool*MiB,
                   pool_used_bytes=0, jobs={'private': dict(used_bytes=0, limit_bytes=3456*MiB)},
                   minimum_bytes=512*MiB, preferred_bytes=512*MiB, reserve_bytes=3072*MiB)
    if expected is None:
        assert _admit_owner_memory(**request) == 512*MiB
        return
    with pytest.raises(AdmissionDeferred) as refused:
        _admit_owner_memory(**request)
    assert str(refused.value) == 'insufficient shared RAM headroom'
    assert admission_code(refused.value) == expected


@pytest.mark.parametrize('reason,code', [
    ('sustained host memory pressure', 'host_memory_pressure'),
    ('emergency host RAM reserve reached', 'host_memory_reserve'),
    ('insufficient shared RAM headroom', 'memory_budget'),
    ('another job is being admitted', 'admission_lock'),
    ('native verification reservation still in use', 'verification_busy'),
    ('measurement worker resource admission deferred', 'collection_deferred'),
    ('resource_admission_deferred', 'qualification_deferred'),
    ('insufficient shared RAM headroom private details', 'unclassified'),
])
def test_admission_code_is_closed(reason, code):
    from household_native_daily import admission_code
    assert admission_code(AdmissionDeferred(reason)) == code


@pytest.mark.parametrize('used,expected', [(96, None), (97, 'pool_budget')])
def test_owner_accounts_for_parent_charges(used, expected):
    from household_job_budget import MiB
    from household_native_daily import admission_code
    request = dict(available_bytes=8192*MiB, pool_limit_bytes=1024*MiB,
                   pool_used_bytes=used*MiB, jobs={'other': dict(used_bytes=32*MiB, limit_bytes=448*MiB)},
                   minimum_bytes=512*MiB, preferred_bytes=512*MiB, reserve_bytes=3072*MiB)
    if expected is None:
        assert _admit_owner_memory(**request) == 512*MiB
        return
    with pytest.raises(AdmissionDeferred) as refused:
        _admit_owner_memory(**request)
    assert admission_code(refused.value) == expected
