from pathlib import Path
from hashlib import sha256
import json
import pytest
from household_state_audit import main
from test_household_state_archive_analytics import evidence


def test_existing_audit_entrypoint_binds_roots_and_writes_only_isolated_reports(evidence,tmp_path,capsys):
    store,snapshot,path=evidence;before={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()};out=tmp_path/'report'
    assert main(['--retention-store',str(store),'--analytics-snapshot',str(path),'--analytics-snapshot-sha256',sha256(path.read_bytes()).hexdigest(),'--retention-report-dir',str(out)])==0
    report=json.loads(capsys.readouterr().out)
    assert report['analytics_rows']==1 and report['analytics_snapshot_claims_complete']
    assert report['execution_authorized'] is False and report['production_changed'] is False
    assert {p.name for p in out.iterdir()}=={'CATALOG.json','PLAN.json','ANALYTICS_BINDING.json'}
    assert before=={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()}


def test_catalog_only_mode_does_not_invent_database_completeness(evidence,capsys):
    store,_,_=evidence;assert main(['--retention-store',str(store)])==0
    report=json.loads(capsys.readouterr().out)
    assert report['analytics_binding_id'] is None and report['live_database_inventory_qualified'] is False


@pytest.mark.parametrize('extra',[
    ['--analytics-snapshot','/tmp/missing'],['--analytics-snapshot-sha256','a'*64],
    ['--analytics-row-id','7'],['--producer-revision','a'*40],['--current-selected'],['--shadow-store','/tmp/other'],
])
def test_incomplete_or_mixed_modes_refused_before_inspection(evidence,extra):
    store,_,_=evidence
    with pytest.raises(SystemExit) as result:main(['--retention-store',str(store),*extra])
    assert result.value.code==2


@pytest.mark.parametrize('destination',['archive','live','existing'])
def test_report_mode_cannot_mutate_operational_or_existing_namespaces(evidence,tmp_path,destination):
    store,_,_=evidence
    target=store/'reports' if destination=='archive' else Path.home()/'.local/state/household-intel/audit-reports' if destination=='live' else tmp_path
    with pytest.raises((ValueError,FileExistsError)):main(['--retention-store',str(store),'--retention-report-dir',str(target)])


def test_existing_shadow_required_arguments_still_fail_before_source_reads():
    with pytest.raises(SystemExit) as result:main([])
    assert result.value.code==2


@pytest.mark.parametrize('pin',['short','g'*64,'A'*64])
def test_malformed_snapshot_pin_refused_before_archive_scan(monkeypatch,pin):
    import household.state_archive_catalog as catalog
    monkeypatch.setattr(catalog,'capture',lambda *a,**k:pytest.fail('archive scan before argument validation'))
    with pytest.raises(SystemExit) as result:
        main(['--retention-store','/tmp/missing','--analytics-snapshot','/tmp/missing-snapshot','--analytics-snapshot-sha256',pin])
    assert result.value.code==2
