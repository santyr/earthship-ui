from copy import deepcopy
from datetime import timedelta
import pytest
import score_dc_forecast as audit
from review_dc_forecast import FIRST
from test_household_multiday_outcomes import setup, observed, score, ORIGIN
from household.codec import identity


@pytest.fixture(scope='module')
def original_packet():
    d = setup()
    observed(d, 24, soc=39.)
    s = score(d)
    return (dict(candidate=d['candidate'], inputs=dict(state=d['state'])), s, d['assessed_at'])


@pytest.fixture
def packet(original_packet, monkeypatch):
    monkeypatch.setattr(audit, 'EPOCH', audit.epoch(original_packet[1]['output']['cohort']))
    return original_packet


def test_original_evidence_and_missing(packet):
    r = audit.paired(*packet)
    assert r['scores']['24']['actual'] == 39.
    assert 'actual' not in r['scores']['12']
    assert audit.summary([r], 24, packet[-1])['reserve_observations'] == 1
    assert r['scores']['24']['forecast'] == packet[0]['candidate']['storage']['trajectory'][23]['nominal_soc_pct']


def test_coverage_without_forecasts():
    result = audit.evaluate([], FIRST + timedelta(days=1))
    assert result['starts']['missing'] == 2 and result['starts']['future'] == 28
    assert result['by_lead']['24']['issued'] is None
    assert len(result['absent']) == 30 and result['absent'][0]['status'] == 'missing'
    assert not result['promotion_allowed']


def test_wrong_epoch(packet, monkeypatch):
    monkeypatch.setattr(audit, 'EPOCH', '0'*64)
    assert audit.paired(*packet)['scores']['24']['soc_reason'] == 'epoch_changed'


@pytest.mark.parametrize('damage', ['clock', 'source', 'prediction', 'identity', 'retrospective'])
def test_resealed_conflicts(packet, damage):
    r, s, at = deepcopy(packet)
    if damage == 'clock':
        at -= timedelta(minutes=1)
    elif damage == 'source':
        s['inputs']['endpoint_sources'].pop('24')
    elif damage == 'prediction':
        s['output']['by_horizon']['24']['soc']['predictions_pct']['multiday_nominal'] = -1
    elif damage == 'identity':
        s['inputs']['candidate_id'] = '0'*64
    else:
        s['output']['population'] = 'retrospective_original_inputs'
    s['score_id'] = identity({k:v for k,v in s.items() if k != 'score_id'})
    with pytest.raises(ValueError):
        audit.paired(r, s, at)


def test_bad_tail_is_reported():
    point = dict(soc='scored', actual=29, forecast=30, alternate=32, multiday_nominal=1, hold_initial_soc=2)
    at = FIRST + timedelta(days=2)
    row = dict(origin=FIRST.isoformat(), initial=31, assessed=at.isoformat(), scores={'24': point})
    result = audit.summary([row], 24, at)
    assert result['hold'] == dict(mae=2, p90=2, bias=2, max_over=2)
    assert result['below_30'] == 1
    assert result['regressions'] == ['mae', 'p90', 'max_over']
