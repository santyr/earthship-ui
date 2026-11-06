# Weather receipt lifetime qualification

## Implemented source

Revision `9afe136e0cf1e8858fde041cf78a82b611dc1b38` registers the exact
`weather-emissions` receipt schemas v1 and v2 for explicit minimum-retention
proposals. The anchor is each original receipt's `confirmed_at`. Before assigning
a deadline, the existing shared-weather reader verifies the original receipt,
state bytes, publication/confirmation interval, weather evidence and, for v2,
declared scoring membership. The returned canonical receipt must match the
catalog's byte-verified original. This does not invoke numerical replay.

The policy wire format and existing state/confirmation rules are unchanged.
Unknown schemas retain unknown lifetimes. An expired lifetime alone cannot
release a consumer dependency, select an operational policy or authorize removal.
No production source, service, policy or collector is selected by this change.

## Source checks

The corrected initial fixture reproduces both unsupported-rule refusals in
`RED_V3.xml`; the earlier fixture-directory mistakes remain separate diagnostics.
The initial implementation passes 32 checks. The final affected weather-custody
and lifecycle scope passes 50 cases in 66.47 seconds. The first broader command
has an incorrect test-file path and runs no tests; `REGRESSION_V2.xml` is the
passing corrected scope.

All 82 checks in the frozen-source scope pass in 30.16 seconds, covering the new
rules, exact deadline boundaries, score-root protection in flat and partitioned
plans, resealed invalid clocks and scoring declarations, unknown schema/bucket
refusal, original-lineage reader failure and existing catalog contracts. The
619-source namespace is hashed before and after execution; fixture imports are
separate and production imports cannot fall through to the mutable checkout.
Cold scope memory peaks at 128,593,920 bytes under its admitted 1-GiB cap, with
zero memory/task limit events. These overlapping scopes are not a project-wide
test count or proof of deployed behavior.

## Evidence and remaining work

Private evidence is retained under
`artifacts/shared-weather-lifecycle-20261106.local/`. The real-data assessment
uses the existing dated private snapshot and catalog; it does not claim a live
consumer-root lease. Its deliberately short demonstration policy is unselected
and does not represent an approved operational duration.

Both full real-data attempts are terminal without qualified assessments. The
first reaches its explicit 270-second guard. The second, under `attempt2/`, uses
the same frozen source and data, a 512-MiB memory cap and 900-second outer bound,
then reaches its 840-second internal guard. Both progress logs and unselected
demonstration policies are retained. Elapsed observation alone is not counted as
completion or operational collection-latency qualification. The successor
bounded validation/assembly implementation and qualification are tracked in
`household-state-lifecycle-segments-20261106.md`. Neither failed full attempt
selects a policy, deletes originals or changes production.

The original source/index fingerprints of the two dirty checkouts match, and
the frozen parser and selected production source remain clean at their original
revisions. The fingerprint command uses the original NUL-delimited porcelain
format; a preliminary comparison using newline delimiters is not a source drift.

A separate read-only live observation at 06:11:49 UTC sees naturally published
root `eef78b21394a6193e7631d54cb4bf9e8581040e949ab6ffa96674e17d4564452`,
published at 06:11:03 UTC with weather valid until 06:25:15 UTC. Writer and
capture units are inactive between scheduled jobs with successful last results.
This is continued publication evidence, not deployment of the lifetime change.

Other record classes, complete current consumer roots, operational policy
selection, race-safe collection/commit/recovery, sustainable monitoring and all
remaining revision-4 acceptance requirements remain open. No original is deleted.
