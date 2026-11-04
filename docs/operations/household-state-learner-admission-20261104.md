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


## Natural 19:50 UTC workflow

The unchanged timer started invocation
`10c73bea26fe42ac8e2d7382b86ed038` at 19:50:00 UTC (PID 2387091).
The outer managed scope was admitted and ran for approximately 60 seconds.
The existing AC-load step completed a real profile fit, trained through
`2026-11-04T07:00:00+00:00`, artifact
`74259d91c098fde0178a344e92d44740785b539390935adc073c985283591d1d`.
This is natural existing-workflow behavior, not a newly authorized model
selection performed by the audit.

The native run then ended at 19:51:02 UTC with exit 75,
`daily_native_refresh_deferred` / `resource_admission_deferred`, after
59.610204 seconds inside the learner. Its new run targets the 19:00 UTC cutoff,
has an empty assembly directory and no completed native fit evidence. This is
not an outer-launch admission failure: AC-profile work and the native run
started. The available evidence does not isolate which inner admission/guard
raised the deferral, so no narrower cause is asserted. Journal messages from
Energy UI and the scorer are distinguished from this learner's scoped result.

The service is in its existing `auto-restart` state with a 15-minute delay;
no manual invocation, counter reset, timer edit or resource increase occurred.
The old activation retry record remains separately retained and does not prove
that this new cutoff was fitted or activated. Full normal native training and
activation acceptance remains open.

Private status, invocation journal, broader scoped journal, original result
readback and `WORKFLOW_RESULT.json` are retained in
`artifacts/shared-normal-learner-1950-20261104.local/`. This observation credits
the AC-load result separately from the incomplete native workflow.


The subsequent unchanged automatic retry completed fitting and activation at
20:13:12 UTC. Its first issue had a partial extended-PV domain, and the next
natural issue restored the complete product family. Exact source, deployment,
resource, scoring and qualification limits are in
`household-state-normal-retraining-20261104.md`; the earlier 19:50 deferral
remains a separate result. This closes the launcher follow-up, not the full plan.
