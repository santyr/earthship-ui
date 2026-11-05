# Observation files in native handoff and rollback

The optional observation schedule now has an explicit v5 native handoff
contract. The existing handoff preparer/verifier binds its selected and previous
schedule manifests to their exact native families, then records the original
and desired bytes for all four fixed observation unit targets. It supports
adding, replacing and explicitly removing owned scheduling definitions. Existing
model, score-history, source, shared-storage and family checks remain mandatory.

Ordinary handoffs refuse an existing observation unit or enable link unless an
explicit paired transition is supplied. Empty/unknown definitions and broken
links cannot silently disappear from ownership accounting. The original v1–v4
routes otherwise retain their existing behavior when observation scheduling is
absent. Unchanged immutable packages remain separate from this source change.

Before and throughout file installation, all four observation actors must be
inactive, services must have zero PIDs, loaded definitions must have the exact
owned fragment without extra drop-ins, and enable-link identities must remain
unchanged. Real systemd timer/path objects omit MainPID; the guard handles that
API shape separately from service PID checks. Unknown/load-error states refuse.

The existing installer and undo log cover the extra files in the same guarded
transaction as the native definitions. Any failure restores transaction-owned
native and observation bytes. Concurrent operator edits are preserved and their
roles identified for reconciliation. File operations do not create/remove enable
links, reload the manager or start actors. Replacing individual files does not
claim atomic visibility of the whole set to a running manager.

## Activation boundary

The current live reload/activation route explicitly refuses v5 before mutation:
`observation schedule activation requires external lifecycle coordination`.
The external reservation/recovery owner still manages only the existing native
timers. It must be extended to coordinate observation triggers, drain or refuse
busy workers, verify coherent selected definitions and restore the exact owned
trigger state before v5 can be activated. File installation helpers are internal,
have no live CLI, and remain behind the existing caller readiness/lock/epoch gates.

This is qualified source for file reconciliation and rollback, not complete
operational rollback or permission to install the unapproved candidate. Weather
runtime review, approved combined descriptors, a fresh closed package,
storage-compatible backward/forward operation, parent/child resources, installed
cadence and original expiry/latency observations remain open.

## Final evidence

142 distinct cases pass against the same final source bytes: 46 observation
schedule/transaction checks, 41 receipt-family/upgrade/preparation checks and
55 storage/handoff/activation/window checks. No cases are skipped. Tests cover
initial installation, replacement/removal, failure during writes, final refusal
after all removals, full byte restoration, concurrent edit preservation,
enablement/actor drift, malformed/resealed records, unpaired families, and
refusal of activation before lifecycle support exists.

Schedule-renderer verification is deliberately stubbed in the focused handoff
fixtures; they exercise the actual native handoff and filesystem transaction.
The separate renderer suite runs as well. These are source/disposable-fixture
checks, not closed-stage or production activation results.

The final admitted groups retain 256-MiB minimum/512-MiB preferred, 24 tasks,
90 seconds and the original host/pool/swap guards. Group durations are
34.96/50.11/19.36 seconds. Maximum memory peak is 164,208,640 bytes; each group
has zero memory/task limit events and a four-task peak. An earlier 138-case
qualification remains retained separately. A subsequent fixture failed because
it compared read access time on a symlink. The final fixture checks identity,
ownership, size and modification/change times; no production guard was relaxed.

A separate read-only execution of the actual source guard against the real
manager confirms all four observation units are absent/inactive and both enable
links absent. Exact properties are unchanged across the probe. No manager or
filesystem mutation, service start/stop or observation acquisition occurred.
Dirty main and original implementation checkout/index hashes remain unchanged.

Final evidence is under
`artifacts/shared-observation-handoff-20261105.local/verified-source/`:
`FINAL_OBSERVATION`, `FINAL_LEGACY` and `FINAL_STORAGE` XML/JSON/log files,
`ACTUAL_MANAGER_SHAPE.json` and `QUALIFICATION.private.json`.
The qualification SHA-256 is
`c9df86e3c4c46eb5cbe1db4844c0149c4cc0b05b1e188312c7ac3ae7a0c82e0e`.
All earlier attempts and source-bound reports are retained. The previously staged
`454521b` package is unchanged and does not contain this v5 handoff implementation.
The full revision-4 goal remains active and unproven.
