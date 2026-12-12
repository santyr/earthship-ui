# Calibrated forecast coverage on December 12

Times are UTC. The live reader and the isolated census used the same
receipt selection and digest. The writer retains an hourly offer in
its existing checkpoint. Discovery can consider that offer plus enough
markers in filename order to reach four marker checks per pass.
A new offer can replace an older one before enrollment. The archive
scan still considers the older marker, but its position depends on
the filename. Restoring reader compatibility does not establish
historical coverage.

## Read-only observations

At 18:27 the census examined 8,462 retained v2 markers. It checked
919 recent receipt hashes and selected origins since December 7 at
minute zero with conditional forecasts and fresh original availability.
Of 74 eligible origins, only the 18:00:15 December 12 issue was indexed.
The other 73 passed the scorer's normal marker enrollment in memory,
including archive membership checks. The production schedule remained
unchanged across the 8.22-second check. The table counts missing eligible
origins only. A zero does not establish continuous forecast production.

| December UTC date | 7 | 8 | 9 | 10 | 11 | 12 through 18:27 |
|---|---:|---:|---:|---:|---:|---:|
| Missing eligible origins | 21 | 22 | 10 | 0 | 3 | 17 |

The 18:00:15 candidate reproduced its original forecast and clocks in
1.99 seconds from its retained source package without live observations.
The first measured outcome is a separate verification.

## Admission implications

Enrolling every missing candidate together would raise the active
schedule from 356 to 429 of 512 origins. Six reports per candidate
would add 438 files. At the 18:13 measurement only 537 outcome entries
remained before reservations. Retries, other publications and archive
pages also use that namespace. These numbers rule out treating the
aggregate byte quota as sufficient evidence of safe catch-up capacity.

## Ordinary scoring and independent replay

At 18:30:53 the installed timer started the selected scorer. It exited
successfully at 18:31:43. The schedule reached 357 active origins.
The worker enrolled one of the 73, issued December 7 at 17:00:15,
and scored its one-hour battery endpoint using one query with two
meter rows. The first-hour load was excluded by the availability rule.
The receipt had 159 files. The report bound the selected reader and
its original assessment and source clocks. Replaying report
a69ba090fdfe from the original artifacts without a network reproduced
its bytes and clocks in 4.67 seconds. Promotion remained disabled.
72 of the initial census cohort still needed reconciliation at this
check. The December 12 18:00 case is tracked separately.

## Revision inventory

The accompanying read-only audit uses the selected scorer's v2
schedule parser, historical pages and private file reader. The
six tests exercise damaged bytes, identity mismatch, an inactive
page, namespace exhaustion, an index rewrite and differing inputs.
Run the tests with the selected scorer on the Python import path.
Run the census with the normal publication guard, read-only originals,
and a private disk-backed output directory. No production code changed.

At 18:32:34 the guarded inventory finished in 26.25 seconds. It found
9,465 outcome entries, 174 schedule pages and 3,283 multiday reports.
It checked both identity hashes and the compressed filename hash.
The active and archived references covered 548 reports. Another 1,141
earlier revisions had matching fixed inputs and a subset of the
selected measurement packets. These represented 69,472,540 bytes.
The remaining 1,594 had different fixed inputs. No two reports shared
the same retention ID, fixed inputs and packet set. A filter for
exactly repeated inputs would therefore recover zero entries here.

This audit covers schedule references. It does not establish all
consumer or rollback dependencies. All originals remain protected.
No report was relocated, removed or backdated. No service limits,
models, admission checks or equipment permissions changed.

## Measurement coverage at 18:37:04

The guarded reconciliation took 25.94 seconds using both production
indexes on read-only mounts. Each original marker was checked again.
The selected scorer checked 133 distinct target clocks for the 73
candidates. It made no new measurement queries. Five tests passed
for overlap, partial prior data, missing inputs, the maturity boundary
and bounded admission.

| Lead hours | In candidate | Required packets available | Missing both packets | Immature |
|---:|---:|---:|---:|---:|
| 1 | 1 | 72 | 0 | 0 |
| 6 | 1 | 67 | 0 | 5 |
| 12 | 1 | 62 | 0 | 10 |
| 24 | 0 | 53 | 0 | 20 |
| 48 | 0 | 31 | 22 | 20 |
| 72 | 0 | 20 | 33 | 20 |

The 55 gaps cover 33 distinct December 10 and 11 clocks. These are
gaps in the retained packet lookup. The upstream meter record was
not queried. A packet being present does not qualify its measured
value or imply that scoring passed. One candidate was enrolled and
72 remained outside the schedule at this check. The next ordinary
run advanced the enrolled candidate through 24 and 48 hours, reusing
two packets each without new measurement queries.

## Calibrated owner inventory

The original whole-owner audit accumulates all rows in RuntimeFiles,
limited to 16,384 entries, and encodes one document limited to 16 MiB.
The explicitly selected owner permits 32,768 entries and 8 GiB.
The companion capture_owner_pages reader uses the existing original
hash helper and the explicit owner policy, with at most 256 files and
1 MiB per page, 64 MiB of page metadata in total. It preserves original
paths, signatures and hashes and rechecks the snapshot before return.
The original helper and production admission remain unchanged.

Twelve focused tests passed, including equality with legacy object
rows, namespace and byte limits, mutation between pages and hard links.
The guarded read-only run finished at 18:43:13 UTC in 66.70 seconds.
The caller persisted and read back 105 private pages with 18,826,902
metadata bytes. The manifest covered 26,766 files and four directories
with 3,552,022,304 original bytes. It classified 4,041 files as
controls or unknown. All remain protected. The manifest is a point
in time inventory. No production storage was reclaimed or modified.

## December 7 candidate through 72 hours

The 18:46:47 result retained the 72-hour report for the same recovered
candidate. Its target was December 10 at 17:00:15. The earlier lookup
had found neither required packet at that clock. Two normal source
queries supplied the endpoint and the preceding hour, with two battery
rows and 727 AC rows. All six battery horizons scored. Five load
horizons scored, with the one-hour lead correctly excluded by issue
availability. At 72 hours the AC coverage was 99.994% and absolute
error was 0.00572 kWh. The battery model and hold-initial comparator
both had zero absolute error on this endpoint. This single comparison
does not establish predictive superiority.

Read-only cold replay reproduced the complete report ee3296088894
and its original clocks in 4.80 seconds. The first-hour report and
the final report use distinct outcome configuration records. The
archive selection check refused the earlier report even though its
measurement packets matched. Both originals remain protected.

The 18:58:23 independent comparison reproduced this same 72-hour
result with both current meter epochs. The cutoff forecast was present.
This observation does not verify physical cutoff settings.

## Isolated revision return

Twelve focused cases passed. The first integration attempt refused the
December 7 first-hour record due to the configuration difference above.
The second selected the latest eligible earlier record by assessment
time and digest. The census checked 548 referenced records, 1,599
revisions with different inputs and 1,141 earlier matching revisions.
Every reference from every archived schedule page was protected.
The private test copied 103,358 compressed bytes. Its sealed plan,
2cc90cf73e97, is separate from the original reports.

The installed collection module imports a catalog helper unavailable
in the selected scorer. The drill used standalone copies of its three
file primitives, compared by Python syntax tree with both the selected
and development implementations. It only operates on a private fixture.
Normal scoring and production collection code are unchanged.

For reproduction, run the drill with the selected scorer on the import
path, the normal admission launcher, no network, read-only originals
and a fresh private working directory containing a scratch directory.
Run prepare first. Pin its printed plan identity for all further calls.
For archive verification, project the private revision-drill/archive
directory over the outcomes directory as a read-only bind mount inside
the isolated job only. Run archive with the pin. In a separate job
without that projection run return with the same pin. Repeat verification
using the private revision-drill/active projection and the active mode.
Each verification checks the projected device and inode against the
fixture, preventing fallback to live originals.

Both reads reproduced report 17fd08033b26, with expanded bytes
b7f1c521bc07 and the original clocks. This qualifies one private
loose-candidate rehearsal. Packed candidate replay, all consumer
references, owner exclusion, rollback capacity and an authorized
live transition remain separate. No production files moved.

## Packed candidate rehearsal

The second isolated drill requires the existing signed scorer manifest
and matching receipt selection. Add --packed before each mode and use
packed-revision-drill for the private projection. The selection verifies
the literal original marker and its digest. No loose copy of the receipt
may be present. The replay uses the scorer's packed receipt route.

Fourteen tests passed. At 19:02 there were 476 packed routes among
the 1,141 earlier matching reports. The latest matching packed case
used a 103,712-byte private copy. Both archive and return projections
reproduced 87e8c279f90a with expanded digest 88df78f83454. The private
plan starts with 991397357899. This is a single packed case, with no
production relocation.

## Current scoring and schedule pressure

The scheduled scorer ran from 19:05:51 to 19:06:40. The 18:00:15
original scored its one-hour battery target at 19:06:35 from one
retained endpoint with zero new source queries. Its load window was
excluded by original availability. The report, runtime, indexed
reference and checkpoint matched. The 19:00:15 issue also entered
the schedule, increasing it to 358. The 19:05:15 household issue
reached the five views, openHAB and advice with a 19:20:15 deadline.

The 19:07:13 read-only recovery calculation used the selected scorer,
original marker paths, fixed census and receipt selection. It replayed
all 72 remaining enrollments in memory and reopened all 430 proposed
origins. The resulting schedule would require 246,035 bytes. No
checkpoint was written. The first outstanding lead of every origin
matched the existing scheduler. Two additional lead-accounting tests
passed. The run took 24.95 seconds.

The active schedule had 11 outstanding leads, none mature. The
additional 72 origins would require 432 lead reports, 358 mature.
Of 10,000 slots, 9,472 were occupied. With one successful report per
lead, just 85 slots would remain before reserves, new arrivals, other
score writers, retries and archive pages. A simultaneous live catch-up
cannot be justified by the schedule's 512-origin limit alone.
