#!/usr/bin/env python3
"""Evaluate one pinned charge dataset using retained, meter-defined episode bounds."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'openhab/scripts'))
from household.charge_learning import evaluate_phase_residual, meter_episode_dataset
from household.codec import canonical, identity, loads
from household.state_storage import read_private_file


def evaluate(dataset_path, dataset_id, episode_path, episode_sha256):
    dataset = loads(read_private_file(dataset_path, 8 * 1024**2)[0])
    if dataset['dataset_id'] != dataset_id or dataset_id != identity({k: v for k, v in dataset.items() if k != 'dataset_id'}):
        raise ValueError('charge dataset identity differs')
    raw = read_private_file(episode_path, 2**20)[0]
    if sha256(raw).hexdigest() != episode_sha256:
        raise ValueError('meter episode inventory differs')
    inventory = loads(raw)
    windows = [
        dict(id=e['id'], physical_bank_epoch=inventory['bank'], bms_epoch=e['epoch'], start=e['start'], end=e['end'])
        for e in inventory['episodes']
    ]
    grouped = meter_episode_dataset(dataset, windows)
    return dict(source_dataset_id=dataset['dataset_id'], episode_file_sha256=episode_sha256,
                rows=len(grouped['rows']), outside_whole_episode=len(grouped['outside_whole_episode']),
                experiment=evaluate_phase_residual(grouped))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, required=True)
    parser.add_argument('--dataset-id', required=True)
    parser.add_argument('--episodes', type=Path, required=True)
    parser.add_argument('--episodes-sha256', required=True)
    args = parser.parse_args()
    sys.stdout.buffer.write(canonical(evaluate(args.dataset, args.dataset_id, args.episodes, args.episodes_sha256)) + b'\n')
