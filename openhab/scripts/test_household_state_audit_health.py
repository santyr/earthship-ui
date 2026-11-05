import json
import pytest
from household_state_audit import main
from household.state_publication import publish_household_state
from test_household_state_monitoring import observation_state


def committed_pair(store):
    old=observation_state()
    publish_household_state(old,store=store,expected_current_id=None,guard=lambda:None)
    new=observation_state(previous=old)
    publish_household_state(new,store=store,expected_current_id=old['state_id'],guard=lambda:None)
    return old,new


def test_health_command_reads_adjacent_originals_without_writing(tmp_path,capsys):
    old,new=committed_pair(tmp_path)
    before={str(p):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    assert main(['--state-health-store',str(tmp_path),'--compare-preceding-state'])==0
    report=json.loads(capsys.readouterr().out)
    assert report['state_id']==new['state_id']
    assert report['observation_lineage']['previous_state_id']==old['state_id']
    assert report['observation_lineage']['changes']==[]
    assert report['automatic_actuation'] is False
    assert before=={str(p):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}


def test_health_command_does_not_invent_a_missing_predecessor(tmp_path,capsys):
    old,new=committed_pair(tmp_path)
    (tmp_path/'objects'/(old['state_id']+'.json')).unlink()
    with pytest.raises(FileNotFoundError):
        main(['--state-health-store',str(tmp_path),'--compare-preceding-state'])
    assert capsys.readouterr().out==''
    assert main(['--state-health-store',str(tmp_path)])==0
    assert json.loads(capsys.readouterr().out)['observation_lineage']['status']=='baseline_not_supplied'


def test_health_command_refuses_a_pointer_change_before_printing(tmp_path,monkeypatch,capsys):
    import household.state_publication as publication
    _,state=committed_pair(tmp_path);reads=iter([state,None])
    monkeypatch.setattr(publication,'read_current',lambda store:next(reads))
    with pytest.raises(ValueError,match='selected state changed'):
        main(['--state-health-store',str(tmp_path)])
    assert capsys.readouterr().out==''


def test_health_command_refuses_corrupt_predecessor_bytes(tmp_path,capsys):
    old,_=committed_pair(tmp_path)
    path=tmp_path/'objects'/(old['state_id']+'.json')
    damaged=json.loads(path.read_bytes());damaged['generation_sequence']=99
    path.write_text(json.dumps(damaged))
    with pytest.raises(ValueError,match='root integrity'):
        main(['--state-health-store',str(tmp_path),'--compare-preceding-state'])
    assert capsys.readouterr().out==''


@pytest.mark.parametrize('extra',[
    ['--retention-store','/tmp/other'],['--shadow-store','/tmp/other'],
    ['--current-selected'],['--analytics-row-id','1'],['--shared-score-owner','/tmp/other'],
])
def test_health_modes_refuse_conflicts_before_reading(extra):
    with pytest.raises(SystemExit) as result:main(['--state-health-store','/tmp/missing',*extra])
    assert result.value.code==2


def test_predecessor_option_requires_health_store():
    with pytest.raises(SystemExit) as result:main(['--compare-preceding-state'])
    assert result.value.code==2
