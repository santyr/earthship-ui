# Calibrated scorer retained-inventory memory repair

The current matching-user-service capture covers forty installed units, including
exact definitions, selected roots and schedules. It exposed intermittent
calibrated scoring failures: the 06:31:12 UTC error receipt records a worker
memory-limit-counter change after retained numerical replay. The current
numerical producer was already first in the 32-entry registry; reordering it
again would not address the retained receipt population. A later unchanged
06:35:54–06:36:16 run succeeded, so this is not a continuous outage claim.

The scorer previously retained up to 512 full confirmed component receipts,
as well as legacy receipts, before spawning replay. Its inventory now retains
only schema, original document identity and the unchanged sampling key. The
confirmed receipt reader exposes a streaming iterator; its existing list API
remains available for original callers. Required receipts are reopened through
the existing confirmation reader and checked against the inventoried identity.
Origin ordering, 36-hour selection, 512-origin bound, original publication
checks, cohort sampling and outcome/pressure/deadline guards remain intact.

Fifty-two affected confirmation/scoring/runtime/regression checks passed under
existing backend limits. The new regression bounds simultaneously retained
payload objects and rejects changed originals on reopen. An actual read-only
inventory check processed 419 retained origins in 8.94 seconds with 100,204 KiB
peak RSS under the existing 768 MiB cap. The latest original identity and all
resource guards passed. This is inventory evidence, not whole-job peak memory.

The isolated repair is based on the exact selected e6085e9 scorer, with only
two runtime files and its regression test changed. Immutable source
2190989af9535e84b0e72134cead8d1c43d6e2e7 completed a private full run through
original numerical replay and report publication under the same 768 MiB cap.
It retained 94 sampled origins; no horizon was due in that final private run,
so it is not evidence of a newly matured score or predictive skill.

Two disposable setup failures remain recorded. The first private snapshot used
hard links and failed the original single-link custody guard. All 5,390 links
were promptly removed and replaced with independent mode-0600 byte copies,
restoring original single-link metadata. The second run completed computation
but refused the non-private report-parent directory; the output was moved
inside the existing mode-0700 private state. No custody/resource guard was
weakened. All 1,666 original immutable outcome files were then verified against
their retained exact byte digests and original/private single-link status.
These failures are not passing qualification and did not rewrite original scores.

At 06:40:28 UTC the idle scorer selected the repaired immutable source while
its existing worker lock was held and timer briefly stopped. The timer was
restored without manually starting scoring. Existing resource arguments and
service properties, all 32 numerical registry entries/interpreters, models,
forecast publisher, UI and equipment authority remain unchanged. The prior
admission drop-in and exact new override are retained. Reversal removes only
the new shared-state scorer override while idle/locked, reloads definitions and
restores the existing timer; do not alter the registry or scores.

Evidence is under artifacts/shared-calibrated-inventory-repair-20261101.local/:
ORIGINAL_FAILURE.json, LIVE_INVENTORY.json, PACKAGE_AND_PRIVATE_SNAPSHOT.json,
PRIVATE_HARDLINK_FAILURE.json, PRIVATE_SNAPSHOT_CORRECTION.json,
PRIVATE_VIEW_DIRECTORY_FAILURE.json, ORIGINAL_OUTCOME_PRESERVATION.json,
private-state/last-score-result.json and ACTIVATION.json. Service inventory
sources are in artifacts/shared-producer-consumers-20261101.local/. The first natural operational run is verified below.

This repair does not complete producer/consumer inventory, qualify capacity or
charge acceptance, change a forecast model, or close the full shared-state plan.

## First natural operational verification

The existing timer ran the selected scorer from 06:40:52 to 06:41:10 UTC,
terminal service success with exit status zero. Its actual report generated at
06:41:09.645610 UTC has a valid original view identity. The run retained 94
sampled origins and had no horizon due, so scored_origin is null; do not
claim a new mature score or improved skill. All 1,666 retained original outcome
files still match their literal byte digests and single-link custody, and the
32-root numerical registry is unchanged. NATURAL_PERFORMANCE.json,
NATURAL_RESULT.json, NATURAL_SERVICE.txt and NATURAL_VERIFICATION.json retain
this independently checked evidence. Sustained memory behavior, matured scores
and all remaining full-plan gates remain separate unfinished requirements.
