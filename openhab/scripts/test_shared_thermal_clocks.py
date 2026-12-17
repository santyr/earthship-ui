"""The optional report clocks come from one exact, previously verified fit."""
from datetime import timedelta
from hashlib import sha256

import pytest

from household.codec import canonical, identity, loads
from household.state_fields import clock
from household import shared_thermal_performance as reports
from test_household_shared_thermal_performance import unscored
from test_native_model_serving_receipt import originals, prepared


def selected(tmp_path, originals):
    module, artifacts, candidate, path, _, runtime, at, directory = prepared(tmp_path, originals)
    receipt = module.admit_model(
        path, runtime=runtime, expected_artifact_sha256=candidate['artifact_sha256'],
        directory=directory, clock=lambda: at + timedelta(seconds=1), guard=lambda: None)
    return candidate, dict(candidate_path=str(path), model_receipt_path=str(receipt),
        model_receipt_sha256=sha256(receipt.read_bytes()).hexdigest(),
        runtime_sha256=candidate['runtime_sha256'], artifact_sha256=candidate['artifact_sha256']), at


def test_exact_deployed_clocks_without_a_second_validation_or_fit(tmp_path, originals, monkeypatch):
    import native_thermal_artifact as artifacts
    candidate, settings, created = selected(tmp_path, originals)
    monkeypatch.setattr(artifacts, 'read_native_candidate', lambda *a, **k: pytest.fail('re-ran numerical admission'))
    now = created + timedelta(hours=1)
    metadata = reports.selected_model_timing(settings, assessed_at=now)
    assert metadata == dict(schema='earthship-thermal-fit-times/v1',
        artifact_sha256=settings['artifact_sha256'], receipt_sha256=settings['model_receipt_sha256'],
        created_at=candidate['created_at'], training_end=candidate['fit']['training_end'],
        verified_at=(created + timedelta(seconds=1)).isoformat())
    assert clock(metadata['training_end']) <= created
    assert reports.selected_model_timing(settings, assessed_at=created) is None
    for field in ('artifact_sha256', 'model_receipt_sha256', 'runtime_sha256'):
        assert reports.selected_model_timing(dict(settings, **{field: '0'*64}), assessed_at=now) is None
    assert reports.selected_model_timing({}, assessed_at=now) is None
    with open(settings['candidate_path'], 'ab') as f:
        f.write(b' ')
    assert reports.selected_model_timing(settings, assessed_at=now) is None


def test_optional_model_timing_does_not_change_the_population_or_extend_coverage():
    source, rows, now = unscored()
    kwargs = dict(source=source, read_score=lambda *a: pytest.fail('unexpected read'),
                  generated_at=now, guard=lambda: None)
    timing = dict(schema='earthship-thermal-fit-times/v1', artifact_sha256='b'*64, receipt_sha256='c'*64,
        training_end='2026-10-30T07:00:00+00:00', created_at='2026-11-01T06:00:00+00:00',
        verified_at='2026-11-01T06:00:01+00:00')
    before = reports.performance(rows, **kwargs)
    assert 'model_timing' not in before
    result = reports.performance(rows, **kwargs, model_timing=timing)
    assert len(canonical(result)) <= reports.MAX_REPORT
    assert result['view_sha256'] == identity({k:v for k,v in result.items() if k!='view_sha256'})
    assert result.pop('model_timing') == timing
    assert result.pop('view_sha256') != before['view_sha256']
    assert result == {k:v for k,v in before.items() if k!='view_sha256'}
    for bad in (dict(artifact_sha256='a'*64), dict(receipt_sha256='short'), dict(private_path='private'),
                dict(training_end=now.isoformat()), dict(created_at='bad'), dict(verified_at=now.isoformat()),
                dict(created_at='2026-11-01T06:00:01.000001+00:00')):
        assert reports.performance(rows, **kwargs, model_timing=dict(timing, **bad)) == before


def test_legacy_scoring_does_not_require_optional_metadata():
    source, rows, now = unscored()
    kwargs = dict(source=source, read_score=lambda *args: None, generated_at=now, guard=lambda: None)
    old = reports.performance(rows, **kwargs)
    assert reports.performance(rows, **kwargs, model_timing=None) == old
    assert canonical(loads(canonical(old))) == canonical(old)
