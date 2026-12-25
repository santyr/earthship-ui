from datetime import datetime, timedelta, timezone

import pytest

from review_pv_delivery import review

T = datetime(2026, 12, 22, 14, tzinfo=timezone.utc)


def packet():
    origin = T - timedelta(minutes=5)
    hour = dict(start=T.isoformat(), score='a'*64, meter='b'*64, policy='c'*64,
                model='d'*64, bins=[dict(start=(T+timedelta(minutes=i*5)).isoformat(),
                                        solar=40, scope='low_input') for i in range(12)])
    steps = [dict(start=(origin+timedelta(hours=i)).isoformat(),
                  end=(origin+timedelta(hours=i+1)).isoformat(), value=v)
             for i,v in enumerate([1.2, 2.4])]
    capture = dict(start=hour['start'], score=hour['score'], origin=origin.isoformat(),
                   product='e'*64, model='storage', intervals=steps, outputs=[[.05, 300]]*12)
    return hour, capture


def test_overlap_missing_score_and_low_input():
    h,c = packet()
    missing = dict(start=(T+timedelta(hours=1)).isoformat(),status='no_selected_score')
    r = review([h,missing],[c,missing])
    assert r['missing']==[missing['start']]
    x = r['groups']['below_100']
    assert x['hours']==1 and x['proxy_eligible_bins']==0
    assert r['by_local_hour']=={'7':x}
    assert x['capture_kwh']==pytest.approx(1.3)
    assert x['controller_kwh']==pytest.approx(.6)
    assert x['mean_signed_w']==pytest.approx(700)
    assert r['groups']['at_least_100']['mean_signed_w'] is None
    assert not r['promotion_allowed'] and not r['automatic_actuation']


def test_missing_light_and_weak_coverage_are_explicit():
    h,c=packet()
    h['bins'][1]['solar']=None
    assert review([h],[c])['groups']['unknown_light']['hours']==1
    c['outputs'][2]=[.04,284]
    r=review([h],[c])
    assert r['insufficient_coverage']==[h['start']]
    assert r['groups']['all']['hours']==0


@pytest.mark.parametrize('error',['gap','duplicate','late','nan','identity','negative','phase'])
def test_invalid_evidence(error):
    h,c=packet()
    if error=='gap': c['intervals'][1]['start']=T.isoformat()
    if error=='late': c['origin']=(T+timedelta(seconds=1)).isoformat()
    if error=='nan': c['outputs'][1]=[float('nan'),300]
    if error=='identity': c['score']='f'*64
    if error=='negative': c['intervals'][0]['value']=-1
    if error=='phase': h['bins'][3]['start']=T.isoformat()
    n=2 if error=='duplicate' else 1
    with pytest.raises(ValueError):
        review([h]*n,[c]*n)


def test_partial_bin_boundary_and_coverage_weighting():
    h,c=packet()
    # Move the native hour switch into the last five-minute meter interval.
    for step in c['intervals']:
        for key in ('start','end'):
            step[key]=(datetime.fromisoformat(step[key])+timedelta(seconds=150)).isoformat()
    c['origin']=c['intervals'][0]['start']
    c['outputs'][-1]=[.04,285]
    for b in h['bins']:
        b.update(solar=100, scope='reference')
    group=review([h],[c])['groups']['at_least_100']
    assert group['capture_kwh']==pytest.approx(1.1+.15*285/300)
    assert group['controller_kwh']==pytest.approx(.59)
    assert group['covered_seconds']==3585
    assert group['proxy_eligible_bins']==12


def test_distinct_hours_cannot_mix_meter_histories():
    h,c=packet()
    later=timedelta(hours=1)
    def shifted(value):
        return (datetime.fromisoformat(value)+later).isoformat()
    h2,c2=packet()
    h2['meter']='f'*64
    h2['score']=c2['score']='1'*64
    h2['start']=c2['start']=shifted(h['start'])
    c2['origin']=shifted(c['origin'])
    for b in h2['bins']:
        b['start']=shifted(b['start'])
    for step in c2['intervals']:
        for k in ('start','end'):
            step[k]=shifted(step[k])
    with pytest.raises(ValueError,match='common meter'):
        review([h,h2],[c,c2])
