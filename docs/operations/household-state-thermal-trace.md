# Reuse the computed thermal baseline in advice

Source implementation only; current native and component releases remain selected.
The full shared-state plan and scientific/action-effect gates remain open.

The anticipatory advisory previously rolled the original thermal baseline again
after the existing forecast graph had produced its hourly projection. The
projection now has an explicit private-trace option: one model rollout returns
the unchanged original projection plus its five-minute air/latent-mass states.
Default projection APIs and original hourly output remain unchanged.

The common graph's trace mode caches the numerical projection and trace together.
It rebinds current prepared/projection lineage after cache lookup, including when
unrelated source metadata changes without changing physics. The existing pipeline
retains the private trace beside its original projections. It does not insert
that trace into the bounded public state.

The existing advice publisher passes this original trace and projection identity
to the anticipatory comparison. Before reuse, advice checks exact trace identity,
prepared/model/runtime binding, forcing timestamps, finite state pairs and original
projection identity. Changed or corrupt traces are refused; there is no silent
fallback to a competing baseline. Historical contexts without the optional trace
retain their original independent calculation/replay path. Prescribed alternative
schedules still need their own calculations and effect qualification. Native
capture and explicit independent verification are not retired by this change;
this is not a claim of complete numerical-owner consolidation.

All 211 affected graph/model/native/pipeline/advice-publication checks passed in
12.24 seconds under the original 256–768 MiB / 24-task / 90-second wrapper.
A read-only parity check of actual retained native issue 2026-11-01T01:50:15 UTC
produced 288 trace points / 19,473 bytes and exact original projection plus hourly
trajectory equality. The advisory trace reader consumed the same states without
inference. Evidence is retained in
`artifacts/shared-thermal-trace-20261101.local/NATIVE_PARITY.json`.

This is current-adapter numerical parity, not a claim to have executed an old
historical source under the new identity. Original immutable runtime dispatch and
releases remain. Deployment needs a reviewed native source closure/profile,
original-fit parity and natural forecast/advice readback. Connecting these
comparisons to same-bundle coordinated advice, scenario constraints, actual
operator state and original expiry remains further S07/S15/S16 work.
