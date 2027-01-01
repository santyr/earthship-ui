"""A shared movement changes both apertures but contributes one motion cost."""
from copy import deepcopy
from datetime import timedelta

import pytest

from household.codec import identity
from household.shade_coverage import coverage
from review_shade_replay import shared_travel_example
from household.shade_study import check_preview, prepare
from household.shade_search import study
from review_shade_cases import START, snapshots, evidence, sky, glass_config, LIMITS, FABRICS, PLANT, State


@pytest.fixture(scope='module')
def owners():
    return snapshots()


@pytest.fixture
def linked(owners):
    glass=glass_config()
    weather=(sky(glass,'clear'),)
    initial=State(26.,27.)
    fabrics=(FABRICS[0],)
    sample=evidence(glass,owners['all'],weather,PLANT,initial,fabrics,pct=100)
    return glass,sample,weather,initial,fabrics


def run(linked):
    glass,sample,weather,initial,fabrics=linked
    return study(glass,sample,LIMITS,weather,fabrics,PLANT,initial,now=sample['known_at'],guard=lambda:None)


def test_one_drive_two_apertures_one_observation_and_same_heat(linked):
    glass,e,*_=linked
    original=run(linked)
    shared_travel_example(linked[0],e,'shade-1','shade-2')
    result=run(linked)
    assert result['commands']==0 and result['manual_only'] and not result['automatic_actuation']
    assert result['coverage_revision']==identity(e['coverage'])
    assert result['hold']==original['hold']
    assert result['rollouts']==original['rollouts']
    provenance=result['position_evidence']
    assert len(provenance)==26
    assert provenance['shade-2']['measured_open_pct'] is None
    assert provenance['shade-2']['assumed_open_pct']==provenance['shade-1']['measured_open_pct']==100
    assert provenance['shade-2']['confidence']=='assumed_common_travel'
    assert len({v['event_id'] for v in provenance.values()})==25
    widest=next(a for a in result['alternatives'] if a['windows']==26 and a['target_open_pct']==0)
    assert widest['moves']==50 and widest['direction_changes']==25 and widest['travel_pct_points']==5000
    assert any(a['range']==widest['range'] and a['moves']==52 for a in original['alternatives'])
    assert check_preview(result,glass,e,LIMITS,now=e['known_at'])
    e['coverage']['supersedes']='e'*64
    assert not check_preview(result,glass,e,LIMITS,now=e['known_at'])


@pytest.mark.parametrize('mode',['private','unknown','all'])
def test_override_closes_the_coupled_set_without_stopping_other_kitchen_windows(linked,owners,mode):
    glass,e,*_=linked
    shared_travel_example(linked[0],e,'shade-1','shade-18')
    e['owner']=owners[mode]
    result=run(linked)
    assert result['commands']==0 and result['alternatives']
    assert any('shade-2' in keys for a in result['alternatives'] for _,keys in a['groups'])
    for alt in result['alternatives']:
        for _,keys in alt['groups']:
            assert ('shade-1' in keys)==('shade-18' in keys)
    if mode!='all':
        assert result['excluded']['shade-1']=='shared_travel_inhibited'
        assert result['excluded']['shade-18']=='policy'
    else:
        assert 'shade-1' not in result['excluded']
        assert any(a['windows']==26 for a in result['alternatives'])
    assert prepare(glass,e,LIMITS,now=e['known_at'])['held']['shade-18']==100


def test_lost_source_or_follower_manual_hold_never_creates_permission(linked):
    _,e,*_=linked
    shared_travel_example(linked[0],e,'shade-1','shade-2')
    e['members']['shade-2']['manual_clear']=False
    assert run(linked)['excluded']['shade-1']=='shared_travel_inhibited'
    e['members']['shade-1']['observed']=None
    result=run(linked)
    assert result['status']=='withheld' and result['hold'] is None and not result['alternatives']


@pytest.mark.parametrize('fault',['incomplete','duplicate','mapping','epoch','foreign','newer','ambiguous','unbound'])
def test_ambiguous_coverage_never_defaults_to_independent_windows(linked,fault):
    g,e,*_=linked
    old=deepcopy(e['members']['shade-2'])
    shared_travel_example(linked[0],e,'shade-1','shade-2')
    doc=e['coverage']
    rows=doc['drives']
    if fault=='incomplete':rows.pop()
    if fault=='duplicate':rows[0]['windows'].append('shade-3')
    if fault=='mapping':rows[0]['mapping_id']='9'*64
    if fault=='epoch':e['members']['shade-2']['epoch']='replacement'
    if fault=='foreign':rows[0]['windows'].append('shade-27')
    if fault=='newer':doc['known_at']=(START+timedelta(seconds=1)).isoformat()
    if fault=='ambiguous':e['members']['shade-2']=old
    if fault=='unbound':e['coverage']=None
    with pytest.raises(ValueError):
        coverage(g,e)
