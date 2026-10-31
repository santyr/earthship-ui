from datetime import datetime, timedelta, timezone
import unittest
from household.codec import identity
from household.episodes import build_demand_days, build_thermal_endpoint

KEY='electrical/household/power/ac_demand'


def fact(at, value=1000, **changes):
    body=dict(schema='earthship-household-history-fact/v1', key=KEY,
        event_at=at.isoformat(), available_at=at.isoformat(), source_ref='a'*64,
        value=value, reason=None, unit='W', kind='measurement', epoch='meter-v1',
        valid_until=(at+timedelta(hours=1, seconds=1)).isoformat())
    body.update(changes)
    return {**body, 'fact_id':identity(body)}


def hourly(start, hours):
    return [fact(start+timedelta(hours=i)) for i in range(hours+1)]


class Episodes(unittest.TestCase):
    def day(self, samples, first_day='2026-10-31', known_at='2026-11-01T07:00:00Z'):
        return build_demand_days(samples=samples,key=KEY,first_day=first_day,
            day_count=1,known_at=known_at,maximum_gap_seconds=3600)[0]

    def test_demand_day_integral_deduplicates_originals(self):
        rows=hourly(datetime(2026,10,31,6,tzinfo=timezone.utc),24)
        result=self.day(rows+[rows[0]])
        self.assertFalse(result['censored']);self.assertEqual(result['target'],24)
        self.assertEqual(result['duration_seconds'],86400)
        self.assertFalse(result['action_effect_qualified'])
        self.assertEqual(result,self.day(list(reversed(rows))))

    def test_dst_civil_days_have_real_23_and_25_hour_energy(self):
        for day,start,hours,end in [
            ('2026-03-08',datetime(2026,3,8,7,tzinfo=timezone.utc),23,'2026-03-10T00:00:00Z'),
            ('2026-11-01',datetime(2026,11,1,6,tzinfo=timezone.utc),25,'2026-11-03T00:00:00Z')]:
            result=self.day(hourly(start,hours),day,end)
            self.assertEqual(result['target'],hours)
            self.assertEqual(result['duration_seconds'],hours*3600)

    def test_missing_and_estimated_intervals_are_not_zero_labels(self):
        start=datetime(2026,10,31,6,tzinfo=timezone.utc)
        rows=hourly(start,24)
        for altered in (rows[:5]+rows[6:],
                        rows[:5]+[fact(start+timedelta(hours=5),kind='derived_estimate')]+rows[6:],
                        rows[:5]+[fact(start+timedelta(hours=5),epoch='new-meter')]+rows[6:],
                        rows[:5]+[fact(start+timedelta(hours=5),value=None,reason='no_packet')]+rows[6:]):
            result=self.day(altered)
            self.assertTrue(result['censored']);self.assertIsNone(result['target'])

    def test_late_label_and_incomplete_day_stay_censored(self):
        rows=hourly(datetime(2026,10,31,6,tzinfo=timezone.utc),24)
        result=self.day(rows,known_at='2026-10-31T18:00:00Z')
        self.assertIn('target_not_mature',result['censor_reasons'])
        body={k:v for k,v in rows[-1].items() if k!='fact_id'}
        body['available_at']='2026-11-02T00:00:00Z'
        rows[-1]={**body,'fact_id':identity(body)}
        self.assertTrue(self.day(rows)['censored'])

    def test_predicted_or_wrong_unit_label_refused(self):
        at=datetime(2026,10,31,6,tzinfo=timezone.utc)
        for changes in ({'kind':'prediction'},{'unit':'kW'}):
            with self.assertRaises(ValueError):self.day([fact(at,**changes)])

    def test_ambiguous_same_clock_is_not_integrated_twice(self):
        start=datetime(2026,10,31,6,tzinfo=timezone.utc)
        rows=hourly(start,24)+[fact(start+timedelta(hours=5),value=2000)]
        self.assertIn('ambiguous_observation_clock',self.day(rows)['censor_reasons'])

    def test_thermal_endpoint_preserves_sensor_scope_and_no_late_fallback(self):
        at=datetime(2026,10,31,12,tzinfo=timezone.utc)
        key='thermal/hall/temperature/sensor_location'
        rows=[fact(at,value=70,key=key,unit='degF')]
        kwargs=dict(samples=rows,key=key,target_at=at.isoformat(),
                    origin=(at-timedelta(hours=1)).isoformat(),known_at=at.isoformat(),
                    maximum_endpoint_age_seconds=300)
        result=build_thermal_endpoint(**kwargs)
        self.assertEqual(result['target'],70)
        self.assertEqual(result['context']['scope'],'sensor_location')
        rows.append(fact(at,value=None,key=key,unit='degF',reason='missing_packet'))
        self.assertTrue(build_thermal_endpoint(**kwargs)['censored'])
        kwargs['samples']=[fact(at-timedelta(minutes=10),value=70,key=key,unit='degF')]
        self.assertIn('endpoint_stale',build_thermal_endpoint(**kwargs)['censor_reasons'])


class ActionEpisodes(unittest.TestCase):
    def action(self, kind='feedback_observed', evidence='physical_feedback', value=100):
        at='2026-10-31T12:00:00Z'
        body=dict(schema='earthship-household-action-event/v1',event_kind=kind,
            episode_id=None,entity_id='front_shade',event_at=at,received_at=at,available_at=at,
            source_ref='a'*64,source_sequence='packet-1',recommendation_id=None,
            request_id=None,owner_id='shade_owner',scenario_id=None,requested_value=None,
            confirmed_value=value,evidence_class=evidence,reason_code='native_position',
            supersedes_event_id=None,mapping_epoch='motor-v1')
        return {**body,'event_id':identity(body)}

    def build(self, event, samples=None):
        from household.episodes import build_action_outcomes
        at=datetime(2026,10,31,12,tzinfo=timezone.utc)
        key='thermal/hall/temperature/sensor_location'
        if samples is None:
            samples=[fact(at,70,key=key,unit='degF'),
                     fact(at+timedelta(hours=1),75,key=key,unit='degF')]
        return build_action_outcomes(events=[event,event],samples=samples,key=key,unit='degF',
            domain='shade',entity_id='front_shade',known_at='2026-10-31T14:00:00Z',outcome_seconds=3600,
            maximum_endpoint_age_seconds=60)

    def test_physical_action_observation_is_not_causal_effect(self):
        result=self.build(self.action())
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['target'],5)
        self.assertFalse(result[0]['action_effect_qualified'])
        self.assertTrue(result[0]['context']['action_physically_confirmed'])

    def test_ack_command_and_report_cannot_confirm_action(self):
        for kind in ('acknowledged','request_observed','transport_accepted','operator_reported'):
            result=self.build(self.action(kind,'operator_report',None))[0]
            self.assertTrue(result['censored']);self.assertIsNone(result['target'])
            self.assertIn('action_not_physically_confirmed',result['censor_reasons'])

    def test_false_feedback_and_missing_outcome_refused_or_censored(self):
        with self.assertRaises(ValueError):self.build(self.action(evidence='autoupdate'))
        self.assertIn('endpoint_missing',self.build(self.action(),[])[0]['censor_reasons'])
