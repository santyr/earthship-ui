from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib

import pytest


@pytest.fixture
def api(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root/'openhab/scripts'))
    monkeypatch.syspath_prepend(str(root/'scripts'))
    return importlib.import_module('profile_hallway')


NOW = datetime(2026, 12, 1, 13, 0, 15, tzinfo=timezone.utc)


def test_hourly_error_and_daily_peak_are_separate(api):
    original, candidate = api.paired([70]*9, [69]*8+[71], [70]*9)
    metrics = api.summarize([original])
    assert metrics['peak'] == dict(n=1, mae=1, bias=1)
    assert metrics['hourly'] == dict(n=9, mae=1, bias=-7/9)
    assert api.summarize([candidate])['peak']['mae'] == 0


@pytest.mark.parametrize('bad', [None, float('nan'), float('inf'), True])
def test_never_fill_or_drop_missing_observations(api, bad):
    with pytest.raises(ValueError):
        api.paired([70]*8+[bad], [70]*9, [70]*9)


def test_second_offset_must_match(api):
    times = [(NOW+timedelta(hours=h)).isoformat() for h in range(1, 11)]
    intervals = [dict(end=t) for t in times]
    assert api.morning_targets(NOW, intervals, dict.fromkeys(times, 72)) == [72]*9
    with pytest.raises(ValueError, match='clocks'):
        api.morning_targets(NOW.replace(second=0), intervals, {})


@pytest.mark.parametrize('offsets', [[0, 0], [0, 1]])
def test_reject_duplicate_or_future_grid_before_fitting(api, offsets):
    data = dict(grid=[[(NOW+timedelta(minutes=n)).isoformat(), 1] for n in offsets])
    fit = dict(training_end=NOW.isoformat(), model_rule=api.curves.RULE,
               dataset_sha256=api.native._hash(data))
    with pytest.raises(ValueError, match='duplicate or future'):
        api.training_rows(data, fit, NOW)
    data['grid'].clear()
    with pytest.raises(ValueError, match='training data differ'):
        api.training_rows(data, fit, NOW)


def test_deadline_is_enforced_after_each_stage(api):
    profile = api.Profile()
    with pytest.raises(TimeoutError):
        with profile.stage('history'):
            profile.deadline = 0


def test_rebuild_uses_original_assessment_and_requires_identical_grid(api, monkeypatch, tmp_path):
    snapshot, angles = tmp_path/'snapshot', tmp_path/'angles'
    snapshot.touch()
    angles.touch()
    source = dict(snapshot=str(snapshot), geometry=str(angles))
    history = dict(sources=[source], assessed_at=NOW.isoformat(), grid=[[NOW.isoformat(), 67]])
    rebuilt = dict(history)

    def collect(parts, *, assessed_at, guard):
        assert parts == [(snapshot, angles)]
        assert assessed_at == NOW.isoformat()
        guard()
        return rebuilt, ['endpoint']

    monkeypatch.setattr(api.native, 'collect', collect)
    profile = api.Profile()
    fit = dict(model_rule=api.curves.RULE, dataset_sha256=api.native._hash(history),
               training_end=NOW.isoformat(), endpoint_count=1)
    assert api.training_rows(history, fit, NOW, root=tmp_path, profile=profile) == ['endpoint']
    assert profile.stages['collect_sources']['calls'] == 1
    rebuilt['grid'] = []
    with pytest.raises(ValueError, match='rebuilt history'):
        api.rebuild(history, tmp_path, profile.check)


def test_rebuild_rejects_unbounded_or_redirected_inputs(api, tmp_path):
    path = tmp_path/'alias'
    path.symlink_to(tmp_path/'data')
    (tmp_path/'data').touch()
    guard = api.Profile().check
    for bad in ([], None, [{}]*(api.native.MAX_PARTS+1)):
        with pytest.raises(ValueError, match='source count'):
            api.rebuild(dict(sources=bad), tmp_path, guard)
    for bad in (path, tmp_path.parent, Path('relative')):
        with pytest.raises(ValueError, match='original native source'):
            api.rebuild(dict(sources=[dict(snapshot=str(bad))]), tmp_path, guard)
