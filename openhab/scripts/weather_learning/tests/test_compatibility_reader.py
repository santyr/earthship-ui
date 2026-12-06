from hashlib import sha256
import io
import tarfile

import pytest

from weather_learning.compatibility_reader import prepared_reader_offer, unpack_reader
from weather_learning.production_worker import run_worker


ENTRY = 'openhab/scripts/household_state_audit.py'
ANALYTICS = 'analytics/src/earthship_energy/power_evidence.py'
READER = b"""from hashlib import sha256
import json, pathlib, sys
output = pathlib.Path(sys.argv[sys.argv.index('--forecast-compatibility-output') + 1])
raw = b'example offer'
output.write_bytes(raw)
output.chmod(0o600)
print(json.dumps({'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}))
"""


def source_archive(*members):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode='w') as archive:
        for name, content in members:
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return raw.getvalue()


def test_pinned_reader_child_keeps_offer_private_and_cleans_up(tmp_path):
    archive = tmp_path/'reader.tar'
    raw = source_archive((ENTRY, READER), (ANALYTICS, b'# retained dependency'))
    archive.write_bytes(raw)
    archive.chmod(0o600)
    with prepared_reader_offer(archive, archive_pin=sha256(raw).hexdigest(),
            store='/store',journal='/journal',intent_sha256='a'*64,guard=lambda:None) as (offer,pin):
        assert offer.read_bytes() == b'example offer'
        assert sha256(offer.read_bytes()).hexdigest() == pin
        assert offer.stat().st_mode & 0o777 == 0o600
    assert not offer.exists()


def test_mismatched_reader_digest_refuses_before_unpack(tmp_path):
    archive = tmp_path/'reader.tar'
    archive.write_bytes(b'invalid source')
    archive.chmod(0o600)
    with pytest.raises(ValueError, match='package identity differs'):
        with prepared_reader_offer(archive,archive_pin='a'*64,store='/store',journal='/journal',
                                   intent_sha256='b'*64,guard=lambda:None):
            pytest.fail('unverified reader ran')


@pytest.mark.parametrize('name', ['outside.py', 'openhab/scripts/../../outside.py', ENTRY])
def test_archive_rejects_namespace_escape_and_duplicate(tmp_path, name):
    raw = source_archive((ENTRY, READER), (ANALYTICS, b''), (name, b'other'))
    with pytest.raises(ValueError, match='bounded shared reader source'):
        unpack_reader(raw, tmp_path)


def test_worker_refuses_reader_without_original_archive_selection():
    with pytest.raises(ValueError, match='pinned reader/archive selection'):
        run_worker('/no-config',publish=True,shared_compatibility_reader_archive='/reader',
                   shared_compatibility_reader_sha256='a'*64)
