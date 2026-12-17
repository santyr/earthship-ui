# Confirmed shared-weather outcome scoring

The shared publisher and existing outcome owner are selected. Actual v2
confirmations, eligible declarations and one mature score/exact replay are
verified. Sustained discovery, aggregate-report integrity and lifecycle
qualification remain open.

New shared weather confirmations use emission v2. A fixed policy declares the
existing lead offsets and actual committed hourly temperature / local hourly-mean
wind targets before outcomes are observed. Every included point must match the
retained production row. Native instantaneous wind is not an hourly-mean label.
Only future eligible targets enter the bounded scoring population; no provider,
model search, observation read or inference occurs during declaration.

The shared emission reader verifies the original canonical state bytes, retained
weather originals, bundle/product/evidence identities, original publication and
confirmation clocks, issued status and exact declaration. It reads archived
objects rather than requiring an old issue to remain the current pointer. Old
v1 receipts remain readable and unchanged; they cannot acquire retrospectively
predeclared score targets.

`score_shared_weather` consumes an identified acquired observation only after its
target and acquisition are mature. It scores the retained original prediction
with the existing production metric functions. Matching target/input/source and
measurement cohort are required. A changed sensor cohort yields an explicit
mismatch with null metrics; it is not pooled with the original model's skill.
The result identifies the shared-state emission, state, evidence, fixed policy,
original forecast/model, observation, assessment and scoring source/runtime.
It does not manufacture an OpenHAB emission, refit a model, run forecasting,
renew expiry or grant coverage/probability/equipment authority.

The affected custody/codec/weather-owner run passed 18 checks in 34.82 seconds
under the existing 256–768 MiB, 24-task, 90-second wrapper. The final expanded
scoring refusal test separately passed in 4.68 seconds, covering future actual
availability, unpublished target, changed measurement cohort, no-inference and
legacy undeclared-emission refusal. An earlier 17-check run passed the original
reader/declaration contracts before scoring was added. The original installed
v1 receipt also passed read-only byte/projection validation, recorded privately
in `artifacts/shared-weather-scoring-20261101.local/LEGACY_READER.json`.

Remaining work includes the existing-owner queue/observation-reader integration,
immutable score retention and quotas, original-version dispatch, runtime/source
selection, natural v2 confirmations, mature real outcomes, source reversal and
whole-population monitoring. No historical v1 outcome is claimed as an as-issued
predeclared shared score. The independent OpenHAB publisher/scorer remains active
until all actual consumers and retirement gates are satisfied.


## Existing outcome-owner queue integration (source only)

Before operational activation, the fixed policy now selects the issue whose UTC
origin minute is 30, once per hour. Other five-minute shared issues retain their
published-point membership but have no score targets. This explicit prospective
population avoids expanding the hourly owner's fixed observation workload; it
is not a retrospective choice based on observed errors. Repeated partial/final
confirmations of the same original issue/row/policy deduplicate to one target.

`SharedWeatherQueue` adds shared-specific tables to the existing
`production-scores.sqlite3`; the same 256 MiB database page limit and connection
headroom checks cover both populations. It reuses already-captured original
observations under the existing weather-outcomes quota. Original score rows are
insert-only and identified by source/policy/runtime scope. Recovery, target reads,
label attempts, maturity, retry and seven-day arrival handling are bounded.
Expired versus pending work is explicit. No new permanent queue database,
service, timer, provider access or equipment permission is added.

The existing production callback accepts optional `--shared-weather-store`.
Legacy work runs first; shared work receives only the unused part of the same
allowance, and the combined count is validated. Preview performs no shared work.
Existing overall monitor reporting retains the shared subreport and combined
attempt count. The opt-in is not selected in production yet. Old confirmations
without predeclared targets remain unscored by this contract. Backlog, sustained
throughput, retention lifecycle, original-version dispatch and natural operation
still require verification; the presence of a queue does not qualify model skill.

The initial 13 queue/callback checks passed in 15.75 seconds. The expanded stable
run passed all 24 queue/callback/custody/scoring checks in 51.81 seconds under the
unchanged 256–768 MiB / 24-task / 90-second wrapper, including duplicate
confirmation, existing DB cap, idempotent repeated-target scoring, zero allowance,
preview/no-raw-query behavior, hourly selection, original metrics and refusals.
The unchanged legacy queue and full-monitor run passed 45 checks plus 20
subtests in 25.79 seconds. No limit or test workload was reduced to obtain these results.


## Staged source selection, 2026-11-01 UTC

Immutable d863b83121c7761571190be994ebd60a9668ff6f matches the installed
production-weather runtime manifest and selected component profile exactly.
No fitted model, admission, weather configuration or profile was rebound.
A fresh private 01:40:15 shadow publication matched all nine operational
numerical products, retained terminal history/weather originals and validated
its actual v2 emission. As specified by the prospective minute-30 policy, that
minute-40 issue had no score targets. The first profile verification command
used an incorrect release-path suffix and failed imports; the corrected exact
archive path passed without changing the package or policy.

At 01:41:52 both existing idle owners selected the immutable source: the
component/shared-state publisher and `weathernext-evaluate.service`. The latter
now has the explicit shared-store argument. Both source selections preserve
all original resource arguments, the hourly evaluation timer schedule, existing
path watcher, all 28 previous calibrated replay roots and the UI/weather
publisher selections. Their path/timer were restored active. Previous unit
bytes and releases remain available for source reversal.

Private evidence is under `artifacts/shared-weather-outcomes-20261101.local/`:
PROFILE_VERIFICATION.json, SHADOW_RUN.json, SHADOW_VERIFICATION.json,
WORKER_INSTALL_PLAN.json and ACTIVATION.json. This proves source selection,
not a subsequent operational v2 declaration, natural monitor execution or
mature real outcome. Those observations, first eligible sampled issue, bounded
backlog and source reversal remain pending. No old v1 receipt was modified or
retrospectively scored as a predeclared shared emission.


The normal 01:45:15 operational issue subsequently published source d863b83.
At 01:46:28 its actual v2 receipt passed original state-byte/weather validation,
binding 441 published points and zero score targets for this unsampled
minute-45 issue. `LIVE_DECLARATION.json` retains the source/state/emission IDs.
This establishes operational declaration, not eligible-sample scoring or natural
outcome-owner execution, which remain pending.


The first normal existing-owner run after selection started at 01:52:21 and
completed at 01:53:16 with Result=success. Its actual report includes the shared
subreport: eight emissions inspected, seven legacy undeclared receipts withheld
from new scoring, one v2 emission recovered, zero invalid originals and zero
shared targets/scores (no eligible minute-30 issue has yet been published).
Legacy work used all 48 observation attempts. The aggregate allowance stayed
unchanged. `NATURAL_MONITOR.json` retains the actual report identity and counts.
This verifies natural queue integration, not mature shared outcome scoring.
The observed full legacy allowance also makes fair allocation/backlog behavior
an explicit remaining requirement before sustained shared scoring is claimed.


## Fair allocation and discovery correction (source only)

The first natural run used all 48 legacy attempts. The callback now recovers
shared work once, detects mature due targets under the exact scoring scope, and
reserves up to eight attempts for them. Legacy receives the remainder; shared
can borrow unused legacy capacity afterward. Without due shared work, legacy
retains the full allowance. Tiny/zero allowances and preview remain bounded.
The combined reported attempt count is still validated against the original
allowance. No score population, observation cutoff, model, timer or resource
limit was changed by this correction.

Recovery's default bounded pass is 32 receipts, because the existing publisher
can create up to 24 partial/final confirmations per hourly monitor interval.
The previous eight-receipt discovery rate could fall behind even though only
one issue per hour is sampled. Original state/weather validation is preserved
for every recovered receipt; no source-validation shortcut was introduced.
An isolated-queue run over all 30 actual retained receipts completed in 12.392
seconds under the original outcome-worker 256–512 MiB / 24-task / 120-second
wrapper: six v2 recovered, 24 legacy undeclared, zero invalid, no observation
reads and no operational-store change. RECOVERY_CHECK.json is retained under
`artifacts/shared-weather-fairness-20261101.local/`.

The final affected queue/callback/full-monitor/legacy run passed 62 checks plus
20 subtests in 40.85 seconds under unchanged test limits. Saturated legacy work,
due versus not-due shared targets, zero/tiny allowances, one recovery pass and
preview behavior are covered. This does not yet establish installed fairness,
long-running backlog stability, mature real scores or complete retention.


## Isolated outcome-only fairness selection

The fairness patch was isolated from deployed d863b83 in its own worktree. Only
shared_weather_queue.py and monitor_worker.py differ at runtime; native model,
thermal trace, policy and publisher sources were excluded. All 14 focused worker
checks passed in 4.94 seconds. Initial inherited group-writable source modes
failed the unchanged immutable-source guard; correcting isolated checkout modes
restored the full workload. The installed weather runtime remained identical.

At 02:02:57 UTC the existing idle outcome owner selected immutable
f69918bfdd937193f98f6cd5f2c62d88e279ce84. Original resource arguments, effective
budget properties, hourly timer definition and active timer were verified.
Publisher d863b83, native models, profile/admission files, UI and all replay roots
were unchanged. Evidence: `artifacts/shared-weather-fairness-20261101.local/ACTIVATION.json`.
Natural eligible-target allocation, actual mature shared scores, sustained backlog
and source reversal remain pending; installation is not proof of those effects.


## First eligible operational declaration

At 02:33:55 UTC, both original partial/final confirmations of issue
2026-11-01T02:30:15 UTC passed immutable state, weather custody, original-clock
and exact target-policy validation. Each retained 439 actual published points
and the same 37 predeclared targets. These confirmations are not independent
forecast samples; the queue deduplicates their original issue/row/policy.
Evidence: `artifacts/shared-weather-outcomes-20261101.local/ELIGIBLE_DECLARATION.json`.
This proves actual eligible declaration, not mature labels or scores. The existing
minute-52 outcome owner must naturally demonstrate due-target allocation and
actual mature scoring; backlog, retention and reversal gates remain open.

## First natural fairness-source run

The selected f69918b outcome owner ran normally at 02:52:16–02:53:21 UTC and
exited successfully. Its actual report inspected 32 original confirmations,
recovered 16 v2 records and recognized 16 undeclared legacy records. Deduplication
left 37 shared targets pending. No shared target was mature during the run, so
reserved/shared attempts and new scores were zero; the legacy owner used all 48
existing attempts. This verifies natural recovery and correct no-due allocation,
not fair reservation under load or mature shared scoring. Original report bytes
and the bounded summary are retained in
`artifacts/shared-weather-fairness-20261101.local/NATURAL_REPORT.json` and
`NATURAL_MONITOR.json`. The next due-target, backlog and retention gates remain open.

## First mature operational score and remaining report/discovery work

The normal 03:52:58–03:53:51 UTC outcome run retained one real shared score for
the predeclared 02:30:15 issue / 03:00 temperature target. Actual observation
availability was 03:53:29.332143 and assessment 03:53:29.341695. Original forecast,
predeclared membership, acquired observation and immutable score identity passed
independent exact replay through the frozen f69918b source. No observation was
reacquired, model inferred/retrained or expiry renewed. The measurement cohort
matched; physical calibration remained unqualified.

Observed temperature was 5.3°C. Raw absolute error was 1.362622°C and local-model
absolute error 2.538563°C: the local correction was worse on this one point. This
is not a skill/coverage qualification or model-promotion result. The original
score remains `65d9a0bce97b59d477fb08e85fa9b1e82bec4f8451324c25606e5792c2853a91`.
Private originals/replay are in
`artifacts/shared-weather-first-score-20261101.local/`.

The callback reserved eight shared attempts while legacy work was due; actual
counts were 40 legacy plus one shared, 41 total under the existing 48 cap. The
top production report's observations-attempted field is the combined count,
not another legacy-only count. Pending shared targets remained 36. This proves
natural due-work reservation and one actual score, not sustained throughput.

The outer performance identity is valid and the immutable score replays exactly.
However, the nested production report retains its pre-enrichment checksum after
the callback appends shared results/changes the total count; its current combined
body therefore does not match that nested checksum. Aggregate timestamps also
reflect the earlier assessment/legacy phases and need explicit availability review.
These derived-report issues must be fixed without rewriting original scores.

Discovery also still rotates over hash-sorted filenames including known records;
valid undeclared v1 receipts are revisited rather than remembered as completed
recovery work. The observed run inspected only two tail records despite its
32-record bound. It eventually wraps, so this is not a claim of permanent cursor
loss, but bounded discovery is not yet proven sustainable as the archive grows.
Complete unknown-record recovery, report identity/timing and unused allowance
accounting under the existing DB/attempt/resource bounds before closing S20 or
retiring independent consumers.

## Natural compact report verification, 05:52 UTC

The naturally scheduled outcome run on isolated `8c1e5ff8cd40ed5ea6adddab60fec5cf99ec740f` started at 05:52:21 and exited successfully at 05:53:29 UTC. The compact summary and outer report identities both validate; source aggregate identity is retained separately. Original aggregate assessment/completion are 05:53:06.282698/05:53:12.096475 UTC, with no renewed assessment clock. The original first score's literal SQLite body bytes match the retained original exactly.

The run used 45 observation attempts under the existing 48 cap, including five shared attempts. It added three shared scores, for seven total; two outcomes were missing. Recovery inspected 32 unknown receipts, with 21 declared and eleven undeclared legacy records, zero invalid. Scope remained c678059b5ea3947fac8db20b439f3aed8c9b9e5c747e58ea8865c073253142d7. The pending count of 143 includes future work and does not alone establish an overdue backlog or sustainable service rate. No calibration, skill, coverage or promotion claim follows from these seven scores. Dependency-aware retention and sustained queue behavior remain open. Exact report and verification are private in `artifacts/shared-weather-recovery-20261101.local/compact-report-rollout/`.
