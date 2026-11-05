# Exact observation request recovery

## Source behavior

Fresh observation mode retains an immutable delivery request after original
capsule custody and before consumption. The request uses the existing lossless
content-addressed blob store and common publication exclusion. It binds the
original retention receipt, selected native deployment, writer revision,
source/configuration fingerprint and original worker publication deadline.
Private configuration is represented by hashes/custody metadata in the
fingerprint; credential bytes are not serialized into the request.

The original 80-second worker opportunity is represented by its initial clock
and expiry. Preparation cannot be rebound to a later opportunity, and an expired
request cannot be returned as ready after retention. Request size, archive
byte/object admission and the 32-MiB disk reserve retain ordinary bounds.
Request retention creates no operational signal or new writer authority.

`--shared-observations --shared-observation-request <blob-sha256>` reconstructs
current fixed configuration and decoder bindings through the same worker lock
and selection reader. It compares those bindings to the retained request and
consumes the exact original capsule. It does not acquire physical inputs or
consume/acknowledge forecast dispatch. Producer/deployment changes, different
source/configuration custody and malformed/missing originals refuse recovery.

An unpublished request retains its original deadline and exact predecessor.
Starting another invocation does not extend that opportunity or rebase facts.
An already-selected matching observation can return its actual committed root
after expiry without history/advice reevaluation or numerical inference,
including a same-frame continuation. Root readback confirmation can be recovered
without renewing observation clocks. Source bindings still require qualification.

The archive catalog registers request -> original capsule as a hard dependency
and replays its actual cross-reference, preserving producer/deployment/binding
as external requirements. Flat, paged and segmented scans agree. Request expiry
does not grant deletion authority; unknown retention lifetimes stay unknown.

## Software evidence and limits

**188 distinct checks pass**: 175 final worker/mode/request/catalog checks and
13 final recovery cases. This includes 33 new cases and 155 existing cases.
The original 512-MiB minimum/1-GiB preferred audit admission, 24-task and 90-second
job bounds stayed unchanged. The two final jobs completed in 36.21 and 67.22
seconds. Earlier overlapping runs are not added to that total. Automatic approval
review timed out before process creation on several earlier launch attempts;
the required final checks subsequently ran successfully under normal admission.

The qualifications use actual disposable archive/history/policy transactions,
with fixture source/stage/selection boundaries. Recovery specifically constructs
a genuine new collector for a changed-token case: current collector checks pass
but the original request fingerprint refuses the changed source. Mode tests also
verify original worker exclusion and unchanged forecast signals.

Real child processes exit before pointer replacement (73) and immediately after
replacement (74); recovery uses the retained request with no new acquisition and
preserves history bytes. The latter exit precedes the publisher's directory fsync,
so these are process-interruption checks, not power-loss acceptance. These
fixtures use established synthetic native/file-clock admission to exercise fresh
history events; they are not physical or live writer qualification.

The initial request run had 29 passing cases and one test-fixture API error:
segmented catalog finalization requires pinned segment references and a reader.
The fixture was corrected to supply those inputs; catalog validation was kept.
All logs, source hashes and final counts are retained privately under
`artifacts/shared-observation-request-20261105.local` in the main workspace.

## Remaining integration

There is no automatic observation readiness pointer, claim, admission dispatch,
request selection after an unknown invocation, installed scheduler or production
activation in this change. Explicit recovery needs the exact retained request
identity. An interruption before any request becomes durable cannot be invented
as a completed capture. Originals and requests remain retained under existing
bounds; retries do not silently delete them.

Compatible forward/rollback archive/source closure, immutable packaging, coupled
observation/forecast timing, installed writer exclusion, live consumer continuity,
natural cadence and all broader S00-S22/Q01-Q34/H01-H06/G0-G7 gates remain open.
Existing observation-reader compatibility does not qualify an old writer or old
archive tool that lacks the new request dependencies. No live source, state,
history, unit, timer, selected release, memory limit or equipment changed during
the software qualification.
