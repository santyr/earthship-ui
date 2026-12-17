# Shared forecast refresh cadence across clock changes

The November 1, 2026 read-only audit found correct UTC forecast intervals and a
25-hour Denver local day, but an actual operational scheduling gap. Local-time
`OnCalendar` refresh expressions skipped the repeated 01:00 MST hour. Analytics
snapshot acquisition ran at 07:57 UTC and next at 09:02 UTC, a 65-minute gap.
UTC-scheduled native thermal and shared component producers continued through
that repeated hour. Archived selected weather retains both `01:00-06:00` and
`01:00-07:00` in strictly increasing UTC order. Independent receipt/lock failures
are retained separately; the audit did not attribute those failures to DST.

## Corrected refresh owners

The existing hourly weather ingestion, publication, evaluation, sensitivity,
capabilities and daily-PV producer timers now specify UTC. The existing analytics
snapshot, UI publication and quality timers do likewise. All minute phases are
unchanged. The daily household/accounting schedules remain local-calendar jobs.
No permanent service or timer was added. `weathernext-capabilities.timer` is now
retained as source for the already-installed timer.

UI source `1aeb564` and Solar_PV source `53cca36` contain the timer corrections.
Nineteen tests use the installed `systemd-analyze calendar` evaluator over spring
and autumn transitions. They verify both repeated-hour refreshes and continuous
five-minute analytics cadence. The tests preserve the earlier daily scorer UTC
regression. Initial tests failed against the original source as expected.

## Selection and recovery

Only additive `zzzzzz-shared-refresh-utc.conf` timer drop-ins were installed.
Selection at 20:29:42 UTC used `daemon-reload` without starting/restarting a timer
or service. Every original fragment stayed byte-identical. Effective boot policy,
service target, jitter, persistence, accuracy, last trigger, service commands,
working directories, environment-file references and resource limits were checked
unchanged. Effective calendars now explicitly contain UTC.

Installed systemd normalizes `0/5` to `00/5`; the first preflight correctly made no
changes until the verifier used the native normalized expression. Later verifier
failures automatically removed all owned drop-ins and restored the old calendars.
The boot-policy guard caught an important rule: empty `OnCalendar=` resets both
calendar and monotonic triggers. The final override explicitly replays the
original publisher `OnBootSec=5min` after that reset. Effective monotonic readback
matches exactly. The failed attempts and successful activation remain separate.

Private evidence: `artifacts/dst-refresh-rollout-20261101.local/LATEST.json` points
to `20261101T202942Z/VERIFICATION.json`. The directory retains source revisions,
exact original fragments/selected drop-ins, before/after effective properties and
the activation tool. Earlier attempts are retained, including automatic rollback
results. `artifacts/dst-audit-20261101.local/AUDIT.json` preserves the prior audit.

To reverse this slice, first verify each owned drop-in still matches its retained
selected bytes, remove only those nine files and reload the user manager. Retain
all original definitions, source packages, forecasts, database rows and evidence.
Reversal restores the known repeated-hour gap. It does not reverse unrelated
shared-state or model selections. Do not restart the publisher timer merely to
apply this change: its boot-relative trigger could otherwise fire immediately.

This verifies source, calendar semantics and live selection. Future DST operation
cannot be observed today. Subsequent ordinary invocations are separate evidence;
no forecast accuracy, physical action-effect or complete-plan acceptance is
claimed. Main clock/history tooltips still depend on the viewing device timezone;
forecast labels explicitly use Denver. End-of-day aggregation of this 25-hour
day is not due until after local midnight.

## First natural analytics observations

The unchanged timers naturally invoked `energy-ui-publish` at 20:30:27–28 UTC
(invocation `31f931c7782a47e489af500d6df7382b`) and snapshot acquisition at
20:32:00–01 UTC (`ac2514a05f664a9a8b842328a43b00ea`). Both exited 0. The
structured acquisition report is `earthship-shared-forecast-acquisition/v1` with
status `ok`; no legacy acquisition or manual start was used. Selected evidence
`NATURAL_ANALYTICS.json` and its original observer are in the same successful
activation directory. The remaining hourly jobs have not yet run after selection.

## Natural hourly observations after selection

`NATURAL_HOURLY.json` records successful natural runs of ingestion (13:41 MST),
daily PV (13:46), publication (13:47), capabilities (13:50) and evaluation (13:52).
All five exited 0 with their UTC calendars selected; no service was manually
started. Weather sensitivity and the next quality invocation remain separate
future observations. This does not substitute for a future DST runtime test.

## Final ordinary timer observations

`NATURAL_FINAL_20261101T214859Z.json` retains weather sensitivity's natural
14:18–14:19 MST run and data quality's 14:20 MST run. Both exited 0 with UTC
calendars selected. The bounded child-scope quality report is Routine, uses
`shared_committed_state_v1`, and marks weather/PV/storage/thermal healthy. Together
with the earlier two observations this establishes ordinary post-selection
execution of all nine refresh jobs, without manual starts. Future DST runtime
and the November 1 end-of-day aggregate remain separate acceptance evidence.
