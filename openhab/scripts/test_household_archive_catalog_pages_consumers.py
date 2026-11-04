"""Paged metadata keeps the same original analytics and lifecycle evidence."""
from hashlib import sha256
import pytest
from household.codec import canonical
from household.state_archive_catalog import protected_plan
from household.state_archive_catalog_pages import write_catalog
from household.state_archive_analytics_census import bind_census_roots,protected_census_plan
from test_household_state_archive_analytics import evidence
from test_household_state_archive_analytics_census import census
from test_household_archive_catalog_pages import original
from test_household_archive_lifecycle import policy


def test_complete_census_and_plan_have_exact_flat_parity(census,tmp_path,monkeypatch):
    import household.state_archive_analytics_census as api
    flat,path,manifest=census
    view=write_catalog(flat,directory=tmp_path/'pages',page_rows=1)
    def forbidden(*a,**kw):pytest.fail('reference binding invoked numerical projection')
    monkeypatch.setattr(api,'analytics_projection',forbidden)
    kwargs=dict(census_path=path,census_sha256=sha256(path.read_bytes()).hexdigest())
    expected=bind_census_roots(flat,**kwargs);actual=bind_census_roots(view,**kwargs)
    assert canonical(actual)==canonical(expected)
    assert protected_census_plan(view,actual,now=manifest['snapshot_at'])==protected_census_plan(flat,expected,now=manifest['snapshot_at'])
    assert not actual['collection_authorized'] and not actual['original_projection_replay_qualified']


def test_explicit_lifecycle_proposal_and_confirmation_pairs_keep_exact_parity(original):
    flat,directory=original;view=write_catalog(flat,directory=directory,page_rows=1)
    configured=policy('2026-10-31T12:00:00+00:00');now='2026-11-04T00:00:00+00:00'
    expected=protected_plan(flat,now=now,lifecycle_policy=configured)
    actual=protected_plan(view,now=now,lifecycle_policy=configured)
    assert actual==expected and len(actual['confirmation_custody_pairs'])==2
    assert not actual['execution_authorized'] and not actual['lifecycle_policy_operationally_selected']


def test_paged_parent_lookup_cannot_renew_expired_or_change_original_bytes(census,tmp_path):
    flat,path,manifest=census;view=write_catalog(flat,directory=tmp_path/'pages')
    before={str(p):p.read_bytes() for p in tmp_path.joinpath('shared').rglob('*') if p.is_file()}
    result=bind_census_roots(view,census_path=path,census_sha256=sha256(path.read_bytes()).hexdigest())
    assert result['census_rows']==17 and not result['live_database_inventory_qualified']
    assert before=={str(p):p.read_bytes() for p in tmp_path.joinpath('shared').rglob('*') if p.is_file()}


def test_existing_operator_audit_accepts_pages_without_rebuilding_flat_wire(evidence,tmp_path,capsys,monkeypatch):
    from household_state_audit import main
    from household.state_archive_catalog import capture
    from household.codec import loads
    import household.state_archive_catalog as legacy
    store,snapshot,path=evidence;flat=capture(store);pages=tmp_path/'pages'
    view=write_catalog(flat,directory=pages)
    monkeypatch.setattr(legacy,'capture',lambda *a,**kw:pytest.fail('paged audit ran flat live capture'))
    output=tmp_path/'report'
    assert main(['--retention-store',str(store),'--retention-catalog',str(pages),'--analytics-snapshot',str(path),
        '--analytics-snapshot-sha256',sha256(path.read_bytes()).hexdigest(),'--retention-report-dir',str(output)])==0
    report=loads(capsys.readouterr().out)
    assert report['schema']=='earthship-state-retention-audit/v4' and report['catalog_id']==flat['catalog_id'] and report['analytics_rows']==1
    assert not (output/'CATALOG.json').exists() and (output/'CATALOG_REFERENCE.json').exists()
    assert loads((output/'CATALOG_REFERENCE.json').read_bytes())['manifest_bytes_sha256']==sha256(view.content).hexdigest()


@pytest.mark.parametrize('damage',['wrong_store','report_inside_pages','no_store'])
def test_paged_audit_cannot_use_wrong_store_or_write_into_metadata(original,damage):
    from household_state_audit import main
    flat,path=original;write_catalog(flat,directory=path)
    args=['--retention-catalog',str(path)]
    if damage!='no_store':args+=['--retention-store',str(path.parent/'wrong' if damage=='wrong_store' else flat['store'])]
    if damage=='report_inside_pages':args+=['--retention-report-dir',str(path/'report')]
    with pytest.raises((ValueError,SystemExit)):main(args)
