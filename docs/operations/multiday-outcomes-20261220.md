# HOME multiday battery outcomes, 20 December 2026

**Keep the existing operational horizon.** The 72-hour candidate improves
mean absolute error on the pooled sample, but misses more often than the
initial-charge baseline, has a worse 90th percentile, and performs poorly
on recent targets. The lowest measured endpoint in the 72-hour comparison
was 81%. These observations cannot qualify low-reserve forecasts, charge
completion, extended thermal projections or automated controls.

## Matched battery measurements

The [aggregate results](multiday-outcomes-20261220.json) cover a frozen
18:09:37 UTC schedule of 772 candidate origins from November 1 to December
20. It includes 388 active and 384 archived origins. The scored reports cover 79 scoring
cohorts. These are prospective candidate forecasts. The operational
publisher did not select them. Treat the pooled results as a diagnostic
across changing models, input streams and dates.

All errors are percentage points of reported charge. Hold predicts the
charge observed at issue time. Bias is forecast minus observed. P90 uses
the nearest rank of absolute error.

| Lead | Target time passed | Scored | Candidate MAE | Hold MAE | Bias | Candidate P90 | Hold P90 | Candidate worse |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 24 h | 768 | 675 | 2.248 | 2.084 | +1.959 | 3.735 | 4.000 | 476 |
| 48 h | 758 | 589 | 1.846 | 1.766 | +1.810 | 3.363 | 3.000 | 418 |
| 72 h | 735 | 502 | 1.764 | 1.859 | +1.685 | 3.418 | 3.000 | 351 |

The trailing seven elapsed days use target times through the schedule
timestamp. Candidate versus hold MAE was 1.485 versus 0.296 at 24 hours
(142 pairs), 1.673 versus 0.384 at 48 hours (146), and 1.652 versus
0.419 at 72 hours (124). This is a retrospective diagnostic slice.

Overlapping issues share observations and weather. Keeping only the longest
scored lead per target gives 904 target times and MAE of 2.249 versus
2.019. A separate exercise selected the first mature issue at each lead,
then the next issue strictly after the previous endpoint, before checking
outcome availability. Only 36 of 40, 17 of 21 and 11 of 15 windows had
qualified measurements respectively. Even these windows can share weather
regimes and training inputs.

## Coverage and provenance

The offline check reopened active and archived references with the installed
scorer and its selected receipt reader. It checked identity, issue clocks,
hourly PV balance, cumulative flows, minima, first crossings, endpoints
and paired errors. It also checked the recorded AC prediction for each
scored ending hour using actual covered seconds. At 24, 48 and 72 hours,
463, 407 and 352 such hours qualified. Their MAEs were 0.0427, 0.0473
and 0.0482 kWh. These are ending-hour errors only. The review did not
retrain a model or replay every upstream measurement from scratch.

Re-reading original openHAB BMS packets with the scorer's endpoint parser
reproduced 3,994 scored pairs over 1, 6, 12, 24, 48 and 72 hours. Seven
stream epochs occurred among the measurements. The [BMS evidence rule](../../openhab/rules/bms-soc-evidence.js) matched
the installed rule body in the December 20 inventory. It starts a new stream
when private state is absent or its clock goes backward. A stream change
alone cannot tell us whether the hardware changed. Keep the original epoch
check until independent calibration and physical continuity are established.

A changed epoch excluded
93, 168 and 233 targets at the three long leads. Another lead had a matching
observation at 229 of those 233 times. This cannot establish continuity
with the original forecast's meter epoch, so the exclusions stand. One
48-hour outcome still awaiting assessment at the snapshot was scored at
18:11:46 UTC and remains outside this review.

The lowest projected charge was 62%. No projection crossed its specified
cutoff. Only 354 trajectories included a separate 10% floor calculation.
The other 418 lack that evidence. An absence of reported shortfalls
does not establish coverage of a real cutoff or recovery event.

## Reproduction and limits

The private review retains the pinned index, original scorer binding,
verification scripts, two derived batches and their checksums. Each batch
contains the same schedule pin, total count, half-open index range and
details ordered by retention identity. The public summarizer expects these
already verified batches. It checks their digests, completeness, repeated
origins, matched errors and observation agreement. It cannot attest the
underlying equipment or replace source verification. Run from the source
root with the retained evidence directory in `AUDIT`.

    python3 -B scripts/test_review_multiday_scores.py
    python3 -IB scripts/review_multiday_scores.py \
      --at 2026-12-20T18:09:37.984392+00:00 \
      --schedule-sha256 9a12cc46cfa5bb2157f8049ea052dd2a9fc66480af3cee7c46b1aba1ff4b85a5 \
      --part "$AUDIT/batch-0-8.fUDl5Gcj" 0a6ff4ea67242ab60a88d300e8f79fb9bd20741c413344499596e8692f39968a \
      --part "$AUDIT/batch-8-772.HA3Owb1t" ba666efbc537d9885b30b4b0f2324c09b730ddf44eb079a1682ba25146657b5c

No runtime change or rollback is required. Future qualification needs a
prospectively fixed evaluation policy, comparable source epochs, independent
seasonal observations, load coverage, and evidence in the reserve ranges.
Do not apply a constant bias correction from this sample.
