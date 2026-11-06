"""Hash/identity cases emulate the flag; real cache/resource proof is separate."""
import errno
import os
from hashlib import sha256

import pytest
from household import state_original_hash as reader
from household.state_archive_catalog import signature


def private(tmp_path, data=b'original bytes'):
    path = tmp_path / 'original'
    path.write_bytes(data)
    path.chmod(0o600)
    return path


def emulate(monkeypatch, *, partial=None):
    calls = []
    def preadv(fd, buffers, offset, flags):
        assert len(buffers) == 1 and flags == reader.RWF_DONTCACHE
        length = len(buffers[0])
        calls.append((offset, length, flags))
        raw = os.pread(fd, min(length, partial) if partial else length, offset)
        buffers[0][:len(raw)] = raw
        return len(raw)
    monkeypatch.setattr(os, 'preadv', preadv)
    monkeypatch.setattr(os, 'posix_fadvise', lambda *args: pytest.fail('original cache eviction'))
    return calls


@pytest.mark.parametrize('length', [0, 1, 65535, 65536, 65537, 2 * 1024**2 + 7])
def test_exact_streamed_bytes_and_signature_with_bounded_reads(tmp_path, monkeypatch, length):
    data = (b'0123456789abcdef' * ((length + 15) // 16))[:length]
    path = private(tmp_path, data); before = signature(path); calls = emulate(monkeypatch)
    assert reader.original_sha256(path, expected_signature=before) == sha256(data).hexdigest()
    assert signature(path) == before and path.read_bytes() == data
    assert all(0 < length <= reader.CHUNK_BYTES for _, length, _ in calls)
    assert calls[-1][:2] == (len(data), 1)


def test_partial_successful_reads_are_completed(tmp_path, monkeypatch):
    path = private(tmp_path, b'x' * 100)
    calls = emulate(monkeypatch, partial=7)
    assert reader.original_sha256(path, expected_signature=signature(path)) == sha256(b'x' * 100).hexdigest()
    assert len(calls) > 2


def test_unsupported_flag_refuses_without_buffered_fallback_and_closes_fd(tmp_path, monkeypatch):
    path = private(tmp_path); seen = []
    def unsupported(fd, *args):
        seen.append(fd)
        raise OSError(errno.EOPNOTSUPP, 'unsupported flag')
    monkeypatch.setattr(os, 'preadv', unsupported)
    monkeypatch.setattr(os, 'read', lambda *args: pytest.fail('buffered fallback'))
    with pytest.raises(OSError) as raised:
        reader.original_sha256(path, expected_signature=signature(path))
    assert raised.value.errno == errno.EOPNOTSUPP
    with pytest.raises(OSError) as closed:
        os.fstat(seen[0])
    assert closed.value.errno == errno.EBADF


def test_premature_eof_is_not_a_complete_hash(tmp_path, monkeypatch):
    path = private(tmp_path)
    monkeypatch.setattr(os, 'preadv', lambda *args: 0)
    with pytest.raises(ValueError, match='complete original byte stream'):
        reader.original_sha256(path, expected_signature=signature(path))


@pytest.mark.parametrize('damage', ['grow', 'rewrite', 'replace'])
def test_mid_read_original_change_refused(tmp_path, monkeypatch, damage):
    path = private(tmp_path); before = signature(path); once = []
    emulate(monkeypatch); base = os.preadv
    def changed(fd, buffers, offset, flags):
        result = base(fd, buffers, offset, flags)
        if not once:
            once.append(True)
            if damage == 'grow':
                with path.open('ab') as out: out.write(b'x')
            elif damage == 'rewrite':
                path.write_bytes(b'original bytes')
            else:
                target = tmp_path / 'replacement'; target.write_bytes(b'original bytes'); target.chmod(0o600)
                target.replace(path)
        return result
    monkeypatch.setattr(os, 'preadv', changed)
    with pytest.raises(ValueError, match='original (grew|changed)'):
        reader.original_sha256(path, expected_signature=before)


@pytest.mark.parametrize('damage', ['mode', 'hardlink', 'symlink', 'size', 'signature', 'boolean-signature'])
def test_private_identity_and_size_requirements_retained(tmp_path, monkeypatch, damage):
    path = private(tmp_path); expected = signature(path); maximum = reader.MAX_FILE
    if damage == 'mode': path.chmod(0o644); expected = signature(path)
    elif damage == 'hardlink': os.link(path, tmp_path / 'alias'); expected = signature(path)
    elif damage == 'symlink':
        alias = tmp_path / 'alias'; alias.symlink_to(path); path = alias; expected = signature(path)
    elif damage == 'size': maximum = 1
    elif damage == 'signature': expected[-1] -= 1
    else: expected[4] = True
    monkeypatch.setattr(os, 'preadv', lambda *args: pytest.fail('invalid original read'))
    with pytest.raises(ValueError):
        reader.original_sha256(path, expected_signature=expected, maximum=maximum)


def test_deadline_failure_does_not_write_original(tmp_path, monkeypatch):
    path = private(tmp_path); before = signature(path); emulate(monkeypatch); calls = []
    def guard():
        calls.append(True)
        if len(calls) == 2: raise TimeoutError('audit deadline')
    with pytest.raises(TimeoutError):
        reader.original_sha256(path, expected_signature=before, guard=guard)
    assert signature(path) == before
