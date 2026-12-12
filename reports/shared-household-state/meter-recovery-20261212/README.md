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
