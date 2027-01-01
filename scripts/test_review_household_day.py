import pytest
from review_household_day import choose, yesterday


@pytest.mark.parametrize(('captured', 'offset'), [
    ('2026-03-09T06:05:00Z', '-06:00'), ('2026-03-08T12:05:00Z', '-07:00'),
    ('2026-11-02T07:05:00Z', '-07:00'), ('2026-11-01T15:05:00Z', '-06:00')])
def test_previous_day_at_dated_denver_issue(captured, offset):
    target = yesterday(captured)
    assert target.isoformat().endswith('T09:00:15' + offset)
    assert target.day in (7, 8, 1, 31)


def test_day_selector_never_substitutes_nearby_issue_or_similar_confirmation():
    at = yesterday('2026-12-30T17:11:15Z')
    power = dict(issued_at='2026-12-29T16:00:15+00:00', state_id='a', owner='shared_energy', horizon_hours=None)
    thermal = dict(power, owner='shared_thermal', horizon_hours=6)
    assert choose([thermal, power], at) == 'a'
    assert choose([power], at) == 'a'
    for refs in ([power, power], [thermal, dict(power, state_id='b')],
                 [dict(power, issued_at='2026-12-29T16:05:15Z')], [dict(thermal, horizon_hours=12)]):
        with pytest.raises(ValueError):
            choose(refs, at)
