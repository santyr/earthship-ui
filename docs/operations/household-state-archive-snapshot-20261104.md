# Stable archive evidence snapshot, November 4

The shared-state continuation now has a private-copy capture path for its
read-only archive audit. The original optimistic live scan refused concurrent
publication correctly; the remedy is to retain a dated copy, then parse it after
releasing the source read lock. This adds no scheduler, forecast authority,
retention policy, production writer or collection operation.

## Source contract

`household.state_archive_snapshot.capture_snapshot` uses the existing
nonblocking shared publication read lock. It enumerates the literal bounded
namespace, copies each private original into a new private directory, and
revalidates the original signatures before releasing the lock. Original file
inodes, ownership, modes, link counts, sizes, modification times and change
times are compared; access-time changes from ordinary reads are not included.
No original file is linked, rewritten, removed or recompressed.

The completion manifest binds original and private inventories plus per-file
SHA-256 hashes. A copy is usable only after private verification completes.
Contention, byte/count/disk bounds, cancellation and changed sources refuse;
partial evidence has no completion manifest. The copied namespace and manifest
are independently checked on reuse. Expensive parsing and consumer-root binding
use the private namespace after source exclusion ends.

The completion manifest is dated evidence. It is not an active lease, a census
of future readers, or collection authority. Later producer publications can
advance the live root without invalidating the copied bytes. Retain the exact
source worktree/runtime pinned in the manifest for replay; subsequent source
work should use a successor worktree rather than edit that pinned runtime.

## Verification

The initial test run reports the expected missing snapshot module. After
implementation, 70 focused snapshot/audit/scan checks pass in 23.44 seconds.
They cover exact copies, original signature preservation, separate inodes,
permissions, current-pointer isolation after later publication, catalog edge
parity, writer contention, release before private inventory, cancelled copies,
source mutation, missing/changed copies, output separation and finite budgets.
These are source checks; real capture and parser results are separate below.

Tests use the existing supported Python 3.12 interpreter and resource-admission
launcher, minimum 256 MiB / preferred 512 MiB, 24 tasks and 90 seconds.
The standalone acquisition command has a maximum 50-second internal deadline.
No installed resource or equipment limits change.

## Real acquisition

Evidence directory:
`/home/sat/earthship-ui/artifacts/shared-archive-snapshot-20261104.local/`.

At 18:21:36 UTC, the existing SELECT-only repeatable-read reader captured 745
analytics references in 47 pages. It closed without a database commit. The
census has no continuing collection lease or coverage of later transactions.

The production copy completed at 18:22:07 UTC: 11,467 physical objects and
2,202,514,929 original bytes. The read-lock interval was at most 12.210521
seconds; original signature revalidation completed at 18:22:01 UTC. All later
private verification and catalog parsing occur after lock release. The
completed snapshot identity is
`d887a209c8bb968fc812e7554e7b8d609a8ea8f36a63789bfcc8b66548b3de18`.
Its private index was independently verified at 18:23:51 UTC.

Both acquisition and private byte verification reached the enforced 512-MiB
memory cap through file-cache pressure: `memory.events max` increased by
17,534 and 5,553 respectively. Neither job had an OOM, OOM kill or PID-limit
event. They completed within their original time/cap limits; this does not
establish zero-pressure resource qualification or justify recurring collection.
The final counters are retained alongside each result, including these events.

Catalog segments, complete assembly, dated analytics binding and the protected
plan have individual result records in the evidence directory. Their final
counts and limitations are recorded in `QUALIFICATION.json` and `REPORT.md`.
No full-plan milestone or operational collection gate is closed by a successful
dated inventory.

## Reproduce

From the pinned source worktree, use the existing supported interpreter under
`scripts/run-household-job.py --minimum-mib 256 --preferred-mib 512 --tasks 24
--seconds 90`. Set `PYTHONPATH=openhab/scripts:/home/sat/Solar_PV/analytics/src`
and `PYTHONDONTWRITEBYTECODE=1`.

```sh
python3.12 openhab/scripts/household_state_archive_snapshot.py \
  --store /home/sat/.local/state/household-intel/shared-state \
  --destination /absolute/new/private-evidence-directory \
  --maximum-store-bytes 4294967296 --seconds 50
```

The destination must be new and outside the original archive. It can contain
up to the explicit 4-GiB acquisition bound; do not run unbounded copies. A busy
writer refuses immediately. Do not stop services or retry blindly to force a
capture. The live production quota is not changed by this argument.

`capture-evidence.py`, `catalog-evidence.py` and `run-catalog-segments.py` retain
exact acquisition and private-parser orchestration in the evidence directory.
The latter admits one at-most-512-object segment per original 90-second job and
stops on refusal. This is resumable metadata work, not a claim of an unsplit
numerical workload. A complete catalog must pass final assembly and current
private-source signature checks; isolated segments are not a complete result.

## Remaining acceptance

A private catalog plus the dated analytics census can establish protection for
those identified parents. Live collection additionally needs current complete
consumer roots, every reader/commit/owner coordination boundary, approved
original-clock lifetimes, sustainable byte/object headroom and tested crash/
rollback/recovery. Unknown lifetimes retain originals. Missing physical and
scientific evidence stays separate. No retained forecast issue, source clock,
BMS setting, equipment owner or existing model is changed by this work.


## Complete dated catalog and analytics binding

All 23 private segments complete, covering all 11,467 objects. The longest body
is 19.77 seconds; their peak memory is 304,664,576 bytes, with zero memory/PID
limit events. Final assembly takes 3.65 seconds and verifies 36,086 dependency
edges with closed internal paths. The complete catalog is 16,694,067 bytes,
leaving only 83,149 bytes under the unchanged 16-MiB metadata-document ceiling.
Further growth needs qualified partitioned metadata, not an unrecorded cap lift.

The full 47-page census binds 745 exact immutable state parents in 5.29 seconds.
This is reference custody; no numerical projection replay or model ran. The
protected planner reconstructs the binding, retains all 11,467 objects and
2,202,514,929 bytes, and produces zero collection candidates. Unknown lifetimes
and unqualified live/global roots remain explicit. This closes the dated
private-inventory subtask, not the full live retention/collection milestone.

At 18:29:44 UTC, a subsequent genuine 18:25:15 forecast is unexpired, all eight
reported components are available, the whole-root marker matches original
bytes, and household-state/daily-PV HTTP reads return 200. Producer revision
remains `4c16de3428ba3aad2975d5abd0979379cb34def1`. No observer started a model,
service or equipment command. This is a bounded continuation observation.

## Authorized memory adjustment

The user explicitly authorized higher memory limits with safe margins based on
actual system usage. A fresh kernel preflight counts all sibling commitments
and parent charges while retaining the existing 3-GiB host reserve, 6-GiB pool
ceiling and no-swap policy. Future audit requests can use minimum 768 MiB /
preferred 1,536 MiB through the existing adaptive launcher; unsafe requests
still defer. Production unit limits, task/time limits and the 16-MiB artifact
bound are unchanged.

At 18:32:18 UTC, the launcher admits the full 1,536-MiB audit allocation. Exact
reverification of all private bytes takes 6.03 seconds, peaks at 1,582,727,168
bytes and records zero memory, OOM or PID-limit events. Minimum sampled host
available memory is 5,418,463,232 bytes (over 5.04 GiB), above the retained
3-GiB reserve. This is a repeat read of the existing private copy; cold-cache
qualification remains false. It does not erase the original 512-MiB pressure
records or retroactively change their source results.

Evidence files include `MEMORY_PREFLIGHT.json`, `USER_MEMORY_AUTHORIZATION.json`,
`MEMORY_REQUALIFICATION.json`, all segment results, `CATALOG.json`,
`ANALYTICS_BINDING.json`, `PROTECTED_PLAN.json`, `LIVE_READBACK_AFTER.json` and
`QUALIFICATION.json`. The snapshot source worktree remains pinned for replay;
future Python source edits should use a successor worktree.
