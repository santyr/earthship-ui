from datetime import timedelta

import pytest

from charge_followup import followup
from review_multiday_scores import stamp


def case():
    start = stamp('2026-12-14T16:00:00Z')  # 09:00 Denver
    stream = 'b'*64
    hours = [dict(at=(start+timedelta(hours=i)).isoformat(), item=613,
                  bank=start.isoformat(), source='d'*64,
                  segments=[[0, 3600, 100 if i < 9 else 80, stream]]) for i in range(34)]
    issue = dict(origin='2026-12-15T01:00:15Z', initial=80, stream=stream, lows={'24': 81},
                 scores={'24': dict(soc='scored', actual=80),
                         '12': dict(soc='scored', actual=80, forecast=82)})
    day = dict(date='2026-12-14', pairs=[[hours[0]['at'], hours[1]['at']]], n=1)
    return issue, day, hours


def test_between_sample_dip_keeps_original_pair():
    issue, day, hours = case()
    s = issue['stream']
    hours[1]['segments'] = [[0, 110, 100, s], [110, 120, 99, s], [120, 3600, 100, s]]
    report = followup(issue, day, hours)
    assert report['morning_error'] == 2 and report['low_error'] == 1
    assert report['pairs'][0]['below_full_seconds'] == [0, 10]
    assert report['pairs'][0]['supported'] is False


def test_half_open_and_coverage():
    issue, day, hours = case()
    s = issue['stream']
    hours[1]['segments'] = [[0, 285, 100, s], [300, 3600, 99, s]]
    result = followup(issue, day, hours)['pairs'][0]
    assert result['supported'] and result['covered_seconds'] == [300, 285]
    hours[1]['segments'][0][1] = 284
    assert not followup(issue, day, hours)['pairs'][0]['supported']


@pytest.mark.parametrize('fault', ['bank', 'gap', 'stream', 'date', 'reuse', 'order',
                                    'issue', 'morning', 'status', 'initial', 'overlap', 'grid'])
def test_reject_invalid_join(fault):
    issue, day, hours = case()
    if fault == 'bank':
        hours[5]['item'] += 1
    elif fault == 'gap':
        hours.pop(3)
    elif fault == 'stream':
        hours[6]['segments'][0][-1] = 'a'*64
    elif fault == 'date':
        day['date'] = '2026-12-15'
    elif fault == 'reuse':
        day['pairs'] *= 2
        day['n'] = 2
    elif fault == 'order':
        day['pairs'][0].reverse()
    elif fault == 'issue':
        issue['origin'] = '2026-12-15T01:00:00Z'
    elif fault == 'morning':
        issue['scores']['12']['actual'] = 79
    elif fault == 'status':
        issue['scores']['12']['soc'] = 'missing'
    elif fault == 'overlap':
        day['pairs'][0][1] = '2026-12-15T01:00:00Z'
    elif fault == 'initial':
        issue['initial'] = 76
    else:
        day['pairs'][0][1] = '2026-12-14T17:01:00Z'
    with pytest.raises(ValueError):
        followup(issue, day, hours)
