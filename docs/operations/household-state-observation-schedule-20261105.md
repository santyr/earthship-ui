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

## Immutable package and actual draft family

Signed source `454521b0be326e89d980fb92006a2029f97dd7f9` was subsequently staged
as a complete 617-source package at
`artifacts/shared-observation-schedule-release-454521b-20261105.local/candidate-454521b/final`.
Its deployment SHA-256 is
`30bd761dcd3cf46a6825a52d7790d59f1e39c9ff4c7e7a4433426092fc5a90aa`.
The actual incumbent deployment at staging remained `917e4284`; its original
native artifact `96c717d7`, fitted runtime, receipt, protected/native maps and
forecast configuration bytes were preserved. Fresh complete history assessment
and revalidation retain 62 scoring references and reserve one rollback slot.
One eligible reference is omitted only from this unselected dispatch; no
original or operational dispatch was deleted or changed.

All 48 affected cases pass again with production imports exclusively from that
immutable stage. These repeat the source cases and are not 48 additional unique
cases. All 617 source hashes are rechecked. Cold scope peak was 104,501,248 bytes
with zero memory/task limit events.

A separate actual-stage preparation derives the matching component profile by
changing only its runtime identity and verifies it through the actual component
owner. It prepares and independently reconstructs a real draft native family
and all four schedule files. Advice/projection/history options are copied only
from the actual existing owner invocation. Original common configuration,
component profile and owner drop-in bytes remain unchanged. The draft common
configuration points to the explicitly pending weather descriptor; the actual
weather owner still refuses it with
`original selected weather release identity required`.

Thus native-family byte verification and schedule reconstruction pass, while
combined approved-descriptor admission remains false. This is a draft family
with an unapproved dependency, not a runnable approved release or compatible
rollback qualification. No unit is installed or enabled. Scope peak for actual
preparation was 109,309,952 bytes with zero memory/task limit events. Both checks
used the original 256/512-MiB, 24-task, 90-second admission and existing reserves.

`QUALIFICATION.private.json` in that release artifact root binds stage, closed
checks, actual draft preparation and unchanged main/original checkout status
and index hashes. Its SHA-256 is
`16532543ee2d07b1a0a5c492f64bcc700cb3d1a65014c3e6ed7131c7f0abfcd9`.
`PREPARATION_NOTE.txt` retains an initial relative-path driver preparation failure
that occurred before any workload was launched. Earlier immutable packages
remain unchanged. Weather review, full backward/forward recovery, lifecycle
installation/restoration, parent/child runtime, actual cadence and the whole
revision-4 goal remain open.
