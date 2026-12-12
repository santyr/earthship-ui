# December 12 meter recovery

## Scope and results

The 18:37:04 UTC census found 55 comparisons with both source packets
missing across 33 distinct meter targets. All 3,707 shared score
revisions had been searched. The separate multiday schedule supplied
one original pair for December 10 at 17:00:15 UTC. Its original receipt
clocks and identity were preserved.

At 19:42 UTC the restricted database reader recovered the other 32
pairs directly from openHAB history. Each target used the original
one-hour AC reader and the original two-row BMS endpoint reader.
Both use bounded read-only repeatable-read transactions. Actual
requests and receipts used the December 12 clock. Reading the set
and checking all 33 pairs took 2.405 seconds. All endpoints had
rows and all AC windows were accounted with 99.9927% to 99.9945%
coverage. These checks alone do not establish matching meter epochs
or eligibility for a particular forecast.

## Combined assessment

The December 8 11:00:15 UTC forecast was missing both the 48 and
72 hour observations. The private run at 19:42:22 UTC on December 12
combined four shared targets with those two later acquisitions.
The selected dispatch implementation replayed the forecast and
sealed one 125,193-byte compressed report for all six leads. A separate
networkless cold replay from the retained source bundle loaded 110
project modules and reproduced report 52059f421233 (compressed digest
prefix), including its original clocks. The original was loose.

| Hours | Battery | AC load |
| ---: | --- | --- |
| 1 | scored | excluded by availability |
| 6 | scored | scored |
| 12 | scored | scored |
| 24 | scored | excluded for 98.59475% coverage |
| 48 | scored | scored |
| 72 | scored | scored |

The combined report preserves exclusions and supports one current
assessment of previously unscored horizons. It cannot recreate prior
assessments. Do not replace a previously enrolled or archived report.

## Reproduction and limits

The private work directory was multiday-reader-20261212. Use the
selected scorer as the first project import path and the existing
admission launcher. Keep the production owner, shared state and
selected release read-only. Use a private meter-recovery directory
with empty private, scratch and reports subdirectories on disk.

1. Run the two test files and originals.py offline. Sixteen tests
   passed. The latter uses the dated coverage evidence, the negative
   shared search result, the pinned receipt selection and the active
   multiday index. It considers complete matching pairs only.
2. Run meter_packets.py with the approved restricted local energy
   reader. It checks existing pairs and only acquires absent ones.
   Leave private packets and credentials off the review branch.
3. With networking disabled run grouped.py with the exact origin
   from the original census. The run refuses active or archived
   candidates. It keeps the real assessment time, verifies the
   schedule is unchanged and writes only private evidence.
4. In a fresh isolated namespace project reports read-only over
   the original outcomes directory for the replay process only.
   Run replay.py with the same origin. Require exact byte and clock
   agreement and cleaned scratch before counting a cold replay.

The live scorer, schedule, owner archive, model and equipment remained
unchanged. One private result does not qualify the other 71 cases.
Recheck current enrollment, deadlines, quota, source manifests, owner
exclusion, source custody and rollback before any installation. The
ordinary scoring path retains its existing scheduling limits.

## Bounded reconciliation follow-up

At 20:34:52 UTC the private set contained 21 assessments with 126
endpoint packets and 105 load windows, totaling 2,640,795 compressed
bytes. These are counts across assessments, not unique readings.
Six assessments had completed isolated replay including the original
pilot. Each matched the original clocks and bytes and reported cleaned
scratch, no acquisition, no actuation and no operational selection
change. This snapshot leaves the remainder unverified.

* Run batch.py in the read-only owner namespace. It skips live and
  archived records after identity checks. It checks the digest of
  already assessed private reports before resuming. The loop admits
  at most six assessments and starts no more after 20 seconds.
* Run replay_batch.py under the separate read-only report projection
  described above. Each replay invokes the original isolated runtime.
  An existing proof file prevents re-execution. The projection below
  independently checks evidence before counting it.
* Add the matching multiday-revision-audit-20261212 directory to the
  Python import path alongside the deployed scorer. Run grouped_budget.py
  with the actual owner mounted read-only and no report projection.
  It compares current enrollment with the fixed cohort, verifies proof
  fields and both byte hashes, and evaluates a prospective index in
  memory. It omits assessments without replay evidence. Existing and
  newly proposed pending lead counts use the actual scheduler. It
  checks the archive reservation for the proposed files and rejects
  an observed change in the owner directory or index during inspection.
  The pending lead counts remain estimates of later demand. The check
  cannot reserve future writes or authorize an installation.

All 31 focused tests passed, including the earlier budget tests and
new refusal cases for modified evidence, missing replay and duplicates.
The work used the project launcher with one optional job at a time,
no networking, 768 MiB, 24 tasks and the normal admission thresholds.

At 20:37:43 UTC a read-only projection inspected 359 scheduled origins
and 9,480 outcome entries. One of the 73 was already active. Six
verified proposals added 753,537 compressed bytes in memory. The
resulting 365-origin index occupied 223,713 bytes. All six proposals
had complete source coverage under the scheduler, leaving 16 future
leads across the previous active set and 514 free outcome entries
before later writes and reservations. The 66 without replay proof
were excluded. The owner and schedule stability checks passed.
Elapsed time was 24.16 seconds. No schedule entry or outcome file
was installed. Recheck against the then-current owner before rollout.
