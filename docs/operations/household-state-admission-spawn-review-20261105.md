# Weather runtime and admission deadline review

Review of the three standalone weather-runtime differences found a deadline
gap in optional admission waiting. An attempt could begin inside the wait
window, then spend time taking the admission lock or reading counters and reach
the spawn callback after expiry. The wrapper checked between attempts but did
not check at that final boundary.

## Source correction and tests

`launch_with_admission_wait` now checks a positive optional wait deadline at the
spawn callback before setting its spawned marker or invoking the scope creator.
Exact expiry or later refuses with `AdmissionDeferred`. The existing admission
gate then releases normally without creating a scope. Default zero-wait behavior
retains its original single admission path. Expiry after a spawn neither cancels
started work nor repeats it; its original runtime and health/cancellation policy
remain in charge.

Five new cases fail before correction: first and resampled attempts at/after
expiry, plus the actual serialized admission gate over a fake cgroup tree.
The latter verifies no scope is created and the lock is available afterwards.
Positive cases retain zero-wait behavior and a terminal status after started
work crosses the optional wait deadline.

All **79 launcher/pool/budget/startup/bytecode cases pass** after correction.
The tests preserve original memory/task/runtime arguments, fresh admission
counters, collection restrictions, cancellation and no-replay behavior. They
use private resources and process doubles; no live admission rollout is claimed.
All **57 calibration/weighting/historical-serving/admission cases also pass**.
The final 136 cases are distinct, with no failures or skips, completing in
1.80 and 3.38 seconds under unchanged 256/512-MiB, 24-task, 90-second admission.
Direct pytest logs contain no cgroup peak/event samples; no new measurement is
claimed.

## Other weather differences reviewed

The explicit UTC timer is a behavior choice, not merely cosmetic formatting.
The installed `systemd-analyze calendar` is exercised with both expressions,
Denver timezone, six events each and March/November transition windows. The
March window gives identical UTC events. In the November window the old local
expression goes from 07:47 to 09:47 UTC, while the candidate includes 08:47 UTC
and preserves hourly spacing. Raw outputs and tool version are retained.
These four evaluations do not install a timer or prove natural cadence/capacity.

For `site_calibration.py`, AST comparison proves every original node remains
unchanged except the addition of `predict_retrospective`. It retains model/
feature identities and actual artifact training time, checks the held-out cutoff
and explicitly withholds historical artifact-availability and prospective-score
claims. Serving `predict`, fitting, calculation, evaluation and validation remain
unchanged. Review accepts that source addition's retrospective-only behavior;
this neither selects a model nor proves candidate skill or serving qualification.

The 25-file numerical/eight original model-admission/ten gate retained review
inputs are byte-rechecked against their original preparation. This is not a new
admission at the current clock or a transfer of original approval.

## Exact review and deployment boundaries

The uncorrected runner bytes match all three staged forward/fallback/recovery
roles exactly. The review binds their deployment/source pins and records
**SOURCE_CORRECTION_REQUIRED**. Timer and retrospective-helper behavior notes
remain separately scoped. Complete shared-runtime review is still open.

Evidence: `artifacts/shared-admission-spawn-deadline-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`b86d82278da82c86d87af9b6a4226142d395550142af4b30eebc61904430cd67`.
It binds terminal test reports, exact sources, calendar outputs, model/gate input
custody, review finding and preserved main/original checkout fingerprints.

No installed launcher or immutable package is edited. The separately qualified
admission worktree and existing live units retain their original bytes. Future
release preparation must review/rebind the corrected exact runner rather than
reuse the earlier equality assertion against that old launcher. Incorporate all
lifecycle findings too, finish remaining review, and qualify coherent corrected
descriptors/rollback before activation and natural-operation acceptance.
No model, Item/persistence state, timer selection or equipment changes.
