# Incremental PV confirmation discovery on HOME

All times are UTC on December 12, 2026.

## Source

Apply [the PV reader patch](PV_INCREMENTAL_20261212.patch) to the
signed capacity reader `ab9f3d3fefcb`. The patch passed a dry application
against that release. The candidate `de34215b7b92` differs in two Python
modules and one test file out of 3,160 verified files.

The old 49,152 combined entry limit could reject a valid archive while
the owner still had capacity. The reader now uses the owner's 196,608
per-directory and 344,064 total object ceilings. It stores the winning
confirmation and a checksummed list of eligible marker and state identities
in the existing derived SQLite database. Each record costs 65 bytes.
Derived headers rotate at 24,576 rows to retain 8,192. The database
remains capped at 64 MiB with room reserved for its rollback journal.

Each lookup still enumerates names and checks historical file signatures.
That work is linear. The expensive JSON and root checks run on uncovered
markers and the previous winner. A late marker is considered even if its
clock predates the checkpoint. Confirmations newer than the requested hour
are reconsidered on later runs. Changed signatures or earlier targets
require a full comparison. Missing covered markers stop selection.
The scorer always reopens the selected originals and applies the original
expiry, availability and tie-breaking rules. A missing or withdrawn winner
cannot turn into an older favorable score. Losing the cache requires a
validated rebuild before normal operation. Keep the matching rollback copy.

## Offline verification

Two regression tests failed before the change. The final six-file suite
passed 80 tests. The 49,153-marker test simulates signatures and exercises
real SQLite membership across chunks. It does not measure a full archive.
Qualification rehashed 6,703,474,021 original bytes from 19,744 cached roots
under the production admission launcher in an isolated directory.

The 15:00 score reproduced all original fields except the runtime manifest
and score digest in 28.711 seconds. Both readers selected byte-equivalent
canonical inputs for 16:00. Separate private comparisons including pressure
checks and SQLite quick checks took 22.921 seconds for the deployed reader
and 2.183 seconds for a warm candidate with 28,837 covered confirmations.
This is a single comparison. The candidate's initial checkpoint took
17.189 seconds using prevalidated headers. No live meter queries, backdated
scores or publication changes were part of these checks.

## Deployment and scheduled operation

The 17:40 capture was refused by the existing memory-pressure check.
The 17:45 issue reached the five views, advice and openHAB with its
18:00:15 deadline. The hourly weather publisher finished at 17:47:40.
The first switch attempt yielded to the thermal scorer. At 17:48:40
the idle selector installed the paired source and derived database.
All worker limits and timer definitions matched. The next timer firing
shifted by one second within its existing randomized delay.

The 17:55:06–17:55:12 scheduled service scored the 16:00 hour using six
eligible intervals. Its result, SQLite selection and original score
`a3b21b0012be` agreed with both changed source digests. The 17:50:15
and 17:55:15 forecasts matched openHAB, the five prepared scopes and
advice with ten forecast days and unchanged fifteen-minute deadlines.

To roll back, use the private December 11 handoff evidence under
`rollover/pv-incremental-20261212` during a quiet window. Verify the
current selector and signed manifest, then run `python3 -B restore.py`
there. It checks the idle lock and timer margin, saves the displaced
cache, restores the predecessor cache, removes only the owned drop-in
and verifies the previous effective service and timer. Check the next
ordinary score separately. Original reports remain in place.

## Independent multiday evidence

Read-only replay on December 12 matched the December 8 reconciliation.
For the December 4 and 5 forecast origins, equal-date PV mean absolute
errors in watts were 954.77 raw and 895.05 fitted at one local day,
177.61 and 369.93 at two, and 248.56 and 443.93 at three. Shared dates
reused the same original observations. No model was promoted.

The separate 72-hour battery and AC-load comparison matched the three
frozen local dates, eleven targets each. Mean absolute error on those
dates was 1.672 percentage points for nominal charge and 7.667 for
holding initial charge. Holding initial charge won on December 4.
AC-load mean absolute error was 0.04317 kWh. These overlapping windows
do not establish physical cutoff behavior or general predictive skill.
