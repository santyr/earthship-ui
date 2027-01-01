from datetime import datetime, timedelta, timezone
import pytest
from household.solar_planes import Incident
from household.glazing import specification
from review_clear_day import summarize
from test_household_glazing import load

DAY = [datetime(2026, 12, 21, tzinfo=timezone.utc) + timedelta(minutes=i) for i in range(1440)]


def test_components_at_controlled_peak_and_darkness():
    open_sun = Incident(1., 1000., 0., 0.)
    dark = Incident(0., 0., 0., 0.)
    windows = [dark]*600 + [open_sun]*5 + [dark]*835
    pv = [dark]*1440
    glass = specification(*load())
    response = summarize(glass, dict(dc_nameplate_w=4200), windows, pv, DAY, guard=lambda:None)
    assert response['peak_kw_th'] == pytest.approx(35.899386, abs=.0001)
    assert response['heat_kwh_th'] == pytest.approx(2.99162, abs=.0001)
    assert response['peak_at'] == DAY[600].isoformat()
    assert response['potential_kwh_dc'] == {'-5':0, '5':0}
    assert summarize(glass, dict(dc_nameplate_w=4200), pv, windows, DAY,
                     guard=lambda:None)['potential_kwh_dc']['-5'] > 0
    with pytest.raises(ValueError):
        summarize(glass, {}, windows[:-1], pv, DAY, guard=lambda:None)


def test_ground_sensitivity_does_not_change_sky_or_beam():
    from review_clear_day import reflected
    source = Incident(.75, 90, 75, 10)
    changed, = reflected([source], .2, .6)
    assert changed.cosine == source.cosine and changed.beam == source.beam and changed.sky == source.sky
    assert changed.ground == pytest.approx(30) and source.ground == 10
    with pytest.raises(ValueError):
        reflected([source], 0, .6)
