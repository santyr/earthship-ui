"""Bounded compatibility Item bytes from a trusted shared-state reader."""
import json

from .config import Site
from .contracts import canonical, digest, identity, instant
from .production_publish import DETAIL, NUMERIC_ITEMS

SCHEMA = 'earthship-forecast-compatibility-offer/v1'
MAX_BYTES = 256 * 1024
ITEMS = {DETAIL, 'Forecast_Hourly_JSON', 'Forecast_Daily_JSON', *NUMERIC_ITEMS}
IDENTITIES = {'state_id', 'bundle_id', 'weather_id', 'production_issue_id'}
CLOCKS = {'issued_at', 'available_at', 'valid_until'}


def make_offer(source, site, states, *, now):
    """Bind the exact Item bytes and original lease for cross-owner delivery."""
    body = {'schema': SCHEMA, 'source': source, 'site': site, 'states': states}
    raw = canonical({**body, 'offer_sha256': identity(body)})
    read_offer(raw, now=now)
    return raw


def read_offer(raw, *, now):
    """Validate the envelope, not the authority of its producing process."""
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_BYTES:
        raise ValueError('bounded forecast compatibility offer required')
    offer = json.loads(raw)
    if (not isinstance(offer, dict)
            or set(offer) != {'schema', 'source', 'site', 'states', 'offer_sha256'}
            or offer['schema'] != SCHEMA or canonical(offer) != raw
            or identity({k: v for k, v in offer.items() if k != 'offer_sha256'}) != offer['offer_sha256']):
        raise ValueError('exact forecast compatibility offer required')
    source = offer['source']
    if not isinstance(source, dict) or set(source) != IDENTITIES | CLOCKS:
        raise ValueError('complete forecast source identity required')
    for key in IDENTITIES:
        digest(source[key])
    if not instant(source['issued_at']) <= instant(source['available_at']) <= now < instant(source['valid_until']):
        raise ValueError('current original forecast lease required')
    site = offer['site']
    if not isinstance(site, dict) or set(site) != {'latitude', 'longitude', 'timezone'}:
        raise ValueError('forecast compatibility site required')
    Site(**site)
    states = offer['states']
    if (not isinstance(states, dict) or set(states) != ITEMS
            or any(not isinstance(value, str) or len(value.encode()) >= 65536 for value in states.values())):
        raise ValueError('bounded forecast compatibility states required')
    detail = json.loads(states[DETAIL])
    if (not isinstance(detail, dict) or detail.get('version') != 3
            or detail.get('timezone') != site['timezone']
            or instant(detail.get('generatedAt')) != instant(source['issued_at'])
            or not isinstance(detail.get('productionModel'), dict)
            or detail['productionModel'].get('issueSha256') != source['production_issue_id']):
        raise ValueError('compatibility detail differs from original issue')
    return offer
