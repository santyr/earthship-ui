# Importing human advice responses

The private server file `advice-feedback.json` contains at most 128 operator responses. Use the file as retained, before the GET handler joins observed targets. Only the private journal has the correct origin and shape. Preserve each retained document and its capture receipt. The import does not poll a route, send commands or change the live schedule.

For each event ID supply the timestamp of the first retained receipt that contains that row. Reuse that clock on every retry and after rollover. Never substitute a later read time, the recommendation time or a guessed equipment action time. An entry without a retained first receipt stays out of the import. Check the retained document against its independent canonical digest before calling the importer.

```python
from household.action_history import import_operator_journal
from household.state_history_catalog import catalog_history_writer

with catalog_history_writer(root, max_segments=max_segments, guard=guard) as writer:
    event_ids = import_operator_journal(
        journal, source_ref=retained_digest, first_captures=receipt_times,
        writer=writer, guard=guard,
    )
```

The importer validates every row before writing, then uses the existing writer in batches of up to 32. Each event has its own durable commit. A conflict or interruption can leave a committed prefix. Retry the same document with the same receipt times after resolving the cause. Changed data for an existing event ID is a conflict. Use the journal's explicit undo record to correct an entry. Retain all segments containing referenced events.

The ledger records the server entry time and the first known time separately. Read the history as known at the requested cutoff. A visible cancellation links to the original through `supersedes_event_id`. Leave the original visible in the audit history. Consumers interpreting current responses must exclude superseded entries only after the correction becomes visible. A report that someone took an action remains a self-report even if a device independently changes state.

The older abbreviated format remains readable. Do not infer links for historical cancellations or rewrite them as new reports. Reconcile any overlapping legacy imports before introducing this mapping. Keep private originals with their ledger. Readers must support the new mapping before enabling writes. A rollback after writing must preserve those originals and use a compatible reader.

## Capturing first availability

Use `household.operator_receipts` from the existing guarded observer. It requires a dedicated private directory separate from the journal owner. The operator must explicitly establish an empty starting point or supply the last independently pinned digest. Never infer an empty history from a missing file. No new scheduling or observation authority is implied by this module.

```python
from household.operator_receipts import audit, capture, replay

head = capture(owner, receipts, expected=previous_head, guard=guard)
summary = audit(receipts, expected=head, guard=guard)
# Pin the returned head in the observer's durable evidence before import.
with catalog_history_writer(root, max_segments=max_segments, guard=guard) as writer:
    ids = replay(receipts, expected=head, writer=writer, guard=guard)
```

A capture reads only the private server journal, takes the observation clock after the read, and retains original bytes when new responses appear. It refuses missing, reordered or altered entries, invalid correction links, clock regression and private file violations. A previously unseen old report first becomes available at capture. The source entry time remains intact.

The 128-entry upstream contract permits at most 128 distinct growing snapshots. Each source is limited to 256 KiB. The archive stores at most 128 base64 envelopes of at most 350,552 bytes each and a ledger lock. Unchanged polls add no receipts. The collector checks the history disk reserve before each publication. Retain the archive independently of history rollover. Do not rotate away a predecessor or silently reset a full source.

The capture lease covers the digest check and publication. If interrupted after publication and before checkpointing, compare the last independently retained digest to the chain, verify the new receipt against the owner journal and audit its proposed new head before advancing the checkpoint. Preserve mismatches for review. Replay needs the pinned capture archive only. It uses the first receipt containing each event even when import happens later. Replaying a committed prefix is safe. A missing or conflicting receipt is an evidence gap.

## Reading corrected responses

Use the server-side reader with independently retained receipt and history pins. Pass the exact references from the history writer. For a single ledger use its directory. For a segmented checkpoint pass the catalog directory, set `segmented=True` and supply the selected membership pack if one was used.

```python
from household.operator_receipts import read_responses

responses = read_responses(
    receipts, directory, expected=receipt_head, history=history_references,
    as_of=event_cutoff, known_at=knowledge_cutoff, max_segments=max_segments,
    segmented=segmented, guard=guard,
)
```

Use the original decision instant for both cutoffs when reconstructing what was known then. A later knowledge cutoff allows retrospective corrections. Each returned row has passed both cutoffs. A visible undo removes only its linked response. Dismissals remain explicit and a snooze expires exactly at its deadline without erasing the evidence. The reader preserves journal order, including ties. It makes no inference about physical outcomes or motivation. Never use the receipt head, later corrections or the journal's eventual size as predictive features.

A verified empty tuple means no surviving responses among the selected records at those cutoffs. It cannot prove collection coverage or non-action. Missing pins, partial imports, legacy overlap, altered receipts or inconsistent checkpoint membership must be handled as unavailable. The reader verifies the complete pinned receipt chain, so even damage to a later receipt can prevent an earlier reconstruction. Preserve raw history separately for audit. No writes or commands are needed.

## Cross-checking the server and history reader

Run the following from the repository root with Node 22, the Python test
environment and the Solar_PV analytics source on the import path.

    PYTHONPATH="openhab/scripts:$SOLAR_ANALYTICS_SRC" python -m pytest -q \
        scripts/test_operator_journal_bridge.py \
        openhab/scripts/test_household_operator_feedback.py \
        openhab/scripts/test_household_operator_receipts.py

The bridge sends in-memory requests to the actual advice middleware using
its example report. Two invocations share only a private temporary owner
directory. It exercises retries, conflicts, delayed capture, report expiry,
undo, and an incomplete import. All five original links must resolve after
replay even though only three responses survive the correction. There is
no network listener or live journal access.

The bridge also replays those exact captures with a catalog rollover
between the four responses and the undo. Seven event and knowledge
cutoffs must yield the same records as the single ledger. The earlier
checkpoint can answer an earlier query. Combining it with a later visible
correction must fail. Repeating the import must leave the sealed segment
unchanged and keep just the correction in the active segment.

This change adds library support. It does not enable collection. Before
importing any HOME records, qualify the selected **and rollback** readers
against the same captured chain and history. A legacy reader may count the
events without resolving their source originals. Keep the original records
and receipts across rollback. An absent journal means coverage is unknown.
