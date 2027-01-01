"""Read historical inventories without accepting incomplete current executions."""
import pytest
from household import thermal_inputs as thermal


@pytest.mark.parametrize('common', [True, False])
def test_only_complete_recorded_layouts(common):
    original = thermal.thermal_execution_runtime(common_weather=common)
    assert thermal._matches_execution_shape(original, common)
    for source in original:
        truncated = {k:v for k, v in original.items() if k != source}
        assert not thermal._matches_execution_shape(truncated, common)
    names = thermal.LEGACY_COMMON if common else thermal.LEGACY_LOCAL
    old = {k:v for k, v in original.items() if k.removeprefix('openhab/scripts/') in names}
    assert not thermal._matches_execution_shape(old, common)
    emitter = 'openhab/scripts/household/thermal_inputs.py'
    for v, support in thermal.ARCHIVE_THERMAL_READERS.items():
        historical = dict(old, **{emitter:v})
        assert thermal._matches_execution_shape(historical, common) is (support or not common)
        assert not thermal._matches_execution_shape(dict(original, **{emitter:v}), common)
        assert not thermal._matches_execution_shape(dict(historical, other=v), common)
        assert not thermal._matches_execution_shape(dict(historical, **{emitter:'a'*64}), common)
        assert not thermal._matches_execution_shape(dict(historical, **{emitter:False}), common)
        assert original != historical
