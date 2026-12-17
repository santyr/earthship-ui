import unittest
import test_household_state_publication as fixtures
from household.state_monitoring import audit_household_state
class Monitoring(unittest.TestCase):
    def test_unavailable_forecast_not_healthy_or_qualified(self):
        s=fixtures.Publication().state();r=audit_household_state(s,now=s['published_at'])
        self.assertFalse(r['forecast_available']);self.assertEqual(r['scientific_performance'],'requires_matched_mature_outcomes')


def test_oversized_worker_checkpoint_trims_only_optional_execution_nodes():
    from household.codec import canonical, identity
    from household.state_monitoring import worker_result_checkpoint

    checked_at = "2026-11-27T21:41:32+00:00"
    nodes = [{"label": "independent thermal input " + str(i), "extra": "x" * 500}
             for i in range(4)]
    numerical = {"nodes": nodes, "node_records_included": 4, "node_details_truncated": False,
                 "nodes_total": 4, "counts": {"produced": 3}}
    report = {"status": "observed", "references": {"state_id": "a" * 64},
              "opportunity": {"numerical": numerical}, "automatic_actuation": False}
    report["report_id"] = identity(report)
    original = {"status": "source_state_published", "state_id": "a" * 64,
                "production_states_written": True, "shared_execution_health": report,
                "shared_archive_health": {"status": "within_quota"}}
    preimage = canonical(original)
    complete_size = len(canonical(dict(original, checked_at=checked_at)))
    unchanged = worker_result_checkpoint(original, checked_at=checked_at, maximum_bytes=complete_size)
    assert unchanged == dict(original, checked_at=checked_at)

    checkpoint = worker_result_checkpoint(original, checked_at=checked_at, maximum_bytes=complete_size - 1)
    compact = checkpoint["shared_execution_health"]
    facts = compact["opportunity"]["numerical"]
    assert len(canonical(checkpoint)) < complete_size and canonical(original) == preimage
    assert checkpoint["checked_at"] == checked_at
    assert {k: v for k, v in checkpoint.items() if k not in ("checked_at", "shared_execution_health")} == {
        k: v for k, v in original.items() if k != "shared_execution_health"}
    assert compact["source_report_id"] == report["report_id"]
    assert compact["report_id"] == identity({k: v for k, v in compact.items() if k != "report_id"})
    assert compact["references"] == report["references"]
    assert facts == {**numerical, "nodes": nodes[:3], "node_records_included": 3,
                     "node_details_truncated": True}


def test_oversized_core_worker_checkpoint_keeps_fail_closed_behavior():
    import pytest
    from household.state_monitoring import worker_result_checkpoint

    with pytest.raises(ValueError, match="bounded worker result required"):
        worker_result_checkpoint({"status": "source_state_published", "state_id": "a" * 64},
                                 checked_at="2026-11-27T21:41:32+00:00", maximum_bytes=80)


def test_confirmed_health_requires_both_markers_and_never_repairs(tmp_path):
    from household.state_monitoring import confirmed_health
    from household.state_fields import clock
    import pytest
    previous = None
    for _ in range(2):
        state = fixtures.Publication().state(previous)
        fixtures.publish_household_state(state, store=tmp_path, expected_current_id=state['previous_state_id'],
            guard=lambda:None, confirm_publication=True, clock_now=lambda:clock(state['published_at']))
        report = confirmed_health(tmp_path, now=state['published_at'], guard=lambda:None)
        assert report['state_id']==state['state_id'] and not report['forecast_available']
        assert (report['changes'] is None)==(previous is None)
        previous = state
    marker = tmp_path/'state-emissions'/(state['previous_state_id']+'.json')
    marker.unlink()
    with pytest.raises(FileNotFoundError):
        confirmed_health(tmp_path, now=state['published_at'], guard=lambda:None)
    assert not marker.exists()


def test_product_health_keeps_entities_and_respects_clock_boundaries():
    from household.state_monitoring import _product_health
    from household.state_fields import clock
    from pathlib import Path
    import json
    bundle=json.loads((Path(__file__).resolve().parents[2]/'tests/fixtures/shared-state-forecast.json').read_bytes())['forecast']
    original=bundle['products'][0]
    second=dict(original,entity_id='other',quality='unavailable',reason='out_of_support')
    pair=dict(bundle,products=[original,second])
    rows=_product_health(pair, clock(bundle['available_at']), applicability={})
    assert len(rows)==2 and rows[0]['available'] and not rows[1]['available']
    assert rows[1]['reason']=='out_of_support'
    for stop in (original['valid_until'], bundle['valid_until']):
        assert not any(p['available'] for p in _product_health(pair, clock(stop), applicability={}))


def test_changes_separate_sensor_replacement_from_product_drift():
    from household.state_monitoring import _changes
    def sample(epoch, feature, configuration):
        field=dict(source_epoch='same',mapping_epoch='same',hardware_epoch=epoch)
        product=dict(product_id=epoch,target='air',unit='degF',physical_scope='room',entity_id='hallway',
                     model_id='unchanged',quality='conditional',feature_set_id=feature,
                     configuration_id=configuration,scenario_id='same')
        return dict(snapshot=dict(fields={'air':field}),forecast=dict(products=[product]))
    diff=_changes(sample('old','a','b'),sample('new','b','c'))
    assert diff['epoch_changes']=={'air':['hardware_epoch']}
    assert diff['product_changes']==[dict(previous='old',current='new',changed=['feature_set_id','configuration_id'])]
    assert not diff['products_removed'] and not diff['products_added']


def test_confirmation_does_not_renew_and_pointer_swap_fails_closed(tmp_path):
    from datetime import timedelta
    from household.state_fields import clock
    from household.state_monitoring import confirmed_health
    import pytest
    state=fixtures.Publication().state()
    later=clock(state['published_at'])+timedelta(seconds=1)
    fixtures.publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,
                                     confirm_publication=True,clock_now=lambda:later)
    with pytest.raises(ValueError,match='time'):
        confirmed_health(tmp_path,now=state['published_at'],guard=lambda:None)
    def swap():
        (tmp_path/'current.json').write_bytes(b'{}')
    with pytest.raises(ValueError,match='selected state changed'):
        confirmed_health(tmp_path,now=later.isoformat(),guard=swap)


def test_health_mode_does_not_allow_writes(tmp_path):
    import household_state_audit, pytest
    with pytest.raises(SystemExit):
        household_state_audit.main(['--confirmed-health',str(tmp_path),'--shadow-store',str(tmp_path)])
    assert not list(tmp_path.iterdir())


def test_retained_health_uses_only_confirmed_bytes_with_explicit_scope(tmp_path):
    from household.state_monitoring import confirmed_health
    from household.state_fields import clock
    import pytest
    a=fixtures.Publication().state()
    fixtures.publish_household_state(a, store=tmp_path, expected_current_id=None,
        confirm_publication=True, clock_now=lambda:clock(a['published_at']), guard=lambda:None)
    (tmp_path/'current.json').unlink()
    def retained(key):
        return confirmed_health(tmp_path,now=a['published_at'],guard=lambda:None,retained_id=key)
    report=retained(a['state_id'])
    assert report['selection']=='retained' and not report['forecast_available']
    with pytest.raises(ValueError):
        retained('../current')


def test_distinguish_missing_measurement_clock_from_elapsed_deadline_and_age():
    from datetime import timedelta
    from household.state_monitoring import _field_status
    from household.state_fields import clock
    from test_household_state_contracts import NOW,receipt
    t=clock(NOW)
    field=dict(receipt(),status='available',max_age_seconds=120)
    assert _field_status(field,t-timedelta(seconds=1))=='not_yet_available'
    assert _field_status(field,t+timedelta(seconds=120))=='available'
    assert _field_status(field,t+timedelta(seconds=121))=='age_exceeded'
    assert _field_status(field,t+timedelta(seconds=300))=='expired'
    assert _field_status(dict(field,status='unavailable',observed_at=None),t)=='unavailable'


def test_live_bank_withdrawal_keeps_conditional_lineage_and_independent_pv():
    from household.state_monitoring import _product_health
    from household.state_fields import clock
    from pathlib import Path
    import json
    bundle=json.loads((Path(__file__).resolve().parents[2]/'tests/fixtures/shared-state-forecast.json').read_bytes())['forecast']
    policy={'reported_soc':dict(available=False,reason='bank_configuration_changed_or_unbound')}
    rows={p['target']:p for p in _product_health(bundle,clock(bundle['available_at']),applicability=policy)}
    assert rows['potential_pv']['available']
    assert rows['reported_soc']['quality']!='unavailable' and not rows['reported_soc']['available']
    assert rows['reported_soc']['applicability_reason']==policy['reported_soc']['reason']
