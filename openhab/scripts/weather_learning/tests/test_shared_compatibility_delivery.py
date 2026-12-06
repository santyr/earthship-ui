from datetime import timedelta
from zoneinfo import ZoneInfo
import json

import pytest

from household import forecast_compatibility
from learning_fixtures import SITE
from test_production_forecast import NOW, prepare, serving
from weather_learning.production_publish import DETAIL
from weather_learning.production_runtime import deliver_shared_compatibility
from weather_learning.production_worker import run_worker


class LocalTransport:
    def __init__(self):
        self.budget = self
        self.states = {}
        self.writes = []

    def remaining(self):
        return 85

    def preflight(self, *, before_request):
        before_request()
        return 'ownership'

    def put(self, item, raw, *, before_request):
        before_request()
        self.writes.append(item)
        self.states[item] = raw

    def read_state(self, item, *, before_request):
        before_request()
        return self.states[item]


@pytest.fixture
def delivery(tmp_path, monkeypatch, serving):
    tmp_path.chmod(0o700)
    now = [NOW + timedelta(minutes=5)]
    source = {'bundle_id': 'bundle', 'issued_at': NOW.isoformat(),
              'valid_until': (NOW + timedelta(minutes=15)).isoformat()}

    def verify():
        if now[0] >= NOW + timedelta(minutes=15):
            raise ValueError('expired')

    product = prepare(serving)
    monkeypatch.setattr(forecast_compatibility, 'prepare_forecast_compatibility',
        lambda *a, **k: (source, SITE.__dict__, serving['provider'], product, verify))
    transport = LocalTransport()
    options = dict(store='/store', journal='/journal', intent_sha256='a'*64, site=SITE,
        evidence_directory=tmp_path, transport=transport, authorize=lambda _: True,
        guard=lambda: None, clock=lambda: now[0], admission_sha256='a'*64)
    return now, transport, options


def test_delivery_uses_original_issue_after_legacy_scoring_window(delivery):
    now, transport, options = delivery
    result = deliver_shared_compatibility(**options)
    assert result['status'] == 'PUBLISHED'
    assert json.loads(transport.states[DETAIL])['generatedAt'] == NOW.astimezone(
        ZoneInfo(SITE.timezone)).isoformat()
    assert transport.writes[0] == transport.writes[-1] == DETAIL
    root = options['evidence_directory']
    assert list(root.glob('*.publication-*-v1.json')) == []
    attempt, = (root/'shared-compatibility').glob('*.publication-attempt-v1.json')
    receipt, = (root/'shared-compatibility').glob('*.publication-result-v1.json')
    assert json.loads(attempt.read_bytes())['started_at'] == now[0].isoformat()
    value = json.loads(receipt.read_bytes())
    assert value['schema'] == 'earthship-shared-forecast-delivery/v1'
    assert value['source']['issued_at'] == NOW.isoformat()
    assert value['completed_at'] == now[0].isoformat()


def test_expired_shared_forecast_has_no_writes_or_receipt(delivery):
    now, transport, options = delivery
    now[0] = NOW + timedelta(minutes=15)
    with pytest.raises(ValueError, match='expired'):
        deliver_shared_compatibility(**options)
    assert transport.writes == []
    assert not (options['evidence_directory']/'shared-compatibility').exists()


def test_lost_lease_after_first_write_cannot_commit_detail(delivery, monkeypatch):
    now, transport, options = delivery
    put = transport.put

    def expire_after_first_write(item, raw, *, before_request):
        put(item, raw, before_request=before_request)
        now[0] = NOW + timedelta(minutes=15)

    monkeypatch.setattr(transport, 'put', expire_after_first_write)
    result = deliver_shared_compatibility(**options)
    assert result['status'] == 'FAILED'
    assert transport.writes == [DETAIL]
    assert json.loads(transport.states[DETAIL])['providerStatus'] == 'UNAVAILABLE'


def test_compatibility_requires_complete_selected_archive():
    with pytest.raises(ValueError, match='complete archive selection'):
        run_worker('/no-config', publish=True, shared_compatibility_store='/store')
