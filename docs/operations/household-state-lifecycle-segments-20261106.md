# Bounded lifetime validation and planning

## Source implementation

Revision `ae14031f6c5b9100684238a5af9045a075fbef84` adds resumable lifetime
assessment after full real-archive attempts reach their 270/840-second guards.
Each worker validates at most 64 policy-matched originals through the existing
full original-state/weather readers. The index binds the exact complete catalog,
policy, assessment time, eligible object IDs and literal validation-source bytes
and signatures. Every worker revalidates that inventory and source set.

Assembly requires complete, nonoverlapping segment coverage, then rereads every
eligible original's actual bytes and clock to verify the supplied deadline.
It revalidates the complete inventory and validation sources before returning the
same canonical assessment as the original monolithic function. Segments are
private execution artifacts, not independently authenticated execution receipts;
their custody/execution evidence is recorded separately. No numerical replay,
current input substitution or inferred lifetime is introduced.

The existing protected planner accepts an explicit complete segment bundle only
with the matching policy and assessment time. It assembles and checks original
clocks before applying deadlines, preserving consumer roots, confirmation pairs,
unknown lifetimes, partition bounds and all false authority qualifications.
Default planner calls and outputs remain unchanged. Partial results cannot be
used as a complete policy assessment or planning input.

## Source qualification

The retained red check reproduces the missing resumable interface. Initial
implementation passes 54 checks; the extended scope passes 119, and final
planner integration passes 126 in 79.17 seconds. These overlapping scopes include
repeated imported publication-fixture cases and are not summed as unique tests.
Cases cover byte-for-byte monolithic/segmented and flat/partitioned parity,
exact deadline boundaries, source/namespace/original drift, resealed wrong
clocks/deadlines, gaps/overlaps, omitted eligible originals, changed policy/time,
callback mutation, malformed bounds and full weather-lineage refusal.

The source is frozen in a separate 620-file namespace. The first cold attempt
has the wrong working directory and stops during fixture loading. The second
passes 124 cases and fails two imported cases because their relative fixture JSON
is absent from the source-only namespace. Both attempts and their resource
records remain separate. The corrected command uses the test checkout as its
fixture working directory, hashes the relative JSON inputs before/after and
requires all production imports to remain in the frozen namespace. Full cold
and actual-data results must be recorded independently before claiming either.

The corrected `COLD_V3` run passes all 126 cases in 69.25 seconds. All 620 source
hashes and both relative JSON fixture inputs are rechecked. Production imports
remain in the frozen namespace. Peak is 138,522,624 bytes under the admitted
1-GiB cap, with zero memory/task limit events. The first two cold attempts are
not passing qualification results.

## Dated real batches

The complete index binds all 1,888 eligible receipts in the existing 16,525-file
catalog. Index preparation takes 19.157 seconds and peaks at 92,598,272 bytes.
Index ID: `9291ce5e36bf0e27caab92b22153557631bd7d179857d905aac381f2acbc2732`.
It binds the prior unselected 60-second demonstration policy and original
assessment time; this is not a newly chosen operational retention window.

The first segment, eligible offsets `[0,16)`, passes full original validation in
27.477 seconds with a 140,333,056-byte peak. Index and first segment use 512-MiB
caps, zero memory/task limit events and before/after checks of all 620 source
hashes. Only these 16 real assignments are qualified at this checkpoint; the
remaining segments, complete assembly and protected-plan execution are pending.
A coordinator runs at most two separately admitted 512-MiB/24-task jobs, with
180-second outer and 165-second internal bounds per batch. It stops launching
new work on a failure and waits for already running jobs to become terminal.
The coordinator's exact running handle and segment receipts are operational
progress, not a complete assessment.

Both original dirty checkout status/index fingerprints are preserved. The
frozen parser and selected production source remain clean at their original
revisions. At 06:34:28 UTC a separate read-only observation sees natural root
`f389c587c67d1c612362a6e67b2d551db3e7b3f8fd03cccd6960cac1c2482471`,
published at 06:31:03 UTC with weather valid through 06:45:15 UTC; writer and
capture last results are successful. This is publication continuity, not
deployment of the new batch source.

## Remaining qualification

Private evidence is under `artifacts/shared-lifecycle-segments-20261106.local/`.
Real batches use the same dated 16,525-file catalog and deliberately unselected
demonstration policy as the prior full attempt. The index, each completed segment,
resource receipt and full assembly are distinct artifacts; incomplete batches
are not a complete assessment. Live mutable publication is not held under a
long-running read lease. A dated copy is not complete current consumer coverage.

No production source, service, policy or collector is selected. Other record
lifetimes, complete current domain/consumer roots, sustainable operating latency,
policy/authority admission, collection/recovery and every remaining revision-4
acceptance requirement remain open. No original is deleted.

## Complete dated qualification

All 31 segments now pass, covering every eligible receipt exactly once. The
coordinator's remaining-batch wall time is 863.787 seconds with two admitted
jobs at most; the longest individual segment is 60.226 seconds. Maximum segment
peak is 199,700,480 bytes. Assembly passes in 21.105 seconds with a
221,126,656-byte peak. Protected planning passes in 34.822 seconds with a
162,185,216-byte peak. Each scope retains its 512-MiB cap and records zero
memory/task limit events. All 620 source hashes and indexed parser signatures
are independently rechecked at closure.

Assessment `2df1d3e2f50d544b8aaf276d82573383ab622962190472c8889a8c4177f015f4`
assigns original confirmation-clock deadlines to all 1,888 weather receipts;
14,637 other catalog objects retain unknown lifetimes. The demonstration plan
has five partitions, at most 8,323 local nodes, and reproduces the exact
assessment ID. Without complete consumer roots, its unselected 60-second policy
lists those 1,888 receipts / 132,664,743 bytes as metadata candidates and retains
14,637 objects / 3,460,269,260 bytes. These are not authorized removals. The
weather database/recovery consumer binding is qualified separately and is not
silently substituted into this earlier assessment's time/source context.

The original 16-receipt checkpoint remains immutable. Complete source/data/
resource qualification is separately sealed in
`artifacts/shared-lifecycle-segments-20261106.local/QUALIFICATION.private.json`,
SHA-256 `54e40d997f02f7b7c0678bc262b92ebad98accbb5856ddb2e57f5bddb67217b1`.
No production source, policy, consumer lease or collector is selected by these
dated private-copy checks.
