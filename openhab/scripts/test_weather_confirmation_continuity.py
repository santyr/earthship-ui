import pytest

from household import state_confirmation
from household.weather_confirmation_continuity import audit_confirmed_weather_continuity


def test_confirmed_weather_gaps_use_original_deadline_and_successor_confirmation(monkeypatch):
    a, b, c, d = (char * 64 for char in 'abcd')

    def confirmed_state(store, state_id, *, guard):
        guard()
        start, expiry = {
            a: ('00:00:30', '00:15:00'),
            b: ('00:05:15', '00:10:00'),
            c: ('00:16:05', '00:30:00'),
            d: ('00:30:00', '00:40:00'),
        }[state_id]
        return {'confirmed_at': f'2026-12-05T{start}Z'}, {'forecast': {
            'available_at': '2026-12-05T00:00:00Z',
            'valid_until': '2026-12-05T01:00:00Z',
            'weather': {'available_at': '2026-12-05T00:00:00Z',
                        'valid_until': f'2026-12-05T{expiry}Z'},
        }}

    monkeypatch.setattr(state_confirmation, 'read_confirmed_state', confirmed_state)
    result = audit_confirmed_weather_continuity(None, [d, b, c, a], guard=lambda: None)
    assert result['coverage_scope'] == 'supplied_confirmed_roots_only'
    assert result['gaps'] == [{
        'start': '2026-12-05T00:15:00+00:00', 'end': '2026-12-05T00:16:05+00:00',
        'seconds': 65, 'preceding_state_id': a, 'successor_state_id': c,
    }]
    with pytest.raises(ValueError, match='distinct'):
        audit_confirmed_weather_continuity(None, [a, a], guard=lambda: None)
    with pytest.raises(TimeoutError):
        def deadline():
            raise TimeoutError
        audit_confirmed_weather_continuity(None, [a, b], guard=deadline)


def test_weather_continuity_audit_cli_passes_manifest_to_reader(tmp_path, monkeypatch, capsys):
    import json

    from household import weather_confirmation_continuity
    from household_state_audit import main

    manifest = tmp_path / 'roots.json'
    ids = ['a' * 64, 'b' * 64]
    manifest.write_text(json.dumps({'state_ids': ids}))
    manifest.chmod(0o600)

    def continuity(store, state_ids, *, guard):
        guard()
        assert store == tmp_path
        assert state_ids == ids
        return {'status': 'insufficient_evidence'}

    monkeypatch.setattr(weather_confirmation_continuity, 'audit_confirmed_weather_continuity', continuity)
    assert main(['--state-health-store', str(tmp_path),
                 '--inspect-weather-continuity', str(manifest)]) == 0
    assert json.loads(capsys.readouterr().out)['weather_confirmation_continuity'] == {
        'status': 'insufficient_evidence',
    }


def test_opportunity_selection_uses_prepared_checkpoints_with_confirmation(monkeypatch, tmp_path):
    from household import forecast_opportunity, state_storage
    from household.weather_confirmation_continuity import select_opportunity_confirmations

    a, b, c = (char * 64 for char in 'abc')
    rows = {
        'head': dict(recorded_at='2026-12-05T03:01:00Z', phase='captured',
                     previous_checkpoint='second'),
        'second': dict(recorded_at='2026-12-05T02:55:00Z', phase='prepared',
                       candidate_state_id=b, previous_checkpoint='first'),
        'first': dict(recorded_at='2026-12-05T02:50:00Z', phase='prepared',
                      candidate_state_id=a, previous_checkpoint='before'),
        'before': dict(recorded_at='2026-12-05T01:50:00Z', phase='prepared',
                       candidate_state_id=c, previous_checkpoint=None),
    }
    monkeypatch.setattr(forecast_opportunity, 'read_head', lambda store: ('head', rows['head']))
    monkeypatch.setattr(forecast_opportunity, 'read_checkpoint', lambda store, pin: rows[pin])

    def read_marker(path, maximum):
        if path.stem == b:
            raise FileNotFoundError(path)
        assert path.stem == a

    monkeypatch.setattr(state_storage, 'read_private_file', read_marker)
    result = select_opportunity_confirmations(
        tmp_path, start='2026-12-05T02:00:00Z', end='2026-12-05T03:00:00Z', guard=lambda: None,
    )
    assert result['state_ids'] == [a]
    assert result['scanned_checkpoints'] == 3
    assert result['prepared_candidates'] == 2
    assert result['unconfirmed_candidates'] == 1
    assert result['reached_preceding_checkpoint']

    rows['first']['previous_checkpoint'] = 'second'
    with pytest.raises(ValueError, match='checkpoint clocks'):
        select_opportunity_confirmations(
            tmp_path, start='2026-12-05T02:00:00Z', end='2026-12-05T03:00:00Z', guard=lambda: None,
        )


def test_weather_continuity_window_reports_incomplete_population(tmp_path, monkeypatch, capsys):
    import json

    from household import weather_confirmation_continuity
    from household_state_audit import main

    def select(store, *, start, end, guard):
        guard()
        assert start == '2026-12-05T02:00:00Z'
        assert end == '2026-12-05T03:00:00Z'
        return dict(state_ids=[], prepared_candidates=1, unconfirmed_candidates=1)

    monkeypatch.setattr(weather_confirmation_continuity, 'select_opportunity_confirmations', select)
    assert main(['--state-health-store', str(tmp_path), '--inspect-weather-continuity-window',
                 '2026-12-05T02:00:00Z', '2026-12-05T03:00:00Z']) == 0
    report = json.loads(capsys.readouterr().out)['weather_confirmation_continuity']
    assert report['status'] == 'insufficient_evidence'
    assert report['coverage_scope'] == 'confirmed_opportunity_candidates_only'
    assert report['checkpoint_selection']['unconfirmed_candidates'] == 1
    assert report['gaps'] == []
