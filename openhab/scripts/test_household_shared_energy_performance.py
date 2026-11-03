from datetime import datetime,timedelta,timezone
from copy import deepcopy
import pytest
from household.shared_energy_performance import performance,POPULATION


def case():
    # Repeated local 01:00 hours on the actual Denver fall-back date.
    now=datetime(2026,11,1,11,tzinfo=timezone.utc)
    source=dict(forecast_population=POPULATION,origin=dict(issued_at='2026-11-01T08:00:15+00:00',cohort_id='a'*64,calibration_model_sha256=None))
    rows=[dict(issued_at=f'2026-11-01T0{hour}:00:15+00:00',cohort_id='a'*64,score_file_sha256=None) for hour in (7,8)]
    return source,rows,now


def test_dst_distinct_utc_origins_and_unscored_maturity_remain_visible():
    source,rows,now=case()
    report=performance(rows,source=source,read_score=lambda r:pytest.fail('unscored original read'),generated_at=now,guard=lambda:None)
    assert report['independent_origin_days']==1
    assert report['first_issue']=='2026-11-01T07:00:15+00:00' and report['last_issue']=='2026-11-01T08:00:15+00:00'
    for name in ('soc','load'):
        assert report['by_horizon']['1'][name]['attempted_count']==2
        assert report['by_horizon']['1'][name]['count']==0
        assert report['by_horizon']['6'][name]['attempted_count']==0
    assert report['by_horizon']['1']['soc']['mae_soc_pct']['calibrated_pv'] is None
    assert report['calibration_model_sha256'] is None and report['model_version_count']==0


def test_legacy_or_other_cohort_rows_do_not_contribute_to_shared_metrics():
    source,rows,now=case();other=deepcopy(rows[0]);other.update(cohort_id='b'*64,score_file_sha256='c'*64)
    a=performance(rows,source=source,read_score=lambda r:pytest.fail('unexpected score'),generated_at=now,guard=lambda:None)
    b=performance([other,*rows],source=source,read_score=lambda r:pytest.fail('other cohort score read'),generated_at=now,guard=lambda:None)
    assert a==b
    source['forecast_population']='legacy'
    with pytest.raises(ValueError,match='population'):performance(rows,source=source,read_score=lambda r:None,generated_at=now,guard=lambda:None)


@pytest.mark.parametrize('damage',['duplicate','future','expired','bound'])
def test_invalid_shared_reporting_window_refuses(damage):
    source,rows,now=case()
    if damage=='duplicate':rows.append(deepcopy(rows[0]))
    elif damage=='future':rows[0]['issued_at']=(now+timedelta(hours=1)).isoformat()
    elif damage=='expired':rows[0]['issued_at']=(now-timedelta(days=8)).isoformat()
    else:rows=[dict(rows[0],cohort_id='b'*64) for _ in range(513)]
    with pytest.raises(ValueError):performance(rows,source=source,read_score=lambda r:None,generated_at=now,guard=lambda:None)
