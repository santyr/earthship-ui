"""Ownership readback for a deliberately incomplete dormant schedule removal."""
from hashlib import sha256

import pytest

import household_native_lifecycle as life


@pytest.mark.parametrize("view", ["cached", "collected", "foreign", "enablement", "restarted", "dropin"])
def test_owned_dormant_removal_survives_partial_exact_transition(tmp_path, view):
    capture = tmp_path / life.OBSERVATION_TRIGGERS[0]
    delivery = tmp_path / life.OBSERVATION_TRIGGERS[1]
    native = tmp_path / "thermal-native-geometry-prepare.timer"
    for path in (capture, delivery, native):
        path.write_bytes(b"original unit")
        path.chmod(0o600)

    def pin(path):
        return sha256(path.read_bytes()).hexdigest()

    paused = dict(ActiveState="inactive", LoadState="loaded", UnitFileState="disabled",
                  FragmentPath=str(capture), DropInPaths="", MainPID="0",
                  **{key: "17" for key in life.TRANSITIONS})
    record = dict(phase="quiesced",
                  original={capture.name: paused},
                  paused={capture.name: paused},
                  request=dict(root=str(tmp_path), manage_observations=True,
                               previous_observation_schedule={"path": "/original/schedule"}),
                  new_observation_schedule=None,
                  old_targets={str(path): pin(path) for path in (capture, delivery, native)},
                  new_targets={str(capture): None, str(delivery): None, str(native): "a" * 64})
    capture.unlink()
    after = dict(paused, UnitFileState="")
    if view == "collected":
        after.update(LoadState="not-found", FragmentPath="",
                     **{key: "0" for key in life.TRANSITIONS})
    elif view == "foreign":
        delivery.write_bytes(b"operator change")
    elif view == "enablement":
        after["UnitFileState"] = "enabled"
    elif view == "restarted":
        after[life.TRANSITIONS[0]] = "21"
    elif view == "dropin":
        after["DropInPaths"] = str(tmp_path / "foreign.conf")

    assert life._owned_pause(record, capture.name, after) is (view in ("cached", "collected"))
    assert not life._matches(record["new_targets"])
    assert delivery.exists()
