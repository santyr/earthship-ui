# Bounded multiday outcome scheduling

The existing calibrated scorer now has an explicit, default-off
`--multiday-candidates` option. Its existing 24-hour computation, sampling,
publication and source access have priority. Candidate work runs only after the
existing report is committed, when no existing source acquisition was attempted
and at least 25 seconds of the original 75-second deadline remain. The existing
managed memory/task/90-second wrapper limits are unchanged. Optional candidate
failure returns a separate deferred status without relabeling the old report.

The new scheduler scans at most the existing 10,000-entry owner bound and
examines four marker/receipt discoveries per run through a wrapping cursor.
Its declared sample consists of original UTC minute-zero issues; non-anchor
captures are not relabelled or shifted to fill a missing hour. At most 512
sampled origins are admitted. Existing entries are never dropped by age or
forecast expiry. This is bounded admission, not a complete live root census or
an assertion of statistical independence.

Origin clocks and pending observation packets are reconstructed from immutable
originals, not cached index timestamps or derived completion flags. One run
handles at most one candidate horizon and two existing fixed source acquisitions
(one AC hour and one BMS endpoint). The original 1/6/12/24/48/72-hour maturity,
availability, source epoch, coverage and configuration contracts apply. A first
load hour that started before prediction availability is excluded without an AC
query. Transport failures remain pending; retained successful packets survive
for the retry. Missing or insufficient evidence never becomes zero demand.

Every optional write, including an index-only update, passes the existing owner
archive admission callback. Reports are immutable compressed originals. Their
five-file root graph binds the report, forecast marker/receipt/source package,
and scoring-source package. The existing ownership classifier recognizes these
suffixes but grants no expiry, lifecycle, lease or unlink authority. The mutable
schedule index remains an owner control, not an immutable measurement original.

## Complete project replay sources

The scoring package v2 retains the established bounded project source bundle,
plus the fixed companion validators; it keeps the existing 1,000-file/16 MiB
bundle limits and the separate 128-file numerical source-closure bound. Its
complete source-byte identity is part of the dispatch runtime. This supplies
imports needed to start historical scoring in an isolated interpreter, beyond
the smaller numerical manifest. Existing v1 source packages remain readable for
custody; they are not claimed to have this independent execution qualification.

Outcome replay starts the exact pinned interpreter, loads the saved project
bundle, replays the original candidate in a nested isolated child, then recomputes
the score at its original assessment clock. Complete canonical report bytes and
all loaded project-source hashes must match. Disposable scratch, including the
nested forecast replay, is admitted under the unchanged 16 MiB aggregate bound.
Both levels retain bounded output/deadline handling and cleanup. This establishes
project-source/interpreter replay, not complete OS-wide reproducibility.

## Verification and actual observations

Seventy final scheduling/outcome/replay/root/legacy-dispatch checks pass in
70.48 seconds under the existing backend profile. Checks cover hourly admission,
no immature queries, one horizon per run, first-window exclusion, partial-failure
retention, original-clock reconstruction, forged derived-completion refusal,
old source/deadline priority, optional-failure isolation, source/root drift,
index quota and nested scratch admission. Logs, including earlier fixture clock
refusals, are retained in `artifacts/shared-multiday-consumers-20261101.local/`.
The non-anchor fixture initially moved training/configuration clocks incorrectly;
its valid trained profile and original bindings were corrected. No production
clock or source guard was relaxed.

At 22:58:53 UTC the scheduler admitted the genuine retained 22:00:15 candidate
in its private namespace, with no database acquisitions while immature. At
23:07:31 the same original candidate's mature one-hour target was evaluated using
one bounded read-only BMS endpoint acquisition and no AC acquisition. Observed
reported SoC was 98.0%, nominal prediction 97.9200959925087% (error
-0.07990400749129378 percentage points), versus hold-initial 99.0% (error +1.0).
The first load hour remained availability-excluded. This is one comparison and
establishes neither predictive skill nor promotion.

The original report independently cold-replayed with 548 retained project/
companion source files, 69 numerical/runtime pins and all 113 loaded project
modules from the saved bundle. Its five dependency originals total 7,047,592
bytes, all retained, zero collection candidates. The original candidate bytes
and signatures stayed unchanged. Evidence is `schedule-pending-20261101T225853Z/`
and `schedule-mature-20261101T230731Z/`, including original acquisition/report,
source package, root/retention proofs, exact replay and qualifiers. That mature
report retains its exact source version; later index/scratch bookkeeping checks
do not rewrite or relabel its historical execution.

The entire scorer also ran successfully with the option enabled against an
isolated copy of the genuine 23:00:15 component forecast and a privately retained
candidate. Its actual private availability was 23:11:37.056963 while fresh.
Both original and final private executions published the existing calibrated
report and admitted the one future hourly candidate, with zero candidate source
acquisitions. Original writer and 29-root registry configurations stayed equal
to their selected bytes. Evidence is `private-scorer-input-20261101T231136Z/`,
with input/original copies, both stdout/stderr sets and qualification metadata.
No production outcome scheduling flag is selected by this source qualification.

Remaining release work: immutable scorer/dependency packaging and cold checks,
final private run from that package, guarded source-only scorer activation and
normal-operation/recovery observations. Continuing discovery/retention lifecycle,
chronological episodes, mature multiday comparisons, promotion and every other
full-plan S00–S22 requirement remain separate and open. Operational storage and
thermal products remain at their selected 24-hour horizons.
