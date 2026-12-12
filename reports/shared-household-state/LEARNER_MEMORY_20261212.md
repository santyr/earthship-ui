# HOME six-hour learner memory and activation, December 12

## Scope and installation

Following the owner's instruction to raise memory appropriately, the
user manager's final shared-graph drop-in for thermal-native-daily.service
now passes 768 MiB as both minimum and preferred allocation to the
existing job launcher. Previously both were 512 MiB. This applies
specifically to the HOME paired serving and controller deployment.
The generic service template is separate from the actual selector.
Future releases must rebase on the loaded drop-in, including this change.

The supervisor remains at 256 MiB. The child minimum remains 256 MiB.
The learner retains 48 tasks, 1,800 seconds and its 120 second admission
wait. No changes to CPU, scheduling, zero worker swap, training cadence,
the 3 GiB host reserve or the 5 GiB high and 6 GiB hard pool limits.

At 20:02 UTC the operation verified the original drop-in digest, paired
controller and serving tree, idle services and existing learner lock.
It exchanged the two field changes atomically, retained the old file
and a byte copy, reloaded the user manager and verified the effective
command, pairing, retry state and next timer. No manual fit or restart.
Private pre-change digest prefix 3e4a1cdf0389 and installed prefix
0aa803f04452. The disk-backed serving revision remained d1414dd9e8ef,
controller 1fb7bfe95b24.

## Admission tests

The production admission module matched the review tree byte for byte.
All 25 budget cases passed, including four new checks for the learner.
The 768 MiB request needs 4,864 MiB available with no siblings and
6,400 MiB with two other 768 MiB commitments. Both include the host
reserve and planned child. Insufficient headroom must still defer.
Increasing this limit can increase admission deferrals on a busy host.

## Natural operation

The 19:50 UTC timer started the learner. It produced the fit and receipt
but failed during activation at 19:55:48. Its worker scope peaked at
512 MiB. The prior family was restored. The first run reported a generic
ValueError. A memory limit event is plausible but unproven. The 19:55
issue still reached openHAB, all five scopes and advice.

Systemd retried at 20:10:48. The kernel enforced 805,306,368 bytes.
Across 767 half-second observations peak usage was 443,949,056 bytes
(423.4 MiB), with no observed memory maximum, OOM, swap or high events.
The task count peaked at 15 in the samples. The retry reused the first
attempt's fit, so this comparison does not establish a full-fit peak or
prove that the memory change alone caused recovery.

Activation succeeded by 20:17:17. The service exited successfully after
one restart, and all eight trigger routes and writer pairing passed.
Next scheduled learner was 01:50 UTC on December 13 (18:50 MST on
December 12). Verify that full attempt separately.

The 20:15:15 UTC issue predated activation and retained its earlier
model. The first later issue at 20:20:15 carried artifact 6f351b337425
for air and mass temperature in the stored state and API. The confirmed
state hash, openHAB projection, five presentation scopes and advice
agreed on the new bundle with a 20:35:15 expiry. Equipment commands
remained disabled. The ordinary score worker retained outcomes at 20:21:35.

## Rollback

Use the private learner-memory-20261212 directory in the December 11
source rollover evidence. Re-read the current selected stage, effective
drop-in, and writer pairing. Use the private return-after-retry.py helper with the paired
interpreter and serving source environment. Its check mode passed
at 20:19 UTC against the post-retry selection and the saved bytes.
Use restore only during an authorized rollback. A later model change
requires another verified witness and rebasing the selection pin.
Require the installed digest to match, an idle learner with its existing
lock, idle dependent services and a safe timer margin. Exchange only the
learner drop-in with the saved 512 MiB bytes, keep the displaced copy,
reload the user manager, and check the effective arguments, current
pairing and timers. Preserve the new model and previous fit records.
Reverting to 512 MiB restores the earlier peak risk.
