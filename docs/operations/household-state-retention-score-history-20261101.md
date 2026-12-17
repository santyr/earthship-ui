# Historical calibrated score custody

The active index covered only 94 sampled origins. The actual outcome store also
retained earlier score revisions. `household/state_archive_score_history.py`
now inventories those literal score/sample originals and resolves their forecast
and native-parent dependencies independently of the mutable index.

The inventory uses the existing 16,384-object and 2-GiB total bounds. It streams
compressed-file hashing, validates bounded samples, records unknown evidence
separately, and rechecks original file/directory signatures. A sample without its
complete score refuses inventory qualification. Scores without samples remain
explicit unresolved roots. Selected subset resolution checks original catalog
signatures, bounded decompression, retained outcome arithmetic, complete
score/sample equality, exact forecast identity and original parent identities.
Each revision remains its own score root; shared files are deduplicated by
literal path-and-byte identity. Unknown lifecycle never becomes a deletion date.

Component forecasts follow their own original references. Legacy forecasts use
only explicitly supplied, pinned native stages from the actual verified score
dispatch. The resolver retains exact parent bytes and the matching stage
manifest. A legacy sample does not identify its original scoring-stage path:
these references are explicitly `retained_native_copy`, with original producer
path qualification false, rather than asserted historical producer identities.
This distinction must survive later runtime-root resolution and collection gates.

## Actual qualification

The final source completed at 2026-11-01 16:49:54 UTC:

- 873 complete historical score/sample pairs from 228 distinct forecasts.
- 533 component-based samples and 340 legacy samples.
- 2,696 physical files / 576,829,833 bytes and 873 consumer grouping nodes.
- 147 unclassified evidence files; no score without a sample in this snapshot.
- Original inventory capture: 3.527 seconds, using 39 explicit retained stages.
- 55 bounded batches, maximum sixteen samples; maximum child 2.272 seconds.
- Total controller time: 176.224 seconds. Each child retained the original
  256–768 MiB, 24-task, 90-second profile; controller time is not one enlarged job.

Source SHA256:
`aea1661986951f05b1ce270c11b2ae9cc9adc546b85e7671299a6bdeefa628f8`.
Catalog ID:
`200d08251f1ef781ed9d78be7a4ee22fa2b238ed29d1180f3e8fbee412f110ad`.
Merged custody bytes SHA256:
`ea8be82e0f59f1c625cc9c2205e4c5a1c659370a8275acb298e3615c9ac9a6a2`.

Evidence is `artifacts/shared-retention-catalog-20261101.local/score-history/`:
`LATEST.json`, immutable source/capture and child proofs, merged `CUSTODY.json`,
`VERIFICATION.json`, and qualification controllers. The earlier eight-sample
source-specific pass remains separately retained (110 children, 238.877 seconds).
The final pass makes the legacy-copy provenance distinction explicit. Both scans
are read-only; neither reacquired measurements, executed inference or selected a
model. Snapshot completeness is distinct from current-directory completeness.

All 86 combined historical-score/indexed-score/runtime/lineage/catalog/retention
checks passed in 78.21 seconds under the original profile. They cover separate
historical revisions, component references without legacy search, index absence,
newer unrelated membership, missing/changed scores, samples, manifests and native
parents, unknown stages, unknown evidence and transitive graph closure. An initial
fixture used the sample's inner self-ID as its filename; it was corrected to the
existing complete-document identity. No source guard was loosened.

The latest ordinary publisher and scorer runs were also read back successfully
at 09:46:21 and 09:46:18 MST respectively. Production selections, schedules,
original clocks, equipment authority and archive bytes were unchanged.

## Remaining full-plan work

This closes sample-parent custody for this historical calibrated snapshot, not
all archive consumers. The 903 runtime-frontier claims still require their own
source/binary closure. Original numerical replay and legacy scoring-stage path
qualification are not inferred from byte-copy custody. Other score domains,
the 147 unclassified evidence files, selected-fit provenance, experiment,
explanation, rollback and feature-store dependencies remain open. Bind complete
roots and approved lifecycle policy before collection/commit/recovery acceptance.
No collection is enabled or authorized. Full consumer migration, scientific
qualification, multiday storage/thermal acceptance, retirement and the remaining
S00–S22 requirements are still open.
