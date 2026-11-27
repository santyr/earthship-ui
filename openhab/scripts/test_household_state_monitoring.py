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
