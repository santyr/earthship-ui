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
