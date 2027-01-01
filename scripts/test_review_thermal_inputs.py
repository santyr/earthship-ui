import pytest
from review_thermal_inputs import gap_summary, read


def test_gaps_are_consecutive_missing_points_including_boundaries():
    assert gap_summary([False, False, True, False, True, False, False, False]) == dict(
        covered=2, eligible=8, longest_consecutive_missing=3)
    assert gap_summary([]) == dict(covered=0, eligible=0, longest_consecutive_missing=0)
    with pytest.raises(ValueError):
        gap_summary([1, 0])


def test_bounded_receipt_input(tmp_path):
    path = tmp_path / 'small'
    path.write_bytes(b'abcdef')
    assert read(path, 6) == b'abcdef'
    with pytest.raises(ValueError):
        read(path, 5)


def test_one_failed_receiver_cannot_erase_a_separate_observation():
    from datetime import datetime, timedelta, timezone
    from review_thermal_inputs import channel_failures, separate_point
    at = datetime(2026, 12, 23, 2, 5, tzinfo=timezone.utc)
    rows = dict(air=71., mass=None, outdoor=17., radiation=36.)
    snap = dict(start=at, end=at+timedelta(minutes=5),
                series_by_role={k: [[at, v]] for k, v in rows.items()})
    observed, bad = channel_failures(snap)
    joint = [at, None, None, None, None, True]
    assert separate_point(at, joint, observed, bad) == ([71., None, 17., 36.], ['mass'])
    assert separate_point(at, [*joint[:-1], False], observed, bad)[0][-1] == 0.
    with pytest.raises(ValueError, match='joint exclusion'):
        separate_point(at, [at,71.,None,17.,36.,True], observed, bad)
    snap['series_by_role']['outdoor'][0][1] = 145.
    pair = separate_point(at, joint, *channel_failures(snap))
    assert pair == ([71., None, None, 36.], ['mass', 'outdoor'])
