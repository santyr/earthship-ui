# Observation scheduling in the external native lifecycle

This source extends the existing external reservation/recovery owner. It does
not install or select a release. The previous v5 file-transaction implementation
is documented in `household-state-observation-handoff-20261105.md`; its blanket
v5 activation refusal is replaced by a requirement for an exact externally
quiesced observation reservation. All existing caller readiness, shared-lock,
model, source, scoring-history and storage gates remain mandatory.

## Explicit source interface

`Reservation(..., manage_observations=True,
previous_observation_schedule=...)` binds the original observation schedule to
the actual previous native family. `quiesce(family,
observation_schedule=...)` binds the desired schedule. Both references retain
their original private bytes and hashes. Ordinary reservations refuse installed
observation definitions/enable links instead of silently ignoring that namespace.
Managed quiescence requires the selection argument explicitly; omission cannot
silently mean retirement. Explicit `None` requests removal and remains subject
to the separate enablement-reconciliation gate.

The manager pauses the observation capture timer and delivery path when reserving
the scorer pause. This prevents new observation invocations during preparation.
The existing caller then lets observation workers drain: both PID zero and an
inactive service are required, with changed/restarted workers refused. The
single 105-second bound comes from the existing draft parent timeout; it never
renews the original reservation deadline or kills a worker. The original scorer
drain, native forecast/preparer handoff phases and their bounds remain.

Full native and observation-family verification stays in the separately admitted
read-only leaf. Original 10/24-second outer and 8/20-second inner verification
bounds are unchanged. Small pinned schedule/unit reads remain in the external
owner; its original resource/kill-domain checks are retained.

The selected schedule is sealed in the quiesced status alongside all native and
observation target hashes. The installer requires that live manager epoch,
quiesced phase, exact request/family/root, original/selected references and target
mapping. It checks the proof throughout the existing file transaction and undo
boundary. Omitting the reservation still refuses v5 without mutations.

## Recovery and effective definitions

Recovery rechecks original and selected schedule custody even if no native
handoff occurred. This closes an executed fault where a changed original
schedule previously escaped pre-handoff restart checks. After handoff, changing
the selected reference is refused even when another manifest names similar unit
files. A complete native family with its complete observation definitions is
required; a mixture keeps owned triggers quiescent for reconciliation.

The admitted effective readback checks exact inactive fragments, no extra
drop-ins, command/argv identity, memory/task/swap/CPU limits, timeouts, readiness
path and UTC calendar. It handles real systemd timer/path objects without a
MainPID and matches formatted commands using the selected retained interpreter.
The original native-command matcher is unchanged.

Draft observation parent services now explicitly retain the existing 20% CPU
cap, alongside 256 MiB, 24 tasks and no swap. Their original production children
keep the existing independent admission contract. Previously retained draft
packages are unchanged; they do not acquire this new source or CPU setting.

Original trigger activity and enable links are preserved. Previously inactive
triggers remain inactive, including a first installation. This does not grant
first-enablement authority or prove live cadence. Removing an observation
schedule while its enable links remain requires explicit reconciliation; no
link is silently removed. Operator definition/enablement edits, ownership epochs,
busy workers and unresolved mixtures remain refusal paths.

## Qualification scope and remaining work

Private process tests use a file-backed manager double. A separate process
survives killing the mutation owner's entire process group and recovers coherent
old/new native and observation definitions. Tests also cover first-installation
inactivity, mixtures, changed original/selected schedule references, trigger ABA,
enable-link drift, busy workers, exact v5 reservation binding, worker drain,
retained-interpreter readback and effective-property corruption. Numerical/model
verification is explicitly stubbed in these lifecycle fixtures; these are not
real systemd activation or numerical qualification results.

Earlier evidence includes a genuine failing changed-schedule recovery fixture,
followed by its source correction. An existing phase-poll test also raced atomic
status replacement. Its bounded polling helper now accepts both documented
replacement errors while still propagating unexpected corruption; dedicated
tests cover all three cases. No production immutable-read guard was weakened.

Cold packaging, actual admitted verifier latency, ordinary controller/retraining
inheritance, coordinated owner/template and writer selection, approved combined
weather/component descriptors, real systemd pause/recovery, first enablement,
enabled-schedule retirement, sustained archive/resource capacity and natural
observation-to-state cadence remain separate unproven gates. No live unit,
selector, shared archive, model, original receipt or equipment authority changed.
The full revision-4 goal remains active.

## Final source qualification

294 distinct final cases pass with no skips: 58 observation/schedule, 28 file
transaction, 80 external manager/capture lifecycle, 41 receipt-family/upgrade,
55 storage/activation/window and 32 installer-composition cases. Each admitted
group verifies unchanged final production/test source bytes after execution.
The earlier corrected and preliminary runs are retained separately and are not
added to the final case count.

All six groups retain 256-MiB minimum/512-MiB preferred admission, 24 tasks,
90 seconds, original host/pool/swap guards and their original per-case bounds.
The longest group took 58.23 seconds. Maximum scope memory was 173,789,184 bytes,
maximum tasks five, with zero memory/task limit events. No source quota,
verification deadline or original model resource limit was raised.

Final evidence is retained under
`artifacts/shared-observation-lifecycle-20261105.local/release-source/` in the
six `FINAL_*` XML/JSON/log sets and `QUALIFICATION.private.json`. The latter
SHA-256 is
`aba5eb50a1c04a436e27fcb3fb6b2b924e6dfe42dc2e55534d02c93120b777b4`.
It binds source, per-group evidence and unchanged dirty main/original worktree
status/index hashes. Existing immutable releases remain unchanged. This source
has not been cold-packaged, installed or exercised by the real systemd owner.
