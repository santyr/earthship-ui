"""Consume one prepared spare via the existing catalog owner, without ledger repair."""
import os

from household import state_history_catalog as catalog
from household.codec import canonical, identity
from household.state_history import HistoryStore, _sync_directory
from household.state_storage import require_private_directory


def require(condition, message):
    if not condition:
        raise ValueError(message)


def due(active):
    # A little over one day of the current nine-fact, five-minute cadence.
    # A byte limit can precede the count limit for larger observations.
    return (active['remaining_records'] <= 3072
            or active['remaining_original_bytes'] <= 4 * 1024**2
            or active['remaining_index_bytes'] <= 4 * 1024**2)


def _record(path, value):
    with path.open('xb') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())
    _sync_directory(path.parent)


def maintain(*, root, successor, journal, expected, budget, verify, guard, apply=False):
    """Caller supplies fresh capacity and a function to recheck both installed owners.

    The journal is single-use even after a crash or an external reversal. Never
    create a successor, change a profile, checkpoint or issue data in this job.
    """
    guard()
    require_private_directory(journal)
    require(next(journal.iterdir(), None) is None, 'used rollover journal requires inspection')
    require(type(apply) is bool and budget['schema'] == 'earthship-household-history-write-capacity/v1'
            and budget['automatic_actuation'] is False and budget['catalog_sha256'] == expected,
            'bound history capacity required')
    a = budget['active']
    segments = budget['segments']
    limit = segments['maximum']
    opts = dict(max_segments=limit, guard=guard)
    with catalog.open_history_catalog(root, **opts) as (head, layout):
        used = len(layout['retained']) + 1
        require(head == expected and 2 <= used < limit and used == segments['used']
                and segments['unassigned'] == limit-used, 'different catalog or no spare')
    require(budget['checkpoint_entries']['remaining'] >= 512
            and budget['membership']['remaining_pages'] >= 4096
            and budget['membership']['remaining_bytes'] >= 32 * 1024**2
            and budget['filesystem']['free_bytes'] >= budget['filesystem']['reserve_bytes'] + 128 * 1024**2,
            'independent checkpoint, membership or filesystem headroom required')
    require_private_directory(successor)
    spare = HistoryStore(successor, read_only=True)
    empty = spare.capacity_status(guard=guard)
    require(empty['history']['event_count'] == empty['originals']['count'] == 0
            and not spare.action_sources.exists() and empty['profile_sha256'] is not None
            and empty['profile_sha256'] == a['profile_sha256'] and root.stat().st_dev == successor.stat().st_dev,
            'empty prepared ledger with matching capacity required')
    if not due(a):
        return dict(status='headroom', remaining=a['remaining_records'])

    proof = verify()
    require(proof['catalog_sha256'] == expected and proof['previous_limit'] == proof['proposed_limit'] == limit
            and proof['used_segments'] == used and proof['unassigned_segments'] == limit-used
            and proof['active_history'] == a['history'] and proof['event_count'] == budget['total_records']
            and proof['membership_manifest_sha256'] == budget['membership_manifest_sha256'],
            'stale or incompatible rollover predecessor')
    old = catalog.read_history_checkpoint(root, proof['checkpoint'], **opts)
    require(old == [*layout['retained'], dict(directory=layout['active'], history=a['history'])],
            'checkpoint differs from selected segments')
    current = HistoryStore(layout['active'], read_only=True).capacity_status(guard=guard)
    require(all(current[k] == a[k] for k in ('history', 'index', 'originals', 'profile_sha256')),
            'active history capacity changed')
    selection = dict(schema=catalog.SCHEMA, active=str(successor), previous=expected, retained=old)
    target = identity(selection)
    require(not (root/'generations'/(target+'.json')).exists(), 'successor generation already exists')
    require(verify() == proof, 'installed predecessor changed before rollover')
    guard()
    if not apply:
        return dict(status='ready', target=target)
    _record(journal/'intent.json', dict(previous=expected, target=target, predecessor=proof))
    # This performs the final head and ledger comparisons under exclusive
    # catalog ownership. Use only the active references, never aggregate counts.
    selected = catalog.publish_history_catalog(root, active=successor, expected=expected,
                                               previous_history=proof['active_history'], **opts)
    with catalog.open_history_catalog(root, **opts) as (pin, value):
        require(selected == pin == target and value == selection, 'rollover selection differs')
        require(catalog.read_history_checkpoint(root, proof['checkpoint'], **opts) == old,
                'prior checkpoint no longer resolves')
    guard()
    result = dict(status='selected', target=target, previous=expected,
                  previous_checkpoint=proof['checkpoint'], automatic_actuation=False)
    _record(journal/'verified.json', result)
    return result


def installed_check(binding, *, guard, quiet, apply=False):
    """Run with the installed runtime. Never switch across a source or archive change."""
    from datetime import datetime, timezone, timedelta
    from hashlib import sha256
    from pathlib import Path
    import subprocess

    from household.codec import loads
    from household.native_selection_reader import NativeSelectionReader
    from household.state_history_membership_pack import HistoryMembershipPack
    from household.state_storage import read_private_file
    from household.state_fields import clock
    from household.state_publication import read_current
    from household_cycle_deploy import verify_staged_writer_source
    from household_history_transition import installed
    from household_native_common_capture import read_config
    from household_native_source_upgrade import verify_common_writer_revision
    from household_state_audit import history_write_capacity

    config, pin = binding['config'], binding['config_sha256']
    settings, _ = read_config(config, pin)
    spec = settings['history_catalog']
    root = Path(spec['path'])
    journal = Path(binding['journal'])
    successor = Path(binding['successor'])
    require_private_directory(journal)
    require(root == Path(binding['catalog']) and spec['max_segments'] == binding['maximum'],
            'changed history settings')
    opts = dict(max_segments=spec['max_segments'], guard=guard)
    if (journal/'verified.json').exists():
        record = loads(read_private_file(journal/'verified.json', 4096)[0])
        intent = loads(read_private_file(journal/'intent.json', 16384)[0])
        with catalog.open_history_catalog(root, **opts) as (head, layout):
            require(head == record['target'] == intent['target'] and record['status'] == 'selected'
                    and record['previous'] == intent['previous'] == binding['expected'] == layout['previous']
                    and layout['active'] == str(successor), 'completed rollover selection changed')
        return dict(status='already selected')
    require(next(journal.iterdir(), None) is None, 'interrupted rollover requires inspection')
    pack = settings['history_membership_archive']
    archive = HistoryMembershipPack(pack['directory'], catalog=root, manifest_sha256=pack['sha256'])

    def verify():
        require(quiet(), 'production window occupied')
        with NativeSelectionReader() as read:
            selected = read()
            stage = Path(selected['stage'])
            raw = read_private_file(stage/'deployment.json', 8*1024**2)[0]
            require(sha256(raw).hexdigest() == selected['deployment_sha256'], 'deployment changed')
            deployment = loads(raw)
            manifest = deployment['source_manifest']
            revision = deployment['code_revision']
            require(revision == binding['revision'] and identity(manifest) == binding['manifest'],
                    'serving sources changed')
            verify_staged_writer_source(stage, code_revision=revision, source_manifest=manifest)
            command = subprocess.check_output(
                ['systemctl', '--user', 'show', 'household-calibrated-energy.service',
                 '--property=ExecStart', '--value'], text=True, timeout=5).strip()
            verify_common_writer_revision(common_capture=settings, code_revision=revision,
                                          writer_state=dict(ExecStart=command), stage=stage,
                                          equivalent_writer_sources=manifest)
            result = installed(config, pin, guard=guard, rollover=True)
            require(read() == selected and result['deployment_sha256'] == selected['deployment_sha256']
                    and quiet(), 'owner or window changed')
            state = read_current(settings['shared_state_store'])
            now = datetime.now(timezone.utc)
            require(state['producer_revision'] == revision
                    and state['state_id'] == result['predecessor']['state_id']
                    and clock(state['published_at']) <= now
                    and clock(state['forecast']['valid_until']) > now + timedelta(minutes=5),
                    'fresh confirmed publication with maintenance margin required')
            return dict(result['predecessor'], paired_proof_id=result['proof_id'])

    require(quiet(), 'production window occupied')
    budget = history_write_capacity(root, membership_pack=archive, **opts)
    require(budget['active']['profile_sha256'] == binding['profile'], 'ledger profile changed')
    # Exercise the entire owner check even on a read-only qualification run.
    if not apply:
        verify()
    return maintain(root=root, successor=successor, journal=journal, expected=binding['expected'],
                    budget=budget, verify=verify, guard=guard, apply=apply)
