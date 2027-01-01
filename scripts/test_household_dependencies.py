"""Guard the contracts even when dependencies are local to rarely used functions."""
from household_dependencies import graphs, paths, summary


def test_includes_conditional_imports_and_aliases(tmp_path):
    package = tmp_path / "household"
    package.mkdir()
    (package / "a.py").write_text("from . import b\n")
    (package / "b.py").write_text("def check():\n    from household.c import verify\n")
    (package / "c.py").write_text("if condition:\n    import household.a as a\n")
    top, full, _ = graphs(package)
    assert top == {"a": {"b"}, "b": set(), "c": set()}
    assert summary(full)["cycles"] == [("a", "b", "c")]
    assert paths(full, "a")["a"] == ("a", "b", "c", "a")


def test_consumers_never_pull_in_writers_or_selection_workers():
    top, full, external = graphs()
    assert not summary(top)["cycles"]
    neutral = {
        "frozen_weather", "frozen_thermal", "common_thermal_weather", "phased_weather",
        "weather_selection", "state_confirmation", "state_pointer", "state_outcome_checkpoint",
        "decision_comparison", "forecast_graph", "scenarios", "solar_resource", "solar_planes", "glazing",
        "state_sqlite_readonly", "state_original_hash", "state_retention_partitions",
    }
    owners = {
        "cycle_weather", "thermal_inputs", "state_publication", "state_confirmation_writer",
        "state_outcome_store", "observation_worker", "source_handoff_worker", "state_cycle",
        "state_policy", "weather_originals", "observation_originals", "forecast_originals",
    }
    assert owners <= full.keys()
    assert 'source_handoff_worker' not in paths(full, 'thermal_inputs')
    for name in ('state_original_hash', 'state_sqlite_readonly', 'state_retention_partitions'):
        assert 'state_archive_catalog' not in paths(full, name)
    for module in sorted(neutral):
        reachable = paths(full, module)
        assert not {name: chain for name, chain in reachable.items() if name in owners | {module}}
    for module in ("decision_comparison", "forecast_graph", "scenarios", "solar_resource", "solar_planes", "glazing"):
        assert not external[module] & {"os", "requests", "http", "socket", "sqlite3",
                                      "pathlib", "subprocess", "urllib", "openhab_runtime_io"}


def test_public_weather_and_confirmation_bindings_are_identical():
    from household import cycle_weather, frozen_weather, frozen_thermal, thermal_inputs
    from household import state_confirmation, state_pointer, state_publication
    assert cycle_weather.FrozenWeatherInputs is frozen_weather.FrozenWeatherInputs
    assert cycle_weather._frozen_provider is frozen_weather.frozen_provider
    assert cycle_weather._restore_origin_contexts is frozen_weather.restore_origin_contexts
    assert thermal_inputs.FrozenThermalInputs is frozen_thermal.FrozenThermalInputs
    assert state_publication.read_current is state_pointer.read_current
    assert state_confirmation.validate_original_state is state_publication.validate_original_state


def test_source_and_storage_owners_keep_previous_public_contracts():
    from household import state_archive_catalog as catalog, state_storage as storage
    from household import source_handoff, source_handoff_worker
    assert source_handoff_worker.QualifiedForecastIntake is source_handoff.QualifiedForecastIntake
    assert catalog.signature is storage.signature
    assert catalog.BUCKETS == storage.ARCHIVE_BUCKETS
    assert catalog.MAX_ARCHIVE_OBJECTS == storage.MAX_ARCHIVE_OBJECTS
    assert catalog.MAX_FILE == storage.MAX_ARCHIVE_FILE == 16*1024**2
    assert catalog.MAX_TOTAL == storage.MAX_ARCHIVE_BYTES
    assert catalog.MAX_CATALOG_OBJECTS == storage.MAX_ARCHIVE_OBJECTS + storage.MAX_OBJECTS
