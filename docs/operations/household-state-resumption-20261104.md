# Shared household state: resumed work, November 4

The revision-4 package remains the specification. Implementation already exists
in `.worktrees/shared-household-state-20261031`, not in the dirty main checkout.
This continuation is isolated in `.worktrees/shared-state-retention-resume-20261104`
on `feature/shared-state-retention-resume-20261104`, based on `43c1d8c`.
It carries the five unfinished archive lifecycle/scan files forward with their
original byte identities recorded in the evidence directory. Their originals
were preserved, including the uncommitted catalog changes.

## What remains

The inherited OpenSpec checklist has 963 completed and 273 open entries before
this continuation. These include repeated historical follow-ups and the 23
original milestone boxes; they are not 273 independent new features. All
S00–S22 milestones retain acceptance gaps. The inherited requirement ledger is
`/home/sat/earthship-ui/.worktrees/shared-household-state-20261031/reports/shared-household-state/REQUIREMENTS_STATUS.json`; its per-task assessments are historical,
not a fresh verification of every claim.

The next work falls into these acceptance groups:

| Work | Required evidence still outstanding |
| --- | --- |
| S00–S04: sources and history | Complete dynamic Item/rule/service/API consumer inventory; actual action/outcome imports; qualified charge episodes and feedback/commissioning mappings. Receiver timestamps remain distinct from unknown physical measurement clocks. |
| S05–S09: common forecast ownership | Finish source/model selection and actual numerical-owner consolidation; complete backend consumer migration, fault acceptance and same-parent parity. Preserve current telemetry and alarms independently. |
| S10–S14: learning | Integrate retained serving vectors and complete observed charge/storm/action episodes; finish H01–H06 comparative decisions with chronological folds, matched coverage and ablations. Existing rejected or limited diagnostics do not close these milestones. |
| S15–S18: scenarios and advice | Real coupled nonbaseline adapters, approved policy and arbitration, feedback/what-if acceptance and qualified 72-hour storage/load/thermal support. Longer weather/PV coverage does not qualify multiday storage. |
| S19–S21: migration and retention | Complete algorithm/rule/scorer handoff, consumer-root census and coordinated reader coverage, explicit retention lifetimes and recovery; retire old writers only after parity and rollback. |
| S20/S22: operation and closure | Verify normal admitted learning, sustained scoring/publication, bounded resource results, staged rollback and the complete Q01–Q34 evidence package. Physical commissioning, predictive skill and action effects remain separate claims. |

An unavailable physical effect is a valid reported limitation; it does not
substitute for missing evaluator software or missing comparative experiments.
No milestone has been closed by this continuation.

## Recovery status reconciled

The earlier archive incident and approval-boundary documents describe an earlier
checkpoint. They are superseded for operational recovery by these retained
records in `artifacts/shared-archive-recovery-release-20261104-v2.local/`:

- `USER_APPROVAL.json`: explicit approval at 17:01:49 UTC of the guarded recovery
  and temporary 2-to-4-GiB archive budget, with models/compute/originals preserved.
- `FULL_CONTROLLER_QUALIFICATION.json`: the subsequent guarded rehearsal.
- `activation-attempt-4/SOURCE_ACTIVATION_READBACK.json` and
  `PAIRED_ACTIVATION.json`: selected native/writer source `4c16de3`, at 17:38:50 UTC.
- `activation-attempt-4/FIRST_NATURAL_WEATHER.json`: fresh 17:40:15 issue,
  whole-root confirmation, matching projection and daily HTTP 200.
- `LIVE_WEATHER_BROWSER.json`: Home/Weather at both supported tablet sizes,
  with no page errors, mutation requests or overflow. Its resource counters
  include memory-limit events; it is functional browser evidence, not proof
  of zero resource pressure.

This continuation performed no installation, restart, model selection or budget
change. At 18:01:14 UTC, a fresh read-only sample verified selected producer
`4c16de3428ba3aad2975d5abd0979379cb34def1`, exact archived/current state equality,
its whole-root confirmation, an unexpired 17:55:15 forecast, all eight reported
components available, and HTTP 200 on both household-state and daily-PV routes.
The HTTP state matched the sampled immutable state exactly. These are bounded
observations, not indefinite availability or a new numerical replay.

At 17:59:50 UTC, archive health measured 2,173,791,034 bytes in 11,366 objects,
with 2,121,176,262 bytes and 5,018 objects remaining under the selected 4-GiB /
16,384-object limits. Object headroom is finite even when byte headroom exists.
No retention duration or sustainable collection rate can be inferred from this
single sample. Reverting to 2 GiB would already place usage above that ceiling.

## Source work and verification

The inherited explicit lifecycle proposal binds only registered original
publication/confirmation clocks. Unregistered records retain unknown lifetime.
Confirmed state/marker pairs stay together through dependency-aware planning.
The planner continues to report no execution authority, no selected lifecycle
policy and no complete live consumer inventory. No deletion implementation or
production collection has been added.

Segmented capture retains literal file/directory and parser-source signatures,
checks complete namespace coverage and root-pointer classification, and rejects
changed or incomplete inputs. The new `household_state_archive_audit.py` exposes
bounded health or optimistic catalog inspection. It uses the existing owners
and resource launcher; it never acquires a provider, invokes a model, selects a
policy, or holds a publication lock across catalog parsing. New private output
must be outside the original archive. A failed read does not create a successful
report or partial catalog.

The affected source suites pass 129 collected checks. The first updated run
had four refusal-message assertion failures; the final run preserves the
existing `changed` refusal wording and passes. Duplicate imported publication
cases in the newly added suite were removed from test discovery. The separate energy/thermal/partition/audit consumer suites pass 52 collected
checks in 72.61 seconds. Their initial missing-fixture import and immutable-source
mode errors were resolved in the disposable worktree, preserving every production
guard. Exact commands/results are recorded in `TEST_RESULTS.md` in the evidence
directory. Frontend/build/browser tests were not rerun for this
Python-only observational change; prior browser evidence is identified above.

A single 60-second-bounded optimistic production catalog attempt refused with
`archive namespace changed or incomplete` when live publication advanced. It
held no lock across parsing, changed no archive bytes and produced no catalog.
This is an expected concurrent-write refusal, not complete live catalog
qualification. No retry, service quiescence, quota change or collection was used
to force success. Complete stable inventory, live consumer coordination,
approved lifetimes, crash/recovery and collection remain open.

## Reproduce

Use the verified interpreter and existing admission launcher. From this worktree:

```sh
PYTHONPATH=openhab/scripts:openhab/scripts/weather_learning/tests:/home/sat/Solar_PV/analytics/src \
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 scripts/run-household-job.py \
  --minimum-mib 256 --preferred-mib 512 --tasks 24 --seconds 90 -- \
  /home/sat/earthship-ui/artifacts/weathernext3-capabilities.local/supported-environment-20261023T060710631462Z/bin/python3.12 \
  openhab/scripts/household_state_archive_audit.py \
  --store /home/sat/.local/state/household-intel/shared-state \
  --maximum-store-bytes 4294967296 --mode health \
  --report-directory /tmp/shared-state-health-NEW
```

Choose a new output directory each time. `--mode catalog --segment-objects 128
--seconds 60` attempts a complete optimistic inventory; concurrent mutation or
deadline expiry refuses the result. The explicit quota is an observation input,
not an instruction to alter the installed quota. The audit does not establish
external-root completeness, numerical replay or collection eligibility.

Evidence: `/home/sat/earthship-ui/artifacts/shared-retention-resume-20261104.local/`.
The review report and machine-readable continuation status are also under this
worktree's `reports/shared-household-state/`. Source-only work is reversible by
leaving this branch unselected; no operational rollback is needed.
