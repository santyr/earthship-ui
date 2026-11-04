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


def test_normal_learner_reports_deferred_exit_without_private_worker_text(tmp_path,monkeypatch,capsys):
    import json
    from types import SimpleNamespace
    import household_native_training as training
    import household_native_daily as daily
    config=tmp_path/'config.json';config.write_text('{"timezone":"UTC"}');config.chmod(0o600)
    backend=SimpleNamespace(state=tmp_path)
    monkeypatch.setattr(training,'NativeTraining',lambda config:backend)
    def deferred(*a,**kw):raise AdmissionDeferred('private scheduler details')
    monkeypatch.setattr(daily,'run_daily',deferred)
    assert daily.main(['--config',str(config)])==75
    result=json.loads(capsys.readouterr().out)
    assert result['status']=='daily_native_refresh_deferred'
    assert result['reason']=='resource_admission_deferred'
    assert 'private scheduler details' not in str(result)
    assert json.loads((tmp_path/'last-result.json').read_text())==result
