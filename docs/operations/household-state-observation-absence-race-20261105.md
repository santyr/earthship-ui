# Observation namespace absence revalidation

The native retraining adapter could miss a newly loaded observation unit when
no observation files or enable links existed. It read manager state once,
then rechecked only filesystem state before returning the ordinary native-only
path. A cached or transient unit can appear without creating those files.
Returning that path would omit observation ownership from the later reservation.

## Source change and tests

`household_native_observation_training.capture_installed_schedule` now rereads
the four fixed manager definitions before returning absence. Both rounds require
LoadState `not-found`, ActiveState `inactive`, and empty fragment/drop-in paths.
Changed manager state raises the existing namespace-change refusal. Resource
guards surround the reads; the closing file/link checks remain in place.
No state is stopped, enabled, reconciled or silently adopted by this discovery.

Sixteen new regression cases introduce late changes in load state, activity,
fragment or drop-ins for each of the four observation units, while files and
enable links remain absent. The original implementation fails all sixteen;
its other 103 controller/retry/schedule cases pass. With the fix all 119 pass.
The additional observation lifecycle and native installation/composition suites
pass 70 cases. The final **189 cases are distinct**, with no failures or skips.
These tests use synthetic manager states and explicitly doubled installation
boundaries; they do not activate a native model or observation schedule.

All test runs use the existing 256-MiB minimum/512-MiB preferred admission,
24-task and 90-second profile. The final controller group takes 2.66 seconds;
the lifecycle group 37.84 seconds. No host reserve/pool, runtime limit or
retry policy changes. These direct pytest records do not include cgroup peak
measurements, so no new memory-peak or zero-limit-event measurement is claimed.

## Read-only host observation

At `2026-11-06T01:14:21Z`, the patched adapter inspected the actual selected
native family. Instrumentation records eight real manager reads: all four
definitions twice. Every definition is absent/inactive with no fragment or
drop-in path. The call takes 0.279 seconds and returns no schedule. The original
native selection remains unchanged across the bounded observation.

This probe creates no reservation and changes no unit, enable link, service,
selector, model, pointer, Item, persistence state or equipment. It qualifies the
current empty-namespace path only, not an installed schedule's real migration
or absence at every future instant. Manager and filesystem reads are bounded
observations; later reservation/activation guards remain necessary.

## Custody and remaining release work

Evidence: `artifacts/shared-observation-absence-race-20261105.local/` contains
before/after/lifecycle JUnit and logs, the read-only probe and exact source hashes,
and the closing verifier. `QUALIFICATION.private.json` SHA-256:
`9a02ccdf901e57eca5b5a1de72df21453889393c0e7b1fba4e2b1e1d9d79bf1b`.
The main and original implementation worktree status/index fingerprints are
unchanged. Existing immutable release packages are untouched and do not acquire
this fix. Fresh source/profile packaging, complete runtime review, compatible
rollback, actual lifecycle activation and natural schedule/Astro delivery remain
open under the existing broad OpenSpec tasks. No full-plan gate closes from
this source correction alone.
