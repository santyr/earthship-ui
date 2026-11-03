"""Synthetic process boundary over real detached original temperature packets."""
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256
import pytest
from household.codec import canonical
from household.source_handoff_worker import collect_common_thermal,collect_selected_physical
from test_household_shared_thermal_collection import backend_fixture


def setup(tmp_path,monkeypatch):
    import household_native_family as family
    import subprocess
    adapter,backend,requests,_=backend_fixture(tmp_path,monkeypatch)
    points=collect_common_thermal(native_backend=backend,issue=adapter.issue,known_at=requests['air']['assessed_at'],
        remaining=lambda:6.,guard=lambda:None)
    stage=tmp_path/'stage';stage.mkdir(mode=0o700)
    cycle=stage/'cycle.json';cycle.write_bytes(canonical({'forecast_config':str(tmp_path/'forecast.json')}));cycle.chmod(0o600)
    record={'code_revision':'c'*40,'cycle_sha256':sha256(cycle.read_bytes()).hexdigest()}
    deployment=stage/'deployment.json';deployment.write_bytes(canonical(record));deployment.chmod(0o600)
    selected={'stage':str(stage),'deployment_sha256':sha256(deployment.read_bytes()).hexdigest()}
    interpreter={'path':'/synthetic/pinned/python'};calls=[]
    def pinned(stage,*,deployment_sha256,guard,retained):
        assert retained is True;guard();return interpreter
    monkeypatch.setattr(family,'selected_interpreter',pinned)
    response=dict(sources={'original':'physical'},producer=selected,code_revision='c'*40,
        collector_module=str(stage/'sources/openhab/scripts/household_cycle_sources.py'),shared_current_point_queries=0,
        retained_history_points_reused=True,source_scope='current physical points only; no thermal prediction',seconds=1.)
    def run(argv,**kw):
        assert argv[:3]==[interpreter['path'],'-B',str(stage/'sources/openhab/scripts/household_cycle.py')]
        assert argv[argv.index('--source-issue')+1]==adapter.issue.isoformat()
        path=Path(argv[argv.index('--source-points')+1]);assert path.read_bytes()==points.packets
        assert kw['cwd']==stage and 0<kw['timeout']<=10 and kw['capture_output']
        assert kw['env']['PYTHONPATH'].split(':')[0]==str(stage/'sources/openhab/scripts')
        calls.append(path)
        return SimpleNamespace(returncode=0,stdout=canonical(response),stderr=b'')
    monkeypatch.setattr(subprocess,'run',run)
    return adapter,points,selected,response,calls,run


def test_actual_selected_driver_invocation_preserves_query_and_removes_owned_transport(tmp_path,monkeypatch):
    adapter,points,selected,_,calls,_=setup(tmp_path,monkeypatch)
    before={str(p):p.read_bytes() for p in points.source._files}
    assert collect_selected_physical(selected=selected,points=points,issue=adapter.issue,guard=lambda:None)=={'original':'physical'}
    assert len(calls)==1 and not calls[0].exists()
    assert all(Path(p).read_bytes()==raw for p,raw in before.items())


@pytest.mark.parametrize('damage',['producer','revision','module','query','bool_query','retained','scope','duration','extra','exit','oversized','stderr','points','deployment','cycle','interpreter'])
def test_wrong_process_reply_or_changed_originals_never_return_sources(tmp_path,monkeypatch,damage):
    import subprocess
    import household_native_family as family
    adapter,points,selected,response,calls,run=setup(tmp_path,monkeypatch)
    field={'producer':'producer','revision':'code_revision','module':'collector_module','query':'shared_current_point_queries',
        'bool_query':'shared_current_point_queries','retained':'retained_history_points_reused','scope':'source_scope','duration':'seconds'}
    if damage in field:
        response[field[damage]]={'producer':{},'revision':'d'*40,'module':'/different/module.py','query':1,
            'bool_query':False,'retained':False,'scope':'forecast','duration':11}[damage]
    elif damage=='extra':response['alternate_authority']=True
    pinned=family.selected_interpreter
    def changed(argv,**kw):
        result=run(argv,**kw)
        if damage=='exit':result.returncode=1
        elif damage=='oversized':result.stdout=b'x'*1048577
        elif damage=='stderr':result.stderr=b'x'*4097
        elif damage=='points':calls[0].write_bytes(calls[0].read_bytes()+b' ')
        elif damage in ('deployment','cycle'):
            path=Path(selected['stage'])/('deployment.json' if damage=='deployment' else 'cycle.json');path.write_bytes(b'changed original')
        elif damage=='interpreter':monkeypatch.setattr(family,'selected_interpreter',lambda *a,**kw:{'path':'/another/python'})
        return result
    monkeypatch.setattr(subprocess,'run',changed)
    # The function holds the original imported callable, just as a real
    # metadata update changes its result rather than replacing that callable.
    if damage=='interpreter':
        count=[0]
        def different(*a,**kw):
            count[0]+=1
            return pinned(*a,**kw) if count[0]==1 else {'path':'/another/python'}
        monkeypatch.setattr(family,'selected_interpreter',different)
    with pytest.raises(ValueError):collect_selected_physical(selected=selected,points=points,issue=adapter.issue,guard=lambda:None)
    assert calls and not calls[0].exists()


def test_transport_cleanup_does_not_remove_a_replaced_inode(tmp_path,monkeypatch):
    import subprocess,os
    adapter,points,selected,_,calls,run=setup(tmp_path,monkeypatch)
    def replaced(argv,**kw):
        result=run(argv,**kw);other=calls[0].with_suffix('.replacement')
        other.write_bytes(b'other writer');os.replace(other,calls[0]);return result
    monkeypatch.setattr(subprocess,'run',replaced)
    with pytest.raises(ValueError):collect_selected_physical(selected=selected,points=points,issue=adapter.issue,guard=lambda:None)
    assert calls[0].read_bytes()==b'other writer'


def test_unqualified_point_dictionary_cannot_enter_original_driver(tmp_path):
    with pytest.raises(ValueError):collect_selected_physical(selected={},points={},issue=None,guard=lambda:None)
