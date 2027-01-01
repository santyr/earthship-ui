"""The syntax index never runs the inspected files or marks a test passed."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from shutil import copytree

import pytest

source = Path(__file__).resolve().with_name('audit-shared-state-acceptance.py')
spec = spec_from_file_location('acceptance_audit', source)
audit = module_from_spec(spec)
spec.loader.exec_module(audit)


@pytest.fixture
def corpus(tmp_path):
    plan = 'docs/earthship-shared-state-plan-2026-10-26-v4'
    copytree(source.parents[1]/plan,tmp_path/plan,
             ignore=lambda folder,names: set(names)-{'MANIFEST.sha256','FULL_PLAN.md'})
    for tree in audit.TREES:
        root=tmp_path/tree
        root.mkdir(parents=True)
        (root/'test_index.py').write_text(
            'raise AssertionError("discovery executed source")\n'
            'def test_boolean_not_numeric(): pass\n')
    return tmp_path


def test_partition_matches_single_capture_and_preserves_limits(corpus, monkeypatch):
    a=audit.audit(corpus)
    monkeypatch.setattr(audit,'MAX_FILES',1)
    with pytest.raises(ValueError,match='inventory bound'):
        audit.audit(corpus)
    path=corpus/'assessment'
    b=audit.partitioned(corpus,path)
    assert a['tasks']==b['tasks'] and a['python_source_bytes']==b['python_source_bytes']
    assert b['python_source_count']==3 and len(b['inventories'])==3
    assert not b['tests_executed'] and not b['full_plan_complete']
    assert b==json.loads(path.read_bytes())
    for part in b['inventories']:
        data=(corpus/part['path']).read_bytes()
        assert sha256(data).hexdigest()==part['sha256'] and part['file_count']==1
    with pytest.raises(FileExistsError):
        audit.partitioned(corpus,path)
    (corpus/'tests/test_extra.py').write_text('pass\n')
    other=corpus/'next'
    with pytest.raises(ValueError,match='inventory bound'):
        audit.partitioned(corpus,other)
    assert not other.exists()


def test_changed_tree_cannot_finish_and_syntax_error_is_recorded(corpus, monkeypatch):
    file=corpus/'tests/test_index.py'
    file.write_text('!\n')
    assert audit.audit(corpus)['parse_issues']==[dict(path='tests/test_index.py',error='SyntaxError')]
    capture=audit.audit
    def mutate(*args,**kwargs):
        if kwargs.get('tree')=='tests':
            (corpus/'scripts/test_added.py').touch()
        return capture(*args,**kwargs)
    monkeypatch.setattr(audit,'audit',mutate)
    with pytest.raises(ValueError,match='inventory changed'):
        audit.partitioned(corpus,corpus/'unstable')
    assert not (corpus/'unstable').exists()


def test_input_and_output_bounds_still_apply(corpus,monkeypatch):
    with pytest.raises(ValueError,match='byte budget'):
        audit.audit(corpus,tree='scripts',remaining=10)
    monkeypatch.setattr(audit,'MAX_BYTES',2048)
    with pytest.raises(ValueError,match='bounded acceptance'):
        audit.partitioned(corpus,corpus/'large')
    assert not (corpus/'large').exists()


def test_execution_proof_requires_every_parameter_and_a_successful_teardown():
    from verify_shared_behaviors import Record
    spec={'a::b':{'sha256':'v','requested':[['S01','example']]}}
    run=Record(spec)
    run.chosen['a::b']=['a::b[x]','a::b[y]']
    ok=[('setup','passed'),('call','passed'),('teardown','passed')]
    run.results['a::b[x]']=ok
    with pytest.raises(ValueError,match='inventory changed'):
        run.report()
    run.results['a::b[y]']=ok[:-1]+[('teardown','failed')]
    with pytest.raises(ValueError,match='incomplete'):
        run.report()
    run.results['a::b[y]']=ok
    assert run.report()['a::b']['passed']==['a::b[x]','a::b[y]']


def test_subtests_neither_count_as_calls_nor_hide_a_failure(monkeypatch):
    from verify_shared_behaviors import Record
    from types import SimpleNamespace

    class Child(SimpleNamespace):
        pass

    monkeypatch.setattr(pytest, 'SubtestReport', Child, raising=False)
    run=Record({'a::b':{}})
    run.chosen['a::b']=['a::b']
    child=Child(nodeid='a::b', when='call', outcome='passed')
    run.pytest_runtest_logreport(child)
    run.results['a::b']=[('setup','passed'),('teardown','passed')]
    with pytest.raises(ValueError,match='incomplete'):
        run.report()
    run.results['a::b'].insert(1, ('call','passed'))
    assert run.report()['a::b']==dict(passed=['a::b'], subtests={'a::b':1})
    run.pytest_runtest_logreport(Child(nodeid='a::b', when='call', outcome='skipped'))
    with pytest.raises(ValueError,match='subtest'):
        run.report()


def test_mapped_assertion_names_do_not_count_as_exact_matches():
    from verify_shared_behaviors import MAPPED, part
    assert part('S08','openhab/scripts/test_household_common_weather_thermal.py')=='reconsider'
    assert len(MAPPED['bank_change_invalidates_storage_only'])==2
    assert MAPPED['verification_replay_separate']==MAPPED['each_numeric_key_once']
