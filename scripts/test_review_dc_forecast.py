from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import identity
from test_household_multiday_outcomes import setup
from review_dc_forecast import FIRST, issues, replay, select

def receipt():
    data = setup()
    return dict(candidate=data['candidate'], inputs=dict(state=data['state']))

def test_exact_starts_no_replacement():
    slots = issues()
    assert len(slots) == 30 and slots[-1].isoformat() == '2027-01-22T15:00:15+00:00'
    row = dict(origin=FIRST.isoformat())
    panel = select([row, dict(origin=(FIRST + timedelta(seconds=1)).isoformat())])
    assert panel[FIRST] is row and sum(v is None for v in panel.values()) == 29
    with pytest.raises(ValueError):
        select([row, row])

def test_adjustment_uses_issue_only():
    original = receipt()
    old = deepcopy(original)
    report = replay(original)
    assert original == old
    assert len(report['adjusted']) == 72
    assert all(0 <= x <= y['nominal_soc_pct'] + 1e-9 for x,y in
               zip(report['adjusted'], original['candidate']['storage']['trajectory'], strict=True))
    assert any(x < y['nominal_soc_pct'] for x,y in
               zip(report['adjusted'], original['candidate']['storage']['trajectory'], strict=True))
    assert not report['promotion_allowed'] and not report['automatic_actuation']

@pytest.mark.parametrize('damage', ['id','storage','bundle','authority'])
def test_drift_rejected(damage):
    r = receipt()
    c = r['candidate']
    if damage == 'id':
        c['candidate_id'] = '0' * 64
    elif damage == 'bundle':
        r['inputs']['state']['forecast']['bundle_id'] = '0' * 64
    else:
        if damage == 'storage':
            c['storage']['trajectory'][0]['nominal_soc_pct'] += 1
        else:
            c['promotion_allowed'] = True
        c['candidate_id'] = identity({k:v for k,v in c.items() if k != 'candidate_id'})
    with pytest.raises(ValueError):
        replay(r)
