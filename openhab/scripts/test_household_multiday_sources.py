"""A busy score cycle may see the same immutable numerical package many times."""
from hashlib import sha256
from pathlib import Path

import pytest

from household import multiday_receipt as receipt
from household.calibrated_multiday_pack import retained_candidate_validations
from household.codec import canonical, loads
from test_household_state_archive_multiday import bind
import test_household_state_archive_multiday as archive


evidence = archive.evidence


def _packet(n):
    source = 'openhab/scripts/example.py'
    text = f'value = {n}'
    manifest = {source: sha256(text.encode()).hexdigest()}
    package = dict(runtime_manifest=manifest, sources={source: text},
                   schema='earthship-multiday-runtime-source/v1')
    return canonical(package), manifest


def test_presence_never_replaces_custody(evidence, monkeypatch):
    marker = evidence[2]
    path = Path(marker['runtime_source_path'])
    original = path.read_bytes()
    reads = []
    parse = receipt.loads

    def count(raw):
        if raw == original:
            reads.append(True)
        return parse(raw)

    monkeypatch.setattr(receipt, 'loads', count)
    expected = bind(evidence)
    with retained_candidate_validations():
        assert bind(evidence) == bind(evidence) == expected
        assert len(reads) == 2
        path.write_bytes(original + b' ')
        with pytest.raises(ValueError, match='bytes differ'):
            bind(evidence)
        assert len(reads) == 2
    path.write_bytes(original)
    with retained_candidate_validations():
        bind(evidence)
        assert len(reads) == 3


def test_manifest_bytes_and_payloads_are_checked_independently():
    raw, manifest = _packet(1)
    other, alternate = _packet(2)
    expected = sha256(raw).hexdigest()
    with retained_candidate_validations():
        assert receipt._source_digest(raw, manifest) == expected
        assert receipt._source_digest(loads(raw), manifest) == expected
        mutable = loads(raw)
        mutable['sources'].clear()
        for package, declared in [(raw, alternate), (other, manifest), (raw + b' ', manifest),
                                  (mutable, manifest), (dict(), manifest), (raw, {})]:
            with pytest.raises(ValueError):
                receipt._source_digest(package, declared)
        assert receipt._source_digest(other, alternate) == sha256(other).hexdigest()
        assert receipt._source_digest(raw, manifest) == expected


def test_cache_is_bounded_per_pass_and_resets_on_failure():
    with pytest.raises(RuntimeError):
        with retained_candidate_validations():
            for i in range(receipt._MAX_VALIDATED_SOURCES + 5):
                raw, manifest = _packet(i)
                assert receipt._source_digest(raw, manifest) == sha256(raw).hexdigest()
            seen = receipt._VALIDATED_SOURCES.get()
            assert len(seen) == receipt._MAX_VALIDATED_SOURCES
            assert all(len(key) == 2 and all(len(v) == 64 for v in key) for key in seen)
            with retained_candidate_validations():
                assert receipt._VALIDATED_SOURCES.get() == set()
            assert receipt._VALIDATED_SOURCES.get() is seen
            raise RuntimeError('interrupted pass')
    assert receipt._VALIDATED_SOURCES.get() is None


def test_altered_receipt_still_refused_with_valid_package(evidence):
    owner, _, marker = evidence
    raw = Path(marker['runtime_source_path']).read_bytes()
    value = loads(Path(marker['receipt_path']).read_bytes())
    with retained_candidate_validations():
        assert receipt.validate_retention(marker, receipt=value, package=raw, store=owner) == marker
        value['automatic_actuation'] = True
        with pytest.raises(ValueError, match='original retained multiday receipt'):
            receipt.validate_retention(marker, receipt=value, package=raw, store=owner)
