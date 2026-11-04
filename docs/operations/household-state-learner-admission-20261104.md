# Normal learner admission across serving windows

The original 13:50 scheduled invocation and 14:05/14:20 automatic retries
returned admission 75 before a fit. The shared resource guard was working:
future sibling commitments, the host reserve, parent/child budget and pool
ceiling left insufficient conservative headroom at those aligned opportunities.
A four-minute read-only kernel trace captured 47 admissible and 74 deferred
samples for the unchanged 512–2048 MiB parent and 256 MiB child request.
After the 14:10 boundary, the first observed admissible sample was 107.904462
seconds later. Counter assessments are not executed fits or guarantees of a
future window.

## Source and limits

Signed integration `99cf144` adds `--admission-wait-seconds`, default zero,
restricted to integer 0–120. Waiting owns no scope or admission lock. Each
attempt reuses the existing fresh-counter/health/serialized kernel admission.
A spawn attempt permanently ends eligibility for waiting retries: running
pressure stops, child exit 75, other child exits, invalid metadata and
cancellation are terminal. Compatible collection cannot enable this option.
No reserve, cap, numerical workload argument or retry budget is reduced.
The existing service's 30-minute wall-clock deadline includes the wait;
waiting does not extend that deadline or its 1,800-second child-scope cap.

Seventeen missing-API regressions failed before implementation. The complete
affected budget/pool/launcher/wait/CLI group passed 71 tests, followed by 71
cold checks in a clean isolated source. The actual lock-release test uses a
fixture kernel-counter tree and simulated scope, without a model or service.
A real benign command subsequently passed after a genuine prestart refusal:
3.107 seconds total, original numerical import resolution, 642 MiB admitted
scope, 48-task cap and zero memory/task limit events. It did not import or fit
a numerical model.

## Actual selection

The launcher-only port is signed `b3110f1eef1c276d332638efe0a548f6b44b5c4e`,
root `.worktrees/shared-learner-admission-20261104`. Its sole production change
is `household_job_run.py`; all numerical sources equal selected 9dc0a1d.
The learner continues using the 9dc0a1d working directory, PYTHONPATH,
interpreter/configuration and selected native/model family. Only the outer
launcher script path and explicit 120-second wait argument changed.
This does not create another numerical package, history selection or service.

The original metadata-application attempt was itself refused before its child
started; the unchanged override is retained in `FIRST_APPLY_ADMISSION.json`.
Installation completed at **14:22:13 UTC**, with the exact next 14:35 automatic
retry preserved. Before/after checks cover service resource/deadline/restart
properties, working directory/environment, invocation and restart count,
original native retry-file bytes and selected numerical family. No service was
started/restarted manually, counter reset, model selected or timer modified.

Original/planned drop-in bytes are `LEARNER_BEFORE.conf` and
`LEARNER_PLANNED.conf`. The old launcher and all original bytes remain available
for an idle guarded reversal. Preserve the independent launcher authority and
wait option explicitly during future numerical-source reconciliation; do not
silently overwrite them from an old whole-root assumption.

Private evidence is in `artifacts/shared-learner-admission-20261104.local/`:
`WAIT_RED.xml`, `WAIT_FINAL.xml`, `WAIT_COLD.xml`, `ADMISSION_TRACE_RESULT.json`,
`ADMISSION_TRACE.jsonl`, `QUIET_WINDOW_ASSESSMENT.json`,
`SOURCE_PORT_PACKAGE.json`, `LAUNCHER_QUALIFICATION.json`, `BENIGN_SMOKE.log`,
`LAUNCHER_ACTIVATION.json` and `PRE_CHANGE_AUTOMATIC_RETRIES.json`.
The original automatic retry is being observed separately. Successful normal
admission/training and all full-plan acceptance gates remain unproven.


## Original retry disposition

At 14:35 UTC systemd reached the preserved three-start limit in its original
three-hour window. Its journal says the start request repeated too quickly;
the main execution timestamps and invocation remain those of the 14:20 refusal.
The new launcher did not start, so this is neither a bounded-wait failure nor
an admitted fit. The observer's original deadline expired without a new
invocation; that observer is terminal and must not be restarted as a retry.
`NORMAL_RETRY_NOT_STARTED.json` and its original journal retain the distinction.
No start-limit reset, failure-counter reset, manual service start or scheduling
change was made. The unchanged next regular learner timer is **19:50 UTC**.
Successful normal admission/training remains open, along with the full plan.
