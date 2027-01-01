from copy import deepcopy

import pytest

from household.codec import canonical
from household.solar_resource import SolarResource
from household_pv_components import array_projection
from review_heat_transfer import specification_at_review
from review_sky_methods import assess
from test_site_sunlight import inputs, ARRAY, check


def test_isolating_sky_inputs_never_changes_selected_projection_or_clock():
    args = inputs()
    guard = args.pop('guard')
    engine = SolarResource()
    w = engine.prepare(**args, guard=guard)
    raw = array_projection(engine,w,array=ARRAY,guard=guard)
    before = canonical(raw)
    case = dict(state='a'*64,bundle='b'*64,selected_raw=raw,near=args)
    r = assess(case,specification_at_review(),guard,anisotropic=False)
    assert not r['automatic_actuation'] and r['measured'] is False
    assert set(r['trials'])=={'native','without_terrain','total_only'}
    assert r['sources']['native']['raw_pv']==raw['projection_sha256']
    assert r['sources']['native']['solar']!=r['sources']['total_only']['solar']
    assert r['trials']['native']['covered_seconds']==7200
    assert r['trials']['native']['complete']['raw_kwh_dc']==pytest.approx(raw['potential_pv_kwh'])
    assert canonical(raw)==before
    bad = deepcopy(case)
    bad['selected_raw']['potential_pv_kwh']+=.1
    with pytest.raises(ValueError):
        assess(bad,specification_at_review(),check,anisotropic=False)
