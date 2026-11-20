# Outcome scorer release qualification

On November 20 the historical November 1 package bfd59b9 matched all 2,876
entries in its retained file manifest. Compared with f69918b, Git records
changes to two worker modules, their two test files and two OpenSpec files.
The packaged versions of all six match Git. The selected service configuration
differs only in its release paths and revision.

The two frozen worker suites passed all 22 checks in 29.23 seconds under a
256 MiB audit job with eight tasks and a 120-second deadline. The original
private database replay took 27.94 seconds. Its two passes inspected 64
receipts, recovered 44 and identified 20 undeclared legacy receipts. The
qualification record confirms exact reproduction of the single original score
and its scope, with zero observation reads and zero operational database writes.

The 04:43 UTC selection precedes the failed first scheduled compact report.
That report lacks the completion time and its nested digest fails recomputation.
The corrected 8c1e5ff release was selected at 04:55 UTC. Its 05:52 UTC
scheduled invocation preserved the original score and produced three new
scores. The retained verification checks both identities and the ordering of
assessment, completion and service exit. The first-run failure and sustained
backlog requirements remain open. This historical review made no deployment.

The reproducible manifest, source, configuration and receipt checks are in
`artifacts/shared-state-handoff-20261120.local/r76/outcome-rollout/verify.py`.

## November 20 compatibility and recovery trial

The installed release reproduced the first retained shared score byte for byte.
Under the current reader the sole score-body difference before sealing was its
source manifest (weather_originals.py and weather_blob_storage.py). All metric
fields and clocks matched. Both implementations still generated the original
scope. Retain the original scorer for exact replay and qualify how prospective
scores identify their producing implementation before selection.

The source recovery report now exposes the total archive receipts and unindexed
receipts observed at discovery, including receipts left for later bounded
passes. All 22 focused queue and monitor checks passed under 256 MiB. On a
temporary copy of the live index under 512 MiB, a single 32-receipt discovery
pass completed in 46.74 seconds. It registered 32 receipts, added 38 target
keys, and preserved all 1,670 stored scores including scope, key and body.
At scan time 3,828 of 5,308 receipts were unindexed. The retained archive had
201 to 287 confirmations per trailing 24-hour interval over the preceding week.
The trial measures discovery alone. Scheduled end-to-end processing, backlog
drain and operational deployment remain open.

## Scoring a recovered v3 receipt

A retained November 19 receipt had a declared temperature target and a matching
observation acquired November 20 at 05:52 UTC. Two independent processes read
the original capsule, registered the target in separate temporary databases,
and reproduced the same canonical score bytes with the actual 11:24 UTC audit
assessment time. Its raw absolute error was 3.69944 °C. The row had no local
score. This is a new retrospective assessment, separate from production scores.

The shared monitor evaluated the same receipt in a private queue using only
observations available by the audit clock. Nine targets were due. Seven had
retained observations and yielded seven scores. Two remained pending because
their observations were missing. The monitor stored exactly the same bytes as
the direct replay for the selected target. A repeat at the same clock made
zero attempts and added zero scores. Registration and both monitor calls took
22.80 seconds. The trial pre-registered the receipt and exercised shared
scoring without legacy scoring or live acquisition.

A separate read-only pass verified the embedded score hash on all 1,670
production shared scores. They currently share one scope, one scoring manifest
and one runtime hash. Qualifying the prospective producer still requires a
retained, selectable implementation for each score manifest and end-to-end
worker timing under the existing combined load.

## Combined discovery and scoring budget

The November 20 private combined-callback trial used the ordinary 48-attempt
allowance, a consistent copy of the production index, the actual immutable
legacy and shared originals, and private copies of retained observations.
Missing observations used offline callbacks. All score and report writes
went to temporary storage. The trial deadline was 85 seconds within the
installed worker's 90-second internal deadline and 120-second service budget.

The initial callback took 84.59 seconds. Discovery took 46.64 seconds for 32
receipts. Legacy work took 16.62 seconds and shared scoring took 21.32 seconds.
It added one legacy score and eight shared scores. This left insufficient
measured headroom for the outer monitor and live observation acquisition.

Scheduled recovery now stops starting new receipt validations after 24 seconds.
The current validation finishes and only inspected receipts advance the cursor.
Fast passes can still inspect 32. Two successive private passes recovered 18
and 16 receipts and took 42.14 and 63.14 seconds including scoring. The first
batch produced zero shared scores and the second produced eight. The seven
preceding complete 24-hour windows had 201–287 retained arrivals each. Two
passes do not establish sustained recovery capacity.

The scorer also reuses the existing bounded validation context for the shared
scoring batch. It checks the underlying files on every read and discards the
validation context when the batch ends. On the same isolated receipt, the
seven-score private monitor and retry took 7.83 seconds with reuse and 22.80
seconds without. The selected target score matched the direct cold replay.

With validation reuse in the actual combined callback, the two successive
private cycles took 42.53 and 47.98 seconds. The second pass recovered 16
receipts and formed eight shared scores. Its shared scoring phase took 6.48
seconds. Both cycles kept the 48-attempt cap. Timing covers the combined
callback with offline lookups, excluding live acquisition, other outer monitor
domains and preparation of the private snapshot.

A separate replay candidate builds on the 2,876-file selected 8c1e5ff
manifest. The first assembly lacked the current snapshot reconstruction
argument and failed on a retained v3 receipt. The second includes that
dependency. All 2,879 candidate files matched the second manifest. The
outcome worker, custody reader dependencies and tests account for 12 overlays.
The private replay selector matched the stored scoring manifest to the
incumbent and the prospective scoring manifest to the isolated candidate.
Fresh interpreters exactly reproduced both scores with the original runtime.
The candidate reread a genuine 22-blob capsule and rejected both private
post-validation corruption attempts.

The modern independent-custody integration suite imports newer publisher test
fixtures absent from this outcome-only package. Its results on the source
worktree and the package's worker tests and genuine receipt checks are tracked
separately. The trials made no service change. Qualification of live acquisition, the full scheduled worker
and sustained backlog drainage is still pending.

The second candidate passed 16 cold worker tests. Seven fixtures required
two additional files to compute the numerical cycle runtime manifest. The
third package includes those files and carries the two outcome worker test
modules. Its 2,880 manifest entries verified, all 23 cold worker tests passed,
and two deliberately damaged private blob reads were refused after successful
validation. Independent replay using that package reproduced the same v3 score
bytes. The incumbent still reproduced the historical score exactly. On the
source worktree all 41 queue, monitor and independent-custody tests passed in
156.65 seconds. The first source test invocation reached its 120-second test
timeout; service limits were unchanged.

Two consecutive callbacks from the isolated third package on the same
private database took 43.05 and 47.41 seconds. They recovered 18 and 15
receipts respectively, with zero invalid and 48 observation attempts per
cycle. The second callback produced eight shared scores. No live observation
requests, index writes to production, or service selection occurred.

## Full worker and frozen release

Signed commit d1941227ba6be72841a180d63bf516cc450f669c on local branch
`outcome-v3-reader-20261120` derives from the selected 8c1e5ff release.
All 2,880 Git archive files match the private candidate. The staged manifest
SHA-256 is 34ff5b4ab31181508f6bc1eba45cdedcaf897d97be176d7e7a714ff6eab6d086.

The complete monitor CLI ran with its production observation readers and
read-only archive against a private 1.84 GB shadow copy, including consistent
backups of five SQLite files. The first trial completed in 65.55 seconds.
Two subsequent invocations of the frozen release used the same private
snapshot and finished in 66.39 and 65.75 seconds. They registered 18 and 15
receipts, with zero invalid receipts, and used 48 observation attempts each.
The first had no due shared observations. The second scored eight, increasing
the private index from 1,670 to 1,678 scores. Outer and nested report identities
verified on all three runs. These timings include worker startup and actual
reads, and exclude private snapshot creation. Each worker retained its 90-second
internal deadline and a 120-second outer timeout within the audit job.

The outcome-only drop-in, exact prior bytes and a rehearsed rollback are staged
in `artifacts/shared-weather-outcome-v3-20261120.local`. Read-only systemd
preflight observed the incumbent selected, the worker idle and the timer
active. Forward, reverse, failed-reload restoration and busy-owner refusal
passed with a simulated unit. Operational selection and natural backlog
measurements are pending.

## Availability of observations for unindexed forecast targets

At 11:48:59 UTC on November 20, 326 of 3,830 unindexed confirmations declared
6,785 distinct forecast targets under the existing scoring policy. None of
those target IDs was already in the target index. The read-only census
verified receipt identities, deduplicated using the worker's target key, and
validated retained measurements against their original kind, target interval,
policy and acquisition clock. Multiple forecasts can use the same measurement;
638 distinct mature observation keys were checked.

| State at census | Temperature targets | Wind targets |
| --- | ---: | ---: |
| On-time observation retained | 4,671 | 224 |
| Missing, acquisition window expired | 49 | 340 |
| Missing, acquisition window open | 361 | 13 |
| Not yet mature | 1,127 | 0 |

Five of the 13 missing wind targets had less than a day left for acquisition.
The census checks declarations and observation availability. A full original
forecast replay can still withhold a score for a cohort mismatch.

For each kind, a separate private trial chose the earliest, middle and latest
confirmed issue among those with an on-time observation, then selected one
declared row deterministically. The frozen scorer validated the complete
originals and produced six raw scores. Four rows had an eligible local score
(one temperature and three wind). These are retrospective sample assessments,
without a skill estimate or production score writes. Census and sample scripts
and outputs are under `r76/outcome-rollout` in the private handoff evidence.

### Rollback with a partially scored v3 emission

At 13:41 UTC the installed selection matched the captured incumbent
configuration. A private SQLite queue exercised both immutable release
directories against one confirmed v3 emission with eight due targets.

| Reader in sequence | New scores | Previously committed scores preserved |
| --- | ---: | ---: |
| Staged d1941227, first target | 1 | 0 |
| Installed 8c1e5ff8, next target | 0 | 1 |
| Staged d1941227, remaining eligible targets | 6 | 1 |
| Installed 8c1e5ff8, repeat | 0 | 7 |

Both readers derived the same score scope. The incumbent rejected the v3
original and recorded a one-hour retry on the target it attempted.
Reselecting the candidate honored that retry. A deadline query using the
candidate returned no eligible targets one microsecond before 14:41:54.742719
UTC and returned exactly the deferred target at that instant. This query
checked eligibility only. On a real forward switch after rollback, allow the
recorded retry to mature, then verify the score on a subsequent scheduled
assessment. Preserve the retry row and original observations.

All seven stored scores matched the independent replay on forecast, outcome,
provenance and numerical results. No live unit selection or queue write was
part of this trial. Private evidence is under
`r76/outcome-rollout/observation-recovery/` in the November 20 handoff,
including `roundtrip-*.json` and `retry-boundary.log`.

### Natural report and historical score continuity

The November 20 scheduled run started at 12:52:30 UTC and exited successfully
at 12:53:05 UTC on release 8c1e5ff8. The new read-only command
`python3 scripts/verify-weather-performance-report.py DIRECTORY` checked
the two retained report files. It reproduced the checksum of the full
combined report by joining the persisted production assessment with the
shared assessment, attempt count and original completion time. This also
verified the outer and compact report checksums. Assessment was at
12:52:57.687128 UTC and aggregate completion at 12:53:04.444475 UTC.

The same run inspected 32 receipts and rejected all 32. It added zero shared
scores. Its reported 1,670 shared scores and 13,555 legacy scores agreed with
the live database snapshot. A literal row comparison found all 3,153 legacy
scores and the one shared score from the November 1 preselection qualification
snapshot at their original scope and key, with identical bodies.

The first November 1 run on bfd59b95 retains its documented compact-checksum
failure. The next release repaired compaction. Report integrity and historical
score continuity on the selected release do not establish backlog recovery.
The two original November 20 reports and verification output are in
`r76/outcome-rollout/report-chain/` under the private handoff.

### Scheduled scoring capacity

In seven consecutive 24-hour windows ending November 20 at 13:00 UTC,
1,816 retained receipts declared 2,876 distinct new shared targets.
During those windows 2,809 shared targets and 3,232 registered legacy
targets reached their two-minute maturity deadline. The census deduplicated
partial/final confirmations using the queue's issue, row and policy identity.
The shared targets used 190 distinct kind and target-time pairs.

| Window starting at 13:00 UTC | Receipts | Shared targets reaching maturity | Legacy targets reaching maturity |
| --- | ---: | ---: | ---: |
| Nov 13 | 216 | 340 | 481 |
| Nov 14 | 264 | 387 | 466 |
| Nov 15 | 277 | 391 | 457 |
| Nov 16 | 285 | 429 | 457 |
| Nov 17 | 282 | 433 | 457 |
| Nov 18 | 224 | 424 | 457 |
| Nov 19 | 268 | 405 | 457 |

The timer calls the worker hourly. With 168 passes, a fixed reserve of eight
can supply only 1,344 attempts if the legacy queue consumes its allocation.
Both queues together had 6,041 newly mature targets against 8,064 nominal
attempt slots. Retries, failed passes, observation availability and execution
time reduce that margin. Discovery throughput alone cannot establish that the
worker can score arrivals fast enough.

The source change reserves the number of shared targets currently due, up to
24 at the normal 48-attempt budget. At full demand this leaves 24 slots for
legacy work. Unused legacy attempts can still pass to the shared queue.
The existing outer and per-pass limits apply. For small budgets the previous
allowance of up to eight shared targets is retained.

Nineteen worker tests passed on source 4d06b61. The first two offline
callbacks on one private queue completed in 62.38 and 59.19 seconds, adding
24 shared scores each. The third callback's process was killed by its 256 MiB
audit cgroup. This stress trial used one interpreter across cycles and a
temporary queue on tmpfs. The kernel recorded a cgroup OOM. The trial provides
two completed cycles.

Isolated release-matched source 07d9b24 differs from d1941227 only in the
attempt allocation and its tests. A fresh full monitor using the actual
observation readers finished in 70.95 seconds in a 384 MiB private job.
It added 24 legacy and 24 shared scores, discovered 15 receipts, and withheld
no domains. The full and compact report checksums reproduced. The worker
wrote to a private disk-backed copy of the shadow data. The 13:52 UTC
production assessment on 8c1e5ff8 still rejected all 32 receipts it inspected.

A first minimum-memory harness stopped under the host guard partway through
snapshot creation. The worker was then tested independently of copying:
a new disk-backed 4,440-file snapshot with five consistent SQLite backups
finished under separate admission. One fresh complete worker on that snapshot
ran at the installed 256 MiB minimum and exited successfully within its
120-second job budget. It discovered 16 receipts and scored 24 shared targets.
The combined report checksum reproduced. The cgroup peak reached the full
256 MiB limit. This single cycle establishes no spare memory margin.

The census, source checkout, private cycle receipts, memory samples and
minimum-memory report are retained under
`r76/outcome-rollout/capacity/` in the November 20 handoff. Operational
selection, catch-up time and sustained scheduled throughput remain open.

### Capacity-aware scorer package and rollback

The signed outcome-only revision is
`07d9b24e029762bf91b56544f194e2a9be6772b9`. Its immutable package and
guarded selector are in `artifacts/shared-weather-outcome-capacity-20261120.local/`.
Of the 2,880 release files, two differ from d1941227: the worker allocation
and its tests. The manifest SHA-256 is
`0fbbefe5edbf89cf69ae5ec22a9b9e642b583614a3f56038328d1f74650bb7f2`.
The selector verifies the exact incumbent and successor inventories and
configuration preimages. Live read-only preflight found the incumbent
8c1e5ff8 selected, its owner idle, and its hourly timer active.

On private unit files, forward selection and rollback succeeded. A simulated
reload failure restored the captured prior bytes. An active process or a
competing monitor lock prevented selection. Holding the same lock also
prevented rollback. After release of the lock, the reverse selection succeeded.
The package's `ROLLBACK.md` gives the operator command. A reverse selection
restores the incumbent reader's limitation for v3 originals.

Three successive fresh processes from the packaged release shared a private
disk-backed queue and each exited successfully at 256 MiB. They registered
18, 17 and 18 receipts respectively, with zero invalid. Their shared score
increments were 24, 24 and 14. Each also added 24 legacy scores. The third
pass classified ten targets as expired, consuming ten of its selected work
slots without acquiring observations. It used 38 of the 48 observation
attempts. The 62 additional shared scores each matched the package's metric
source hashes, original confirmation time, declared row and retained
observation. All three full combined-report checksums reproduced.

The read-only score comparison began after the first legacy batch committed.
All 13,651 legacy and 1,694 shared bodies present at that snapshot remained
byte-identical through the third exit. The shared total rose to 1,756.
The three private invocations ran consecutively, so they establish restart
continuity on this queue. Operational hourly drainage remains unobserved.
Receipts and per-score verification are under `capacity/minimum/packaged-*`
in the private outcome evidence.

### Expired targets and unused scoring attempts

A source refinement inspects at most 48 due targets per pass. A target whose
seven-day deadline has passed and whose observation file is absent can be
classified before original validation. Such rows leave the remaining validation
and observation slots available for subsequent targets. Original validation
failures, missing observations inside the acquisition window and late retained
observations still consume a validation slot. A zero allowance inspects no
targets. Each examined row passes the existing worker guard.

Two independent private databases reproduced the shared queue input for the
third packaged pass. Only that pass's 14 score insertions and ten expiry
deferrals were excluded from each comparison copy. Both readers selected the
same ordered first 48 due targets. The packaged scorer reproduced all 14
original scores apart from their new assessment times and dependent digests.
The revised source produced those same 14 plus ten additional scores.
Both classified ten targets as expired and made zero new measurement requests.
Shared scoring took 13.70 and 22.31 seconds respectively. In a second comparison
with no intervening expirations, both readers produced the same 24 results
and queue counts. The comparison used retained observations and exercised the
shared scoring phase only. The 07d9b24 package predates this refinement.

### Complete expiry-aware worker

Signed release `d3d3ac4f8c885cf83b2d2cb9c71fa87e3182f35e` is staged in
`artifacts/shared-weather-outcome-expiry-20261120.local/`. Its 2,880-file
manifest SHA-256 is
`1bf8683f8c7be4e34d48ec2cd35d1e30c900c58bf73af69fed1a2a73386b913f`.
Only the shared queue and its tests differ from signed release 07d9b24.

The actual monitor CLI ran at the existing 256 MiB admission floor against a
disk-backed private shadow with five copied databases. The input reproduced
the ten expirations from the earlier packaged pass. With production observation
readers it registered 15 additional receipts, classified all ten expirations
and recorded 24 shared and 24 legacy scores. All 24 shared results matched
the measured scoring-phase trial after excluding assessment time and its digest.
Aggregate completion came 71.65 seconds after the outer report's assessment
began. The process exited successfully with no withheld domains, and the full
combined report checksum reproduced.

The private selector rehearsal passed forward, rollback, reload restoration,
busy-owner refusal, refusal under a competing lock in both directions and
retry after unlock. Read-only preflight verified the current incumbent and
timer. The release includes the exact preimage and operator instructions in
`ROLLBACK.md`. Qualification evidence is under `capacity/expiry/` in the
private outcome handoff.

A separate cold replay selected the incumbent for the original November 1
score and the successor for the retained v3 input, based on each score's
recorded numerical source hashes. Both scores reproduced byte for byte.
