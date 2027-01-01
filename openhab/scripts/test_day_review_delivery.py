from datetime import datetime
from time import monotonic

import pytest

from household import day_review_delivery as day
from household.codec import canonical, identity, loads

NOW = '2026-12-30T16:00:15Z'


def successful():
    return dict(state_id='b'*64,capture_dispatch=dict(status='acknowledged'),
                shared_state=dict(openhab_projection=dict(state_id='b'*64,status='confirmed',readback_verified=True)),
                outcome_offer=dict(status='prepared'))


def args(tmp_path):
    config = tmp_path/'config'
    config.write_bytes(canonical(dict(schema='earthship-weathernext-thermal-live-config/v2',
                                      evidence_directory=str(tmp_path/'receipts'))))
    config.chmod(0o600)
    return dict(store=tmp_path,started=monotonic(),clock_now=lambda:datetime.fromisoformat(NOW),
                guard=lambda:None,reserve=lambda size,guard:guard(),sources=(tmp_path,config))


def test_no_review_ahead_of_acknowledgement_or_during_pressure(tmp_path,monkeypatch):
    options = args(tmp_path)
    monkeypatch.setattr(day,'publish',lambda **x:pytest.fail('work without slack'))
    for key in ('capture_dispatch','outcome_offer'):
        assert day.after_delivery({**successful(),key:dict(status='deferred')},**options) is None
    for change in (dict(state_id='c'*64),dict(readback_verified=False),dict(status='staged')):
        x = successful()
        x['shared_state']['openhab_projection'].update(change)
        assert day.after_delivery(x,**options) is None
    options['started'] -= 71
    assert day.after_delivery(successful(),**options)=='no_slack'


def test_score_is_written_once_and_reconstructed_examples_excluded(tmp_path,monkeypatch):
    options = args(tmp_path)
    path = tmp_path/day.NAME
    values = dict(schema=day.SCHEMA,origin='2026-12-29T16:00:15Z',end='2026-12-29T22:00:15Z',
                  as_of=NOW,confirmed_state_id=successful()['state_id'],
                  comparison_issued=False,automatic_actuation=False,training_allowed=False)
    def emit(*a,**opts):
        return dict(values,view_sha256=identity(values))
    monkeypatch.setattr(day,'produce',emit)
    assert day.after_delivery(successful(),**options)=='awaiting_checkpoint'
    assert not path.exists()
    values['comparison_issued']=True
    def interruption(size,guard):
        assert size>=2*day.MAX_BYTES
        raise TimeoutError()
    with pytest.raises(TimeoutError):
        day.after_delivery(successful(),**dict(options,reserve=interruption))
    assert not path.exists()
    assert day.after_delivery(successful(),**options)=='retained'
    assert loads(path.read_bytes())==emit()
    before = path.stat().st_mtime_ns
    monkeypatch.setattr(day,'produce',lambda *a,**opts:pytest.fail('same issue read twice'))
    assert day.after_delivery(successful(),**options)=='already_retained'
    assert path.stat().st_mtime_ns == before
    path.write_bytes(b'{"schema":"another"}')
    with pytest.raises(ValueError):
        day.after_delivery(successful(),**options)
