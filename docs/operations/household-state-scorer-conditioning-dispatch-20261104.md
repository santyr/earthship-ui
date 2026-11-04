# Historical scorer conditioning-source dispatch

At 2026-11-04 05:36 UTC, the actual scheduled thermal scorer withheld scoring
with `validation_refused` at `production_thermal_source.py:103`: the captured
weather context's runtime differed from the executing source. The 05:41 and
05:46 exits were separately verified resource-admission deferrals (75).

The pinned current dispatch selected historical deployment `8b274859...` from
`20261101-5b78534b07f44c55a8ff94f380c21420/final`. Its fitted runtime and model
helper match the current release, but `weather_learning/provider.py` differs:
historical `7775f285...`, current `a324aad5...`. The existing two-field
compatibility check therefore admitted this historical source to a current
worker whose original-context validator correctly refused it. Private evidence:
`artifacts/shared-analytics-commit-rollout-20261104-v2.local/SCORER_DISPATCH_DIAGNOSTIC.json`.

The source repair requires equality of the complete declared v1/v2 conditioning
source closures in addition to the fitted runtime and model helper. Both the
selected historical dispatch and the current worker's bounded historical model
list apply this check. A changed or missing conditioning source sends historical
work to its original sealed worker; the current slot excludes it from in-process
history. No archived source, context, issue clock or fitted artifact is changed.
Original lifetime, slot rotation and the 31-selection inference limit remain.

Two regressions first reproduced the wrong current-worker execution for changed
provider and v1 shade-origin sources. Additional checks cover complete declared
closure coverage, missing source manifests, compatible execution and exclusion
from the current worker's history list. An existing retained-interpreter test
fixture was updated to mock the actual `_producer_records` registry boundary;
mocking `producer_roots` no longer controlled interpreter selection. Early runs
also exposed missing analytics/weather test import paths; production was not
changed to work around test setup.

All **49** affected dispatch, lifetime, retained-worker, slot and shared thermal
schedule regressions passed in **26.62 seconds**, using the original managed
256–512 MiB, 24-task, 90-second profile. `SCORER_TESTS.xml` is retained alongside
the diagnostic. These routing tests do not constitute natural outcome scoring.

At initial source qualification, the running native family still selected
`9effd7b`; this repair required a closed same-model package,
matching writer/entry-point binding, guarded handoff and natural historical
scoring before it is operationally qualified. The full shared-state plan,
normal learner verification, complete retention/lifetimes and recovery remain
open. Collection and model actuation authority remain disabled.

## Immutable staging and closed qualification

Signed minimal release **264805df2320a241d6347b4337892fa626e89605** extends the
selected `9effd7b` source with only the scorer repair, affected fixtures and this
note. The unselected stage is
`shared-native-complete-264805d-20261104T055458Z/final`, deployment digest
`57ebf44d420115c96a7af6120a9afa39acd4206518a902f5abc68572ce0cd23a`.
Its 586 source files, unchanged fitted artifact/receipt/configuration and all
63 historical stages were verified. Literal component, weather and conditioning
descriptors still validate against the stage; no scientific admission changed.

All 49 checks passed again against the sealed coordinator using importlib
collection and separate fixture paths, in 27.29 seconds. Every staged source
pin remained unchanged; peak was **170,823,680 bytes**, with zero memory or task
limit events under the original profile. The first admission deferred (75)
while real writer/scorer processes were active; it ran only after those exact
processes were verified terminal. No resource limit was increased.

The original family interpreter/shared store/common capture were preserved
through family preparation. A paired writer plan changes only source paths
and the shared revision; it verifies that the unpaired current writer refuses
and the proposed matching writer passes. The candidate's actual compatibility
function also rejects the exact historical manifest from the 05:36 failure,
while accepting its own manifest. This is a metadata dispatch check, not an
executed historical score.

Evidence is retained in
`artifacts/shared-scorer-conditioning-20261104.local/`: `STAGING_REPORT.json`,
`RUNTIME_CONTEXT_REVIEW.json`, `CLOSED_TEST_RESULT.json`, `CLOSED_SCORER_TESTS.xml`,
`FAMILY_REPORT.json`, `PAIRED_WRITER_PLAN.json` and `ACTUAL_DISPATCH_CHECK.json`.
At staging, the active family remained `9effd7b`. Guarded paired activation, effective
entry-point binding and normal historical scoring are still required.

## Real-family preflight and first guarded attempt

Repeated verification of the actual old/new families and the two cold
installation passes completed in **18.819 seconds**, with equal repeated
reports, **89,296,896-byte** peak and zero resource-limit events. The original
private configuration hashes, service resource properties and retry file
remained identical; the retry count was two. The first admission deferred until
the actual writer process completed; no guard or resource bound was reduced.

The first guarded attempt exited at **06:06:25 UTC**, before publishing an
activation reservation: the new Git checkout inherited group-write modes,
which `source_snapshot` correctly rejected. The paired procedure restored the
old writer and active publication path. Selected native deployment remained
`d298a711...`; peak was **91,226,112 bytes**, with zero limit events.
`PAIRED.log`, `PAIRED_FAILURE.json`, `PAIRED_RESOURCE_AFTER.json` and
`FIRST_ATTEMPT_REVIEW.json` preserve this refusal separately from later work.

Group/world-write permissions were then removed from this isolated checkout
only, preserving every file's bytes and its execute bits. Git remained clean,
and the strict complete **575-file** owner snapshot passed. Other checkouts,
private runtime configuration, archive originals and the fitted model were
unchanged. `PERMISSION_REPAIR.json` records each local mode change. Future
isolated releases must pass this source snapshot before pausing publication;
staging a private copy alone does not qualify the original Git checkout's modes.

## Successful guarded selection

The independent second attempt completed at **06:17:46.957971 UTC**, selecting
release `264805d` / deployment `57ebf44d...` with the matching writer revision.
`PAIRED_ACTIVATION.json` and `SOURCE_ACTIVATION_READBACK.json` record the actual
selection; `PAIRED_ATTEMPT2.log` retains the effective-family receipt and
`PAIRED_RESOURCE_AFTER_ATTEMPT2.json` records exit zero, **257,060,864-byte** peak
and zero memory/task limit events under the unchanged 512 MiB/24-task/600-second
profile. The external reservation `ae4b7aff37b34119bc581c3b8b5a0b42` reached
`restored`, and the publication path resumed. No model fit or manual forecast
start occurred. The existing preparer timer's enablement was preserved.

At **06:18:15 UTC**, the idle learner and complete external-owner template were
bound to the clean signed source checkout, preserving effective resource limits
and the 256 MiB child minimum. At **06:18:33 UTC**, independent readback verified
the selected native package, paired writer, common descriptors, actual owner
restoration, critical entry-point hashes (including the scorer), exact original
configuration and unchanged retry bytes/count two. See
`ENTRY_POINTS_ACTIVATED.json` and `POST_ACTIVATION_VERIFICATION.json`.

The normal learner timer remains due **07:50 UTC**; it was not manually started.
Natural postactivation capture/publication and actual historical score operation
remain separate qualifications. A successful source handoff does not prove them.

## Current full-plan ledger

The mutable `reports/shared-household-state/REQUIREMENTS_STATUS.json` still held
November 2 service bindings. At **06:19:12 UTC** its domain-specific current
source map was refreshed from actual service definitions and verified rollout
records, including the selected analytics protocol. The previous ledger bytes
were preserved as `PREVIOUS_REQUIREMENTS_STATUS.json`; the before/after hashes
are in `ACCEPTANCE_LEDGER_REFRESH.json`. All **34** requirements and **23** tasks
remain present, with `completion_proven=false` and `full_plan_complete=false`.
No physical/scientific gate, lifetime or collection authority was promoted by
this status refresh. Historical top-level revision fields remain historical.

## First natural publication and remaining thermal freshness gap

The next new common capture and writer completed naturally at **06:21:21 UTC**.
`FIRST_NATURAL_PREPARATION.json` validates confirmed state `469da9a6...`, bundle
`9db80af7...`, original **06:20:15** issue and **06:35:15** expiry against the
retained preparation, without numerical replay. `FIRST_NATURAL_COMPONENTS.json`
records five products: load, PV, storage, extended PV and weather detail remain
available; thermal and its dependent weather forcing are unavailable. This is
verified partial-domain publication, not complete thermal operation.

The bounded operator diagnostic located the thermal refusal at
`thermal_model/origin_capture.py:126`, reached from
`weather_originals.retain_thermal_result`'s first freshness check. The original
current temperature receipt expired before immutable result handoff. A retained
comparison (`THERMAL_FRESHNESS_COMPARISON.json`) read the failed and earlier
available input capsules without substituting current sources:

| Original issue | Temperature assessment | Earliest initial-receipt expiry | Thermal handoff |
| --- | --- | --- | --- |
| 06:20:15, unavailable | 06:19:28.498 | 06:20:38.608 (23.608 seconds after issue) | Refused before retention |
| 04:30:15, available | 04:29:28.572 | 04:30:50.943 (35.943 seconds after issue) | 04:30:42.067 (27.067 seconds after issue) |

The failed case's limiting receipt is mass temperature. The earlier source
capture leaves a variable, narrow post-issue margin even though its original
assessment was valid. The same early point packets are deliberately reused by
the late physical collector; a later power acquisition does not refresh them.
The next repair must qualify genuinely later initial-temperature acquisition
through the existing collector while reusing earlier history, or demonstrate
that the unchanged numerical/handoff work reliably fits the original expiry.
It must preserve event/availability/validity clocks, exact original replay and
all acquisition/deadline/resource limits. No expiry or receipt was extended.

The natural **06:21 current** and **06:26 historical** scorer slots both exited
75 before numerical execution because the existing admission guard reserved
full sibling memory caps. Exact reports are retained separately as
`NATURAL_CURRENT_SCORER_DEFERRAL.json` and
`NATURAL_HISTORICAL_SCORER_DEFERRAL.json`. A later normal **06:28:20 battery**
slot exited zero with `waiting`, zero scores and refreshed profiled performance;
that does not qualify historical thermal dispatch. The reader did not conflate
this newer service invocation with the earlier historical deferral. No schedule
or resource policy was changed to obtain a passing run. Normal historical
scoring, the 07:50 learner and the full shared-state plan remain open.
