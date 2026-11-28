"""Retain originals across frequent operational deployments without wider inference."""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
import pytest

from household_dispatch_validation import MAX_HISTORICAL_SCORE_SELECTIONS


@pytest.mark.parametrize('count',[32,63,64,MAX_HISTORICAL_SCORE_SELECTIONS])
def test_dispatch_roundtrip_retains_every_explicit_stage(tmp_path,monkeypatch,count):
    from test_native_serving_dispatch_package import fixture
    import household_cycle_deploy as deploy,household_forecast_score as score
    writer,legacy,pin,config,output=fixture(tmp_path,monkeypatch)
    current=tmp_path/'current';current.mkdir(mode=0o700)
    references=[]
    for i in range(count):
        stage=tmp_path/str(i);stage.mkdir(mode=0o700)
        path=stage/'deployment.json';path.write_bytes(b'{}');path.chmod(0o600)
        import json
        config_path=stage/'forecast.json';config_path.write_text(json.dumps({'schema':'earthship-weathernext-thermal-live-config/v2'}));config_path.chmod(0o600)
        cycle=stage/'cycle.json';cycle.write_text(json.dumps({'forecast_config':str(config_path)}));cycle.chmod(0o600)
        references.append(dict(stage=str(stage),deployment_sha256=sha256(path.read_bytes()).hexdigest()))
    current_record={'schema':'earthship-household-cycle-deployment/v3'}
    def verify(stage,*,expected_deployment_sha256=None):
        if stage==current:return current_record
        assert expected_deployment_sha256==pin
        return {'schema':'earthship-household-cycle-deployment/v3'}
    monkeypatch.setattr(deploy,'verify_stage',verify)
    result=writer(historical_selections=tuple(references),output=output,guard=lambda:None)
    current_record['score_dispatch']={'path':str(output),'sha256':result['sha256']}
    assert score.read_score_dispatch(current,deployment_sha256='a'*64,guard=lambda:None)['historical']==references
    assert output.stat().st_size<=131072
    # Every retained worker remains independently scheduled, including entries
    # outside the current process's original 31-model inference envelope.
    selected={score.native_score_selection({'historical':references},at=datetime(2026,10,15,0,6,tzinfo=timezone.utc)+timedelta(minutes=10*i))['stage'] for i in range(count)}
    assert selected=={r['stage'] for r in references}


def test_current_native_pass_preserves_original_31_selection_envelope(tmp_path,monkeypatch):
    from test_native_serving_score_driver import fixture
    import household_cycle_deploy as deploy,native_model_serving_receipt as admission
    coordinator,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,1)
    refs=[dict(stage=str(tmp_path/str(i)),deployment_sha256='a'*64) for i in range(63)]
    dispatch['historical']=refs
    old=deploy.verify_stage
    monkeypatch.setattr(deploy,'verify_stage',lambda actual,**kw:old(stage,**kw))
    monkeypatch.setattr(admission,'load_serving_selection',lambda actual,**kw:str(actual))
    monkeypatch.setattr(admission,'read_serving_model',lambda *a,**kw:model)
    def score(settings,*,guard,clock,queue,serving_model,historical_selections):
        assert historical_selections==tuple(r['stage'] for r in refs[-31:])
        return dict(status='waiting',scored=0,automatic_actuation=False)
    monkeypatch.setattr(coordinator,'score_with_report',score)
    assert coordinator.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100)['status']=='waiting'


def test_dispatch_retains_a_finite_inventory_bound(tmp_path,monkeypatch):
    from test_native_serving_dispatch_package import fixture
    writer,legacy,pin,config,output=fixture(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match='bounded explicit historical'):
        writer(historical_selections=({},)*(MAX_HISTORICAL_SCORE_SELECTIONS+1),output=output,guard=lambda:None)
    assert not output.exists()


@pytest.mark.parametrize('target_index',[0,62])
def test_selected_compatible_history_outside_envelope_executes_its_retained_worker(tmp_path,monkeypatch,target_index):
    from test_native_serving_score_driver import fixture
    import household_cycle_deploy as deploy,native_model_serving_receipt as admission
    c,config,stage,calls,model,now,dispatch=fixture(tmp_path,monkeypatch,6)
    refs=[dict(stage=str(tmp_path/str(i)),deployment_sha256='a'*64) for i in range(63)]
    dispatch['historical']=refs;target=refs[target_index]
    old=deploy.verify_stage
    monkeypatch.setattr(deploy,'verify_stage',lambda actual,**kw:old(stage,**kw))
    monkeypatch.setattr(c,'native_score_selection',lambda *a:target)
    monkeypatch.setattr(admission,'load_serving_selection',lambda actual,**kw:str(actual))
    monkeypatch.setattr(admission,'read_serving_model',lambda *a,**kw:model)
    executed=[]
    def retained(selected,*,deadline):
        assert deadline==220.
        executed.append(selected);return dict(status='waiting',scored=0,automatic_actuation=False)
    def in_process(settings,*,guard,clock,queue,serving_model,historical_selections):
        assert historical_selections==tuple(r['stage'] for r in refs[-31:])
        return dict(status='waiting',scored=0,automatic_actuation=False)
    monkeypatch.setattr(c,'execute_retained_native_score',retained)
    assert not hasattr(c,'execute_legacy_score')
    monkeypatch.setattr(c,'score_with_report',in_process)
    assert c.run(config,stage=stage,deployment_sha256='a'*64,clock=lambda:now,monotonic=lambda:100)['status']=='waiting'
    assert executed==([target] if target_index==0 else [])
    assert ('locked' in calls)==(target_index==62)
