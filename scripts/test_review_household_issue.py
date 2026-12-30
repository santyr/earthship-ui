from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import pytest

from review_household_issue import check_view, read


def saved(scope='energy-analytics'):
    origin = datetime(2026, 12, 30, 14, 45, 15, tzinfo=timezone.utc)
    def at(seconds):
        return (origin + timedelta(seconds=seconds)).isoformat()
    state = dict(state_id='s', published_at=at(55),
                 forecast=dict(bundle_id='f', origin=at(0), valid_until=at(900)))
    provenance = dict(stateId='s', bundleId='f', issuedAt=at(0), sourceValidUntil=at(900))
    if scope == 'energy-analytics':
        provenance.update(forecastValidUntil=at(900), sourceValidUntil=at(720))
    view = dict(schema='earthship-presentation/v1', scope=scope, status='available',
                provenance=provenance, validUntil=at(120))
    return view, dict(scope=scope, state=state,
                      receipt=dict(path='api/presentation/v1/' + scope, start=at(80), end=at(81)))


@pytest.mark.parametrize('scope', ['energy-analytics', 'storage-forecast', 'forecast-daily', 'thermal-model'])
def test_original_parent_and_independent_accounting_clock(scope):
    view, context = saved(scope)
    check_view(view, **context)
    for field in ('stateId', 'bundleId', 'issuedAt',
                  'forecastValidUntil' if scope == 'energy-analytics' else 'sourceValidUntil'):
        bad = dict(view, provenance={**view['provenance'], field: context['receipt']['end']})
        with pytest.raises(ValueError):
            check_view(bad, **context)
    for changes in (dict(status='stale'), dict(scope='other'), dict(validUntil=context['receipt']['end'])):
        with pytest.raises(ValueError):
            check_view(dict(view, **changes), **context)
    for changes in (dict(end=context['state']['published_at']), dict(path='wrong')):
        with pytest.raises(ValueError):
            check_view(view, **dict(context, receipt=dict(context['receipt'], **changes)))


def test_read_bytes_reject_corruption_and_oversize(tmp_path):
    raw = json.dumps(dict(example='test')).encode()
    path = tmp_path / 'state.json'
    path.write_bytes(raw)
    metadata = dict(saved()[1]['receipt'], sha=sha256(raw).hexdigest(), bytes=len(raw))
    assert read(tmp_path, 'state', len(raw), dict(state=metadata)) == raw
    with pytest.raises(ValueError):
        read(tmp_path, 'state', len(raw) - 1)
    path.write_bytes(raw.replace(b'test', b'lost'))
    with pytest.raises(ValueError):
        read(tmp_path, 'state', len(raw), dict(state=metadata))
