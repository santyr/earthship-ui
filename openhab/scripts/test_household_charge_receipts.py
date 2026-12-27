from datetime import timedelta
import pytest
from household_charge_accounting import reconcile_charge_receipts
from test_household_power_snapshot import source,NOW,POWER_EPOCH


def run(rows,epoch=POWER_EPOCH):
 return reconcile_charge_receipts(observations=rows,start=NOW.isoformat(),end=(NOW+timedelta(seconds=120)).isoformat(),known_at=(NOW+timedelta(seconds=180)).isoformat(),cutover=(NOW-timedelta(seconds=10)).isoformat(),terminal_epoch=epoch)

def row():
 s=source();return {k:s[k] for k in ('persisted_at','raw')}

def test_original_expiry_bounds_held_reading_without_filling_tail():
 r=run([row()]);assert r['coverage']=='censored'
 assert r['covered_seconds']==115 and r['missing_seconds']==5
 assert r['terminal_discharge_kwh']==pytest.approx(500*115/3600000)
 assert r['terminal_charge_kwh']==0 and r['recoverable_storage_kwh'] is None
 assert r['interval_semantics']=='qualified_evidence_bounded_held_power_not_measured_interval_mean'

def test_invalid_original_is_a_barrier_not_a_dropped_row():
 r=run([row(),dict(persisted_at=(NOW+timedelta(seconds=60)).isoformat(),raw='{}')])
 assert r['covered_seconds']==60 and r['missing_seconds']==60

def test_epoch_mismatch_withholds_energy_and_empty_window_is_unknown():
 r=run([row()],epoch='other');assert r['coverage']=='censored_epoch_mismatch'
 assert r['terminal_charge_kwh'] is None and r['covered_seconds']==0
 r=run([]);assert r['terminal_discharge_kwh'] is None and r['missing_seconds']==120

def test_future_ingestion_excluded_and_unordered_originals_refused():
 r=run([row(),dict(persisted_at=(NOW+timedelta(seconds=181)).isoformat(),raw='{}')]);assert r['late_receipts_excluded']==1
 with pytest.raises(ValueError):run([row(),row()])


def shifted(seconds, epoch, watts):
    import json
    receipt = row()
    data = json.loads(receipt['raw'])
    data['streamEpoch'] = epoch
    data['recordedAt'] += seconds * 1000
    for field in data['fields'].values():
        field['observedAt'] += seconds * 1000
        field['validUntil'] += seconds * 1000
    data['fields']['battery.dc_power_w']['watts'] = watts
    return dict(persisted_at=(NOW + timedelta(seconds=seconds)).isoformat(),
                raw=json.dumps(data))


@pytest.mark.parametrize('offset', [-5, 0, 1, 2])
def test_epoch_is_bound_to_actual_terminal_support(offset):
    # The first stream expires 85 seconds into the window. Its actual
    # support ends at the next recording, one second before persistence.
    old = '00000000-0000-0000-0000-000000000009'
    receipts = [shifted(-30, old, -500), shifted(offset, POWER_EPOCH, 900)]
    result = reconcile_charge_receipts(
        observations=receipts, start=NOW.isoformat(),
        end=(NOW + timedelta(seconds=60)).isoformat(),
        known_at=(NOW + timedelta(seconds=60)).isoformat(),
        cutover=(NOW - timedelta(seconds=90)).isoformat(),
        terminal_epoch=POWER_EPOCH)
    if offset > 1:
        assert result['coverage'] == 'censored_epoch_mismatch'
        assert result['terminal_charge_kwh'] is result['terminal_discharge_kwh'] is None
        assert result['covered_seconds'] == 0
    else:
        seconds = 60 - max(offset, 0)
        assert result['covered_seconds'] == seconds
        assert result['missing_seconds'] == 60 - seconds
        assert result['terminal_charge_kwh'] == pytest.approx(seconds * 900 / 3600000)
        assert result['terminal_discharge_kwh'] == 0
    assert result['recoverable_storage_kwh'] is None


def test_invalidated_foreign_reading_cannot_censor_later_epoch():
    old = '00000000-0000-0000-0000-000000000009'
    receipts = [shifted(-8, old, -500),
                dict(persisted_at=NOW.isoformat(), raw='{}'),
                shifted(10, POWER_EPOCH, 1200)]
    result = reconcile_charge_receipts(
        observations=receipts, start=NOW.isoformat(),
        end=(NOW + timedelta(seconds=60)).isoformat(),
        known_at=(NOW + timedelta(seconds=60)).isoformat(),
        cutover=(NOW - timedelta(seconds=90)).isoformat(),
        terminal_epoch=POWER_EPOCH)
    assert result['coverage'] == 'censored'
    assert result['covered_seconds'] == 50
    assert result['missing_seconds'] == 10
    assert result['terminal_charge_kwh'] == pytest.approx(50 * 1200 / 3600000)
    assert result['terminal_discharge_kwh'] == 0
