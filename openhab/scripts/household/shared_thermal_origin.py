"""Fixed published thermal origins, independent of legacy OpenHAB receipts.

Read only original predictions and their actual whole-root confirmation. This
adapter grants no measurement, model, publication or action-effect authority.
"""
from datetime import timedelta
from .codec import canonical,loads,identity
from .state_fields import clock
from .state_confirmation import read_confirmed_state
from .forecast_originals import read_original
from .forecast_views import select_state_product
from .weather_originals import retained_input_reads

POPULATION='confirmed_shared_independent_thermal/v1'
HORIZONS=(1,6,12,24)


def read_shared_thermal_origin(store,state_id,*,guard):
    """Resolve a fixed historical root; never use a newer current forecast."""
    with retained_input_reads():
        marker,state=read_confirmed_state(store,state_id,guard=guard)
        bundle=state['forecast']
        if bundle is None:raise ValueError('confirmed original thermal forecast required')
        prepared=read_original(store,bundle);thermal=prepared.get('thermal')
        product=select_state_product(state,target='air_temperature',now=marker['confirmed_at'])
        if thermal is None or product is None:raise ValueError('selected original thermal air forecast required')
        issue=clock(bundle['origin']);confirmed=clock(marker['confirmed_at'])
        if not issue<=clock(state['published_at'])<=confirmed<min(clock(bundle['valid_until']),issue+timedelta(hours=1)):
            raise ValueError('original thermal root must be confirmed before first target and expiry')
        capture=thermal['capture'];output=capture['output'];candidate=capture['candidate']
        if (clock(capture['issued_at'])!=issue or output['artifact_sha256']!=candidate['artifact_sha256'] or
                output['runtime_sha256']!=candidate['runtime_sha256'] or product['unit']!='degF' or
                len(output['trajectory'])!=24 or len(product['intervals'])!=24):
            raise ValueError('same original thermal model and hourly trajectory required')
        # Validate every published point, not just the later sampled targets.
        for hour,(row,point) in enumerate(zip(output['trajectory'],product['intervals']),1):
            target=issue+timedelta(hours=hour)
            if clock(row['at'])!=target or clock(point['end'])!=target or point['value']!=row['air_f']:
                raise ValueError('published thermal point differs from retained prediction')
        cohort=dict(forecast_population=POPULATION,artifact_sha256=candidate['artifact_sha256'],
            fitted_runtime_sha256=candidate['runtime_sha256'],model_rule=output['model_rule'],
            execution_runtime_sha256=identity(thermal['execution_runtime']),
            coordinator_runtime_sha256=identity(prepared['runtime_manifest']),
            air_sensor_epoch=candidate['fit']['sensor_epochs']['air'],
            target='indoor_air_temperature',unit='degF',evaluation='qualified_endpoint_temperature')
        rows={str(h):dict(target_at=(issue+timedelta(hours=h)).isoformat(),
            predictions_f=dict(model=output['trajectory'][h-1]['air_f'],persistence=output['initial']['air_f']))
            for h in HORIZONS}
        guard()
        if read_confirmed_state(store,state_id,guard=guard)!=(marker,state):
            raise ValueError('original thermal publication changed')
        result=dict(schema='earthship-confirmed-shared-thermal-origin/v1',forecast_population=POPULATION,
            state_id=state_id,snapshot_id=state['snapshot']['snapshot_id'],input_snapshot_id=bundle['input_snapshot_id'],
            bundle_id=bundle['bundle_id'],preparation_id=prepared['preparation_id'],thermal_id=thermal['thermal_id'],
            capture_sha256=capture['capture_sha256'],geometry_series_sha256=capture['geometry_series_sha256'],
            thermal_handoff_id=thermal['handoff']['receipt_id'],publication_confirmation_id=marker['confirmation_id'],
            publication_confirmed_at=marker['confirmed_at'],published_at=state['published_at'],original_valid_until=bundle['valid_until'],
            origin=dict(issued_at=issue.isoformat(),cohort=cohort,cohort_id=identity(cohort),by_horizon=rows),
            mass_temperature_accuracy='unavailable_without_qualified_mass_measurement',
            recent_cycle_baseline='requires_separate_qualified_historical_outcomes',
            physical_calibration_qualified=False,causal_benefit_qualified=False,automatic_actuation=False)
        result['origin_id']=identity(result)
        return loads(canonical(result))
