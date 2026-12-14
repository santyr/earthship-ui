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
