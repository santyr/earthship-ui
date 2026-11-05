"""Observation advice consumes retained forecast originals, never new inference."""
from test_household_forecast_restart import restart_case,supported_inputs,owner_files


def test_critical_current_soc_preserves_original_forecast_and_reads_original_input(restart_case,monkeypatch):
    from household.observation_worker import consume
    from household.state_publication import read_current
    from household.state_advice_originals import read_advice_original
    import household.observation_update_storage as storage
    import test_household_forecast_newer_observations as fixtures
    from household.codec import canonical
    case=restart_case
    first=case.run(case.session())
    assert first['independent_forecast_preparation']['status']=='published'
    previous=read_current(case.c.store);before=dict(case.counts);retained=[]
    real=storage.retain_observation_update
    def retain(update,**kwargs):
        reference=real(update,**kwargs);retained.append((update,reference));return reference
    monkeypatch.setattr(storage,'retain_observation_update',retain)
    # Use the established original-native fixture to prepare/custody a new
    # capsule, then let the worker under test perform its actual publication.
    monkeypatch.setattr(fixtures,'publish_household_state',lambda *a,**kw:None)
    fixtures.newer_observation(case,monkeypatch,captured=False,soc=10)
    assert read_current(case.c.store)==previous
    update,reference=retained[0]
    result=consume(store=case.c.store,retention=reference,
        runtime_manifest=update.to_dict()['power_receipt']['runtime_manifest'],producer_revision='e'*40,
        history_store=None,baseline_advice=False,clock_now=case.c.args['clock_now'],guard=lambda:None)
    current=read_current(case.c.store)
    assert canonical(current['forecast'])==canonical(previous['forecast'])
    assert current['snapshot']['snapshot_id']!=current['forecast']['input_snapshot_id']
    assert current['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']['value']==10
    assert current['advisories']['outlook']['status']=='actual_critical'
    assert current['advisories']['suggestions']
    original,advice=read_advice_original(case.c.store,current['state_id'])
    assert original['inputs']['forecast_snapshot']['snapshot_id']==current['forecast']['input_snapshot_id']
    assert advice==current['advisories']
    assert case.counts['pv']==before['pv'] and case.counts['load']==before['load']
    assert result['models_executed'] is result['forecast_reissued'] is False
