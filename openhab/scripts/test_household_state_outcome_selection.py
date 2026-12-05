from datetime import timedelta

import pytest

from household.codec import canonical, loads
from household.state_fields import clock
from household.state_outcome_checkpoint import STATUS
from household import state_outcome_selection as selection
from test_household_state_contracts import NOW
from test_household_state_outcome_checkpoint import report, write_blobs


def fixture(tmp_path, monkeypatch):
    energy = tmp_path / 'energy'
    thermal = tmp_path / 'thermal'
    for path in (energy, thermal, energy/'outcomes', thermal/'shared-thermal-outcomes'):
        path.mkdir(mode=0o700)
    timestamp = clock(NOW)
    originals = {entry['origin_id']:entry for entry in (
        report(i, owner='shared_energy' if i < 13 else 'shared_thermal', horizon=None if i < 13 else 1)
        for i in range(15)
    )}
    energy_rows = {}
    thermal_rows = {}
    for entry in originals.values():
        row = dict(origin_id=entry['origin_id'], issued_at=entry['issued_at'])
        if entry['owner']=='shared_energy':
            row['score_file_sha256']=entry['score_file_sha256']
            energy_rows[entry['origin_id']]=row
        else:
            row['horizons']={'1':{'score_file_sha256':entry['score_file_sha256']}}
            thermal_rows[entry['origin_id']]=row
    paths = (energy/'outcomes/shared-index.json', thermal/'shared-thermal-outcomes/index.json')
    config = thermal/'config.json'

    def write(path,value):
        path.touch(mode=0o600)
        path.write_bytes(canonical(value))

    write(paths[0],dict(origins=energy_rows))
    write(paths[1],dict(origins=thermal_rows))
    write(config,dict(schema='earthship-weathernext-thermal-live-config/v2',evidence_directory=str(thermal)))
    for module in (selection.energy, selection.thermal):
        monkeypatch.setattr(module,'_index',lambda path,store,now:loads(path.read_bytes()))
    reads = []

    def read(store, folder, owner, row, *, horizon_hours, guard):
        guard()
        reads.append(row['origin_id'])
        return originals[row['origin_id']]

    monkeypatch.setattr(selection,'read_owner_reference',read)
    options = dict(energy_owner=energy,thermal_config=config,clock_now=lambda:timestamp,guard=lambda:None)
    return options,paths,reads


def retain(root, attachment, known_at):
    raw = attachment._originals[attachment.watermark]
    pages = {pin:page for pin,page in attachment._originals.items() if pin != attachment.watermark}
    assert write_blobs(root,raw,pages)==attachment.watermark
    return dict(component_status={STATUS:dict(available=True,reason=None)},
                history=attachment.summary(),published_at=known_at.isoformat())


def test_selection_batches_and_carries_committed_references(tmp_path,monkeypatch):
    options,paths,reads=fixture(tmp_path,monkeypatch)
    cutoff=options['clock_now']()
    first=selection.select(tmp_path,None,**options)
    assert first.count==len(reads)==selection.NEW_REPORTS
    previous=retain(tmp_path,first,cutoff)
    options['clock_now']=lambda:cutoff+timedelta(seconds=1)
    second=selection.select(tmp_path,previous,**options)
    assert second.count==len(reads)==15
    assert len(set(reads))==15
    previous=retain(tmp_path,second,options['clock_now']())
    options['clock_now']=lambda:cutoff+timedelta(seconds=2)
    assert selection.select(tmp_path,previous,**options) is None
    assert len(reads)==15
    paths[0].unlink()
    with pytest.raises(FileNotFoundError):
        selection.select(tmp_path,previous,**options)


def test_changed_owner_during_read_refuses_the_offer(tmp_path,monkeypatch):
    options,paths,_=fixture(tmp_path,monkeypatch)
    original=selection.read_owner_reference

    def changed(*args,**kwargs):
        score=original(*args,**kwargs)
        paths[0].write_bytes(canonical({'origins':{}}))
        return score

    monkeypatch.setattr(selection,'read_owner_reference',changed)
    with pytest.raises(ValueError,match='index changed'):
        selection.select(tmp_path,None,**options)


def test_retained_offer_is_bound_to_predecessor_and_cutoff(tmp_path,monkeypatch):
    options,_,reads=fixture(tmp_path,monkeypatch)
    cutoff=options['clock_now']()
    latest=dict(history={'outcome_watermark':None},component_status={},published_at=NOW)
    path=tmp_path/'last-shared-outcome-offer.json'
    assert selection.retain_offer(path,store=tmp_path,previous=latest,**options)
    assert len(reads)==selection.NEW_REPORTS
    owner_options={k:options[k] for k in ('energy_owner','thermal_config')}
    assert selection.read_offer(path,store=tmp_path,previous=latest,now=NOW,**owner_options).count==len(reads)
    advanced=dict(latest,history={'outcome_watermark':'f'*64})
    assert selection.read_offer(path,store=tmp_path,previous=advanced,now=NOW,**owner_options) is None
    assert selection.read_offer(path,store=tmp_path,previous=latest,now=(cutoff-timedelta(seconds=1)).isoformat(),**owner_options) is None
    assert len(reads)==selection.NEW_REPORTS
    envelope=loads(path.read_bytes())
    envelope['reports'].clear()
    path.write_bytes(canonical(envelope))
    with pytest.raises(ValueError,match='bound original outcome offer'):
        selection.read_offer(path,store=tmp_path,previous=latest,now=NOW,**owner_options)
