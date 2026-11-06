# Original preparation parent validator, November 6

Commits `8dcac6f` and `bc650ca` implement the reusable validator discovered by
the earlier [parent-custody pilot](household-state-derived-parent-custody-20261106.md).
`household.state_original_parent_custody.OriginalParentCustody` binds a pinned
snapshot manifest to the complete dated catalog, its original namespace and its
private copies. Capture and current validator source closures are checked at
their literal paths. Ordinary scan-index validation still requires its own
parser namespace; the explicit descriptor path permits verification of the
older frozen capture without changing that index or executing its code.

For each preparation, traverse its complete declared parent graph. Check actual
original signatures and hashes and independent copy signatures/hashes before
and after domain validation. Scoped reads refuse undeclared or changed parents
and preserve original receipt signatures. Final checks without callbacks catch
changes to earlier parents, source files or the snapshot manifest. Unrelated
new original files are allowed; copied-catalog changes invalidate the proof.

The retained reader derives the value, original inputs and bundle in one full
validation pass. Existing public-root reads preserve their expected-bundle and
weather-original checks. The existing bounded decoding lease reuses pure
decoded data while every access still reopens, hashes and checks actual bytes.
The preparation's original clocks and any fully verified thermal-result handoff
are reported separately. No inference, model selection, publication, lifetime
assignment, operational policy or collection follows.

## Source and fixture qualification

The immutable preceding source reproduces the missing-interface failure. A
focused case then reproduces an unscoped preparation-file read, which is fixed.
A later case reproduces two full preparation validations; the final reader
performs one. All three reds remain distinct in private evidence.

The affected source scope passes 94 cases across custody, archive scanning,
snapshot copying, forecast originals and thermal handoffs. The corresponding
frozen 625-source scope also passes all 94 cases. Nine additional source/cold
lease cases verify byte reopening, changed-input refusal, cache byte bounds and
exception cleanup. Fixtures include a real thermal kernel run before custody
validation; the custody read causes no additional kernel execution. These are
synthetic fixtures, not physical model or deployment qualification.

Final frozen source is `bc650ca5c06e4dd48743a151388b7d2d3ee3f234` in
`artifacts/shared-derived-parent-validator-20261106.local/attempt2/closed/sources`.
Preserve that namespace and the earlier 625-source prototype unchanged.
The final cold scopes take 109.51 seconds and 10.92 seconds, peaking at
201,027,584 and 163,999,744 bytes with zero memory/task limit events.

## Actual original namespace qualification

The prototype validates the same dated preparation and v2 thermal handoff in
43.35 seconds. The final single-pass pilot takes 27.66 seconds, peaks at
283,303,936 bytes, and reproduces every semantic proof field. Only the binding
and proof identities change with validator provenance. All 36 declared parents
are read through the scoped original reader. Original capture, preparation and
thermal completion clocks remain unchanged. All recorded limit events are zero.

The bundle reconstructed with the preparation's original byte identity is
`e30eb5d21baa00547e4d2647ecd57f7f6e97d73abceb70f49bbc7471791f0d80`.
The earlier discovery pilot reported an intermediate bundle from
`validate_original`; it did not perform this complete retained-reader flow.
Neither pilot proves a current public-root selection or changes serving state.

The complete type inventory supplies an identified 411-preparation index:
`549e380fbb6ede900361f6d3b72476ccf678ddcb6dbd86f0e8d1331e142ff81f`.
Its first four-record batch passes in 64.42 seconds, peaking at 296,136,704
bytes with zero limit events. Record validations take 9.87–13.19 seconds.
`PILOT_QUALIFICATION.private.json` seals the source/cold scopes, actual pilot,
first batch, index and preservation of the original checkout/index pairs,
frozen scanner and deployed source checkout.

Private evidence is retained in
`artifacts/shared-derived-parent-validator-20261106.local/`. Source tests and
the first prototype remain at the root; the final frozen source, cold results,
actual pilot, preparation index and batch records are under `attempt2/`.

## Complete coverage remains running

The remaining records are running in four-record batches, with at most two
independently admitted jobs, 768–1,024-MiB memory budgets, 24 tasks, a 150-second
internal deadline and 180-second scope limit. Admission/pressure guards and the
existing pool/host reserve remain unchanged. Logical or resource failures stop
new batch work. No executed work is automatically retried. At this documentation
checkpoint, twenty preparations pass with zero limit events; complete coverage
of all 411 preparations and all 375 thermal-result originals is still unproven.

Batch assembly, full coverage, durable proof replay, integration with explicit
lifetime policies, portable custody after original namespace loss, complete
consumer/ownership coverage and collection/recovery remain open. The collector
is disabled. No service, Item, database, model or equipment authority changes.
