# HOME source retention and UI rollback, December 12, 2026

## Release scope

The flat source store had refused an append when the original inventory
and reservations reached 10,001 entries. The December 11 bridge raised
that guard to 16,384 and publication resumed. The durable change keeps
the active scan bounded by draining up to four verified originals per
append toward 512 previous originals plus the incoming one. The current
target and the proposed write are protected. Unrecognized entries remain
charged. A failed publication may leave verified historical moves in
place. Retrying preserves the previous current pointer until commit.

Serving revision `7c08f61d93fb` and controller `d5051c9` are on
`review/source-rollover-20261212` and
`review/source-rollover-controller-20261212`. Common forecast capture
requests 640 MiB minimum and 768 MiB preferred following a worker-limit
refusal at 512 MiB. Score, geometry, host pressure and freshness checks
remain unchanged. The deployed model retained the December 12 07:00 UTC
training cutoff. This release grants no equipment authority.

## Verification

The four pytest modules for source handoff, native family, native
handoff and native common capture passed 119 tests. A disposable
9,998-file rehearsal with nine genuine packets and placeholder
occupancy verified four moves and the new pointer in 0.757 seconds.
The cold runtime, both controller families, 28 scorer routes, four
writer operands, three selector reversals and ten live configuration
preimages passed qualification. The initial managed probe deferred for
RAM commitments and passed after competing jobs finished.

The managed switch selected `e36255dc3fd0` at 15:28:37 UTC and
restored all eight triggers. The first natural issue at 15:30:15
matched the retained state and emission marker, OpenHAB, all five
forecast views and household advice. Its expiry was 15:45:15.
The first four historical moves preserved encoded bytes and inodes.
All 24 sampled originals remained readable. The first capture measured
205.4 MiB peak, so the higher limit still needs a high-demand sample.

## Recovery

Keep the hot directory and sibling archive on the same filesystem.
Retain both in backups. For an exact old packet use
`household.source_handoff.historical_original(store, identifier, encoding)`
with the original encoding. This resolves the active file or its
three-hex-digit archive shard and verifies canonical identity. The
archive preserves full history. At 63,989 bytes per five-minute packet
it grows by roughly 6.3 GiB per year. Monitor disk space, inode capacity,
unknown entries and backlog. At the initial 10,225 originals, net
reduction of three per interval would take about 11.3 days to converge.
This is an estimate. No deletion or long-term convergence is claimed.

For a rollback, recheck the selected model and original release hashes.
Use a fresh managed pairing of the prior native family `6e3eb208f812`
with serving revision `e4671e096aac` and controller `7a49dbc1cedb`
only if the live model still matches. Otherwise qualify a same-model
reverse transition. Rebuild the sealed selector images against the current disk-backed baseline. Use the verified native
handoff originals together under the protected window. Verify trigger
restoration, startup readiness, next scheduled issue and source expiry.
Leave the archive in place. The previous hot reader still follows the
original pointer. The old writer lacks rollover and needs capacity
monitoring. Never reuse an already consumed operation binding.

## Independent UI drill

At 15:31 UTC the UI selector restored predecessor `2b61c09e6897` and
reselected `d567701f9b16`. Both checks covered 90 configuration files,
inherited environment, both releases and the served index. The same
forecast bundle and advice were available before, during and after.
Chromium observed two nine-control returns of 10,409 bytes each without
page errors or attempted writes. OpenHAB reported the Skylight controller
offline. The shade subscription briefly expired and recovered. The
matched 1,802-second soak predates this drill and passed eight budgets.
These checks do not establish physical operation or predictive gains.

The protected HOME evidence is under the December 6 normative audit,
using SOURCE-HANDOFF-ENTRY-LIMIT.path then rollover/. See the staged
release receipts, managed-capacity-operation/finished.json, post-issue
receipts, drill-before, drill-predecessor.json, drill-after and
controls-after.private.json. The December 6 recording is in
sse-selected-soak.Z7ouQIcV. Keep these private records on HOME.

## Follow-up

After UI reselection, the 15:35:15 issue was confirmed with the
original 15:50:15 expiry, all eight triggers active and all five
views and advice available. Eight of the 24 sampled originals had
moved. The historical reader verified all 24. The second worker
peaked at 198 MiB. The 10-second early thermal acquisition remains
a separate risk. From December 11 at 19:40 UTC through December 12
at 15:35 UTC, the 230 logged successful timing samples had median
9.246 seconds and p95 9.529 seconds using lower order statistics.
Five earlier refusals reached this phase's deadline. Preserve the
late power phase and the actual initial temperature receipt ages
when qualifying a fix.
