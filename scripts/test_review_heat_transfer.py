from datetime import timedelta

import pytest
from review_heat_transfer import (
    FIRST, DAYS, HOUR, CONTRASTS, stamp, reopen, conditional,
    canonical, loads, fit_earlier, specification_at_review
)


def record():
    glass = specification_at_review()
    support = dict(through=FIRST-6*24*HOUR, known_at=FIRST, hours=1100, capacity_identified=False)
    held = dict(plant=dict(ca=2., cm=20., ham=.15, hao=.4, hmb=.08, air_share=.61),
                operator=dict(air_fraction=.12, offset_c=0.), assumed_internal_kw=0., support=support)
    return glass, dict(schema='earthship-heat-transfer-development/v1', issued=False, qualified=False,
                       automatic_actuation=False, selection_allowed=False, as_of=FIRST,
                       latest=FIRST-HOUR, through=support['through'], epochs={'air':'early'}, site='a',
                       glazing=glass.configuration_id, training_hours=1100,
                       fitted={k:held if k=='glass' else dict(refused='unsupported') for k in CONTRASTS})


def test_freeze_has_a_distinct_date_population_and_original_inputs():
    assert len(DAYS)==29 and DAYS[0]=='2026-12-01' and DAYS[-1]=='2026-12-29'
    glass, body = record()
    frozen = loads(canonical(stamp(body)))
    result = reopen(frozen,glass,frozen['transfer_id'])
    assert result['glass'][0].plant.ca == 2
    assert result['horizontal'][0] is None
    with pytest.raises(ValueError, match='response'):
        reopen(dict(frozen,inputs=['other']),glass,frozen['transfer_id'])
    with pytest.raises(ValueError, match='epoch'):
        conditional({},[dict(site='a',epochs={'air':'changed'})],[],glass,frozen,frozen['transfer_id'],lambda:None)


@pytest.mark.parametrize('change',[
    {'through':FIRST-23*HOUR}, {'latest':FIRST+timedelta(seconds=1)}, {'issued':True},
    {'automatic_actuation':True}, {'glazing':'different'}, {'selection_allowed':True},
    {'training_hours':1101},
])
def test_reject_time_leaks_and_relabelled_results_even_with_updated_digest(change):
    glass, body = record()
    value = loads(canonical(stamp(body | change)))
    with pytest.raises(ValueError):
        reopen(value,glass,value['transfer_id'])


def test_excludes_post_cutoff_and_refuses_a_grid_shift(monkeypatch):
    glass, _ = record()
    newer = dict(end=FIRST.isoformat(), available_at=(FIRST+HOUR).isoformat())
    old = dict(end=(FIRST-74*HOUR).isoformat(), available_at=(FIRST-72*HOUR).isoformat())
    monkeypatch.setattr('review_heat_transfer.observations',lambda *args: {})
    with pytest.raises(ValueError, match='gap or late'):
        fit_earlier(dict(start=(FIRST-50*24*HOUR).isoformat()), [old,newer], [], glass, lambda:None)
    with pytest.raises(ValueError, match='training window'):
        fit_earlier(dict(start=(FIRST-50*24*HOUR).isoformat()), [newer], [], glass, lambda:None)
