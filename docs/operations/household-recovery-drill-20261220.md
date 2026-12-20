# December 20 HOME writer recovery drill

The last managed release held the score timer at 17:50:18 UTC, recorded
its intent at 17:51:33 and recorded restoration at 17:53:01. Its completion
receipt matches the bound candidate deployment and all eight coordinated
triggers. The transaction is spent. Do not restart it or overwrite its
evidence. The ninth active link in the broader service review falls outside
this transaction.

## Failure reproduced offline

The transition used exclusive creation directly at the final journal path.
If the process dies while it is writing the full intent, the score hold can
already be in effect. The partial intent then selects the full recovery
branch, where parsing fails before the score timer restarts. A truncated
completion file also caused recovery to exit without checking its contents.
Completion is normally written after restoration, so a partial completion
alone does not establish an outage. Neither failure was observed on HOME.

## Source repair for the next transaction

Use [the journal module](../../scripts/household_recovery_journal.py) in the
newly bound controller package. Include its digest in the helper manifest.
Use publish for the score hold, intent and completion records in the private
operation directory. It flushes a private file before creating the final
name with a same-directory hard link, without replacing existing evidence.
An interrupted write can leave a private pending sibling. Ignore these
siblings when deciding which branch to recover. Never promote a pending file
by hand. A directory sync failure propagates even if a complete file became
visible. Check the actual committed record before deciding how to recover.

Before returning early for completion, require the hold record and validate
the receipt with completion, using the exact binding, selector packet and
ordered trigger map. The score-only case requires the absence of a full
intent. A malformed record requires investigation. Do not silently declare
success, overwrite the evidence or start another issuer. Keep the independent
managed recovery, trigger drain, original pair checks and native selection
readback. A historical receipt cannot verify current service health.

## Verification

Run the six file tests on Linux from the repository root.

    python3 -B scripts/test_household_recovery_journal.py

The tests cover concurrent-name refusal, score-only versus full completion,
malformed and mismatched receipts, write and sync failures, and terminating
a disposable child immediately before and after the link.

The private HOME recovery drill used the actual score-window binding
45bdc73c and controller transaction source 855681bd. It isolated the recovery
branch, trigger implementation and guarded selector exchange. The original
selector bytes were copied into disposable directories. The service manager,
native selection and final pair verification were simulated. Original
trigger definitions and both deployment digests were checked read-only.
The candidate replaced the journal writer and added receipt validation.
The retained replay script checks the drill manifest and runs under the
existing admission launcher without network access.

| Candidate drill | Cases | Result |
|---|---:|---|
| Every active subset of eight triggers on each stable side | 512 | Restored all eight |
| All three-selector combinations, triggers stopped, each native selection | 16 | Converged to selected side |
| Interrupted stops, starts, exchanges, reload and verification | 42 | Recovered on retry |
| Unknown selection, foreign selector or failed pair verification | 6 | Refused, triggers stayed stopped |
| Malformed completion evidence | 2 | Refused |
| Hold and intent boundaries, including changed selection | 8 | Five score recoveries, one full recovery, one untouched group and one refusal |

These are separate matrices, not their Cartesian product. All 586 results
matched expectations. The drill did not launch a second writer, restart
systemd, exercise a host power loss or run a live reverse transition.
The repaired journal is tested source for the next release transaction.
It has not been installed into any running service.

At 18:50:49 UTC the effective route check found one configured issuer across
19 units. The shared readback, openHAB projection and five served forecast
views agreed on the 18:45:15 issue with its 19:00:15 deadline. This is an
ordinary availability check. Q30 still requires verification of the full
reversal, original clocks and live protections across an actual handoff.

## Follow-up with the user service manager

Use `recovery_phase` before choosing the recovery branch in a newly
qualified operation. Call it after verifying the supervisor, binding and
packet, once the interrupted writer is quiescent. Pass the operation
directory, the bound digest, the original managed service name, the
selector packet and the ordered trigger map. Reuse the original service
name even if an investigator is reading historical records.

| Return value | Meaning |
|---|---|
| `idle` | No committed hold, intent or completion. Ignore pending siblings. |
| `score` | The score hold exists. Verify the previous selection and restore the score timer. |
| `full` | A linked intent exists. Drain triggers and check the actual selection before aligning and restoring. |
| `complete` | The historical completion matches its required predecessors. Check current health separately. |

Refuse inconsistent records. In particular, a valid completion cannot
excuse a hold from a different unit, a different protected issue in the
intent, or an inspection from another selection. A missing
intent must be distinguished from a damaged file or dangling link. Keep the original
supervisor, selection and resource checks in the caller. This helper
does not grant permission to start a service.

Eight journal tests passed with `python3 -B scripts/test_household_recovery_journal.py`.
The retained production transaction also classified as complete in a
read-only check. A separate HOME trial used transient user services with
real `ExecStopPost` and a network-isolated sandbox. Its initial startup
failed to import a module before any interruption. Supplying the release
module paths explicitly fixed the fixture. The production dispatcher
sets those module paths itself.

Each trial killed its own Python process at one of 13 points. The sandbox
exited 137. The manager invoked cleanup in the same service invocation.
The existing receipt check and the new linked check each ran all 13 cases.
The table gives counts per run.

| Last step or interrupted operation | Expected result | Cases |
|---|---|---:|
| Before linking the score hold | No action or receipt | 1 |
| Score hold visible, score paused, or intent still pending | Score-only restoration | 3 |
| Intent visible, triggers paused, writer or owner exchanged | Previous selection | 4 |
| Candidate selected, learner exchanged, triggers restored, or completion pending or linked | Candidate selection | 5 |

All 26 runs ended with the expected selector bytes and eight simulated
triggers active. Repeating recovery caused no further manager changes.
Only the transient supervisor, forced process exit, file exchanges and
journal operations were real. The household manager, trigger states,
native selection and pair verification were simulated. No production
writer was stopped. Restarting the manager itself, loss during cleanup,
cold verification and a live reversal remain outside this test. The
new helper still needs binding and qualification in a fresh package.

## Subsequent production switch on December 20

A fresh transaction used the linked journal in 6e091ca6. The previously
described transaction remains spent. This follow-up is also complete and
must never be replayed.

**Source.** Private signed serving revision bd02c91f includes the operator
history readers from 579cf640 and dispatch diagnostics from 5ebb582b with
HOME's existing launcher arguments. Controller 13df56c0 preserves the
prior controller changes. The solar runtime fingerprint includes four
changed files, so the candidate profile binds their new digests. The fitted
model and authorization policy stayed unchanged. The weather owner and
all 81 protected and 21 native runtime files matched the incumbent.

**Qualification.** The candidate passed 189 tests. The first staging job
stopped when a monitored memory counter changed. Its partial files were
excluded. A separate 640–768 MiB staging job succeeded inside the original
admission pool. Both controller directions, cold startup, four alignment
rehearsals, ten installed definitions, 38 historical scoring references and
the managed preflight passed. Production budgets stayed unchanged.

**Installation.** The score timer paused at 19:30:18 UTC during an ordinary
dispatch. The 19:30:15 issue passed the pre-switch readback. The controller
recorded intent at 19:31:33 and restored all eight triggers at 19:33:01,
133 seconds before the next issue. The installed learner check returned
bd02c91f. The broader 19-unit check found one forecast issuer, nine active
trigger routes and two parked observation routes.

**Live observation.** The pre-switch forecast retained its 19:45:15 expiry.
The new dispatcher reported publication on the first scheduled attempt.
The 19:35:15 issue matched the capture, preparation and confirmation chain,
openHAB and the energy, storage, daily, hourly and thermal views. Each
carried the 19:50:15 source deadline. These checks cover one ordinary issue.

No live reversal, manager restart or human response import occurred.
Before importing feedback, verify the journal origin and qualify a rollback
reader that understands the new records. Keep the prior release and
originals. A reversal requires a fresh transaction against the then-current
selection, paired controller and matching solar profile. Preserve all
historical scoring routes, source clocks and independent equipment policy.

## Advisory continuity at the switch

**Observed on HOME.** Confirmed generations 24793 and 24795 had a thermal
suggestion. Generation 24794 used a new physical snapshot with the still
valid 19:30:15 UTC forecast. Their code revisions differed. Replaying the
comparison correctly withheld the suggestion. The recorded advisory gave
only the general scenario reason. These records establish what the server
issued. They cannot establish that someone viewed or followed the advice.

**Source change.** When an enabled baseline comparison detects a different
configuration or sensor identity, retain that reason for the presentation
server. Leave suggestion selection, critical battery precedence, original
expiry and equipment permissions unchanged. Older records replay with
their original reason lists. The server derives no new explanation for
already published records.

**Offline checks.** The new reader reproduced all three original reports.
Evaluating the same inputs as new advice changed only the reasons and
content ID of 24794. A separate copy with explanations withdrawn reproduced
all three reports both ways. Focused tests passed (84 Python tests and two
subtests including the hallway profiler, 10 server label tests). The
withdrawal tests check both manifest directions, the independent battery
deadline, and rejection of a mixed old coordinator and new reader.

**Deployment and reversal.** This change was outside the 19:33 selection.
Qualify both signed reader builds with the matching controller and solar
profile before enabling new publications. The explanation withdrawal build
changes only EXPLAIN_THERMAL_TRANSITIONS to False in advisories.py, leaving
INCLUSIVE_AGE_DEADLINE true. Verify its digest against the pinned companion
in state_advice_originals.py. Install through a fresh paired transaction,
never edit a selected artifact. After a new publication, use that compatible
companion for reversal because the preceding release lacks the new pins.
Check confirmed replay, original deadlines and all five served projections
after a switch. No production advice was rewritten during these checks.

## Advice release following scheduled learning

**Baseline.** At 19:53:26 UTC the ordinary six-hour learner completed on
bd02c91f. The 19:55:15 issue used the new hallway artifact c093d0526b94.
All five served scopes and the openHAB projection agreed. The installed
selection 96def8920261 had 36 historical routes. Rebase any later switch
on the actual current selection, including its latest scoring history.

**Source and checks.** Backport bb9268f8 to the installed server and
writer trees. UI source 030b6fc3 changed only the household advice
presentation file in the 231-file package. The browser audit, assets,
release mode and 89 browser source files matched. Ten label tests, loopback
admission, service smoke checks and rendering both isolated peer records
passed. For each writer, 73 focused tests, two subtests and nine common
weather and thermal integration cases passed. The forward integration
cases ran in batches after a time limit interrupted the combined run.
Both readers replayed the retained originals and each other's isolated
transition records. Both signed controllers verified the actual incumbent
and their candidates. Both cold starts and ten service file comparisons
passed. Four simulated interruption cases passed before the managed probe.

**Installed.** The UI process changed at 20:11 UTC. The environment was
preserved, with six forecast scopes verified alongside the battery and
advice readbacks. The managed writer transaction recorded intent at
20:21:33 UTC and restored all eight triggers at 20:23:01. The installed
source 9a9b1869 and controller 4953c88b retained the selected model, its
runtime, scoring routes, observation policy, shared capture and solar
profile. The 20:20:15 forecast remained available until the follow-up
check with its original 20:35:15 deadline. The assembly optimization in
41f9aded belongs to the protected model runtime and was excluded.

**Rollback.** Use the UI selection helper's rollback action only while its
owned drop-in is still selected and baseline files match. For the writer,
retain the qualified withdrawal source 5b167094 and controller 620c413c.
Restage them against the then-current model and selector files, preserve
all historical routes and recheck both signed controllers, cold start,
handoff files, continuity and the guarded recovery transaction. The two
candidates were staged from the same incumbent. The old withdrawal stage
cannot be activated directly after the forward switch. A future release
must retain the ability to replay both sets of records.

**First post-switch issue.** At 20:25:35 UTC the presentation endpoint
matched generation 24814 and explained the configuration change while
the previous issue was still current. At 20:26:19 it matched generation
24815 and replaced that explanation with the new thermal suggestion.
Both signed readers independently reproduced both confirmed records.
The 20:25:15 issue matched its capture, preparation and confirmation
chain, the openHAB projection and all five forecast scopes with the
original 20:40:15 deadline. This verifies the served response. Browser
visibility, user acknowledgement, intervention and a live reversal
remain unverified. No equipment command was issued.
