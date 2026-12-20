"""Durable, create-only records for one managed household writer transition."""
from datetime import datetime
import json
import os
from pathlib import Path
import secrets
import stat

LIMIT = 524288


def encode(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    if len(raw) > LIMIT:
        raise ValueError('recovery record exceeds reader bound')
    return raw


def publish(path, value):
    """Use the existing private operation directory. Never replace a committed name."""
    path = Path(path)
    raw = encode(value)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        tmp = '.pending-handoff-' + secrets.token_hex(16)
        fd = os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_EXCL | os.O_NOFOLLOW, 0o600,
                     dir_fd=directory)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(tmp, path.name, src_dir_fd=directory, dst_dir_fd=directory,
                    follow_symlinks=False)
            os.fsync(directory)
        finally:
            os.unlink(tmp, dir_fd=directory)
            os.fsync(directory)
    finally:
        os.close(directory)


def _record(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('expected regular receipt')
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('oversized recovery receipt')
    record = json.loads(raw)
    if not isinstance(record, dict) or not isinstance(record.get('at'), str):
        raise ValueError('invalid recovery receipt')
    at = datetime.fromisoformat(record['at'])
    if at.utcoffset() is None:
        raise ValueError('missing recovery time offset')
    if raw != encode(record):
        raise ValueError('noncanonical recovery record')
    return record


def completion(path, *, binding, packet, triggers, score_only):
    """Validate historical evidence. A receipt cannot establish current service state."""
    record = _record(path)
    if record is None:
        return None
    expected = dict(binding=binding, at=record['at'], automatic_actuation=False)
    if score_only:
        expected.update(side='before', score_only=True)
    else:
        side = record.get('side')
        if side not in ('before', 'after'):
            raise ValueError('unknown recovery side')
        release = packet['previous' if side == 'before' else 'candidate']
        expected.update(side=side, deployment=release['deployment_sha256'], restored=list(triggers))
    if encode(record) != encode(expected):
        raise ValueError('receipt differs from the bound recovery')
    return record


def recovery_phase(directory, *, binding, unit, packet, triggers):
    """Classify one quiescent operation after supervisor and binding verification.

    Never infer a completed operation from a filename. The caller still owns
    all selection, pause, drain, alignment and live verification decisions.
    """
    directory = Path(directory)
    hold = _record(directory / 'score-hold.json')
    intent = _record(directory / 'intent.json')
    done = completion(directory / 'finished.json', binding=binding, packet=packet,
                      triggers=triggers, score_only=intent is None)
    if hold is None:
        if intent is not None or done is not None:
            raise ValueError('missing score hold')
        return 'idle'
    issue = hold.get('protected_issue')
    if (hold.get('binding') != binding or hold.get('unit') != unit
            or not isinstance(issue, str) or datetime.fromisoformat(issue).utcoffset() is None):
        raise ValueError('unbound score hold')
    if intent is not None:
        proof = intent.get('inspection')
        if (intent.get('protected_issue') != issue or intent.get('binding') != binding
                or not isinstance(proof, dict) or proof.get('binding') != binding
                or proof.get('parent') != unit or encode(proof.get('previous')) != encode(packet['previous'])
                or proof.get('next_family') != packet['candidate_family']):
            raise ValueError('unbound recovery intent')
    if done is not None:
        return 'complete'
    return 'score' if intent is None else 'full'
