from datetime import UTC, datetime, timedelta

import pytest

from learning_fixtures import SITE
from weather_learning.compatibility_wire import ITEMS, MAX_BYTES, make_offer, read_offer
from weather_learning.contracts import canonical
from weather_learning.production_publish import DETAIL

ISSUE = datetime(2026, 12, 6, 2, 0, 15, tzinfo=UTC)
AVAILABLE = ISSUE + timedelta(seconds=35)
EXPIRES = ISSUE + timedelta(minutes=15)


@pytest.fixture
def prepared():
    source = dict(state_id='a'*64, bundle_id='b'*64, weather_id='c'*64,
        production_issue_id='d'*64, issued_at=ISSUE.isoformat(),
        available_at=AVAILABLE.isoformat(), valid_until=EXPIRES.isoformat())
    states = dict.fromkeys(ITEMS, 'UNDEF')
    states[DETAIL] = canonical(dict(version=3, generatedAt=ISSUE.isoformat(),
        timezone=SITE.timezone, productionModel={'issueSha256': 'd'*64})).decode()
    return source, SITE.__dict__, states


def test_round_trip_preserves_original_issue_and_item_bytes(prepared):
    raw = make_offer(*prepared, now=AVAILABLE)
    offer = read_offer(raw, now=EXPIRES - timedelta(milliseconds=1))
    assert offer['source'] == prepared[0]
    assert offer['states'] == prepared[2]


def test_expired_offer_refuses(prepared):
    raw = make_offer(*prepared, now=AVAILABLE)
    with pytest.raises(ValueError, match='original forecast lease'):
        read_offer(raw, now=EXPIRES)


def test_source_and_detail_must_share_original_clock(prepared):
    prepared[0]['issued_at'] = (ISSUE + timedelta(seconds=1)).isoformat()
    with pytest.raises(ValueError, match='differs from original issue'):
        make_offer(*prepared, now=AVAILABLE)


def test_transport_limit_and_tampered_envelope_refuse(prepared):
    raw = make_offer(*prepared, now=AVAILABLE)
    with pytest.raises(ValueError, match='bounded forecast compatibility offer'):
        read_offer(b' '*(MAX_BYTES+1), now=AVAILABLE)
    with pytest.raises(ValueError, match='exact forecast compatibility offer'):
        read_offer(raw.replace(b'UNDEF', b'OTHER', 1), now=AVAILABLE)
