"""Fresh physical intake inside the existing component worker's exclusion."""
from pathlib import Path
from hashlib import sha256
import time


def capture_and_consume(*, selected, store, producer_revision, history_store,
                        baseline_advice, clock_now, guard, maximum_store_bytes):
    from household_observation import _private_file
    from household_cycle_sources import load_cycle_settings,CycleSourceCollector
    from household_cycle_deadline import observation_deadline,MAX_OBSERVATION_SECONDS
    from native_thermal_live import load_settings
    from .state_publication import read_current
    from .energy_configuration import PreparedEnergyConfiguration
    from .codec import canonical,loads
    from .observation_update import prepare_observation_update
    from .observation_update_storage import retain_observation_update
    from .observation_worker import consume
    deadline=time.monotonic()+MAX_OBSERVATION_SECONDS
    def remaining():
        guard();left=deadline-time.monotonic()
        if not 0<left<=MAX_OBSERVATION_SECONDS:
            raise ValueError('original observation acquisition deadline elapsed')
        return left
    with observation_deadline(remaining()):
        stage=Path(selected['stage']);cycle_path=stage/'cycle.json'
        guard();deployment=_private_file(stage/'deployment.json',262144)
        if sha256(deployment[0]).hexdigest()!=selected['deployment_sha256']:
            raise ValueError('selected observation deployment differs')
        cycle_raw=_private_file(cycle_path,8192)
        if sha256(cycle_raw[0]).hexdigest()!=loads(deployment[0]).get('cycle_sha256'):
            raise ValueError('selected observation cycle differs from deployment')
        cycle=load_cycle_settings(cycle_path)
        settings_path=Path(cycle['forecast_config']);settings_raw=_private_file(settings_path,8192)
        settings=load_settings(settings_path)
        def source_guard():
            guard()
            if (_private_file(stage/'deployment.json',262144)!=deployment
                    or _private_file(cycle_path,8192)!=cycle_raw
                    or _private_file(settings_path,8192)!=settings_raw):
                raise ValueError('selected observation source configuration changed')
        source_guard();previous=read_current(store)
        def source_remaining():
            source_guard();return remaining()
        collector=CycleSourceCollector(token_file=settings['token_file'],openhab_base=settings['openhab_base'],
            code_revision=producer_revision,clock=clock_now)
        sources=collector.collect_observations(remaining=source_remaining,guard=source_guard)
        source_remaining();collector.verify_unchanged(source_remaining)
    def check():
        source_guard();collector.verify_unchanged(source_guard)
    check()
    update=prepare_observation_update(power_receipt=sources['power_receipt'],
        energy_configuration=PreparedEnergyConfiguration(canonical(sources['energy_configuration'])),
        runtime_manifest=collector.runtime,producer_revision=producer_revision,
        expected_previous_state_id=None if previous is None else previous['state_id'],
        prepared_at=clock_now().isoformat())
    retention=retain_observation_update(update,store=store,clock_now=clock_now,guard=check,
        maximum_store_bytes=maximum_store_bytes)
    result=consume(store=store,retention=retention,runtime_manifest=collector.runtime,
        producer_revision=producer_revision,history_store=history_store,baseline_advice=baseline_advice,
        clock_now=clock_now,guard=check,maximum_store_bytes=maximum_store_bytes)
    result['observation_capture']=dict(update_id=update.to_dict()['update_id'],retention=retention,
        captured_at=sources['captured_at'],original_snapshot_id=sources['power_receipt']['snapshot']['snapshot_id'],
        automatic_actuation=False)
    return result
