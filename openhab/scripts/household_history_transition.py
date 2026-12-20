"""Read-only predecessor proof for one additional history segment."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path

from household.codec import identity
from household.state_history import _ledger_lock
from household.state_history_catalog import (
    _checkpoint_segments, _directory, _lease_ledger, CHECKPOINT_SCHEMA, open_history_catalog,
)
from household.state_history_membership_pack import HistoryMembershipPack
from household.state_history_retention import capture_history_retention, MAX_PROTECTED_LEDGERS


def predecessor(settings, state, *, guard, rollover=False):
    """Check the exact committed checkpoint and current ledgers under read leases."""
    spec = settings['history_catalog']
    count = spec['max_segments']
    limit = MAX_PROTECTED_LEDGERS if rollover else MAX_PROTECTED_LEDGERS - 1
    if type(count) is not int or not 2 <= count <= limit:
        raise ValueError('one further protected ledger required')
    root = Path(spec['path'])
    if state['component_status'].get('history_checkpoint') != dict(available=True, reason=None):
        raise ValueError('available committed history checkpoint required')
    watermark = state['history']['event_watermark']
    pack = settings.get('history_membership_archive')
    archive = None if pack is None else HistoryMembershipPack(
        pack['directory'], catalog=root, manifest_sha256=pack['sha256'])
    options = dict(max_segments=count, guard=guard)
    with open_history_catalog(root, **options) as (pin, layout), ExitStack() as leases:
        used = len(layout['retained']) + 1
        if rollover and not 2 <= used < count:
            raise ValueError('existing retained ledger and spare segment required')
        if ((not rollover and used != count)
                or layout['retained'][0]['directory'] != spec['legacy_ledger']):
            raise ValueError('full predecessor and original ledger required')
        leases.enter_context(_ledger_lock(_directory(root/'checkpoints'), exclusive=False, writable=False))
        checkpoint, segments = _checkpoint_segments(root, watermark, count, guard)
        if checkpoint['schema'] != CHECKPOINT_SCHEMA or checkpoint['catalog_sha256'] != pin:
            raise ValueError('current generation checkpoint required')
        if sum(row['history']['event_count'] for row in segments) != state['history']['event_count']:
            raise ValueError('published event count differs from checkpoint')
        for row in segments:
            _lease_ledger(leases, row['directory'], row['history'], guard)
        proof = capture_history_retention(root, watermarks={watermark}, membership_pack=archive, **options)
        if (proof['active_generation'] != pin or len(proof['generations']) != used
                or pin not in proof['checkpoint_generations']):
            raise ValueError('current fenced history ancestry required')
        guard()
        extra = dict(used_segments=used, unassigned_segments=count-used) if rollover else {}
        return dict(catalog_sha256=pin, previous_limit=count, proposed_limit=count if rollover else count+1,
                    **extra,
                    active_history=checkpoint['active_history'], retention_id=proof['proof_id'],
                    checkpoint=watermark, event_count=state['history']['event_count'],
                    membership_manifest_sha256=None if pack is None else pack['sha256'])


def inspect(config, config_sha256, *, guard, rollover=False):
    from household_native_common_capture import read_config
    from household.state_confirmation import read_confirmed_state
    from household.state_publication import read_current

    settings, raw = read_config(config, config_sha256)
    store = Path(settings['shared_state_store'])
    current = read_current(store)
    if current is None:
        raise ValueError('current household state required')
    marker, state = read_confirmed_state(store, current['state_id'], guard=guard)
    if state != current:
        raise ValueError('confirmed state differs from current publication')
    result = predecessor(settings, state, guard=guard, rollover=rollover)
    if read_config(config, config_sha256)[1] != raw or read_current(store) != current:
        raise ValueError('selection changed during predecessor inspection')
    guard()
    schema = 'earthship-history-rollover-predecessor/v1' if rollover else 'earthship-history-predecessor/v1'
    record = dict(result, schema=schema,
                  common_capture_sha256=config_sha256, state_id=current['state_id'],
                  confirmed_at=marker['confirmed_at'], generation=current['generation_sequence'],
                  activation_authorized=False, collection_authorized=False, automatic_actuation=False)
    return dict(record, proof_id=identity(record))


def _check_owners(settings, options):
    history = settings['history_catalog']
    if (type(history['max_segments']) is not int
            or set(options) != {'history_store', 'history_catalog', 'history_max_segments',
                                'baseline_advice', 'openhab_projection'}
            or options['history_store'] is not None or options['history_catalog'] != history['path']
            or type(options['history_max_segments']) is not int
            or options['history_max_segments'] != history['max_segments']
            or any(type(options[k]) is not bool for k in ('baseline_advice', 'openhab_projection'))):
        raise ValueError('matching history owners and one additional segment required')


def paired_inputs(settings, options, *, proposed_limit):
    """Construct in memory the sole proposed parameter difference for each owner."""
    _check_owners(settings, options)
    history = settings['history_catalog']
    if (type(proposed_limit) is not int or not 3 <= proposed_limit <= MAX_PROTECTED_LEDGERS
            or history['max_segments']+1 != proposed_limit):
        raise ValueError('matching history owners and one additional segment required')
    return (dict(settings, history_catalog=dict(history, max_segments=proposed_limit)),
            dict(options, history_max_segments=proposed_limit))


def installed(config, config_sha256, *, guard, rollover=False):
    from hashlib import sha256
    import household_cycle_deploy as deploy
    from household.codec import loads
    from household.native_selection_reader import NativeSelectionReader
    from household_native_common_capture import read_config
    from household_native_family import _observation_schedule_files
    from household_native_observation_training import _root

    with NativeSelectionReader() as read:
        selected = read()
        parent = Path(selected['stage']).parent
        family_path = parent/'family'/'family.json'
        schedule = parent/'observation-schedule'
        meta_path = schedule/'observation-schedule.json'
        family_raw = deploy._bytes(family_path, private=True)
        family = loads(family_raw)
        metadata = deploy._bytes(meta_path, private=True)
        meta = loads(metadata)
        if (any(family[k] != v for k, v in selected.items())
                or family['common_capture'] != dict(path=str(config), sha256=config_sha256)
                or meta['family_path'] != str(family_path.parent)
                or meta['family_sha256'] != sha256(family_raw).hexdigest()):
            raise ValueError('observation and capture selections differ')
        settings, _ = read_config(config, config_sha256)
        options = meta['options']
        original = _observation_schedule_files(family, **options)
        root = _root(selected)

        def check():
            guard()
            if (read() != selected or deploy._bytes(family_path, private=True) != family_raw
                    or deploy._bytes(meta_path, private=True) != metadata
                    or meta['file_sha256'] != {k: sha256(v).hexdigest() for k, v in original.items()}
                    or any(deploy._bytes(root/k, private=True) != v
                           or deploy._bytes(schedule/k, private=True) != v for k, v in original.items())):
                raise ValueError('installed observation or forecast selection changed')

        check()
        proof = inspect(config, config_sha256, guard=guard, rollover=rollover)
        if rollover:
            _check_owners(settings, options)
            capture, observation = settings, options
            schema = 'earthship-history-paired-rollover/v1'
        else:
            capture, observation = paired_inputs(settings, options, proposed_limit=proof['proposed_limit'])
            schema = 'earthship-history-paired-proposal/v1'
        check()
        result = dict(schema=schema, predecessor=proof,
                      deployment_sha256=selected['deployment_sha256'],
                      schedule_sha256=sha256(metadata).hexdigest(),
                      proposed_capture_id=identity(capture), proposed_options_id=identity(observation),
                      activation_authorized=False, collection_authorized=False, automatic_actuation=False)
        return dict(result, proof_id=identity(result))


if __name__ == '__main__':
    from household_cycle_pressure import PublicationHeadroom
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config')
    parser.add_argument('config_sha256')
    parser.add_argument('--installed', action='store_true')
    parser.add_argument('--rollover', action='store_true',
                        help='inspect a spare slot under the installed allowance without proposing expansion')
    args = parser.parse_args()
    run = installed if args.installed else inspect
    print(json.dumps(run(args.config, args.config_sha256, guard=PublicationHeadroom().check, rollover=args.rollover)))
