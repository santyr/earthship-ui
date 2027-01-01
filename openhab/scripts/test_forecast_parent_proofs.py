"""Archive custody follows the same prepared products as the original forecast."""
from hashlib import sha256

import pytest

from household import preparation_contract
from household import state_original_parent_results as results
from household.codec import canonical, identity
from household.forecast_originals import rebind_proven_bundle_id
from household.state_archive_catalog import capture, revalidate
from household.state_archive_lifecycle import SCHEMA_V2, SCHEMA_V3, assess_lifecycle, snapshot_policy
from household.state_archive_snapshot import capture_snapshot
from household.state_blob_lifecycle import BLOB_SCHEMA
from household.state_original_parent_custody import OriginalParentCustody
from household.state_publication import read_current
from test_independent_extended_pv import case, future, retained_weather, selected, serving

__all__ = ['case', 'future', 'retained_weather', 'selected', 'serving']


def policy(schema, version, now):
    rule = dict(bucket='weather-blobs', schema=BLOB_SCHEMA, payload_schema=version,
                minimum_retention_seconds=3600)
    obj = dict(schema=schema, created_at=now, rules=[rule])
    return dict(obj, policy_id=identity(obj))


def test_sunlight_generation_clock_requires_explicit_derived_custody():
    now = '2026-10-31T13:15:00+00:00'
    proposal = policy(SCHEMA_V3, preparation_contract.SUNLIGHT, now)
    assert snapshot_policy(proposal, now=now) == proposal
    for unsupported in (policy(SCHEMA_V2, preparation_contract.SUNLIGHT, now),
                        policy(SCHEMA_V3, preparation_contract.PREFIX + 'v99', now)):
        with pytest.raises(ValueError):
            snapshot_policy(unsupported, now=now)


@pytest.mark.parametrize('case', ['multiday', 'sunlight', 'missing_sunlight'], indirect=True)
def test_archive_holds_the_issued_bundle_and_preparation_clock(case, tmp_path):
    root = case['c'].store
    state = read_current(root)
    issued = state['forecast']
    before = (root / 'current.json').read_bytes()
    value = case['value']
    inputs = case['frozen'].to_dict()
    solar = case['mode'] != 'multiday'
    assert value['schema'] == (preparation_contract.SUNLIGHT if solar else preparation_contract.FORCING)
    assert ('site_sunlight' in issued['component_status']) == solar
    if solar:
        assert issued['component_status']['site_sunlight']['available'] == (case['mode'] == 'sunlight')
    assert rebind_proven_bundle_id(value, inputs) == issued['bundle_id']

    destination = tmp_path / 'snapshot'
    snapshot = capture_snapshot(root, destination=destination, maximum_store_bytes=64 * 1024**2,
                                paged_metadata=True)
    assert not snapshot['source_archive_modified'] and not snapshot['collection_authorized']
    manifest = destination / 'SNAPSHOT.json'
    inventory = capture(destination / 'archive')
    context = OriginalParentCustody(inventory, snapshot_path=manifest,
                                    snapshot_sha256=sha256(manifest.read_bytes()).hexdigest())
    path = 'weather-blobs/' + issued['selection_id'] + '.json'
    proof = context.validate_preparation(context.rows[path]['id'])
    assert proof['bundle_id'] == issued['bundle_id'] and proof['preparation_id'] == value['preparation_id']
    assert proof['payload_schema'] == value['schema'] and proof['prepared_at'] == value['prepared_at']
    assert proof['original_input_captured_at'] == inputs['captured_at']
    assert path in proof['original_read_paths']
    assert not any(proof[key] for key in ('numerical_inference_executed', 'lifecycle_assigned',
        'production_modified', 'collection_authorized', 'automatic_actuation'))
    now = snapshot['completed_at']
    _check_worker_result(tmp_path, context, inventory, path, proof, now)
    with pytest.raises(ValueError, match='custody'):
        assess_lifecycle(inventory, policy=policy(SCHEMA_V3, value['schema'], now), now=now)

    # Rehashing the envelope cannot legitimize a version/shape mismatch.
    changed = dict(value)
    if solar:
        del changed['sunlight']
    else:
        changed['sunlight'] = None
    del changed['preparation_id']
    changed['preparation_id'] = identity(changed)
    with pytest.raises(ValueError, match='fields'):
        rebind_proven_bundle_id(changed, inputs)
    with pytest.raises(ValueError, match='identified forecast'):
        rebind_proven_bundle_id(value, dict(inputs, inputs_id='0' * 64))
    if case['mode'] == 'sunlight':
        changed = {k: v for k, v in value.items() if k != 'preparation_id'}
        changed['sunlight'] = None
        changed['preparation_id'] = identity(changed)
        assert rebind_proven_bundle_id(changed, inputs) != issued['bundle_id']
    assert canonical(read_current(root)) == before == (root / 'current.json').read_bytes()
    revalidate(inventory)


def _check_worker_result(directory, context, inventory, path, proof, now):
    """Feed a real proof and a synthetic batch envelope through the final archive reader."""
    files = {'openhab/scripts/' + name: row['bytes_sha256']
             for name, row in context.validation_sources.items()}
    manifest = dict(sources=files, source_count=len(files), source_revision='1' * 40)
    worker = directory / 'test-worker.json'
    worker.write_bytes(canonical(manifest))
    worker.chmod(0o600)
    pin = sha256(worker.read_bytes()).hexdigest()
    target = dict(object_id=proof['object_id'], path=path, bytes_sha256=proof['original_bytes_sha256'],
                  payload_schema=proof['payload_schema'])
    index = dict(schema=results.INDEX, binding=context.binding, inventory_id=identity(target),
                 source_manifest_sha256=pin, targets=[target], production_modified=False,
                 collection_authorized=False)
    index['index_id'] = identity(index)

    def assemble(row):
        # These counters describe only the fixture's accepted batch shape.
        resources = {'memory.peak': '1024', 'memory.max': '2048', 'pids.events': 'max 0',
                     'memory.events': 'low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0'}
        batch = dict(schema=results.BATCH, at=now, status='success', index_id=index['index_id'],
                     start=0, stop=1, proofs=[row], initialization_seconds=0, record_seconds=[0],
                     elapsed_seconds=0, script_sha256=pin, source_revision=manifest['source_revision'],
                     source_count=len(files), all_source_hashes_rechecked=True, rusage_maxrss_kib=1,
                     production_modified=False, collection_authorized=False, resources=resources)
        batch['batch_id'] = identity(batch)
        return results.assemble_parent_custody(
            inventory, index=index, batches=[batch], worker_manifest_path=worker,
            worker_manifest_sha256=pin, now=now)

    checked = assemble(proof)
    assert checked['complete_preparation_coverage_qualified'] and checked['original_bytes_rechecked']
    assert checked['preparation_proof_ids'] == [proof['proof_id']]
    preparation, = checked['preparations']
    assert preparation == {key: proof[key] for key in (
        'object_id', 'preparation_id', 'prepared_at', 'payload_bytes_sha256', 'bundle_id',
        'original_input_captured_at')}
    assert not any(checked[key] for key in ('operational_policy_selected', 'collection_authorized',
                                          'automatic_actuation', 'lifecycle_assigned', 'production_modified'))
    # A self-consistent batch can still refer to a different issue.
    altered = dict(proof, bundle_id='0' * 64)
    del altered['proof_id']
    altered['proof_id'] = identity(altered)
    with pytest.raises(ValueError, match='bundle and parent'):
        assemble(altered)
