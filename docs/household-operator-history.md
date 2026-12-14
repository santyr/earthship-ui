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
