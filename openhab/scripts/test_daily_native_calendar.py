"""Calendar ownership/custody checks; synthetic positions are not physical proof."""
from datetime import timedelta
from pathlib import Path
from hashlib import sha256
from functools import partial
from types import SimpleNamespace
import pytest
from household.codec import identity
from site_daylight import read_selected_calendar_window
from household_native_geometry_prepare import prepare_calendar_cache
from test_native_calendar_geometry import reader_fixture,packet,capture,NOW,SITE,NATIVE,PRODUCER


def window_fixture(tmp_path):
    settings,config,horizon,selected=reader_fixture(tmp_path)
    for _ in range(9):
        prepare_calendar_cache(settings,packet('2026-11-01'),library_paths={},producer_sources=PRODUCER,
            guard=lambda:None,clock=lambda:NOW,days=10,capture=capture)
    dates=[(NOW.date()+timedelta(days=i)).isoformat() for i in range(10)]
    return settings,selected,dates


def test_ten_date_reader_preserves_packet_bytes_clocks_and_external_bindings(tmp_path):
    settings,selected,dates=window_fixture(tmp_path)
    before={p:sha256(p.read_bytes()).hexdigest() for p in Path(settings['geometry_directory']).glob('*.json')}
    result=read_selected_calendar_window(dates,NOW,selection_reader=lambda:selected,expected_site=SITE,expected_native_runtime=NATIVE)
    assert len(result['series'])==10 and [len(s.to_dict()['request']['instants']) for s in result['series']]==[300]+[288]*9
    source=result['source'];assert source['source_id']==identity({k:v for k,v in source.items() if k!='source_id'})
    assert source['selection']==dict(stage=selected[0],deployment_sha256=selected[1]) and source['producer_sources']==PRODUCER
    assert [r['day'] for r in source['packets']]==dates
    for series,ref in zip(result['series'],source['packets'],strict=True):
        assert ref['geometry_sha256']==series.sha256 and ref['original_file_sha256']==before[Path(ref['path'])]
        assert ref['requested_at']==NOW.isoformat() and ref['available_at']==NOW.isoformat()
    assert all(sha256(p.read_bytes()).hexdigest()==pin for p,pin in before.items())


@pytest.mark.parametrize('days',[[],['2026-10-31'],['2026-11-11'],['2026-11-01','2026-11-01'],['2026-11-02','2026-11-01'],[None],'2026-11-01'])
def test_calendar_window_refuses_invalid_or_outside_supported_dates_before_selection(days):
    with pytest.raises(ValueError):
        read_selected_calendar_window(days,NOW,selection_reader=lambda:pytest.fail('invalid window selected a source'))


def test_missing_future_packet_withholds_window_without_fallback_or_native_capture(tmp_path,monkeypatch):
    settings,config,horizon,selected=reader_fixture(tmp_path)
    import astro_geometry_worker
    monkeypatch.setattr(astro_geometry_worker,'capture_batch',lambda *a,**k:pytest.fail('reader acquired native geometry'))
    with pytest.raises(FileNotFoundError):read_selected_calendar_window(['2026-11-01','2026-11-02'],NOW,selection_reader=lambda:selected)


@pytest.mark.parametrize('context',['site','runtime'])
def test_reader_refuses_geometry_from_different_consumer_context(tmp_path,context):
    settings,config,horizon,selected=reader_fixture(tmp_path)
    args=dict(expected_site=SITE,expected_native_runtime=NATIVE)
    if context=='site':args['expected_site']={**SITE,'latitude':39.}
    else:args['expected_native_runtime']={**NATIVE,'collector_sha256':'f'*64}
    with pytest.raises(ValueError):read_selected_calendar_window(['2026-11-01'],NOW,selection_reader=lambda:selected,**args)


def test_daily_consumer_native_mode_never_creates_or_reads_a_daily_geometry_cache(tmp_path,monkeypatch):
    settings,config,horizon,selected=reader_fixture(tmp_path)
    import site_daylight,daily_pv_worker as worker,astro_geometry_worker
    monkeypatch.setattr(site_daylight,'read_selected_calendar_window',partial(read_selected_calendar_window,selection_reader=lambda:selected))
    monkeypatch.setattr(worker,'day_geometry',lambda *a,**k:pytest.fail('native mode used daily owner'))
    monkeypatch.setattr(astro_geometry_worker,'capture_batch',lambda *a,**k:pytest.fail('native mode calculated geometry'))
    state=tmp_path/'no-daily-cache'
    hashes,positions,source=worker.calendar_geometries(['2026-11-01'],geometry_owner='native_preparer',state=state,
        site=SimpleNamespace(latitude=40.,longitude=-105.,timezone='America/Denver'),native_runtime=NATIVE,libraries={},guard=lambda:None,clock=lambda:NOW)
    assert len(hashes)==1 and len(positions)==300 and source['received_at']==NOW.isoformat()
    assert source['original']['packets'][0]['geometry_sha256']==hashes[0] and not state.exists()


def test_daily_native_missing_cache_does_not_fall_back(tmp_path,monkeypatch):
    import site_daylight,daily_pv_worker as worker
    def missing(*a,**k):raise FileNotFoundError('selected packet missing')
    monkeypatch.setattr(site_daylight,'read_selected_calendar_window',missing)
    monkeypatch.setattr(worker,'day_geometry',lambda *a,**k:pytest.fail('missing native packet fell back'))
    with pytest.raises(FileNotFoundError):worker.calendar_geometries(['2026-11-01'],geometry_owner='native_preparer',state=tmp_path/'not-created',
        site=SimpleNamespace(latitude=40.,longitude=-105.,timezone='America/Denver'),native_runtime=NATIVE,libraries={},guard=lambda:None,clock=lambda:NOW)
    assert not (tmp_path/'not-created').exists()


def test_daily_consumer_refuses_backward_receipt_clock(tmp_path,monkeypatch):
    settings,config,horizon,selected=reader_fixture(tmp_path)
    import site_daylight,daily_pv_worker as worker
    monkeypatch.setattr(site_daylight,'read_selected_calendar_window',partial(read_selected_calendar_window,selection_reader=lambda:selected))
    clocks=iter([NOW,NOW-timedelta(seconds=1)])
    with pytest.raises(ValueError):worker.calendar_geometries(['2026-11-01'],geometry_owner='native_preparer',state=tmp_path/'not-created',
        site=SimpleNamespace(latitude=40.,longitude=-105.,timezone='America/Denver'),native_runtime=NATIVE,libraries={},guard=lambda:None,clock=lambda:next(clocks))
