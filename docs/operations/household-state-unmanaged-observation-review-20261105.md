# Unmanaged observation ownership review

Partial runtime review found a second observation namespace gap in
`household_native_lifecycle._unmanaged_observations`. The gate rejected installed
files and enable links, but accepted an empty filesystem namespace without
reading manager definitions. A cached or transient loaded unit can exist in
that state. Reservation construction, external watch and recovery all use this
gate; they must refuse an unowned actor before pausing or restoring timers.

This is a reproduced source-contract failure, not evidence of an actual
unmanaged observer or equipment incident on this host. It is distinct from the
earlier retraining capture revalidation repair.

## Exact affected packages and correction

The review binds the uncorrected lifecycle file byte for byte to all three
staged roles in `shared-corrected-fallback-chain-20261105.local`: forward
`c4d0b95`, baseline fallback `2d156d5` and forward recovery `c4d0b95`.
Their lifecycle file equals the committed pre-fix source. The explicit review
decision is **SOURCE_CORRECTION_REQUIRED**. No complete runtime approval or
prior approval transfer is recorded.

The source gate now reads all four fixed effective definitions when observation
ownership is unmanaged. Every definition must be `not-found`/`inactive` with no
fragment or drop-ins. Read errors and incomplete/foreign definitions are not
treated as absence. Existing file/link checks remain first. Explicitly managed
observation flows retain their separate schedule, drain, identity and effective
readback gates. The discovery check neither adopts nor stops any actor.

## Test and live evidence

Twenty new cases initially produce **19 failures and one pass**. They cover
cached load/activity/fragment/drop-in changes for all four units, complete
absence reads, propagated manager failure, managed-path separation and an
actual watch entry in a private subprocess. The latter proves refusal before
reservation status creation or timer mutation; numerical and manager-facing
operations remain doubled.

After correction, **172 distinct cases pass**, without failures or skips:
102 unmanaged/native reservation/manager/capture cases and 70 observation
lifecycle/installer cases. Native-only manager fixtures now explicitly supply
absent definitions for their four observation units, rather than accidentally
querying the host. Observation fixtures still supply their own actual private
definitions and foreign-state overrides. No production assertion is weakened.

Tests retain 256-MiB minimum/512-MiB preferred admission, 24 tasks and 90-second
scopes. The manager group takes 58.67 seconds and the observation group 38.06
seconds. These direct pytest reports do not retain cgroup peak/event samples;
no new peak or zero-limit-event measurement is claimed.

A separate read-only host probe performs all four actual definition reads in
**0.032 seconds**. Each is absent/inactive without a fragment or drop-ins.
The native selection stays unchanged. This establishes the current absence
case only; it neither creates a reservation nor proves whole-manager latency,
installed observation migration or absence at every future instant.

## Custody and remaining review

Evidence: `artifacts/shared-unmanaged-observation-review-20261105.local/`.
`REVIEW_FINDING.private.json` retains the real source-review scope/time and exact
affected deployment/source pins. The first report assembler stopped on a local
count-variable typo; its controller/note are retained. The final assembler
rechecks and preserves the original finding rather than replacing its clock.
`QUALIFICATION.private.json` SHA-256:
`04aa56abdd4a67d82a80e797016501370271a4ef7413be336733ec049aefefad`.

Main and original implementation checkout status/index fingerprints are
preserved. Existing immutable packages, installed units, pointers, model
selection, Item/persistence state and equipment remain unchanged. The staged
packages do not acquire this new correction; their earlier test/preflight
results remain evidence of their original bytes, not approval of corrected
runtime behavior.

Finish the remaining runtime diff review before assembling the next corrected
coherent forward/fallback/recovery family. Packaging, approved descriptors,
actual owner lifecycle/effective readback, natural observation/Astro cadence and
every wider revision-4 acceptance requirement remain open.
