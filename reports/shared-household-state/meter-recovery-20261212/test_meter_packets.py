from datetime import datetime, timezone, timedelta
from hashlib import sha256
import pytest

from household_ac_load_window import build_hour_source
from meter_packets import (HOUR, GRACE, canonical, missing_targets, collect,
                           build_endpoint_source, retain, validate)

TARGET = datetime(2026,12,10,11,0,15,tzinfo=timezone.utc)


def example(target):
    late = target + 2*24*HOUR
    args = dict(rows=[], requested_at=late, received_at=late+timedelta(seconds=1))
    return dict(hour=build_hour_source(start=target-HOUR,end=target,item_id=1,**args),
                endpoint=build_endpoint_source(target_at=target,item_id=2,**args))


def test_missing_contract():
    targets=[TARGET+n*HOUR for n in range(33)]
    coverage=canonical(dict(measurements_acquired=False, automatic_actuation=False,
        operational_selection_changed=False, at=(targets[-1]+GRACE).isoformat(),
        targets={t.isoformat():[None,None] for t in targets}))
    audit=dict(coverage=sha256(coverage).hexdigest(), execution_authorized=False,
               counts=dict(inspected=3707), hits=[])
    assert missing_targets(coverage,audit)==targets
    for altered in (dict(hits=[1]),dict(coverage='wrong'),dict(execution_authorized=True)):
        with pytest.raises(ValueError):
            missing_targets(coverage,{**audit,**altered})


def test_maturity_before_any_reader():
    with pytest.raises(ValueError,match='immature'):
        collect(TARGET,connect=pytest.fail,remaining=pytest.fail,current=lambda:TARGET)


def test_actual_late_packet_does_not_rebase_measurement(tmp_path):
    row=retain(tmp_path,TARGET,acquire=example,guard=lambda:None)
    assert row['target']==TARGET.isoformat() and row['endpoint_rows']==row['hour_rows']==0
    assert retain(tmp_path,TARGET,acquire=pytest.fail,guard=lambda:None)==row
    assert len(list(tmp_path.iterdir()))==1


@pytest.mark.parametrize('field',['hour','endpoint'])
def test_wrong_original_clock_or_late_receipt(field):
    pair=example(TARGET)
    with pytest.raises(ValueError):
        validate(pair,TARGET,TARGET+GRACE)
    pair[field]=example(TARGET-HOUR)[field]
    with pytest.raises(ValueError):
        validate(pair,TARGET,TARGET+72*HOUR)


def test_mismatch_before_retention(tmp_path):
    pair=example(TARGET)
    pair['endpoint']['source_sha256']='f'*64
    with pytest.raises(ValueError):
        retain(tmp_path,TARGET,acquire=lambda t:pair,guard=lambda:None)
    assert not list(tmp_path.iterdir())
