"""Bounded, immutable references to separately owned forecast score originals."""
from datetime import UTC
from hashlib import sha256
from itertools import groupby

from .codec import canonical
from .state_fields import DIGEST, clock

LEGACY_CHECKPOINT = 'earthship-household-outcome-checkpoint/v1'
CHECKPOINT = 'earthship-household-outcome-checkpoint/v2'
PAGE = 'earthship-household-outcome-page/v1'
STATUS = 'outcome_checkpoint'
PAGE_SIZE = 24
MAX_PAGES = 64  # Existing archive row dependency bound.
MAX_REPORTS = PAGE_SIZE * MAX_PAGES
MAX_BYTES = 24 * 1024
HORIZONS = {'shared_energy': {None}, 'shared_thermal': {1, 6, 12, 24}}
REFERENCE_KEYS = {
    'owner', 'state_id', 'snapshot_id', 'origin_id', 'horizon_hours',
    'issued_at', 'confirmed_at', 'assessed_at', 'score_file_sha256',
}


def _digest(value):
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def _reference_key(row):
    return row['owner'], row['origin_id'], row['horizon_hours'] or 0


def _bucket(row):
    at = clock(row['issued_at']).astimezone(UTC)
    # Four UTC hours hold up to twenty reports from the current two owners.
    return at.replace(hour=at.hour // 4 * 4, minute=0, second=0, microsecond=0)


def _validate_reference(row):
    if not isinstance(row, dict) or row.keys() != REFERENCE_KEYS:
        raise ValueError('closed outcome reference required')
    owner, horizon = row['owner'], row['horizon_hours']
    if (not isinstance(owner, str) or owner not in HORIZONS
            or (horizon is not None and type(horizon) is not int)
            or horizon not in HORIZONS[owner]):
        raise ValueError('registered outcome owner and horizon required')
    if not all(_digest(row[key]) for key in ('state_id', 'snapshot_id', 'origin_id', 'score_file_sha256')):
        raise ValueError('original outcome identities required')
    if not clock(row['issued_at']) <= clock(row['confirmed_at']) <= clock(row['assessed_at']):
        raise ValueError('original outcome clocks out of order')
    return _reference_key(row)


def validate_page(value):
    if (not isinstance(value, dict) or value.keys() != {'schema', 'reports'}
            or value['schema'] != PAGE or not isinstance(value['reports'], list)
            or not 1 <= len(value['reports']) <= PAGE_SIZE):
        raise ValueError('bounded outcome report page required')
    keys = [_validate_reference(row) for row in value['reports']]
    if keys != sorted(set(keys)):
        raise ValueError('ordered unique outcome references required')
    return value


def validate_checkpoint(value):
    if (not isinstance(value, dict) or value.keys() != {'schema', 'captured_at', 'count', 'pages'}
            or value['schema'] not in (LEGACY_CHECKPOINT, CHECKPOINT) or not isinstance(value['pages'], list)
            or not 1 <= len(value['pages']) <= MAX_PAGES
            or not all(_digest(pin) for pin in value['pages'])
            or len(set(value['pages'])) != len(value['pages'])
            or type(value['count']) is not int
            or not len(value['pages']) <= value['count'] <= len(value['pages']) * PAGE_SIZE):
        raise ValueError('bounded outcome checkpoint required')
    if value['schema'] == LEGACY_CHECKPOINT and value['count'] <= (len(value['pages']) - 1) * PAGE_SIZE:
        raise ValueError('legacy outcome checkpoint pages must be full before the final page')
    clock(value['captured_at'])
    return value


def reference_from_score(owner, score, pin, *, horizon_hours=None):
    """Project a typed, validated owner score without consulting an index."""
    inputs = score['inputs']
    origin = inputs['forecast_origin']
    value = dict(owner=owner, state_id=origin['state_id'], snapshot_id=origin['snapshot_id'],
                 origin_id=origin['origin_id'], horizon_hours=horizon_hours,
                 issued_at=origin['origin']['issued_at'],
                 confirmed_at=origin['publication_confirmed_at'],
                 assessed_at=inputs['assessed_at'], score_file_sha256=pin)
    _validate_reference(value)
    return value


def encode_checkpoint(reports, *, captured_at):
    """Return canonical checkpoint bytes and pages for the existing archive."""
    if not isinstance(reports, list) or not 1 <= len(reports) <= MAX_REPORTS:
        raise ValueError('bounded nonempty original outcome collection required')
    captured = clock(captured_at)
    for row in reports:
        _validate_reference(row)
        if clock(row['assessed_at']) > captured:
            raise ValueError('outcome was assessed after checkpoint capture')
    ordered = sorted(reports, key=lambda row: (_bucket(row), _reference_key(row)))
    keys = [_reference_key(row) for row in ordered]
    if len(set(keys)) != len(keys) or len({row['score_file_sha256'] for row in ordered}) != len(keys):
        raise ValueError('distinct outcome originals required')
    pages = {}
    for _, partition in groupby(ordered, key=_bucket):
        rows = list(partition)
        for start in range(0, len(rows), PAGE_SIZE):
            raw = canonical(validate_page(dict(schema=PAGE, reports=rows[start:start + PAGE_SIZE])))
            pages[sha256(raw).hexdigest()] = raw
    return canonical(validate_checkpoint(dict(schema=CHECKPOINT, captured_at=captured_at,
                                              count=len(ordered), pages=list(pages)))), pages
