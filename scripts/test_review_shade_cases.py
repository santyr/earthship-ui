"""The existing policy model supplies every verdict. No motor code."""
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta

import pytest

from household.shade_search import study
from household.shade_study import prepare, exposure, check_preview
from review_shade_cases import (START, snapshots, evidence, sky, member, glass_config,
                                LIMITS, FABRICS, PLANT, State)


@pytest.fixture(scope='module')
def owners():
    return snapshots()


@pytest.fixture
def fixture(owners):
    g = glass_config()
    w = (sky(g,'clear'),)
    x = State(26.,27.)
    f = (FABRICS[0],)
    e = evidence(g,owners['all'],w,PLANT,x,f,pct=100)
    return g,e,w,f,x


def evaluate(fixture,limits=LIMITS):
    g,e,w,f,x = fixture
    return study(g,e,limits,w,f,PLANT,x,now=START.isoformat(),guard=lambda:None)


@pytest.mark.parametrize('mode,excluded', (
    ('all',()),('private',('bathroom','bedroom')),('unknown',('bathroom','bedroom')),
    ('paused',('kitchen',)),('unreconciled',('living',)),
    ('disconnected',None),('default',None),('current',None)))
def test_consume_policy_without_synthesizing_authority(fixture,owners,mode,excluded):
    g,e,*_ = fixture
    e['owner'] = owners[mode]
    frame = prepare(g,e,LIMITS,now=START.isoformat())
    assert set(frame['excluded']) == {a.shade_id for a in g.apertures if excluded is None or a.zone in excluded}
    assert len(frame['held'])==26
    if excluded is None:
        result = evaluate(fixture)
        assert result['reason']=='no_permitted_contrast' and result['first'] is None


def test_exclusion_recomputes_and_changed_snapshot_discards_every_alternative(fixture,owners):
    g,e,*_ = fixture
    e['owner'] = owners['private']
    e['members']['shade-2']['healthy'] = False
    e['members']['shade-4']['privacy_clear'] = False
    e['members']['shade-6']['last_movement'] = (START-timedelta(minutes=1)).isoformat()
    e['members']['shade-9'] = member(g.apertures[8],START,30,True)
    result = evaluate(fixture)
    assert result['commands']==0 and result['automatic_actuation'] is False
    assert result['schedules'] <= 64 and result['first']
    assert result['excluded']['shade-2']=='health'
    assert result['excluded']['shade-6']=='settling_or_dwell'
    assert result['excluded']['shade-4']=='privacy'
    assert result['excluded']['shade-9']=='manual_or_unknown_movement'
    assert result['position_evidence']['shade-9']['measured_open_pct']==30
    assert result['position_evidence']['shade-20']['measured_open_pct']==100
    for x in result['alternatives']:
        for _,ids in x['groups']:
            assert not set(ids) & set(result['excluded'])
    assert result['first']['target_open_pct'] < 100
    def valid(snapshot,minutes=0):
        return check_preview(result,g,snapshot,LIMITS,now=(START+timedelta(minutes=minutes)).isoformat())
    assert valid(e) and not valid(e,5) and not valid(e,15)
    for key in ('all','resumed','reboot','disconnected','unknown'):
        assert not valid(dict(e,owner=owners[key]))
    assert not valid(dict(e,issue_id='a'*64))
    changed = deepcopy(e)
    changed['members']['shade-1'] = member(g.apertures[0],START,80,True)
    assert not valid(changed)
    changed['members']['shade-1']['observed'] = None
    assert not valid(changed)
    assert not valid(dict(e,experiment='a'*64))
    e['members']['shade-20']['observed'] = None
    assert evaluate(fixture)['reason']=='unknown_reference'
    altered = deepcopy(result)
    altered['first']['target_open_pct']=51
    assert not check_preview(altered,g,changed,LIMITS,now=START.isoformat())


def test_no_restored_estimated_ack_or_unmatched_mapping_can_replace_feedback(fixture):
    g,e,*_ = fixture
    row = e['members']['shade-5']
    row.update(request=0,acknowledgement='ok',reported=100,estimated=50,preview=75)
    assert prepare(g,e,LIMITS,now=e['origin'])['held']['shade-5']==100
    row['epoch']='new'
    assert evaluate(fixture)['reason']=='unknown_reference'
    row.update(epoch='no-hardware',observed=None)
    assert evaluate(fixture)['reason']=='unknown_reference'
    with pytest.raises(ValueError):
        prepare(g,e,LIMITS,now=(START+timedelta(minutes=15)).isoformat())


def test_dwell_travel_curves_and_covered_glass(fixture):
    g,e,*_ = fixture
    assert evaluate(fixture,replace(LIMITS,dwell_minutes=121))['first'] is None
    assert evaluate(fixture,replace(LIMITS,max_travel=40.))['first'] is None
    closed = {a.shade_id:0. for a in g.apertures}
    x = exposure(g,FABRICS[0],closed)
    y = exposure(g,FABRICS[-1],closed)
    assert 0 < x.direct_m2 < y.direct_m2 < g.area_m2
    assert x.diffuse_m2 > x.direct_m2
    assert FABRICS[-1].fraction(50)==.58
    with pytest.raises(ValueError):
        replace(FABRICS[0],travel=((0,0),(50,.4),(80,.2),(100,1)))


def test_search_reuses_light_and_ignores_no_effect(fixture):
    g,e,w,f,x=fixture
    clear = replace(f[0].beam,transmitted=1.,reflected=0.)
    f = (replace(f[0],beam=clear,diffuse=clear,loss_reduction_w_m2k=0.),)
    e = evidence(g,e['owner'],w,PLANT,x,f)
    result = evaluate((g,e,w,f,x))
    assert result['status']=='hold_preferred' and result['first'] is None
    assert result['rollouts'] < result['schedules']
    with pytest.raises(ValueError,match='identity changed'):
        evaluate((g,e,w,FABRICS,x))


def test_worst_case_leader_beating_hold_can_still_be_too_sensitive():
    from household.shade_search import _stable_first

    def effect(gain):
        return dict(benefit_f_hours=gain, max_air_difference_f=.8, avoided_hot_f_hours=gain,
                    avoided_cold_f_hours=0., late_cold_improvement_f_hours=0., terminal_improvement_f_hours=0.)

    first = (0, ('shade-1',))
    leader = dict(target_open_pct=0, groups=(first,), _effects=[effect(2.), effect(3.)])
    later = dict(leader, groups=((1, first[1]),))
    partial = dict(leader, target_open_pct=50)
    strong = [effect(.4), effect(6.)]
    assert not _stable_first(leader, [(later, strong)], .2)
    assert not _stable_first(leader, [(partial, strong)], .2)
    assert _stable_first(leader, [(later, [effect(2.01), effect(3.01)])], .2)
    assert _stable_first(leader, [(dict(leader, groups=(first, (1, ('shade-2',)))), strong)], .2)
    strong[1]['avoided_cold_f_hours'] = -1.
    assert _stable_first(leader, [(later, strong)], .2)
