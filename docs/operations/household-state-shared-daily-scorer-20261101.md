# Shared-state daily PV scorer handoff

The existing daily scorer now has a selected shared-state input path. Runtime
source `57c7b88d6d60e13a58a2f69b84a304fccf79e9d0` was selected at 08:27:35 UTC,
after the initial handoff source at 08:20:26. The declaration fixes the boundary
at November 1, 09:00 UTC outcome-hour starts. Earlier hours continue through the
existing legacy scorer; later hours use the new population. Selection has not
yet demonstrated a natural run or a prospective score.

This extends daily-pv-score.service, its worker lock, historical power reader,
SQLite index and performance publication. It introduces no forecast service,
provider request, PV inference, model fit or equipment command. Of the installed
scorer's existing Python runtime sources, only daily_pv_monitor.py and
daily_pv_performance.py changed; typed shared-state readers and the new scoring
adapter are additive. The previously installed component-scoring correction and
all other existing runtime source bytes remain intact.

## Selection and original evidence

The fixed policy chooses the latest confirmed root generation before the outcome
hour, without consulting outcomes. Equal clocks resolve by generation. The root
must have been fresh at the hour's start and must provide complete supported PV
intervals. A withdrawn latest product never falls back to an older favorable
forecast. The original issue, publication, confirmation, expiry, state, bundle,
scenario, model, product and forecast-input snapshot identities stay explicit.

Current admission reuses existing v2 weather emissions that confirm the entire
committed root's literal bytes. This covers only roots with that existing
readback evidence; weather-less roots and older v1 emissions are not newly
qualified. That coverage limitation remains open. State bytes and canonical
confirmation bytes must match; changing whitespace while preserving JSON values
cannot satisfy original-file custody. Immutable state/input/power/source files
are reopened before committing a score and when returning an already-scored
result. Retained power is replayed without another database acquisition.

The new selected_hours table preserves the original hours table. A preexisting
legacy hour cannot be overwritten by the new population. The installed new
legacy path likewise recognizes an already-selected hour. Performance reads the
two original indexes under the existing 168-hour bound and refuses overlapping
operational populations rather than quietly combining them.

## Metrics and public reader

New v5 scores evaluate the declared constant-power native PV steps against the
existing qualified low-SoC charging controller-input proxy. This is neither
measured daily energy nor unrestricted-array calibration. Original native steps
are clipped exactly into UTC outcome bins, including second-15 issues and DST.
Missing support is unavailable. Raw-model ablations are absent from these
selected inputs, so their baseline and baseline error remain null; they are not
invented from the selected forecast.

The v3 performance view keeps the selected population separate from legacy
daily-publication cohorts. Its selected procedure reference identifies the fixed
scoring policy, not a new fitted PV procedure. UI source
`37f7122a0037f5d20bb32ab722a7c035ecd888aa` was selected at 08:19:48 UTC. It accepts
the new report while preserving older versions, labels the unavailable raw
comparison, and expires reports exactly at their original deadline. Public
OpenHAB connection bytes and UI service resource properties were preserved.

## Qualification and observed state

Fifty-four backend/custody/calendar checks passed in 1.58 seconds on the isolated
installed-source authority under the existing 256–512 MiB/24-task/90-second
admission. Seventeen frontend parser/component checks passed, including every
retained legacy component case. An intermediate test edit unintentionally
replaced those cases; review caught it and all original cases were restored
before final qualification. The immutable UI built in 5.94 seconds with the
existing Home accessibility and chunk-size warnings.

The genuine 07:00–08:00 UTC historical power window was acquired once through the
existing read-only outcome reader into private qualification storage. Later
candidate qualifications reused independent copies of those original bytes.
All 580 existing immutable production scorer files stayed byte-identical, and
the numerical producer registry was unchanged. The private worker retained and
replayed its original forecast, input, power and source files. There were zero
eligible bins, so both error metrics remained null. This was a retrospective
implementation qualification, not a prospective operational score or skill
result. One launcher had an incorrect revision-directory suffix and failed
before execution; the corrected exact packaged wrapper passed.

The selected UI passed the live six-page/two-tablet audit and both embedded views
at 1280/650/380 pixels, including held-state identity/expiry, icons, thermal plots,
Home metadata/charger label, exact advice text, no overflow, no runtime errors and
no mutation traffic. The first live harness comparison failed while its expected
text could remain tied to the private preview. That run and screenshot were
retained. The corrected harness binds assertions to the exact response delivered
to the browser and its displayed bundle; the strict repeat passed without a UI
runtime change. The daily API retains same-state lineage and original expiry.
The actual live performance API still serves the exact original v2 legacy report
and clocks; selected scores were not yet due at readback.

## Repeated-hour timer correction

The actual timer's last trigger was 01:55 MDT (07:55 UTC). Installed systemd's
calendar evaluator demonstrated that the local schedule's next occurrence from
that trigger was 02:55 MST (09:55 UTC), skipping the repeated hour. An explicit
UTC schedule instead includes 08:55 UTC. A separate installed-systemd test also
checked spring-forward and preserved the minute-55 phase, 15-second jitter,
persistence and service target.

Timer source `abebe78c9532635e066c0f56dd11f3407c97c36f` was applied at 08:31:28 UTC
through an additive override. The original base-unit bytes, last trigger,
randomized delay, persistence, service execution and resource properties were
unchanged. Readback now schedules 08:55:12 UTC. No scoring service was manually
started. The expected first selected 09:00–10:00 outcome hour falls at the normal
10:55 scheduled opportunity, after the five-minute maturity requirement.

## Evidence, reversal and remaining gates

Evidence is under `artifacts/shared-daily-score-rollout-20261101.local/`:
`literal-custody/` holds the selected runtime package, actual private worker
verification, prior/current overrides and activation; `handoff/` retains the
original prospective declaration and initial selection; `timer-utc/` retains
calendar source, actual before/after properties and activation; `ui-final/`
contains the immutable UI, build/private/live/API results and original override.
Intermediate packages and failed checks remain separately retained.

Source reversal requires the existing idle-worker lock and exact retained
override, preserving every original score, input, source and index. The original
unmodified legacy scorer does not understand the new table: when reverting to
it, verify the next timer target is an unscored hour before restoring scheduling.
The UTC timer correction is independently reversible by removing only its own
override and restoring the retained calendar; doing so restores the known local
fold behavior. No archive or numerical registry removal is part of rollback.
The complete paired operational rollback gate remains unexercised.

The natural 08:55:13–08:55:20 UTC pre-boundary run succeeded for the original
07:00–08:00 hour. Full original forecast/power replay at 09:49:25 matched the
retained score 8544fc01725d8c4050367437b36260aa32ca864012df80630a6135160020ace3
and all fourteen original runtime sources. Its twelve bins were four censored
and eight low-generation, with no eligible pair and both metrics null. No
selected-hours table existed yet, as expected before the first selected run.
The retained parent service and managed child journals establish natural
execution; the initial verifier assumptions about an existing selected table
and child output under the parent journal were corrected without changing
production. Evidence: PRE_BOUNDARY_NATURAL_VERIFICATION.json plus exact score,
power packet and journals in the rollout directory.

Natural selected runs, eligible/matured score observations,
complete publication custody, geometry-cache ownership, extended selected PV,
external consumer inventory and producer retirement remain open. The independent
daily publisher is still needed and has not been disabled. This rollout does not
complete S00–S22, Q01–Q34, or the full shared-state plan.

## First natural selected-state outcome record

The normal 10:55:04–10:55:07 UTC opportunity retained the first selected-policy
09:00–10:00 outcome hour. Score
03b9eda1ea742d36af2354201d57a5f694b0e872479451ee28735918afbec29d
uses the original 08:55:15 forecast and 08:56:10.110089 confirmed publication,
state fc66b2c4db58eeb4faa7212ae3f192147ed17ffb6aa9cbeef0ff21cd18f328c2.
Full original input/power replay and all 32 retained runtime source files passed
at 11:10:06; original literal bytes were unchanged. Read-only SQLite checks
confirmed the hour exists only in selected_hours. The live performance API now
serves v3 with a distinct selected cohort and unavailable raw-model baseline.
All twelve bins were low-generation exclusions, with zero eligible pairs and
null metrics. This verifies prospective custody, execution and record replay,
not eligible accuracy or physical/model-skill qualification. Original inputs,
score, power and journals plus FIRST_SELECTED_NATURAL_VERIFICATION.json remain
in the rollout directory. Extended coverage and full retirement gates stay open.
