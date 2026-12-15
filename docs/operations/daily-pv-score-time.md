# Daily PV score scheduling on HOME

Only the existing timer changes phase. The score is assessed at minute 32 of each UTC hour. The timer retains a 15 second random delay, persistence, startup readiness and the same service. There is no additional job or retry. The former minute 55 appears in the November service inventory and retirement evidence. Those are historical observations.

## What the job measures

The scoring target is the hour preceding the last UTC hour boundary at least five minutes before launch. For example, a launch at 21:32 UTC on December 15 evaluates the interval from 20:00 through 21:00 UTC with the right endpoint excluded. The old 21:55 UTC phase would have selected the same interval. The ordinary read happens earlier under the new calendar, so observations arriving more than 32 minutes late can change coverage. Do not replace an original just because a later read includes more rows.

Use the original selected input, the recorded OpenHAB energy interval and the enrolled controller-input proxy. A score deferral remains a gap in the scheduled ledger. A comparison made later in a separate study has its own observation and assessment times and cannot be inserted into that ledger as an on-time score. Weather generation, household forecasts, accounting, charge control and calibration eligibility are unchanged.

## Evidence behind the phase

Systemd reported 76 hourly score starts from December 12 at 16:00 UTC to December 15 at 20:00 UTC. Seventy-five completed. The other attempt deferred after five admission refusals during a learner and energy forecast run. Completed jobs took 8.16 seconds at the 95th percentile, with a maximum of 31.13 seconds. Two completions for unrelated jobs had no matching start inside the journal extract. Exclude them and the two clipped boundary intervals from concurrency estimates.

The same 76 launch offsets, shifted to minute 32 and given a duration of 8.162 seconds, overlapped no calibrated energy or native daily learner intervals. The minute 55 simulation overlapped 46 energy and 10 learner intervals. At 90 seconds, the comparison still found zero such overlaps at minute 32. Other household work can coincide. The test uses observed starts and durations and cannot guarantee an admission. Preserve the shared resource limits and record any future deferral.

## Tests and deployment

Run `python3 -m pytest -q scripts/test_daily_pv_timer_dst.py` with systemd-analyze installed. The calendar tests include both Denver folds and the spring transition. The maturity check compares the former and proposed minutes through the jitter, coalescing and admission intervals.

HOME retains its original timer fragment and UTC drop-in. Use the verified managed calendar transition to install the later override while the scorer is idle and the previous run is confirmed. Both next calendar times must fall in the future and represent the same scoring hour. Hold the existing worker lock, stop only the timer, preserve its previous trigger, reload the user manager, and start that timer. Verify its one effective UTC calendar, selected worker, unchanged last trigger and absence of an extra score. Observe the next natural service and inspect its original publication and measured interval before reporting runtime success.

## Withdrawal

Use the paired calendar restore while both candidate hours remain ahead and the scorer is idle. Compare every input with its signed digest before removing only the matched phase override. Preserve the startup check, prior UTC override and timer fragment. Recheck the previous trigger, minute 55 UTC, service and unchanged reader and resource limits. Verify the next scheduled result against its original input. Keep the score database, selected-root cache, forecast history, reported evidence and all other timers intact. A different live reader or override requires a fresh comparison.
