"""Snapshot source guards retain consumed code without hashing unrelated tools."""
from pathlib import Path
import pytest
from household_snapshot import _household_source_paths


def put(root,name,text):
    path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text);return path


def test_literal_transitive_relative_and_package_initializers_are_retained(tmp_path):
    put(tmp_path,'entry.py','from household import first\n')
    put(tmp_path,'household/__init__.py','from . import initialized\n')
    put(tmp_path,'household/initialized.py','VALUE=1\n')
    put(tmp_path,'household/first.py','from .nested.second import VALUE\n')
    put(tmp_path,'household/nested/__init__.py','')
    put(tmp_path,'household/nested/second.py','from .. import initialized\nVALUE=1\n')
    put(tmp_path,'household/unrelated_archive.py','raise RuntimeError("must not execute or include")\n')
    paths=_household_source_paths(['entry.py'],scripts=tmp_path)
    assert {str(p.relative_to(tmp_path)) for p in paths}=={'entry.py','household/__init__.py','household/initialized.py','household/first.py','household/nested/__init__.py','household/nested/second.py'}


def test_import_aliases_cycles_and_function_local_imports_are_static_only(tmp_path):
    put(tmp_path,'entry.py','import household.first as alias\n')
    put(tmp_path,'household/__init__.py','')
    put(tmp_path,'household/first.py','from . import second\nraise RuntimeError("not executed")\n')
    put(tmp_path,'household/second.py','def f():\n import household.first\n')
    assert len(_household_source_paths(['entry.py'],scripts=tmp_path))==4


def test_missing_consumed_source_and_oversized_closure_refuse(tmp_path):
    put(tmp_path,'entry.py','import household.missing\n');put(tmp_path,'household/__init__.py','')
    with pytest.raises(ValueError,match='dependency missing'):_household_source_paths(['entry.py'],scripts=tmp_path)
    put(tmp_path,'entry.py','import household.m0\n')
    for i in range(128):put(tmp_path,f'household/m{i}.py',f'import household.m{i+1}\n' if i<127 else '')
    with pytest.raises(ValueError,match='bounded'):_household_source_paths(['entry.py'],scripts=tmp_path)


def test_source_symlink_is_refused(tmp_path):
    put(tmp_path,'entry.py','import household.first\n');put(tmp_path,'household/__init__.py','')
    original=put(tmp_path,'original.py','VALUE=1\n');(tmp_path/'household/first.py').symlink_to(original)
    with pytest.raises(OSError):_household_source_paths(['entry.py'],scripts=tmp_path)


def test_real_expanded_pipeline_closure_fits_original_receipt_bound():
    from household_pipeline import pipeline_runtime_manifest
    from household_snapshot import ROOT
    manifest=pipeline_runtime_manifest(expanded=True,configured=True,measured=True)
    assert len(manifest)<=128
    assert 'openhab/scripts/household/power_capture.py' in manifest
    assert 'openhab/scripts/household/sensor_observations.py' in manifest
    assert 'openhab/scripts/household/measured_weather.py' in manifest
    assert 'openhab/scripts/household/forecast_graph.py' in manifest
    assert 'openhab/scripts/household/state_archive_catalog.py' not in manifest
    assert 'openhab/scripts/household/multiday_energy.py' not in manifest
    assert (ROOT/'openhab/scripts/household/multiday_energy.py').exists()


def test_reused_import_parse_still_reads_changed_sources_and_resolves_new_modules(tmp_path):
    entry = put(tmp_path, 'entry.py', 'from household import added\n')
    package = put(tmp_path, 'household/__init__.py', '')
    assert set(_household_source_paths(['entry.py'], scripts=tmp_path)) == {entry, package}

    added = put(tmp_path, 'household/added.py', '')
    assert set(_household_source_paths(['entry.py'], scripts=tmp_path)) == {entry, package, added}

    entry.write_text('import household.other\n')
    with pytest.raises(ValueError, match='dependency missing'):
        _household_source_paths(['entry.py'], scripts=tmp_path)
