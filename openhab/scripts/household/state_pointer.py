"""Read a single complete root, applying the contract at its original instant."""
import os
from pathlib import Path
from household_observation import _private_file
from .codec import loads
from .state_contracts import MAX_STATE_BYTES, validate_household_state


def validate_original_state(value):
    if not isinstance(value, dict) or not isinstance(value.get('published_at'), str):
        raise ValueError('original archived state required')
    return validate_household_state(value, now=value['published_at'])


def read_current(store):
    p=Path(store)/'current.json'
    try:
        before = p.lstat()
    except FileNotFoundError:
        return None
    try:
        raw = _private_file(p, MAX_STATE_BYTES)[0]
    except ValueError:
        # A rename unlinks an open reader's old inode and changes its ctime.
        # Retry once only across an actual replacement, never for in-place
        # mutation or for malformed content in a successfully read file.
        if os.path.samestat(before, p.lstat()):
            raise
        raw = _private_file(p, MAX_STATE_BYTES)[0]
    return validate_original_state(loads(raw))
