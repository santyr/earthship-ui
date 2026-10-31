from copy import deepcopy
import pytest
from household_native_source_upgrade import verify_same_model


def original():
    return dict(artifact_sha256='a'*64,runtime_sha256='b'*64,
        protected_runtime_sources={'model.py':'c'*64},native_runtime_sources={'native.py':'d'*64},
        native_originals={'fit':{'path':'/original/fit','sha256':'e'*64}},
        model_verification={'receipt':{'path':'/original/receipt','sha256':'f'*64}},
        source_manifest={'wrapper.py':'1'*64})


def test_same_model_source_upgrade_preserves_original_clocks_and_configuration():
    old=original();new=deepcopy(old);new['source_manifest']['wrapper.py']='2'*64
    assert verify_same_model(old,new,b'original private config',b'original private config') is None


@pytest.mark.parametrize('key',['artifact_sha256','runtime_sha256','protected_runtime_sources','native_runtime_sources','native_originals','model_verification'])
def test_source_upgrade_cannot_bypass_training_or_model_gates(key):
    old=original();new=deepcopy(old);new['source_manifest']['wrapper.py']='2'*64
    new[key]='changed' if key!='model_verification' else {'receipt':{'sha256':'9'*64}}
    with pytest.raises(ValueError):verify_same_model(old,new,b'config',b'config')


def test_source_upgrade_cannot_change_configuration_or_hide_noop():
    old=original();new=deepcopy(old);new['source_manifest']['wrapper.py']='2'*64
    with pytest.raises(ValueError):verify_same_model(old,new,b'old config',b'new config')
    with pytest.raises(ValueError):verify_same_model(old,old,b'config',b'config')
