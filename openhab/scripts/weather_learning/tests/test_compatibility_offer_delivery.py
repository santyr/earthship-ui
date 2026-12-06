from hashlib import sha256
import json
from datetime import timedelta

import pytest

from learning_fixtures import SITE, T
from weather_learning.compatibility_wire import ITEMS, make_offer
from weather_learning.contracts import canonical, identity
from weather_learning.production_publish import DETAIL
from weather_learning.production_runtime import deliver_compatibility_offer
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


def write(path, raw):
    path.write_bytes(raw)
    path.chmod(0o600)


def state_bytes(state):
    return canonical({**state, 'state_id': identity(state)})


@pytest.fixture
def delivery(tmp_path):
    tmp_path.chmod(0o700)
    now = [T + timedelta(minutes=5)]
    available = T + timedelta(seconds=35)
    expiry = T + timedelta(minutes=15)
    store = tmp_path/'shared'
    (store/'objects').mkdir(mode=0o700, parents=True)
    store.chmod(0o700)
    (store/'state-emissions').mkdir(mode=0o700)
    weather = {'weather_id': 'b'*64, 'available_at': available.isoformat(),
               'origin': T.isoformat(), 'valid_until': expiry.isoformat(),
               'production': {'issue_id': 'c'*64, 'provider_id': 'd'*64}}
    state = {'schema': 'earthship-household-state/v1', 'automatic_actuation': False,
             'published_at': available.isoformat(),
             'forecast': {'bundle_id': 'a'*64, 'valid_until': expiry.isoformat(), 'weather': weather}}
    raw_state = state_bytes(state)
    state_id = identity(state)
    write(store/'objects'/(state_id+'.json'), raw_state)
    write(store/'current.json', raw_state)
    marker = {'schema': 'earthship-confirmed-shared-state/v1', 'state_id': state_id,
        'state_bytes_sha256': sha256(raw_state).hexdigest(), 'bundle_id': 'a'*64,
        'root_published_at': available.isoformat(), 'confirmed_at': available.isoformat(),
        'issued': True, 'root_readback_verified': True, 'automatic_actuation': False}
    write(store/'state-emissions'/(state_id+'.json'), canonical({**marker, 'confirmation_id': identity(marker)}))
    source = {'state_id': state_id, 'bundle_id': 'a'*64, 'weather_id': 'b'*64,
              'production_issue_id': 'c'*64, 'issued_at': T.isoformat(),
              'available_at': available.isoformat(), 'valid_until': expiry.isoformat()}
    states = dict.fromkeys(ITEMS, 'UNDEF')
    states[DETAIL] = canonical(dict(version=3, generatedAt=T.isoformat(),
        timezone=SITE.timezone, providerStatus='AVAILABLE', providerSnapshotSha256='d'*64,
        productionModel={'issueSha256': 'c'*64})).decode()
    offer = tmp_path/'offer.json'
    wire = make_offer(source,SITE.__dict__,states,now=now[0])+b'\n'
    write(offer, wire)
    evidence = tmp_path/'evidence'
    evidence.mkdir(mode=0o700)
    transport = LocalTransport()
    options = dict(offer_path=offer,offer_pin=sha256(wire).hexdigest(),store=store,site=SITE,
        evidence_directory=evidence,transport=transport,authorize=lambda:True,
        guard=lambda:None,clock=lambda:now[0],admission_sha256='e'*64)
    return now, state, transport, states, options


def test_confirmed_offer_delivers_exact_states_and_separate_receipt(delivery):
    now, _, transport, states, options = delivery
    result = deliver_compatibility_offer(**options)
    assert result['status'] == 'PUBLISHED'
    assert transport.states == states
    assert transport.writes[0] == transport.writes[-1] == DETAIL
    assert list(options['evidence_directory'].glob('*.publication-*-v1.json')) == []
    receipt, = (options['evidence_directory']/'shared-compatibility').glob('*.publication-result-v1.json')
    recorded = json.loads(receipt.read_bytes())
    assert recorded['source']['issued_at'] == T.isoformat()
    assert recorded['completed_at'] == now[0].isoformat()


@pytest.mark.parametrize('damage', ['wrong_pin', 'expired', 'unconfirmed', 'newer_bundle'])
def test_ineligible_offer_does_not_write(delivery, damage):
    now, state, transport, _, options = delivery
    if damage == 'wrong_pin':
        options['offer_pin'] = 'f'*64
    elif damage == 'expired':
        now[0] = T + timedelta(minutes=15)
    elif damage == 'unconfirmed':
        next((options['store']/'state-emissions').glob('*.json')).unlink()
    else:
        state['forecast']['bundle_id'] = 'f'*64
        write(options['store']/'current.json',state_bytes(state))
    with pytest.raises((OSError,ValueError)):
        deliver_compatibility_offer(**options)
    assert transport.writes == []


def test_new_bundle_during_delivery_prevents_commit(delivery, monkeypatch):
    _, state, transport, _, options = delivery
    put = transport.put

    def supersede(item, raw, *, before_request):
        put(item, raw, before_request=before_request)
        state['forecast']['bundle_id'] = 'f'*64
        write(options['store']/'current.json', state_bytes(state))

    monkeypatch.setattr(transport,'put',supersede)
    result = deliver_compatibility_offer(**options)
    assert result['status'] == 'FAILED'
    assert transport.writes == [DETAIL]
    assert json.loads(transport.states[DETAIL])['providerStatus'] == 'UNAVAILABLE'


def test_offer_mode_refuses_unpinned_offer_before_configuration_read():
    with pytest.raises(ValueError, match='pinned offer'):
        run_worker('/no-config',publish=True,shared_compatibility_offer='/offer')
