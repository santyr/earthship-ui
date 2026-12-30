"""Original candidate runtime and first availability meet actual source contracts."""
from pathlib import Path
from hashlib import sha256
from datetime import timedelta
from copy import deepcopy
import sys
import pytest
from household.codec import identity
from household.multiday_receipt import prepare,retain
from household.state_fields import clock
from household.multiday_outcome_dispatch import seal_retained_outcomes,replay_retained_outcomes
from test_household_multiday_outcomes import setup,observed


def case(tmp_path,*,h=6,late=False):
    args=setup(hours=h);observed(args,h)
    at=clock(args['state']['published_at']);receipt=prepare(state=args['state'],load_source=args['load_source'],clock=lambda:at)
    available=clock(receipt['candidate']['valid_until'])+timedelta(seconds=1) if late else at+timedelta(seconds=1)
    owner=tmp_path/'owner';marker=retain(receipt,store=owner,clock=lambda:available,reserve=lambda _:None)
    path=owner/'forecasts'/(receipt['receipt_id']+'.multiday-retention-v2.json');scratch=tmp_path/'scratch';scratch.mkdir(mode=0o700)
    return dict(owner_store=owner,marker_path=path,marker_sha256=sha256(path.read_bytes()).hexdigest(),interpreter=sys.executable,scratch=scratch,
        hour_sources=args['hour_sources'],endpoint_sources=args['endpoint_sources'],outcome_configuration=args['outcome_configuration'],assessed_at=args['assessed_at'])


def test_retained_candidate_pairs_use_original_availability_and_cold_runtime(tmp_path):
    args=case(tmp_path);result=seal_retained_outcomes(**args);row=result['score']['output']['by_horizon']['6']
    assert row['soc']['status']=='scored' and row['load']['status']=='scored'
    assert result['forecast_replay']['original_clocks_and_bytes_equal']
    assert result['score']['inputs']['availability']['source_ref']==args['marker_sha256']
    assert result['predictive_qualification']=='not_established' and not result['promotion_allowed']
    assert replay_retained_outcomes(result,scratch=args['scratch'])==result
    assert list(args['scratch'].iterdir())==[]


def test_first_hour_load_exclusion_survives_retained_dispatch(tmp_path):
    result=seal_retained_outcomes(**case(tmp_path,h=1));row=result['score']['output']['by_horizon']['1']
    assert row['load']['status']=='availability_excluded' and row['soc']['status']=='scored'


def test_late_retention_cannot_be_relabelled_timely(tmp_path,monkeypatch):
    args=case(tmp_path,late=True)
    import household.multiday_outcome_dispatch as module
    monkeypatch.setattr(module,'replay_retained_candidate',lambda **kw:pytest.fail('late candidate reached numerical dispatch'))
    with pytest.raises(ValueError,match='not originally retained while fresh'):seal_retained_outcomes(**args)


def test_resealed_derived_score_or_dispatch_runtime_cannot_replay(tmp_path):
    args=case(tmp_path);value=seal_retained_outcomes(**args)
    for field in ('score','dispatch_runtime_manifest'):
        changed=deepcopy(value)
        if field=='score':changed['score']['output']['by_horizon']['6']['soc']['actual_soc_pct']=90.
        else:changed['dispatch_runtime_manifest']['runtime/python-version']='f'*64
        changed['report_id']=identity({k:v for k,v in changed.items() if k!='report_id'})
        with pytest.raises(ValueError):replay_retained_outcomes(changed,scratch=args['scratch'])


@pytest.mark.parametrize('local_sources',[170,171])
@pytest.mark.parametrize('kind',['dispatch','outcome'])
def test_source_limit_counts_six_companion_files(monkeypatch,local_sources,kind):
    from household.multiday_outcomes import outcome_runtime_manifest
    import household_snapshot
    from household.multiday_outcome_dispatch import dispatch_runtime_manifest
    from household.multiday_receipt import MAX_RUNTIME_SOURCE_FILES
    from weather_learning import source_bundle

    def paths(roots,*,scripts,max_sources):
        assert max_sources==MAX_RUNTIME_SOURCE_FILES==176
        return [scripts/f'module_{i}.py' for i in range(local_sources)]

    monkeypatch.setattr(household_snapshot,'_household_source_paths',paths)
    monkeypatch.setattr(household_snapshot,'_read',lambda path,limit:b'# fixture')
    monkeypatch.setattr(source_bundle,'capture_sources',lambda root:{})
    capture=dispatch_runtime_manifest if kind=='dispatch' else outcome_runtime_manifest
    if local_sources==170:
        manifest=capture()
        assert len([name for name in manifest if not name.startswith('runtime/')])==176
    else:
        with pytest.raises(ValueError,match='source closure required'):
            capture()


def test_retained_dispatch_scores_the_original_forecaster_when_installed_code_differs(tmp_path,monkeypatch):
    import household.multiday_outcomes as outcomes

    args=case(tmp_path)
    monkeypatch.setattr(outcomes,'evaluate_multiday_energy',
        lambda **options:pytest.fail('current forecaster was used to score a retained receipt'))
    result=seal_retained_outcomes(**args)
    assert result['score']['output']['by_horizon']['6']['soc']['status']=='scored'
    assert replay_retained_outcomes(result,scratch=args['scratch'])==result


def test_retained_dispatch_rejects_a_replay_for_a_different_receipt(tmp_path,monkeypatch):
    import household.multiday_outcome_dispatch as dispatch

    args=case(tmp_path)
    original=dispatch.replay_retained_candidate
    monkeypatch.setattr(dispatch,'replay_retained_candidate',
        lambda **options:dict(original(**options),receipt_id='f'*64))
    with pytest.raises(ValueError,match='original retained forecast replay binding differs'):
        seal_retained_outcomes(**args)


def test_retained_scoring_uses_storage_without_loading_the_publication_catalog():
    from household import state_archive_runtime as runtime, state_storage as storage
    from household.multiday_outcome_dispatch import dispatch_runtime_manifest
    from household.multiday_receipt import MAX_RUNTIME_SOURCE_FILES

    assert runtime.MAX_TOTAL == storage.MAX_ARCHIVE_BYTES
    assert runtime.signature is storage.signature
    manifest = dispatch_runtime_manifest()
    paths = {k for k in manifest if not k.startswith('runtime/')}
    assert len(paths) <= MAX_RUNTIME_SOURCE_FILES
    assert len([p for p in paths if p.startswith('companion/')]) == 6
    required = {'state_archive_runtime', 'state_storage', 'multiday_receipt',
                'multiday_outcome_dispatch', 'multiday_outcomes'}
    assert {f'openhab/scripts/household/{p}.py' for p in required} <= paths
    assert 'openhab/scripts/household/state_archive_catalog.py' not in paths
    # The full cold replay bundle is independently retained and checked.
    assert len(manifest['runtime/execution-source-bundle']) == 64
