# Multiday candidate enrollment on HOME

All times are UTC, December 12, 2026.

## Failure and repair

The separate calibrated scorer returned success for its shared energy
results while reporting a deferred candidate. From 08:00 to 17:54,
89 results had a candidate ValueError. The last checkpoint was at 08:01.
With the selected receipt routes mounted read-only, capacity passed,
all 355 indexed origins were inspected, none were due, and discovery
failed inside multiday_receipt.validate_retention. The writer's 17:00:15
offer included 159 files in 2,057,440 bytes. The older scorer accepted
at most 128.

[The patch](MULTIDAY_READER_20261212.patch) is relative to the installed
597-file scorer, including a standalone boundary test for the project
test directory. The reader accepts the same maximum of 176 files as the
installed writer. Exact source membership, per-file and aggregate byte
limits, hashes, custody paths, freshness, deadlines and actuation
restrictions are unchanged. Only household/multiday_receipt.py differs
in the candidate. The scorer's own source discovery limit is independent.

## Qualification

- In-memory discovery accepted the actual offer. Five altered, missing,
  oversized or mismatched package variants were refused.
- The focused scheduling, discovery, boundary and replay run passed 28
  cases. The broader receipt, archive, boundary and outcome batch passed
  51 cases and failed two assertions about preparing new cutoff-aware
  forecasts. Both failed on the predecessor scorer too. The installed
  writer passed both. The scorer is a reader of those forecasts.
  Counts overlap. Test setup initially lacked the measurement helper
  and then the forecast JSON fixture. Both were restored privately.
- The retained 72-hour result replayed exactly with matching meter epochs
  in 3.719 seconds. In the first full rehearsal today's rolling index no
  longer covered the old test targets. That attempt failed its zero-query
  assertion. No live measurement connection was allowed.
- The repeat used the matching retained shared index for historical
  packet lookup and the current core checkpoint for ordinary scoring.
  Both historical reports matched their original measurement packets and
  measured metrics. The private scorer took 45.897 seconds against the
  75-second deadline, with 308,662,272 bytes peak memory under 768 MiB,
  zero limit events, zero live measurement connections and no live writes.

## Installation

At 18:13:17 the original selector workflow installed signed manifest
`0825f70326a2` with an exact source-path substitution, restored the
timer and left the service idle. The rollback preflight passed.
The predecessor and the shared v2 checkpoint were retained.

During an authorized idle window, enter the private December 11
handoff's `rollover/multiday-reader-20261212` directory. Run
`python3 -B select-reader.py rollback` for the preflight. Recheck
other workers and the deployed baseline before running the same
command with `--apply`. Verify the restored timer and next natural
result. This restores the earlier reader with its 128-file limitation.
It does not reverse scheduled reports or original observations.

## Natural readback

The 18:15:58–18:16:41 automatic run read the new source and the
original packed receipt selection. Core scoring used two source
queries. Candidate discovery scanned four markers and enrolled the
real 18:00:15 offer, increasing the index from 355 to 356 origins.
The marker, index, offer and 159-file package agreed. The original
source window deferred candidate measurement. The one-hour target
is eligible from 19:05:15. This result establishes enrollment only.
The 18:15 household issue and its original 18:30:15 deadline agreed
across five UI views, advice and openHAB.

At 18:13:40, the calibrated archive used 26,753 of 32,768 entries
and 3,542,944,268 bytes of 8 GiB. The separate forecasts and outcomes
directories used 17,197/20,000 and 9,463/10,000 entries respectively.
These are pre-reservation counts. A durable capacity repair needs
coordinated treatment of the owner and its historical readers.
