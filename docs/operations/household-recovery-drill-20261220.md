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
