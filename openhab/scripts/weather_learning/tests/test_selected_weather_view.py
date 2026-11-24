"""Shared bundle weather contract; synthetic sources, no serving credit."""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from learning_fixtures import T,SITE,full_snapshot
from weather_learning.archive import Archive
from weather_learning.native_forecast import make_native_forecast
from weather_learning.selected_publication import load_selected_publication_forecast
from household.weather_view import build_weather_view,validate_weather_view
from household.forecast_contracts import seal_bundle,validate_forecast_bundle
from household.codec import identity,canonical


class WeatherViewTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.archive=Archive(Path(self.tmp.name));self.archive.store_snapshot(full_snapshot(hours=360))
        self.origin=T+timedelta(hours=2,minutes=30);self.known=self.origin-timedelta(minutes=1)
        self.native=make_native_forecast(full_snapshot(hours=48),origin=self.origin,available_by=self.known,horizon_hours=24,site=SITE)
        provider=load_selected_publication_forecast(self.archive,native_forecast=self.native)
        self.view=build_weather_view(provider=provider,native_forecast=self.native,input_snapshot_id='a'*64,
            computed_at=(self.origin+timedelta(seconds=2)).isoformat(),available_at=(self.origin+timedelta(seconds=3)).isoformat(),
            valid_until=(self.origin+timedelta(minutes=15)).isoformat())
        self.base=dict(input_snapshot_id='a'*64,selection_id='b'*64,scenario_id='baseline',origin=self.native['origin'],
            computed_at=self.view['computed_at'],available_at=self.view['available_at'],valid_until=self.view['valid_until'],products=[],component_status={})

    def reseal(self,value):
        value['weather_id']=identity({k:v for k,v in value.items() if k!='weather_id'})
        return value

    def test_versioned_bundle_retains_full_condition_detail_and_native_identity(self):
        bundle=seal_bundle(dict(self.base,weather=self.view))
        self.assertEqual(bundle['schema'],'earthship-forecast-bundle/v2')
        self.assertEqual(bundle['weather']['native_source_id'],self.native['snapshot_sha256'])
        self.assertEqual(len(bundle['weather']['detail']['days']),10)
        self.assertEqual(validate_forecast_bundle(bundle),bundle)
        self.assertNotIn(b'source_original',canonical(bundle));self.assertNotIn(b'latitude',canonical(bundle))
        self.assertLess(len(canonical(bundle)),80*1024)

    def test_legacy_bundle_is_unchanged_and_closed(self):
        bundle=seal_bundle(self.base)
        self.assertEqual(bundle['schema'],'earthship-forecast-bundle/v1')
        self.assertNotIn('weather',bundle)
        bundle['weather']=self.view
        bundle['bundle_id']=identity({k:v for k,v in bundle.items() if k!='bundle_id'})
        with self.assertRaises(ValueError):validate_forecast_bundle(bundle)

    def test_bundle_rejects_mixed_input_scenario_origin_and_publication_clocks(self):
        for field,new in [('input_snapshot_id','c'*64),('scenario_id','other'),('origin',(self.origin-timedelta(seconds=1)).isoformat()),
                ('computed_at',self.origin.isoformat()),('available_at',self.origin.isoformat()),
                ('valid_until',(self.origin+timedelta(minutes=14)).isoformat())]:
            with self.subTest(field=field),self.assertRaises(ValueError):seal_bundle(dict(self.base,**{field:new},weather=self.view))

    def test_weather_clock_cannot_be_renewed_by_later_publication(self):
        value=deepcopy(self.view);value['valid_until']=(self.origin+timedelta(minutes=16)).isoformat()
        with self.assertRaises(ValueError):validate_weather_view(self.reseal(value))

    def test_near_profile_cannot_switch_numerical_parent_even_with_new_digest(self):
        value=deepcopy(self.view);value['native_source_id']='d'*64
        with self.assertRaises(ValueError):validate_weather_view(self.reseal(value))

    def test_source_cannot_arrive_after_the_numerical_cutoff(self):
        value=deepcopy(self.view)
        value['detail']['profiles']['nearTerm']['source']['ingestion_completed_at']=(self.known+timedelta(seconds=1)).isoformat()
        with self.assertRaises(ValueError):validate_weather_view(self.reseal(value))

    def test_unsupported_codes_probabilities_pv_or_daylight_are_not_promoted(self):
        for field,new in [('weatherCode',1),('precipPct',50),('isDay',True),('tempF',float('inf'))]:
            value=deepcopy(self.view);value['detail']['days'][0]['hours'][0][field]=new
            with self.subTest(field=field),self.assertRaises(ValueError):validate_weather_view(self.reseal(value))
        value=deepcopy(self.view);value['detail']['days'][0]['summary']['pvKwh']=3
        with self.assertRaises(ValueError):validate_weather_view(self.reseal(value))

    def test_hour_grid_cannot_duplicate_or_bridge_missing_intervals(self):
        for damage in ('duplicate','gap'):
            value=deepcopy(self.view);hours=value['detail']['days'][1]['hours']
            if damage=='duplicate':hours[1]=deepcopy(hours[0])
            else:hours.pop(1)
            with self.subTest(damage=damage),self.assertRaises(ValueError):validate_weather_view(self.reseal(value))

    def test_unknown_public_fields_and_source_paths_refuse(self):
        value=deepcopy(self.view);value['detail']['path']='/private/original'
        with self.assertRaises(ValueError):validate_weather_view(self.reseal(value))

    def test_near_hours_cannot_be_silently_labeled_as_extended(self):
        value=deepcopy(self.view);value['detail']['days'][0]['hours'][0].pop('forecastProfile')
        with self.assertRaises(ValueError):validate_weather_view(self.reseal(value))

    def test_summary_cannot_invent_daylight_or_reverse_temperature_range(self):
        for update in ({'daylightSeconds':36000},{'highF':10,'lowF':20}):
            value=deepcopy(self.view);value['detail']['days'][0]['summary'].update(update)
            with self.subTest(update=update),self.assertRaises(ValueError):validate_weather_view(self.reseal(value))

    def test_native_astro_custody_remains_available(self):
        from astro_serving_fixtures import astro_source
        provider=load_selected_publication_forecast(self.archive,native_forecast=self.native,astro_source=astro_source(self.known))
        view=build_weather_view(provider=provider,native_forecast=self.native,input_snapshot_id='a'*64,
            computed_at=self.view['computed_at'],available_at=self.view['available_at'],valid_until=self.view['valid_until'])
        self.assertEqual(view['detail']['solarSource']['status'],'AVAILABLE')


if __name__=='__main__':unittest.main()
