"""Core archive reuse must bind the complete OpenHAB site."""
from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock

import pytest

from learning_fixtures import SITE, T
from test_hourly_collection import complete
from weather_learning.archive import Archive
from weather_learning.worker import collect_once


def collect(reader, archive):
    return collect_once(reader, archive, probe=False, horizon=1, free_bytes=10**9,
                        clock=lambda: T+timedelta(hours=2))


def fake(site):
    reader = Mock(site=site)
    reader.discover_run.return_value = {'start_time': T.isoformat()}
    reader.fetch_points.return_value = complete(T, 1)
    return reader


@pytest.mark.parametrize('change', [dict(timezone='UTC'), dict(latitude=SITE.latitude+.001),
                                    dict(longitude=SITE.longitude+.001)])
def test_other_site_cannot_supply_current_run(tmp_path, change):
    archive = Archive(tmp_path)
    original = collect(fake(SITE), archive)
    reader = fake(replace(SITE, **change))
    with pytest.raises(ValueError, match='site'):
        collect(reader, archive)
    reader.fetch_points.assert_called_once()
    assert [p.stem for p in archive.objects.glob('*.json')] == [original['snapshot_sha256']]


def test_missing_site_stops_before_network(tmp_path):
    reader = fake(None)
    with pytest.raises(ValueError, match='site'):
        collect(reader, Archive(tmp_path))
    reader.initialize.assert_not_called()


def test_later_matching_site_wins_without_clock_renewal(tmp_path):
    archive = Archive(tmp_path)
    first = complete(T, 1)
    first['site']['timezone'] = 'UTC'
    archive.store_snapshot(first)
    value = complete(T, 1)
    value['ingestion_completed_at'] = (T+timedelta(minutes=45)).isoformat()
    pin = archive.store_snapshot(value)
    reader = fake(SITE)
    result = collect(reader, archive)
    reader.fetch_points.assert_not_called()
    assert result['snapshot_sha256'] == pin
    assert result['ingestion_completed_at'] == value['ingestion_completed_at']
