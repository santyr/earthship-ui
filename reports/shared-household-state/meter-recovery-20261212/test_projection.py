from hashlib import sha256
import pytest
from grouped_budget import verify, proposal
from replay_batch import pending
from test_batch import ROW, KEY


def example():
    return dict(schema='earthship-retained-multiday-score-replay/v1', report_id='id',
                report_bytes_sha256=sha256(b'report').hexdigest(),
                original_clocks_and_bytes_equal=True, scratch_cleaned=True,
                operational_selection_changed=False, automatic_actuation=False,
                observation_acquisition=False)


@pytest.mark.parametrize('field', list(example()))
def test_replay_binding(field):
    evidence = example()
    verify(evidence, b'report', {'report_id':'id'})
    evidence[field] = None
    with pytest.raises(ValueError, match='cold replay'):
        verify(evidence, b'report', {'report_id':'id'})


def test_assessment_without_proof_excluded(tmp_path):
    assert not list(pending(tmp_path, [ROW]))
    reports = tmp_path/'reports'
    reports.mkdir()
    (reports/(KEY+'.private.json')).touch()
    assert list(pending(tmp_path, [ROW])) == [ROW]
    ref = {}
    assert proposal(tmp_path,tmp_path,KEY,ref,None,None,None) == (None,0)
    assert not ref
    (tmp_path/(KEY+'.replay.private.json')).touch()
    assert not list(pending(tmp_path, [ROW]))
    with pytest.raises(ValueError, match='duplicate candidate'):
        list(pending(tmp_path,[ROW,ROW]))
