from hashlib import sha256
from types import SimpleNamespace

import pytest
from household.codec import canonical, identity
from review_dc_forecast import FIRST
import dc_schedule as audit


@pytest.fixture
def source(tmp_path, monkeypatch):
    owner = tmp_path
    marker = dict(candidate_id='a'*64, available_at=FIRST.isoformat(), available_while_fresh=True,
                  population='prospective_candidate', operationally_selected=False, automatic_actuation=False)
    marker['retention_id'] = identity(marker)
    path = owner/'forecasts'/('a'*64+'.multiday-retention-v2.json')
    path.parent.mkdir()
    raw = canonical(marker)
    ref = dict(marker_path=str(path), marker_sha256=sha256(raw).hexdigest())
    report = dict(report_id='b'*64, promotion_allowed=False, automatic_actuation=False,
                  score=dict(inputs=dict(availability=dict(available_at=marker['available_at']))))
    receipt = dict(candidate=dict(candidate_id=marker['candidate_id']))
    monkeypatch.setattr(audit, '_private_file', lambda *a: (raw, None))
    monkeypatch.setattr(audit.schedule, '_original', lambda *a: (marker, receipt, FIRST, report))
    archived = dict(retention_id=marker['retention_id'], reference=ref, report_id=report['report_id'])
    monkeypatch.setattr(audit.schedule, '_read_archive_page', lambda *a: (None, {path.name: archived}))
    return owner, marker, ref, report, archived


def records(source, active=True, archive=False):
    owner, marker, ref, _, _ = source
    index = dict(origins={marker['retention_id']: ref} if active else {},
                 archive={'aa': 'b'*64} if archive else {})
    return list(audit.records(owner, index, SimpleNamespace(verify=lambda: None), lambda: None))


def test_both_routes_and_duplicate(source):
    assert records(source) == records(source, False, True)
    with pytest.raises(ValueError, match='duplicate'):
        records(source, True, True)


def test_wrong_page_report(source):
    source[-1]['report_id'] = 'f'*64
    with pytest.raises(ValueError):
        records(source, False, True)


def test_original_availability(source):
    source[3]['score']['inputs']['availability']['available_at'] = '2027-01-01T00:00:00Z'
    with pytest.raises(ValueError):
        records(source)


def test_marker_digest(source):
    source[2]['marker_sha256'] = '0'*64
    with pytest.raises(ValueError):
        records(source)


def test_schedule_digest_and_empty_snapshot(tmp_path):
    raw = canonical(dict(schema=audit.schedule.SCHEMA, cursor=None, origins={}))
    verified = []
    selection = SimpleNamespace(verify=lambda: verified.append(True))
    with pytest.raises(ValueError):
        audit.review(tmp_path, raw, 'a'*64, selection, FIRST, lambda: None)
    assert not verified
    report = audit.review(tmp_path, raw, sha256(raw).hexdigest(), selection, FIRST, lambda: None)
    assert report['starts'] == dict(future=29, missing=1, present=0)
    assert len(verified) >= 2


def test_selection_change_is_fatal(tmp_path):
    raw = canonical(dict(schema=audit.schedule.SCHEMA, cursor=None, origins={}))
    checks = []
    def verify():
        if checks:
            raise ValueError('receipt selection changed')
        checks.append(True)
    with pytest.raises(ValueError, match='receipt selection changed'):
        audit.review(tmp_path, raw, sha256(raw).hexdigest(), SimpleNamespace(verify=verify), FIRST, lambda: None)
