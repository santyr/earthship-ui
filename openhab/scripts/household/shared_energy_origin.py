"""As-issued storage/load score inputs from confirmed independent originals.

This is a read adapter, not a collector, model, legacy plan reconstruction or
publication authority. Scores must retain this distinct population/cohort.
"""
from datetime import timedelta
from .codec import canonical,loads,identity
from .state_fields import clock
from .forecast_views import select_state_product
from .state_confirmation import read_confirmed_state
from .forecast_originals import read_original
from .weather_originals import retained_input_reads
from household.battery_outcomes import HORIZONS

POPULATION='confirmed_shared_independent_energy/v1'


def read_shared_energy_origin(store,state_id,*,guard):
    """Read a fixed archived root, never substitute the latest forecast/state."""
    with retained_input_reads():
        marker,state=read_confirmed_state(store,state_id,guard=guard)
        bundle=state['forecast']
        if bundle is None:raise ValueError('confirmed original energy forecast required')
        prepared=read_original(store,bundle);energy=prepared['energy'];private=prepared['energy_snapshot']
        issue=clock(bundle['origin']);confirmed=clock(marker['confirmed_at'])
        if not issue<=clock(state['published_at'])<=confirmed<min(clock(bundle['valid_until']),issue+timedelta(hours=1)):
            raise ValueError('original root must be confirmed before first score target')
        component=energy['component'];load=energy['load_forecast'];initial=energy['storage_initial_conditions']
        soc_product=select_state_product(state,target='reported_soc',now=marker['confirmed_at'])
        load_product=select_state_product(state,target='household_demand',now=marker['confirmed_at'])
        storage=None if component is None else component['profiled_storage']
        raw=None if component is None else component['uncalibrated_profiled_storage']
        observed=private['domains']['energy'];source=observed['battery_soc'].get('evidence')
        calibration=None if component is None else component['calibration_model_sha256']
        cohort=dict(forecast_population=POPULATION,forecast_runtime_sha256=identity(prepared['runtime_manifest']),
            calibration_model_sha256=calibration,physical_bank_epoch=observed['physical_bank_epoch']['value'],
            nominal_bank_kwh=initial.get('nominal_bank_kwh'),source_epoch=None if source is None else source['source_epoch'],
            load_evaluation='hour_ending_at_lead_time_over_qualified_covered_intervals',
            load_power_unit='W',load_energy_unit='kWh')
        if component is not None:
            for key in ('calibration_policy_sha256','procedure_sha256','baseline_rule','measurement_cohort_sha256','power_policy_sha256','solar_grid_sha256'):
                cohort[key]=component[key]
        rows={}
        for h in HORIZONS:
            target=issue+timedelta(hours=h);soc=None;mean=None
            if soc_product is not None:
                if storage is None or storage['status']!='conditional_nominal_simulation' or raw is None:
                    raise ValueError('selected SoC lacks its original matched simulations')
                # Native extrema can precede this hour without moving its scoring target.
                p=next((row for row in soc_product['intervals'] if clock(row['end'])==target),None)
                if p is None:raise ValueError('original selected SoC target missing')
                a,b=storage['trajectory'][h-1],raw['trajectory'][h-1]
                if any(clock(r['at'])!=target for r in (a,b)) or clock(p['end'])!=target or p['value']!=a['nominal_soc_pct']:
                    raise ValueError('same original selected SoC and target required')
                soc=dict(calibrated_pv=a['nominal_soc_pct'],raw_pv=b['nominal_soc_pct'],hold_soc=storage['initial_soc_pct'])
            if load_product is not None:
                if load is None or load['status']!='projected':raise ValueError('selected demand lacks its original projection')
                a,p=load['trajectory'][h-1],load_product['intervals'][h-1]
                if clock(a['at'])!=target or clock(p['end'])!=target or p['value']!=a['ac_kwh']:
                    raise ValueError('same original selected demand and target required')
                mean=a['mean_ac_w']
            rows[str(h)]=dict(target_at=target.isoformat(),soc_predictions=soc,load_mean_ac_w=mean,
                current_load_w=initial.get('current_load_w') if initial.get('current_load_reason') is None else None)
        origin=dict(issued_at=issue.isoformat(),calibration_model_sha256=calibration,
            load_model_sha256=None if load is None else load['model_sha256'],cohort=cohort,cohort_id=identity(cohort),by_horizon=rows)
        guard()
        # Confirm the same archival bytes again after resolving the numerical
        # originals; reading a newer live pointer would silently rebase origin.
        if read_confirmed_state(store,state_id,guard=guard)!=(marker,state):raise ValueError('original score publication changed')
        result=dict(schema='earthship-confirmed-shared-energy-origin/v1',state_id=state_id,
            snapshot_id=state['snapshot']['snapshot_id'],input_snapshot_id=bundle['input_snapshot_id'],bundle_id=bundle['bundle_id'],
            preparation_id=prepared['preparation_id'],publication_confirmation_id=marker['confirmation_id'],
            publication_confirmed_at=marker['confirmed_at'],published_at=state['published_at'],
            original_valid_until=bundle['valid_until'],origin=origin,forecast_population=POPULATION,
            automatic_actuation=False,physical_calibration_qualified=False)
        result['origin_id']=identity(result);return loads(canonical(result))
