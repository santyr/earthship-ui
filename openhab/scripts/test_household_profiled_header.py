from hashlib import sha256
import pytest
from household.codec import canonical
from household_profiled_score import compatible_profiled_header,SUFFIX


def test_incompatible_runtime_does_not_require_plan_or_energy_files(tmp_path):
    raw=canonical(dict(runtime_manifest={'source':'a'*64},load_runtime_manifest={'load':'b'*64}))
    path=tmp_path/(sha256(raw).hexdigest()+SUFFIX);path.write_bytes(raw);path.chmod(0o600)
    assert not compatible_profiled_header(path,forecast_runtime={},load_runtime={})
    assert compatible_profiled_header(path,forecast_runtime={'source':'a'*64},load_runtime={'load':'b'*64})
    path.write_bytes(canonical(dict(runtime_manifest={},load_runtime_manifest={})))
    with pytest.raises(ValueError,match='filename'):compatible_profiled_header(path,forecast_runtime={},load_runtime={})
