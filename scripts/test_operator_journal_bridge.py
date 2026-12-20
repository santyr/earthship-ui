"""In-process middleware to a disposable history catalog, without an HTTP listener."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import subprocess

import pytest

from household import operator_receipts as receipts
from household import state_history_catalog as catalog
from household.state_history import HistoryStore


def test_middleware_feedback_to_corrected_history(tmp_path):
    here = Path(__file__).resolve().parent
    owner, chain, root = [tmp_path / name for name in ('operator', 'chain', 'history')]
    for folder in owner, chain, root:
        folder.mkdir(mode=0o700)

    def submit(phase):
        output = subprocess.check_output(
            ['node', str(here/'operator-journal-fixture.mjs'), str(here.parent), str(owner), phase],
            timeout=10,
        )
        return datetime.fromisoformat(json.loads(output)['epoch'].replace('Z', '+00:00'))

    start = submit('initial')

    def moment(seconds):
        return (start + timedelta(seconds=seconds)).isoformat()

    def guard():
        assert tmp_path.is_dir()

    ledger = HistoryStore(tmp_path/'active')
    options = dict(max_segments=3, guard=guard)
    catalog.publish_history_catalog(root, active=ledger.directory, expected=None,
                                    previous_history=None, **options)

    def take(previous, seconds):
        return receipts.capture(owner, chain, expected=previous, guard=guard, now=lambda: moment(seconds))

    def ingest(head):
        with catalog.catalog_history_writer(root, **options) as writer:
            return receipts.replay(chain, expected=head, writer=writer, guard=guard)

    def visible(head, event, known):
        return receipts.read_responses(chain, ledger.directory, expected=head, **options,
                                       as_of=moment(event), known_at=moment(known), history=ledger.references())

    journal = owner/'advice-feedback.json'
    original = journal.read_bytes()
    first = take(None, 10)
    assert take(first, 11) == first
    ingest(first)
    early = visible(first, 10, 10)
    assert visible(first, 10, 9) == ()
    assert len(visible(first, 0, 10)) == 1
    assert [v['kind'] for v in early] == ['report_action_taken', 'snooze', 'acknowledge', 'dismiss']
    assert early[1]['snooze_active'] and not visible(first, 60, 60)[1]['snooze_active']
    assert all(v['evidence_class'] == 'operator_report' and v['physical_outcome'] == 'unknown'
               and v['available_at'] == moment(10) for v in early)
    assert journal.read_bytes() == original

    assert submit('correction') == start
    corrected = journal.read_bytes()
    head = take(first, 190)
    assert first != head and original != corrected
    with pytest.raises(ValueError, match='differs from visible receipts'):
        visible(head, 190, 190)
    ingest(head)
    before = ledger.references()
    ingest(head)
    assert ledger.references() == before and before['event_count'] == 5
    assert visible(head, 10, 10) == early
    assert visible(head, 181, 189) == visible(head, 180, 190)
    assert len(visible(head, 181, 189)) == 4
    assert visible(head, 181, 190) == visible(head, 180, 190)[1:]
    refs = ledger.action_original_references(expected_history=before, guard=guard)
    assert len(refs) == len({r['source_ref'] for r in refs}) == 5
    assert journal.read_bytes() == corrected
