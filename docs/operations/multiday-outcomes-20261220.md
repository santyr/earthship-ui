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

## Overnight discharge comparison

Keep the current model. The median difference across nine complete December
nights was 23.971 W of DC draw above AC load divided by 0.95. The experiment
added this difference once to the storage calculation during Denver hours
starting at 19 through 04 with zero predicted PV throughout. Its physical
cause is unknown. No change was made to the issued AC load, bank capacity,
charge acceptance, reserve advice or equipment.

### Forecasts frozen before outcomes

All three original receipts reproduced their nominal storage trajectories
and all 18 frozen alternative endpoints exactly. The original outcome reports
scored every endpoint. Entries show signed error in percentage points,
issued / adjusted / hold. Times are UTC in December 2026, at 15 seconds
past the minute. The first two issues started at 17:00 local the previous
day and the third at 02:00 local. The primary endpoint was 12 hours.

| Hours | Dec 14 00:00 | Dec 15 00:00 | Dec 16 09:00 |
|---:|---:|---:|---:|
| 1 | −0.280 / −0.280 / 1 | −0.280 / −0.280 / 1 | 0.192 / 0.069 / 1 |
| 6 | 0.109 / −0.384 / 7 | 0.080 / −0.413 / 7 | 1.215 / 0.845 / 3 |
| 12 | 1.971 / 0.739 / 14 | 1.949 / 0.717 / 14 | 0 / 0 / −13 |
| 24 | 0.886 / 0.886 / 0 | 0.923 / 0.923 / 0 | 2.188 / 1.325 / 0 |
| 48 | 1.100 / 1.100 / 0 | 1.162 / 1.162 / 0 | 2.449 / 1.586 / 0 |
| 72 | 1.112 / 1.112 / 0 | 1.169 / 1.169 / 0 | 2.467 / 1.605 / 0 |

Cumulative adjusted hours were 0, 4, 10, 10, 20, 30 for each evening
start and 1, 3, 3, 10, 20, 30 for the later start. Recharge can erase a
modeled difference. A tie does not establish a correct discharge model.

### Retrospective check on later starts

Using the same schedule pin above, repeat the fixed calculation on every
enrolled issue strictly after the third start. The 68 starts overlap and
span five reported cohorts. Two issues had no report at any lead. All other
missing results were marked immature. No new fit or interpolation was used.
Each paired metric uses the same observations. Values before and after the
slash refer to issued and adjusted estimates. B/T/W counts improvements,
ties and regressions by absolute error.

| Hours | Scored | Immature | MAE | Bias | P90 absolute | Hold MAE | B/T/W |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 66 | 0 | .493/.496 | .272/.229 | 1/1 | 1.758 | 11/43/12 |
| 6 | 64 | 2 | .896/.731 | .865/.590 | 1.614/1.076 | 7.719 | 26/29/9 |
| 12 | 64 | 2 | 1.371/.910 | 1.371/.859 | 2.344/1.406 | 10.719 | 40/23/1 |
| 24 | 64 | 2 | 1.518/1.070 | 1.514/1.047 | 3.025/1.793 | .313 | 33/29/2 |
| 48 | 53 | 13 | 1.608/1.077 | 1.608/1.057 | 2.916/1.724 | .415 | 30/21/2 |
| 72 | 31 | 35 | 1.529/.983 | 1.529/.945 | 2.935/1.721 | .677 | 17/12/2 |

All three later 17:00 starts got worse after six hours (MAE .078 to
.415) and better after twelve (1.856 to .624). Their other scored
endpoints tied. Test time-of-night residuals against independent openHAB
measurements before considering deployment. These overlapping winter
samples cannot establish a safe reserve policy or year-round improvement.

The offline sensitivity function accepts verified schedule rows with the
replayed alternate percentage attached to each scored point. It rejects
incomplete pairs and repeated issues. Receipt replay and source verification
remain separate prerequisites. The original private inputs, replay programs,
digests and output are retained on HOME in the December 20 overnight review.
