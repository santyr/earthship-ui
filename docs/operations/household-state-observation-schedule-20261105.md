# Optional observation schedule packaging

The native-family packager now has explicit `prepare_observation_schedule` and
`verify_observation_schedule` APIs. They stage four inert unit definitions in a
distinct private directory. They do not install files, reload a manager, enable
units, change native selection or alter the normal family metadata/schema.

The staged capture timer uses `*-*-* *:*:00,30 UTC`, one-second accuracy, no
jitter and no persistent catch-up. Its oneshot invokes the existing component
worker with `--shared-observations --shared-observation-capture`, through the
existing production launcher: 256-MiB minimum, 768-MiB preferred, 24 tasks,
90 seconds. No admission wait or automatic retry is added. A running oneshot
does not gain an overlapping invocation from another timer tick.

The path watches the source owner's existing `observation-capture-ready.json`.
Its service enters the existing lightweight `--shared-dispatch-observations`
route directly with the retained interpreter. That route claims before its one
normal production admission attempt; an outer admission scope would violate
that ordering and is deliberately absent. Both routes retain the existing
worker's publication exclusion and original request/receipt/expiry checks.

Arguments come from a verified native family and its pinned common-capture
configuration: state, view, observation path, component profile/hash, shared
store, quota and exact staged revision. History, baseline-advice and OpenHAB
projection options require explicit selection. Weather/model selection and
independent/common forecast execution flags are not copied into this route.
No measurements, private credentials or equipment transport enter unit text.

Both parent service definitions use the existing 256-MiB/24-task/no-swap profile,
105-second start bound and 15-second stop bound; actual admitted children retain
their own original resource guards. Restart is disabled. These are draft
definitions, not measurements of installed scheduling. Their parent/child
resource behavior still needs genuine lifecycle qualification before activation.

Readback verifies the original family hash, calls its existing complete verifier,
reconstructs every unit from originals and explicit options, rejects extra files
or resealed changed service text, and checks originals and guard again at exit.
The versioned manifest explicitly records `install_authorized=false`.

## Source verification

48 source/fixture cases pass: schedule packaging plus existing receipt-family
handoff and observation-storage compatibility checks. The new cases cover
source-bound arguments, retained interpreter, capture versus claim/admission
ordering, default/explicit flags, malformed options, mismatched store, old
worker, changed pinned configuration/family, extra files, resealed service
changes, invented installation authority and final guard refusal. The actual
systemd calendar evaluator accepts the explicit UTC half-minute schedule.

Evidence is retained under
`artifacts/shared-observation-schedule-20261105.local/SOURCE_TESTS.xml` and
`SOURCE_TESTS.log`. Tests use private fixtures and no live manager or production
store. Existing family verification is stubbed only for focused rendering tests;
the affected preexisting handoff/storage suites also run unchanged. These are
not cold-package or installed-runtime results.

## Remaining release work

Changing `household_native_family.py` changes the component runtime descriptor;
the earlier immutable concurrency package and profile remain unchanged. A fresh
complete stage, matching profile and paired descriptors are required. The
weather runtime review remains pending. Stage and independently qualify the
actual schedule with that complete family, including parent/child startup,
interrupted readiness/claim, resource refusal, old-source rollback refusal and
complete storage-compatible rollback/forward recovery. The existing lifecycle
must coordinate unit installation/restoration and existing timers before any
new trigger is enabled. Actual latency, expiry and natural coupled operation
must then be observed. No part of those gates follows from these source tests.

The shared-state endpoint still returned the publication from 03:01:13 UTC at
the beginning of this work. The UI's independently fresh native-weather fallback
does not prove fresh shared publication. The whole S00–S22/Q01–Q34/G0–G7/H01–H06
objective remains active; this slice supplies missing scheduling software only.
