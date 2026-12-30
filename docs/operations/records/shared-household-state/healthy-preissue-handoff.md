# Healthy native source handoff

The independent writer needs the actual native source packet before its original
issue time. On November 2, healthy packets were collected at 16:50:08 and
16:55:08 UTC for 16:50:15 and 16:55:15 issues, but their completed-cycle originals
were persisted after issue. The source-only pointer still referenced 15:50:15.
The coordinator retained source-only handoffs only on failure or deferral.

Retain the existing successful collection immediately when it returns, before
prediction. Use the original source bytes, producer, runtime, issue and collection
clocks. Cache the retention result so a later forecast failure or deferral cannot
repeat collection or retention. Retention failure remains local and does not
discard valid native forecast inputs. The existing opt-in, locks, storage quota,
resource limits and collection ordering remain authoritative.

- [x] Implement immediate successful-collection retention and once-only routing.
- [x] Cover callback ordering and retention/prediction failure combinations.
- [x] Verify real persistence and writer runtime verification for healthy and
  failed native publication with plain and compressed handoffs.
- [x] Complete native family, source/archive and deployment regression checks.
- [x] Stage an immutable same-model source release and verify unchanged model,
  protected runtime, configuration, historical score stages and resource limits.
- [x] Select through the existing guarded source-only activation workflow and
  preserve ordinary learner source continuity.
- [x] Observe actual ordinary healthy preissue publication and qualify the
  independent writer against those genuinely retained inputs.

The last check establishes the explicitly scoped PV strand below. Complete
load/storage/weather/thermal custody and numerical publication remain open.

Synthetic orchestration checks do not prove live preissue opportunity. The
independent writer's numerical, weather, capacity, recovery, ownership, consumer
migration and full revision-4 acceptance requirements remain open.

Evidence: `artifacts/shared-independent-publisher-20261102.local/` retains
`NATIVE_PREISSUE_HANDOFF_FINAL.log` (64 coordinator checks),
`CROSS_PACKAGE_HANDOFF.log` (26 checks in a disposable cold-writer copy with the
exact changed coordinator and tests), and `NATIVE_PREISSUE_DEPLOYMENT.log` (80
source-upgrade/family/deployment/serving-handoff checks). The initial attempt to
run writer-specific tests inside the intentionally smaller native package is
retained as `NATIVE_PREISSUE_REAL_HANDOFF.log`: 75 passed, 15 missing-module
failures. Those dependencies belong to the writer, not the native archive; its
480-source bound is unchanged.

The integrated branch also passes all 90 coordinator/handoff checks together
(`INTEGRATED_PREISSUE_HANDOFF.log`). Installer and rollback checks pass 62 cases
(`NATIVE_PREISSUE_INSTALL.log`). The staged native source is signed commit
`d2d5ca47b6acead75c3907e7054969985acda5bc`, with 479 sources, 81 protected runtime
files, 19 native runtime files and all 46 previous scoring stages. Its deployment
identity is `21c991714b69f786d12dcae65225ca1717b0d8d9184c4d646fd7d9ff3d7f456b`;
`native-activation-preissue-handoff/STAGING_REPORT.json` records the unchanged
model, configuration, verification receipt and gzip/1 GiB source policy.

The initial unscoped activation was refused by resource preflight before any
reservation. A subsequent scoped attempt ended at its 90-second outer bound
while still waiting for idle workers, before creating a reservation. These
terminal attempts are retained independently; neither establishes activation.

An idle-window attempt using that same test bound reached quiescence and was
cancelled by the outer launcher. The external recovery service restored the old
source and all three timers, recorded as reservation
`0895abbb8d9e47cb8757798520783ca9`. The original stage and logs remain intact.
A fresh stage used the existing 600-second source-activation orchestration bound
without changing the runtime qualifier, serving workers or other resource caps.
Its exact deployment identity is
`ba3956610ba0e1de648d116908c6f6887fd2857fef93b5f9720b386fa8d22ae3`.
`NATIVE_PREISSUE_READBACK.json` records successful selection at 17:23:47 UTC;
reservation `13c52161ccac442eaac1ccc9e3f5be02` finished restored with the selected
family. The ordinary learner source-path change at 17:24:13 preserved all 479
stage source pins, configuration, resource properties, command and timer policy.

The first ordinary native forecast completed successfully at 17:25:42. Its actual
handoff was collected at 17:25:08.452064 and retained at 17:25:08.458927 for the
17:25:15 issue (`NATIVE_PREISSUE_NATURAL_HANDOFF.json`). The existing writer then
published its normal calibrated observation at 17:26:11. This establishes healthy
native preissue retention, not yet successful independent numerical preparation.
The first private observer caught the real pointer swap during its waiting read
and refused it; the observer now waits for a fresh stable read before admitting an
opportunity. It does not retry source changes after entering the actual writer.

Separate actual registered-weather checks reproduce the retained 17:20:15 issue
exactly with all eight real registered models on both baseline and candidate
runtime (`WEATHER_NUMERICAL_COMPATIBILITY.json`). The candidate private profile
changes only its runtime pin. No weather release approval or selection follows
from this counterfactual compatibility evidence.

## First genuine independent PV opportunity and transition repair

The stable observer admitted the ordinary 17:35:15 issue. Input bytes and their
actual filesystem signatures were retained at 17:35:09.284767. The real writer
published its private numerical result at 17:35:21.662957, and cold replay exactly
reproduced the retained numerical originals. No source acquisition, model fit,
promotion, production shared-state publication or OpenHAB projection occurred.
`genuine-energy-20261102T173448639121Z/VERIFICATION.json` records both PV products
and explicit unavailable load/storage/thermal/selected-weather domains. This is
not full common-cycle qualification.

The early physical lane exposed a real legacy composition bug: its newer public
snapshot prevented the completed legacy forecast from replacing the root using
its older input snapshot. Source assembly now preserves the latest committed
physical snapshot while retaining the forecast's original input identity and
numerical values. The root publisher revision can be supplied separately from
the immutable physical snapshot producer. Regression checks publish through the
real monotonic root guard and preserve predecessor bytes, including a newer
knowledge clock with unchanged observation time.

Production temporarily uses the legacy writer's completed-input mode, selected
at 17:34:02 without changing source/model/profile, timers, resource limits or
starting a service. Preissue native retention remains active for qualification.
The normal 17:35:15 full shared forecast published at 17:36:12.721418 with PV,
storage, thermal, weather, detail and extended PV available. The exact reversible
drop-in and settings comparison are under `legacy-writer-input-mode/`. Restore
the early physical lane only after qualifying the composition fix or independent
writer; the temporary mode is not the plan's final architecture.

Actual load inspection found a single mismatch: the selected native load model
was admitted with the original 24-hour `household_ac_load_model.py` bytes, while
the candidate changed that file to add 72-hour projection. The artifact remains
available; its strict runtime check correctly refuses those different bytes.
`GENUINE_LOAD_ADMISSION_INSPECTION.json` retains both identities. Keep the
admitted 24-hour kernel intact and qualify the conditional extension separately;
do not refresh admission clocks or fit/promote a replacement to hide this gap.
