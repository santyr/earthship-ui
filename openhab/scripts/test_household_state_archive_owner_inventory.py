import pytest
from household.state_archive_owner_inventory import capture_calibrated_owner


def make(tmp_path):
    root=tmp_path/'owner';root.mkdir(mode=0o700);(root/'forecasts').mkdir(mode=0o700)
    for name in ['forecasts/'+'a'*64+'.multiday-retention-v2.json','last-result.json']:
        p=root/name;p.write_bytes(b'original');p.chmod(0o600)
    return root


def test_complete_inventory_preserves_unknown_diagnostics(tmp_path):
    root=make(tmp_path);p=root/'forecasts/.model-request-interrupted.json';p.write_bytes(b'failure');p.chmod(0o600)
    proof=capture_calibrated_owner(root)
    assert len(proof['objects'])==3 and proof['total_bytes']==23
    assert proof['counts']==dict(recognized_immutable_archive=1,protected_owner_control_or_unknown=2)
    assert proof['file_inventory_complete'] and not proof['execution_authorized']
    assert all(row['retain_until'] is None for row in proof['objects']) and p.read_bytes()==b'failure'


@pytest.mark.parametrize('damage',['symlink','nested','public'])
def test_unqualified_namespace_is_refused(tmp_path,damage):
    root=make(tmp_path)
    if damage=='symlink':(root/'alias').symlink_to(root/'last-result.json')
    elif damage=='nested':(root/'forecasts/nested').mkdir(mode=0o700)
    else:(root/'last-result.json').chmod(0o644)
    with pytest.raises(ValueError):capture_calibrated_owner(root)


def test_concurrent_publication_invalidates_full_inventory(tmp_path,monkeypatch):
    import household.state_archive_owner_inventory as inventory
    root=make(tmp_path);original=inventory.RuntimeFiles.verify
    def publish(self):
        original(self);p=root/'new-result.json';p.write_bytes(b'new');p.chmod(0o600)
    monkeypatch.setattr(inventory.RuntimeFiles,'verify',publish)
    with pytest.raises(ValueError,match='namespace changed'):capture_calibrated_owner(root)
