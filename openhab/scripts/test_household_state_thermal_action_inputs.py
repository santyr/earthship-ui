from collections import Counter
import pytest
from household.thermal_action_features import build_action_candidate_inputs
from test_household_state_thermal_actions import fixture,change,native_geometry,ORIGIN

POLICY=dict(lookback_seconds=600,maximum_gap_seconds=120)
GLAZING=dict(azimuth_degrees=165,tilt_from_vertical_degrees=25.5,has_overhang=False)


def build(rows=None,**kwargs):
    specs,originals=fixture()
    rows=originals if rows is None else rows
    calls=[]
    def read(**query):
        calls.append(query)
        return [r for r in rows if r['key'] in query['keys']]
    result=build_action_candidate_inputs(snapshot={'snapshot_id':'b'*64},history_reader=read,
        registry=specs,origin=ORIGIN,known_at=ORIGIN,glazing_scope='glazing_plane',
        duration_policy=kwargs.pop('duration_policy',POLICY),**kwargs)
    return result,calls


def test_combined_inputs_use_one_bounded_read_per_source_and_native_angles():
    _,rows=fixture()
    rows.append(change(rows[5],event_at='2026-11-04T00:58:00Z',available_at='2026-11-04T00:58:01Z'))
    result,calls=build(rows,geometry=native_geometry(25.5,165),glazing=GLAZING)
    assert Counter(q['keys'][0] for q in calls)==Counter({r['key']:1 for r in rows})
    shade_query=next(q for q in calls if q['keys']==[rows[5]['key']])
    assert shade_query['policy']==dict(limit=4096,event_from='2026-11-04T00:50:00+00:00')
    assert result['values']['shade_open_observed_duration_seconds']==120
    assert result['values']['glazing_incidence_cosine']==pytest.approx(1)
    assert result['values']['solar_aperture_proxy_w_m2']==300
    assert not result['action_effect_qualified'] and not result['selected_model_changed']


def test_missing_inputs_remain_unknown_and_geometry_changes_cohort():
    result,_=build([])
    assert result['values']['shade_open_observed_duration_seconds'] is None
    assert result['values']['glazing_incidence_cosine'] is None
    assert result['geometry_unavailable_reason']=='retained_geometry_not_supplied'
    plain,_=build()
    angled,_=build(geometry=native_geometry(25,165),glazing=GLAZING)
    other_time,_=build(geometry=native_geometry(60,165),glazing=GLAZING)
    assert plain['cohort_id']!=angled['cohort_id']
    assert angled['cohort_id']==other_time['cohort_id']


def test_longer_duration_window_cannot_fill_unavailable_base_position():
    _,rows=fixture()
    rows[5]=change(rows[5],event_at='2026-11-04T00:57:00Z',available_at='2026-11-04T00:57:01Z')
    result,_=build(rows,duration_policy=dict(lookback_seconds=600,maximum_gap_seconds=300))
    assert result['values']['shade_open'] is None
    assert result['values']['shade_open_observed_duration_seconds'] is None
    assert result['position_durations']['shade_open']['reason']=='candidate_position_unavailable_or_different'


@pytest.mark.parametrize('policy',[{},dict(lookback_seconds=True,maximum_gap_seconds=120),dict(lookback_seconds=600,maximum_gap_seconds=0)])
def test_invalid_duration_policy_refused(policy):
    with pytest.raises(ValueError,match='policy'):build(duration_policy=policy)


def test_partial_geometry_refused():
    with pytest.raises(ValueError,match='together'):build(glazing=GLAZING)
