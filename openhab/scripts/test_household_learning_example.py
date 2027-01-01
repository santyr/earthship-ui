"""Disposable future LEX exercise. No client, export, queue or live inputs.

This is a test of what the household can substantiate, not an interchange
standard. The only source is the synthetic shadow comparison test.
"""
from copy import deepcopy
from datetime import timedelta

import pytest

from household.codec import canonical, identity, loads
from household.decision_originals import review_endpoint
from household.state_fields import clock
from test_decision_outcomes import evidence


def exercise():
    """Construct local fixture references after issue completion."""
    decision, _, _ = evidence()
    hold, _ = decision['scenarios']
    sealed = canonical(decision)
    t = clock(hold['end'])
    product = hold['products']['air']['product_id']
    versions = []
    originals = {}
    # There is a gap first, then a late observation and a sensor correction.
    for minute, miss in [(1, None), (9, 4.), (19, -1.)]:
        at = (t+timedelta(minutes=minute)).isoformat()
        raw = dict(end=hold['end'], product_id=product, available_at=at, unit='degF',
                   qualified=True, value=None if miss is None else hold['values']['air']-miss)
        observed = {} if miss is None else {'air': dict(raw, source_id=identity(raw))}
        outcome = review_endpoint(decision, at=at, observations=observed)
        original = canonical(dict(outcome=outcome, observation=observed, known_at=at,
                                  parent=identity(decision), product=product))
        ref = identity(loads(original))
        originals[ref] = original
        versions.append(ref)
    assert canonical(decision) == sealed
    return sealed, originals, versions


def illustrative_copy(sealed, originals, versions):
    """Build a finite, replaceable exercise after the synthetic issue is over.

    Only coarse direction and evidence quality leave this in-memory reducer.
    Resolution of the opaque, exercise-specific IDs stays with the owner.
    """
    if not 1 <= len(versions) <= 3 or len(originals) > 3:
        raise ValueError('bounded example required')
    decision = loads(sealed)
    hold, _ = decision['scenarios']
    earlier = clock(hold['end'])
    aliases = {}
    packet = []
    previous = None
    for i, key in enumerate(versions):
        source = loads(originals[key])
        at = source['known_at']
        if (identity(source) != key or source['parent'] != identity(decision)
                or source['product'] != hold['products']['air']['product_id'] or clock(at) <= earlier
                or source['outcome'] != review_endpoint(decision, at=at, observations=source['observation'])):
            raise ValueError('unrelated, changed or out-of-order evidence')
        earlier = clock(at)
        outcome = source['outcome']['hold']['air']
        error = outcome['error']
        direction = ('missing' if error is None else 'predicted_warmer' if error > 0 else
                     'predicted_cooler' if error < 0 else 'matched')
        token = f'practice-{i+1}'
        aliases[token] = key
        packet.append(dict(example='synthetic', author='fixture-evidence-reader', reference=token,
                           replaces=previous, forecast='hallway_air', lead_hours=6,
                           finding=direction, exposure='unknown', action_effect='unobserved',
                           uncertainty='no_calibrated_interval', training_allowed=False,
                           automatic_actuation=False, export_allowed=False))
        previous = token
    payload = canonical(dict(records=packet))
    if len(payload) > 2048:
        raise ValueError('practice payload too large')
    return payload, aliases


def practice_reader(payload, *, withdrawals=()):
    """Withdraw the chain as a unit. A withdrawn correction never resurrects an old value."""
    if len(payload) > 2048:
        raise ValueError('oversized example')
    packet = loads(payload)['records']
    if not 1 <= len(packet) <= 3:
        raise ValueError('unbounded example')
    prev = None
    for i, item in enumerate(packet):
        if (item['reference'] != f'practice-{i+1}' or item['replaces'] != prev
                or item['example'] != 'synthetic' or item['export_allowed'] is not False
                or item['training_allowed'] is not False or item['automatic_actuation'] is not False):
            raise ValueError('missing predecessor or unsupported practice record')
        if item['reference'] in withdrawals:
            return None
        prev = item['reference']
    return packet[-1]


def test_later_interpretation_is_separate_and_correction_invalidates_it():
    sealed, originals, ids = exercise()
    frozen = dict(originals)
    first, _ = illustrative_copy(sealed, originals, ids[:1])
    assert practice_reader(first)['finding'] == 'missing'
    later, _ = illustrative_copy(sealed, originals, ids[:2])
    prior = practice_reader(later)
    assert prior['finding'] == 'predicted_warmer'
    interpretation = dict(author='practice-reviewer', basis=prior['reference'], claim='unresolved',
                          hypotheses=['less_direct_sun', 'higher_losses', 'air_exchange', 'reading_error'])
    packet, aliases = illustrative_copy(sealed, originals, ids)
    current = practice_reader(packet)
    assert current['finding'] == 'predicted_cooler'
    assert current['replaces'] == interpretation['basis'] != current['reference']
    assert frozen == originals and list(aliases.values()) == ids
    assert loads(originals[aliases[current['reference']]])['outcome']['alternative_outcome'] is None
    assert practice_reader(first)['finding'] == 'missing'
    for secret in [*ids, 'known_at', 'state_id', 'bundle_id', 'source_id', 'schedule',
                   'hypotheses', 'degF', '2026-', 'product_id', 'parent_id']:
        assert secret.encode() not in packet
    for token in aliases:
        assert practice_reader(packet, withdrawals={token}) is None
    with pytest.raises(ValueError):
        practice_reader(canonical(dict(records=loads(packet)['records'][1:])))
    assert sealed == exercise()[0]


def test_no_dependence_on_a_later_transfer_and_no_mutable_substitution():
    sealed, originals, ids = exercise()
    for order in (ids[::-1], ids*2, [ids[0], ids[0]]):
        with pytest.raises(ValueError):
            illustrative_copy(sealed, originals, order)
    changed = deepcopy(originals)
    changed[ids[0]] = originals[ids[2]]
    with pytest.raises(ValueError):
        illustrative_copy(sealed, changed, ids)
    originals.clear()
    assert sealed == exercise()[0]
