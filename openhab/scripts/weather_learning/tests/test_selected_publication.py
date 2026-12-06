"""Synthetic custody checks, not live forecast/model qualification."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sqlite3,unittest
from unittest.mock import patch

from learning_fixtures import T,SITE,full_snapshot
from weather_learning.archive import Archive
from weather_learning.contracts import identity
from weather_learning.native_forecast import make_native_forecast
from weather_learning.native_solar_forecast import make_component_forecast
from weather_learning.provider import forecast_payloads,publication_sources,load_publication_forecast
from weather_learning.selected_publication import load_selected_publication_forecast


class SelectedPublicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.archive=Archive(Path(self.tmp.name))
        self.origin=T+timedelta(hours=2,minutes=30)
        self.known=T+timedelta(hours=2)
        self.source=full_snapshot(hours=48)
        self.native=make_native_forecast(self.source,origin=self.origin,available_by=self.known,horizon_hours=24,site=SITE)

    def load(self,**kwargs):
        return load_selected_publication_forecast(self.archive,native_forecast=self.native,**kwargs)

    def test_near_uses_exact_numerical_original_even_when_newer_eligible_run_exists(self):
        self.archive.store_snapshot(full_snapshot(T+timedelta(hours=1),hours=48,temperature_k=293.15))
        provider=self.load();body=provider.to_dict()
        self.assertEqual(body['near_term']['source']['snapshot_sha256'],self.native['snapshot_sha256'])
        self.assertEqual(body['near_term']['hours'][0]['temp_f'],50)
        self.assertEqual(body['decision_at'],self.origin.isoformat())
        self.assertEqual(body['near_term']['source']['ingestion_completed_at'],self.source['ingestion_completed_at'])
        self.assertEqual(body['extended_status'],'UNAVAILABLE')
        self.assertEqual(len(forecast_payloads(provider,now=self.origin)[0]),14)

    def test_extended_is_selected_at_acquisition_cutoff_and_retains_ten_day_ui(self):
        extended=self.archive.store_snapshot(full_snapshot(hours=360,temperature_k=273.15))
        late=self.archive.store_snapshot(full_snapshot(T+timedelta(hours=2),hours=360,temperature_k=303.15))
        with patch.object(self.archive,'eligible_snapshot',wraps=self.archive.eligible_snapshot) as select:
            provider=self.load()
        self.assertEqual(select.call_count,1)
        self.assertEqual(select.call_args.args[0],self.known)
        body=provider.to_dict();hourly,daily,detail=forecast_payloads(provider,now=self.origin)
        self.assertEqual(body['source']['snapshot_sha256'],extended)
        self.assertNotEqual(body['source']['snapshot_sha256'],late)
        self.assertEqual(len(detail['days']),10);self.assertEqual(len(daily),7);self.assertEqual(len(hourly),14)
        self.assertEqual(hourly[0]['t'],50)
        self.assertEqual(detail['days'][2]['summary']['highF'],32)
        self.assertEqual(detail['profiles']['nearTerm']['source']['snapshot_sha256'],self.native['snapshot_sha256'])
        self.assertEqual(detail['profiles']['extended']['source']['snapshot_sha256'],extended)
        self.assertEqual({row['snapshot_sha256'] for row in publication_sources(provider)},{extended,self.native['snapshot_sha256']})
        self.assertLess(len(json.dumps(detail,separators=(',',':')).encode()),65536)

    def test_extended_coverage_starts_at_origin_after_acquisition_crosses_hour(self):
        self.known = T + timedelta(hours=2, minutes=30)
        self.origin = T + timedelta(hours=3)
        self.native = make_native_forecast(self.source, origin=self.origin,
            available_by=self.known, horizon_hours=24, site=SITE)
        older = self.archive.store_snapshot(full_snapshot(hours=360))
        selected = self.archive.store_snapshot(full_snapshot(
            T + timedelta(hours=2), hours=360, missing_first_hour=True))
        self.archive.store_snapshot(full_snapshot(T + timedelta(hours=3), hours=360))

        body = self.load().to_dict()
        self.assertEqual(body['source']['snapshot_sha256'], selected)
        self.assertEqual(body['near_term']['source']['snapshot_sha256'],
            self.native['snapshot_sha256'])
        independent = load_publication_forecast(self.archive, decision_at=self.known, site=SITE)
        self.assertEqual(independent.to_dict()['source']['snapshot_sha256'], older)

    def test_v2_solar_custody_is_supported_without_changing_numerical_rows(self):
        self.native=make_component_forecast(self.source,origin=self.origin,available_by=self.known,horizon_hours=24,site=SITE)
        before=json.dumps(self.native,sort_keys=True)
        provider=self.load()
        self.assertEqual(provider.to_dict()['near_term']['source']['snapshot_sha256'],self.native['snapshot_sha256'])
        self.assertEqual(json.dumps(self.native,sort_keys=True),before)
        hours,_,detail=forecast_payloads(provider,now=self.origin)
        self.assertEqual(hours[0]['c'],50)
        self.assertIsNone(hours[0]['w']);self.assertIsNone(hours[0]['p'])
        self.assertAlmostEqual(detail['days'][0]['hours'][0]['precipIn'],1/25.4)

    def test_missing_conditions_withholds_near_instead_of_reselecting(self):
        source=full_snapshot(hours=48)
        # Valid native source can lack condition variables used only by the UI.
        gridded=source['source_originals'][1]['payload']
        cloud=gridded['region'][0].index('total_cloud_cover_mean')
        for row in gridded['region']:row.pop(cloud)
        from weather_learning.native_forecast import _snapshot
        source=_snapshot({k:v for k,v in source.items() if k!='points'})
        self.native=make_native_forecast(source,origin=self.origin,available_by=self.known,horizon_hours=24,site=SITE)
        self.archive.store_snapshot(full_snapshot(hours=360))
        body=self.load().to_dict()
        self.assertEqual(body['near_term']['status'],'UNAVAILABLE')
        self.assertIsNone(body['near_term']['source'])
        self.assertEqual(body['extended_status'],'AVAILABLE')

    def test_tampered_native_packet_is_refused_before_any_archive_query(self):
        self.native['snapshot_sha256']='a'*64
        self.native['forecast_sha256']=identity({k:v for k,v in self.native.items() if k!='forecast_sha256'})
        with patch.object(self.archive,'eligible_snapshot',side_effect=AssertionError('selection after invalid custody')):
            with self.assertRaises(ValueError):self.load()

    def test_archive_failure_does_not_remove_near_or_make_network_request(self):
        with patch.object(self.archive,'eligible_snapshot',side_effect=sqlite3.OperationalError('locked')),patch('urllib.request.urlopen',side_effect=AssertionError('network')):
            body=self.load().to_dict()
        self.assertEqual(body['status'],'AVAILABLE')
        self.assertEqual(body['extended_reason'],'ARCHIVE_UNAVAILABLE')
        self.assertEqual(body['near_term']['status'],'AVAILABLE')

    def test_misbehaving_archive_cannot_return_source_unavailable_at_original_cutoff(self):
        source=full_snapshot(T+timedelta(hours=2),hours=360)
        with patch.object(self.archive,'eligible_snapshot',return_value=source):body=self.load().to_dict()
        self.assertEqual(body['extended_reason'],'INVALID_SOURCE')
        self.assertEqual(body['near_term']['status'],'AVAILABLE')

    def test_late_astro_cannot_enter_frozen_numerical_cycle(self):
        from astro_serving_fixtures import astro_source
        source=astro_source(self.origin)
        source['available_at']=self.known+timedelta(seconds=1)
        hours,_,detail=forecast_payloads(self.load(astro_source=source),now=self.origin)
        self.assertTrue(all(row['isDay'] is None for row in hours))
        self.assertEqual(detail['solarSource']['status'],'UNAVAILABLE')

    def test_original_astro_available_at_cutoff_is_retained(self):
        from astro_serving_fixtures import astro_source
        source=astro_source(self.known)
        provider=self.load(astro_source=source)
        _,_,detail=forecast_payloads(provider,now=self.origin)
        self.assertEqual(detail['solarSource']['status'],'AVAILABLE')
        self.assertEqual(detail['solarSource']['availableAt'],source['available_at'].isoformat())

    def test_incomplete_custom_extended_source_does_not_bridge_hourly_gap(self):
        # The original is valid, but does not cover the requested long horizon.
        # Even an archive incorrectly returning it cannot extend its coverage.
        with patch.object(self.archive,'eligible_snapshot',return_value=self.source):body=self.load().to_dict()
        self.assertEqual(body['extended_status'],'UNAVAILABLE')
        self.assertEqual(body['near_term']['status'],'AVAILABLE')

    def test_existing_independent_publication_remains_identical_when_selections_match(self):
        self.archive.store_snapshot(self.source)
        expected=load_publication_forecast(self.archive,decision_at=self.origin,site=SITE)
        actual=self.load()
        self.assertEqual(actual.to_dict(),expected.to_dict())
        with self.assertRaises(ValueError):forecast_payloads(actual,now=self.origin+timedelta(seconds=1))


if __name__=='__main__':unittest.main()
