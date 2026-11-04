# Temperature receiver context and native observation identity

The retained native temperature rows contain values, receiver receipt clocks,
source availability/expiry and source/hardware epochs, while explicitly leaving
the physical sensor measurement clock unknown. The prior common history
correctly omitted those physical fields. That omission did not mean the native
thermal input history or predictions were absent.

## Typed binding

`bind_receiver_temperature_context` interprets the exact original snapshot
under its existing decoder boundary. Its derived fields use distinct semantic
keys: `thermal/hallway/air_temperature/receiver_proxy`,
`thermal/mass_proxy/temperature/receiver_proxy` and
`weather/outdoor/air_temperature/receiver_proxy`. The wall sensor remains a
mass proxy, not measured whole-building thermal mass.

These fields are **derived estimates**, with receiver-first-observation time,
original availability/expiry and explicit source/hardware/mapping epochs. They
do not fill the unknown physical measurement clock. Every original physical
field remains unchanged. Unknown mappings are not guessed; unqualified or
unknown-epoch context stays unavailable. Rebinding a different original is
refused. No Item, sensor, database or provider is queried by this adapter.

The existing opt-in history path passes the already decoded source snapshot
to this binder. The temporary enriched snapshot feeds history only: it does
not replace the operational physical snapshot or frozen numerical inputs.
Ordinary calls without the original-context argument retain prior behavior.
Expired/future context is omitted without fabricating a disconnection event.
Measured thermal target builders continue to reject these derived estimates;
an explicitly registered predictive feature retains estimated-input provenance.

## Versioned native event identity

History fact v2 adds `native_observation_id`, bound to semantic key, source
epoch, native event clock, evidence kind, unit and correction predecessor. A
new query wrapper around that same event retains the first immutable fact,
its actual interpretation clock and original source reference. Changed values
or expiry at the same identity are refused; later delivery cannot backdate
availability. A distinct native observation or source epoch remains distinct.
Explicit corrections retain the previous original.

V1 fact bytes and identity behavior are unchanged. No database schema migration
or new table is needed; the existing rebuildable source-key index handles both
versions. Old immutable readers are not claimed to understand v2. Consumers
that read the new keys must use a v2-capable source before production ingestion
is selected; historical v1 replay remains separate. Collection/retention
authority is not expanded.

## Qualification and release boundary

The missing identity/binding APIs first produced collection errors, retained
without claiming test execution. The native-identity/history group then
passed 29 tests and six subtests; the first integrated context/history group
passed 47 tests and six subtests. Handoff/physical-driver/features/episodes
passed 84 tests and 11 subtests. The final focused receiver/history/features/
episodes group passed **95 tests and 19 subtests**. Groups overlap and their
counts must not be added as a unique total.

A real retained-original qualification imported three receiver contexts into
a new isolated audit history. It preserved physical snapshot bytes, original
clocks, first interpretation and every original file on repeated ingestion.
Read-only reopening produced identical rows. The newly interpreted facts were
not visible as of the historical forecast issue. No model was fitted/executed
in this retained-data audit and production history was untouched.

The coordinator manifest review reproduced two missing-dependency failures.
Its source profile now explicitly pins the history owner/interpreter, receiver
helper and shared source/field adapters. An initial profile-suite attempt
correctly refused the new helper's group-writable mode; its mode was corrected
to 0644 without weakening the guard. The combined corrected suite later
reached its original 90-second scope limit before a final report; it is not
counted as a passing suite. Independent complete file groups retain the same
limits and are verified separately.

All evidence is private in
`artifacts/shared-receiver-context-20261104.local/`, including the original
failed reports, `FINAL.xml`, `INTEGRATION.xml`,
`RETAINED_CONTEXT_QUALIFICATION.json` and `RUNTIME_COMBINED_TIMEOUT.json`.
A fresh reviewed component source-profile binding, complete package/runtime
qualification and staged rollout are still required. Production remains on
8cf4fde with unchanged fitted model, schedules and limits. This does not close
S02/S03/S10 or the full plan, qualify physical sample clocks, or provide
confirmed action labels.


The corrected complete profile/intake/preparation group passed **50 tests in
64.59 seconds**. The complete retained-original file then passed **17 tests in
39.74 seconds**, including independent numerical replay and unchanged original
input/selection refusal paths. These independent file groups cover the same
67 cases as the timed-out combined invocation; neither raised its 90-second
limit. `RUNTIME_INTAKE_FINAL.xml` and `ORIGINALS_FINAL.xml` are the passing
receipts. The new exact dependency pins and helper-drift refusal are included.


## Clean release source

Signed integration commit `50c361c` contains the receiver-context/history work.
A separate release worktree,
`.worktrees/shared-receiver-history-20261104`, is based on the actual selected
8cf4fde source and signed as `9dc0a1d698ad0971203168ecc769c2cf590f3f12`.
Its declared port contains eight production files and seven affected test
files. All other tracked content equals the selected baseline, preserving
its late-query, history-custody/cache and installation fixes. The port also
carries the previously qualified feature-label chronology and learning-policy
eligibility guards. New isolated checkout modes match tracked 0644/0755 modes;
no live checkout or immutable package was normalized or edited.

The clean release source passed **104 tests and 20 subtests in 2.45 seconds**,
covering receiver/native identity, read-only/history ingestion, shared features
and learning, demand and charge comparisons. `SOURCE_PORT_REVIEW.json` and
`SOURCE_PORT_PACKAGE.json` pin every ported file, authority and exact baseline
delta; `COLD_SOURCE.xml` is the clean-checkout receipt. Separate full cold
profile/intake/original rechecks and package qualification remain pending.
No fitted model, production source, service definition or timer was selected
by creating this release worktree.


## Prepared package and rollback qualification

The clean release passed its complete cold profile/intake/preparation group
(50 tests, 64.696 seconds) and original/replay group (17 tests, 39.624 seconds).
The unselected package contains 588 source files, preserves all 63 historical
selections and the incumbent, and retains the exact fitted model and original
configuration. No history retirement proof or omitted rotation was needed.
The reviewed component profile changes only its runtime source identity;
weather, conditioning and fitted-model profile fields remain unchanged.
Its real family was prepared in 38.60 seconds. Production remains on 8cf4fde.

An isolated copy of actual retained history proves that the exact old 8cf4fde
reader supports healthy index metadata and existing v1 appends, but refuses an
index rebuild containing new v2 originals. The staged v2 reader recovers the
same index while preserving every original file. Source rollback after v2
production ingestion therefore requires the prepared old-writer configuration
with only `--shared-history-store` withdrawn. The ledger stays retained for
restoration with a v2-capable reader; ordinary old forecast operation remains
available. No production rollback, ledger rebuild or source selection was
performed by this qualification.

Private package receipts are in
`artifacts/shared-receiver-release-20261104.local/`: `STAGING_REPORT.json`,
`RUNTIME_CONTEXT_REVIEW.json`, `FAMILY_REPORT.json`, `COLD_PROFILE.xml`,
`COLD_ORIGINALS.xml`, `LEDGER_ROLLBACK_QUALIFICATION.json`,
`PAIRED_WRITER_PLAN.json` and `ROLLBACK_WRITER_PLAN.json`.
Sealed tests, full resident-controller rehearsal, guarded activation and
natural ingestion remain distinct pending gates. All original limits,
schedules, model identity, physical-clock semantics and full-plan acceptance
requirements remain unchanged.


The sealed package subsequently passed 57 receiver checks (0.933 seconds),
161 recovery checks (30.146 seconds) and 100 handoff checks (70.999 seconds).
Each run verified critical imports from the sealed stage, all 588 original
source pins afterward, and zero memory/task limit events. The 83-check native
history result is inherited from its unchanged pinned source, not a fresh test
execution. A separate full-controller rehearsal is now required; these suites
alone do not prove installation or natural ingestion.


The exact staged component, weather and conditioning runtime owners passed a
separate cold verification. A scoped installed-user-unit census found one
explicit shared-history consumer: the paired writer. Candidate owner callsites
are recorded in `V2_CONSUMER_INVENTORY.json`; this is not the full S00 inventory.

The full resident-controller/staged-worker rehearsal passed under unchanged
512 MiB, 24-task and 600-second outer limits. Its worker completed in 78.678
seconds; total scope peak was 248,840,192 bytes, with zero memory/task limit
events. The eight-step real family benchmark and both cold checks passed in
19.310 seconds. All 63 historical selections were retained, so the derived
retirement proof is explicitly null. The original opportunity gates and
private 75-second warm cutoff remain unchanged.

External owner `78018595430f4a3c9afc32d26985b78e` restored the selected old family,
terminated, and restored the timers. The rehearsal did not install or select
the package. `FULL_CONTROLLER_QUALIFICATION.json` pins the exact reports and
operator scripts in `reserved-selected-family-rehearsal/`. Actual guarded
activation and natural v2 history ingestion remain separate gates.


## Actual guarded activation

The paired native/writer activation completed at **13:42:19 UTC** on November 4.
The selected source is `9dc0a1d698ad0971203168ecc769c2cf590f3f12`, deployment
`15fd1a8ecc0dd00ae8e1103757beb973f8600a29da7bb84fe8fd8fa261c486e3`.
The original fitted model `fd31c556...` is unchanged. The actual process group
peaked at 224,550,912 bytes with zero memory/task limit events; original caps,
opportunity gates and production cutoff were preserved.

Reservation owner `edf7594ea06942389dfa62fa2da12814` restored and terminated;
the publication path and serving timers are active. At 13:42:33 UTC,
post-activation checks confirmed the matching common-capture/writer context,
normal learner and full owner template source binding, unchanged original
configuration/resource properties and unchanged retry bytes (two attempts).
No learner was started manually and no fitted-model selection changed.
`PAIRED_ACTIVATION.json`, `PAIRED_RESOURCE_AFTER.json`,
`SOURCE_ACTIVATION_READBACK.json`, `ENTRY_POINTS_ACTIVATED.json` and
`POST_ACTIVATION_VERIFICATION.json` retain these distinct claims.

Natural post-activation v2 ingestion and the next normal learner operation
remain pending. The prepared old-reader rollback requires optional history
withdrawal after any v2 write; no rollback execution is claimed. The complete
S00–S22, scientific, consumer-retirement and multiday gates remain open.


## Genuine natural operation

The first new numerical origin was **13:45:15 UTC**, confirmed in shared state
`ad8b42cb520c9f6b3a0b79d5af55044d31e9c8e7b8616d30a77948b7d942b4ac`
at 13:46:14.559802 UTC. All nine products and all component statuses were
available, with the original thermal artifact unchanged. The initial thermal
query was 24.999922 seconds before issue; thermal handoff was 28.611244 seconds
after issue, preserving original expiry margins of 11.142375 seconds for air,
13.239338 for mass proxy and 50.468931 for outdoor. These handoff clocks remain
distinct from the later combined publication clock.

The actual history contains three distinct v2 receiver-context facts for that
issue. Read-only original reconstruction verified their stable native identity,
first interpretation, values and original expiry. Physical snapshot fields and
unknown physical observation clocks remain unchanged. No numerical inference,
production history write or model fit was performed by the verification job.
`FIRST_NATURAL_PREPARATION.json`, `FIRST_NATURAL_COMPONENTS.json`,
`FIRST_NATURAL_SOURCE_CLOCKS.json` and `FIRST_NATURAL_CONTEXT.json` retain the
separate publication, numerical availability, clock and context claims.

The unchanged scheduled learner invocation at 13:50 UTC was genuinely observed
and terminated with exit 75: shared resource headroom was currently reserved.
Its journal records 4,673,937,408 available bytes, the original 3,221,225,472-byte
reserve and 6,442,450,944-byte pool limit. No fit or model promotion occurred.
`NORMAL_LEARNER_1350_OBSERVATION.json` and its original journal retain the exact
invocation and admission report. No service was started manually, no failure
counter was reset, and no timer or resource ceiling was changed. Successful
admitted normal retraining and all remaining full-plan acceptance work remain
open; observing a refused invocation is not completion of that workflow.


## Checklist reconciliation at 19:50 UTC

The independent read-only milestone audit verified the original sealed
57/161/100-test results, every controller-report byte pin, resident-controller
completion, actual matching source/writer activation and first natural
three-fact v2 ingestion with all nine products. This closes the two historical
checklist entries for sealed/controller/activation/ingestion work. Their
remaining-scope clauses preserve all other requirements; they do not require
claiming that those requirements are complete.

Evidence is in
`artifacts/shared-checklist-reconciliation-20261104.local/RECEIVER_MILESTONES.json`
and its verification script. These are verified historical 9dc0a1d milestones,
not a claim that 9dc0a1d is the current selected source or that a new activation
occurred. Successful normal learner/scorer operation, current serving
integration, original rollout gates and full S00–S22 acceptance remain separate.
