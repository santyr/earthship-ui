from datetime import timedelta
import pytest
from test_review_multiday_scores import NOW, row
from multiday_progress import compare


def progress(a, b):
    return compare(a, NOW, b, NOW + timedelta(hours=1))[24]


def test_late_and_new_are_distinct():
    late = row(72)
    new = dict(row(73), assessed=(NOW + timedelta(hours=1)).isoformat())
    result = progress([row(72, actual=None)], [late, new])
    assert result['late']['n'] == result['new']['n'] == 1
    assert result['missing'] == {}


def test_later_enrollment_is_separate_from_late_score():
    result = progress([row(0)], [row(0), row(1)])
    assert result['later_enrollment']['n'] == 1
    assert result['late'] is result['new'] is None


def test_missing_and_unchanged_have_no_new_metrics():
    result = progress([row(0)], [row(0), row(73, actual=None)])
    assert result['new'] is result['late'] is None
    assert result['missing'] == {'no_report': 1}


@pytest.mark.parametrize('after', [[], [row(0, actual=78)], [row(0, actual=None)],
                                  [dict(row(0), cohort='other')], [dict(row(0), key='other')]])
def test_retained_results_must_survive(after):
    with pytest.raises(ValueError):
        progress([row(0)], after)


def test_load_revision_detected():
    before, after = row(0), row(0)
    for r, error in [(before, .1), (after, .2)]:
        r['scores']['24'].update(load='scored', covered=3599., load_err=error)
    with pytest.raises(ValueError):
        progress([before], [after])


def test_must_advance():
    with pytest.raises(ValueError):
        compare([row(0)], NOW, [row(0)], NOW)
