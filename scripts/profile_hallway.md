# Replaying hallway calibration

Run this offline with one CPU thread, a read-only filesystem, no network and
the same Python and numerical dependencies as the selected learner. Use an
admitted job with enough room for imports and the original model. The HOME
trial used a 95% CPU quota, 1100 MiB maximum, zero swap and 190 seconds.
The script stops between stages or at a fit checkpoint after 170 seconds.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD/openhab/scripts:$SOLAR_ANALYTICS_SRC"
EARTHSHIP_QUALIFICATION_FIT=1 "$LEARNER_PYTHON" -B scripts/profile_hallway.py \
    --native "$NATIVE_STATE" --shared "$SHARED_STORE" --evidence "$MORNING_EVIDENCE"
```

Use a trusted, independently verified private morning evidence directory
covering one month. The operator must check the observation packet hashes
and original sensor epochs before running. The tool consumes the resulting
measurements directly and cannot verify receiver packets by itself.

* `issues.json` maps day strings to confirmed state ID (`state`), bundle ID
  (`bundle`) and original ISO issue timestamp (`issue`).
* `comparison.json` lists one record per day with integer `day` and
  `actual` mapping exact UTC ISO target timestamps to observed hallway °F.
  Hours +2 through +10 must all be available. A 06:00:15 local issue
  therefore uses 08:00:15 through 16:00:15 on an ordinary day.

Every replay checks the confirmed state, original model digest and training
grid, reproduces the original fit and all 24 hourly air predictions exactly,
then compares a 28-day refit on the same weather, solar geometry and initial
conditions. The output gives aggregate stage CPU and elapsed seconds, process
peak RSS on Linux, hourly errors and daily peak errors. Bias is predicted
minus measured. The daily peak is the maximum of the nine matched points.
The 28-day alternative is a retrospective experiment. The command prints
metrics, has no activation path and grants no release authority.

## HOME check on 2026-12-20

Six December 14–19 morning issues reproduced exactly. Across 54 matched
hourly temperatures the deployed model had 0.79 °F mean absolute error,
versus 4.41 °F with the shorter history. Mean absolute peak error was
0.72 °F versus 6.75 °F. Retain the current history. A separate 14-day
rolling comparison using measured weather favored the shorter history.
That comparison cannot establish performance with forecast weather.
Six consecutive winter days cannot establish annual accuracy.

## Measuring source assembly

Append `--rebuild-sources` to the command above for a full historical check.
Mount the original native tree read-only at the recorded absolute paths.
The profiler bounds the number of inputs using the production learner's
limit, requires the original files inside that tree, and calls the same
`collect` function at the original assessment time. A mismatched history
digest aborts the run before fitting. Missing inputs are an error in this
mode. No live openHAB request or substitute observation is made.

For repeated offline experiments, the default uses the archived grid after
checking it against the original model's dataset digest. Run the full
check first when qualifying an archive. This shortcut does not replace
source verification for production acceptance.

On December 20, rebuilding the six original histories took 28.56 seconds
elapsed in the collection stage. The six original fits took 1.26 seconds.
A separate run preparing examples from the archived grids took 0.75 seconds
for that stage. Both runs reproduced all 144 hourly predictions and
returned identical error summaries for both models. The timings cover
different preparation paths and exclude production scheduling, acquisition
from live services and activation. They are not end-to-end learner timings.

## Scheduled learner and assembly replay, 2026-12-20

**Production observation.** The 12:50 MST learner finished at 12:53:26
and selected a new deployment. Two-second samples followed the learner
via process ancestry and cgroups. The last sample of the main scope
reported 129.25 CPU seconds and 617 MiB peak memory. It had no individual
CPU quota. The shared eight-CPU pool added zero throttled periods between
19:47:21 and 19:53:25 UTC. These values do not describe every child job.

Three short-lived child scopes ran at 20% of one CPU. Their last samples
showed throttling in 23 of 35, 172 of 185, and 284 of 284 periods, in
start order. The separate activation owner also showed throttling at 30%.
A pool counter alone misses these limits. Counts can omit the last two
seconds of a scope and cannot be added to derive wall time saved. Preserve
the resource handoff's per-worker budgets. The completed cycle gives no
evidence of a missed deadline or a need to raise the shared allocation.

**Implementation.** Reuse the validated, frozen measurements for the
internal assembly check within one call. Provide a separate copy to the
capture code. Keep the full-interval journal read, clock and revision
checks, output restoration, lineage and measurement comparisons. Every
public verification, write or read prepares its own original inputs.

**Offline comparison.** Load the seven original parts in the scheduled
run's manifest, check each hash and verify the retained v2 assembly.
Replay its journal using the original capture clock and revision for
both implementations. Compare canonical bytes of the resulting record
and binding to the retained originals on every trial. With one thread
and an 80% CPU quota, timings in old/new/new/old order were 2.2695,
1.7672, 1.7573 and 2.2715 process CPU seconds. All four pairs matched.
Mean assembly CPU decreased about 22% on this input. This excludes file
loading, persistence, fitting and activation. The process high-water
mark across the four trials was 155260 KiB. Focused assembly, input and
command tests passed (75 tests).

**Release status.** The scheduled cycle used the original implementation.
A new installation must use its own assembly revision and retain the old
source for replay. The fixed revision above is an offline comparison
input only. Qualify the paired sources and rollback against the latest
selected deployment before any switch. No live speedup has been measured.
