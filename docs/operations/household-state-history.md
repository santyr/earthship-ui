# Shared-state observational history

The component publication worker accepts `--shared-history-store` only together
with its selected `--shared-state-store`. It indexes facts already present in
the validated current snapshot. It performs no device/provider request, fitting
or equipment dispatch, and adds no timer. The original source receipts and
forecast archives remain their existing owners' responsibility.

Available typed facts retain physical event time, source identity, units and a
binding/transform epoch. Their journal availability is the actual interpretation
and ingestion time. Importing an old receipt does not claim it was served by
the new architecture in the past. The same original receipt reuses its first
retained fact and availability; a distinct native acquisition of the same value
remains distinct. Fields without qualified physical clocks are explicitly omitted,
not assigned publication time or zero. Current unavailable-state reasons remain
in the snapshot.

History references bind the public state to a digest and count of the actual
journal. Counts describe retained records, not successful actions. The current
snapshot ingestion path creates no outcome episodes: outcome count remains zero
until a separately identified outcome ingestion is implemented. Existing action
and feedback journals remain canonical, with their request/acknowledgment/report/
physical-feedback distinctions intact. Full S03 action import and S10 episode
integration remain tracked requirements.

SQLite is a rebuildable index, never evidence of source time. Reads verify its
metadata binding and the selected immutable originals. Append, rebuild and read
are serialized with a private nonblocking ledger lock. A changed index is refused
until reopened and rebuilt from originals. A corrupt owned database is retained
in quarantine before rebuilding; an unmarked or foreign database is refused.
Interrupted object/index commits recover without rewriting event/availability
clocks. Corrections cannot silently replace another field or hardware epoch.

The default archive bound is 16 MiB and 16,384 original objects. Writes also
preserve 32 MiB of disk reserve. Capacity refusal preserves existing evidence.
History failure makes that component unavailable while valid forecast products
remain usable. A deployment requires a new immutable worker package and its
exact reviewed runtime profile; do not edit an installed package or repurpose a
measured OpenHAB Item. Record actual installation and natural operation separately
from these source contracts. The complete retention lifecycle and monitoring
remain part of S20–S22.

## Installed verification, 2026-10-31

Immutable backend source `c2be1dc6d77a26fd40ed10998baae5dbd344337e` is selected
through the existing component worker with the history opt-in. Its reviewed
profile changes only the runtime identity; model, configuration, authorization,
resource bounds and schedule remain unchanged. All previous numerical producer
registrations are retained. UI source remains `1ab31ce577ed` and was not restarted.

Natural 20:05 and 20:10 UTC issues retained two and four native energy facts,
respectively. Repeated partial/complete delivery retained each receipt once.
The three legacy temperature fields lacking physical measurement clocks were
not fabricated into clock-qualified facts; existing native temperature histories
and thermal predictions remain intact. The 20:10 issue passed exact SoC and
1e-9 kWh PV-total parity against the actual confirmed receipt. A copy of its
retained facts survived corrupt-index quarantine/rebuild with identical bytes
and clocks. The deployed HTTP reader accepted the history references.

Private evidence and the guarded writer-only rollback are under
`artifacts/shared-state-completion-20261031.local/`. Rolling back keeps the
retained facts, source package and replay registration. This is observational
history installation; complete action/outcome ingestion and S03 acceptance
remain open. No equipment command or new device permission was introduced.


## Source target builders (not installed)

`household/episodes.py` builds demand days from measured AC power originals,
thermal sensor-location endpoints and vent/shade/fan observation windows. Demand
integration is explicitly adjacent linear power integration with a caller-supplied
maximum gap. Day boundaries use America/Denver's civil calendar; UTC durations
correctly retain 23/25-hour days. Missing coverage, ambiguous simultaneous records,
estimates, negative demand or mixed epochs censor the target rather than filling
gaps with zero. Label availability is the builder's actual assessment cutoff,
not an invented earlier physical measurement clock.

Action windows require native physical feedback and mapping identity to be
uncensored. A measured temperature change after a confirmed action is still an
observational association and never a qualified causal benefit. These builders
have no acquisition/transport side effects. Their source tests do not prove that
production archives contain the required measured AC or confirmed action inputs.
The existing live estimated-load field cannot become a measured demand label.
Actual source adapters and outcome collection remain separate acceptance work.

## Inspecting the active history writer

Use the operator checkout corresponding to the selected release. In a quiet
window run the existing household audit through the admitted project launcher.
Take the catalog path and segment allowance from the verified common capture
configuration. If that configuration selects a membership pack, supply its
directory and manifest digest together. For a catalog with no pack omit both
pack arguments.

```sh
"$python" -B openhab/scripts/household_state_audit.py \
  --history-membership-catalog "$catalog" \
  --history-membership-max-segments "$max_segments" \
  --history-membership-pack "$membership_directory" \
  --history-membership-sha256 "$manifest_sha256" \
  --history-write-capacity
```

The opt-in report covers catalogs that have begun emitting checkpoints. Omit
the final flag for the existing membership-only v2 response. Use a read-only
mount for the catalog and ledger roots. An unavailable lease, an invalid
index, a changed selection or an expired inspection deadline leaves the
assessment unavailable. Preserve the previous evidence with its original
clock. Retry after the writer finishes. Never rebuild an index as part of
this check.

Read each allowance independently.

* `active` covers records, original bytes and SQLite index bytes in the
  selected ledger. The next batch must fit all three. Record space alone does
  not establish that the batch fits.
* `segments.unassigned` counts remaining allocations under the supplied
  configuration. Zero means another rollover needs a qualified catalog change.
  The current ledger can still have room.
* `checkpoint_entries` counts everything in the writer's checkpoint directory,
  including its lock file. A fresh watermark needs another directory entry.
* `membership` counts loose prefix pages and charges loose, packed and standby
  bytes. A new record can require a new version of a prefix page. Batching
  several records with the same prefix can reduce growth.
* `filesystem` reports the membership filesystem reserve. Shared publication
  archive object and byte limits are separate. Inspect them in the confirmed
  worker health report.

Compare successive observations only when their catalog, active ledger
profile, pack and collection conditions are compatible. Additional storage
does not authorize discarding older checkpoints or changing replay cutoffs.

`retained_declared_records` sums the immutable references in the selected
catalog. `total_records` adds the active ledger count using the same rule as
the writer. This inspection does not reopen every older ledger. Compare with
the confirmed generation and replay the retained watermarks separately when
checking continuity. The membership manifest digest identifies the pack used
for accounting. A null digest means no pack was supplied.

## Size a membership archive before a catalog change

Archive capacity follows the number of distinct page digests referenced by
the retained checkpoints. Count the union of those digests. Pages already
present in an earlier archive do not add a second copy to the union.
Divide the count by 512 and round up for the number of full or partial
packs. Before rotation, verify each required loose original and retain the
previous manifest. Continue charging its bytes. The active and standby
directories have their own physical footprints.

The first ledger uses legacy references. Four subsequent ledgers at 32,768
events per ledger can contribute up to 131,072 immutable prefix versions.
The reader and writer admit up to 256 pack ranges with a 128 KiB manifest.
The reader still holds at most two open packs per archive. The separate
weather custody contract stays at 64 packs. The byte allowance for membership
data on disk is 1 GiB including retained packs, loose pages and standby.
This allowance is independent of the worker's memory budget. A rollover
intent can describe two inventories, so its byte limit is 20 MiB. The bound
covers two maps of 131,072 SHA-256 keys with byte counts of up to seven
decimal digits each and additional room for the catalog identity and paths.
Checkpoint and record deadlines, privacy checks and maximum page size
are unchanged.

A successful pack write alone is insufficient. Reopen the exact manifest
and verify every payload with both the selected and the recovery reader
before considering a change. Earlier releases can be limited to 64 or 192 ranges.
If a selection uses a larger archive, preserve a compatible fallback.
Changing capacity in the source does not allocate another ledger, authorize
a different observation writer or clear any archive files. For the
paired allowance procedure see history-transition.md.
