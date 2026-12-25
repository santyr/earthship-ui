# Sunrise profile review, December 24, 2026

Keep the operating model. A gradual increase in direct sunlight improved the
morning average but increased the largest errors in the 9 a.m. hour.

## Replay

For December 13–24, use the retained daily component forecast received between
6 and 7 a.m. Denver time. Reconstruct each hour from 7 through 9 a.m. MST
with the original OpenHAB Astro positions and horizon. Check the original
array calculation against all 432 stored five-minute DC potential values
before comparing the alternative.

Apply `scripts/review_sunrise_profile.py` to each native hour before the
same array calculation. Let p be the positive part of the sine of elevation.
Set direct normal irradiance to p times the sum of the original horizontal
beam values divided by the sum of p squared. This preserves horizontal beam
energy across equal-duration bins. Keep diffuse light fixed and apply the
original terrain visibility mask afterward. Check energy before masking,
since shifting light across a ridge crossing changes delivered energy.

Compare against controller input with at least 285 observed seconds per bin.
The [delivery review](pv-delivery-review.md) separately examines captured
power. Curtailment can depress measured input even when potential is high.

## Results in watts

Mean absolute error (MAE) uses observed seconds as weights. P90 is the
nearest-rank 90th percentile of absolute bin errors. Each pair shows the
original followed by the alternative.

| Denver hour or population | Bins | Days with lower MAE | MAE | P90 |
|---|---:|---:|---:|---:|
| 07 | 144 | 12/12 | 249.9 → 213.8 | 777.9 → 530.8 |
| 08 | 144 | 12/12 | 361.6 → 241.7 | 760.6 → 508.8 |
| 09 | 144 | 5/12 | 592.4 → 634.4 | 1569.6 → 1885.9 |
| All | 432 | 12/12 | 401.3 → 363.3 | 1028.3 → 986.6 |
| Eligible potential proxy | 179 | 11/11 | 441.3 → 335.4 | 938.5 → 933.7 |
| Remaining bins | 253 | 4/12 | 373.0 → 383.0 | 1129.9 → 1349.1 |

Only nine eligible 9 a.m. bins came from a single day. Eligible 7 a.m.
MAE rose from 388.8 to 394.0 W. Removing December 22 still left higher
9 a.m. MAE across all remaining mornings (623.3 → 669.1 W). A fresh
sample with broader coverage of uncurtailed mornings is needed before
selecting a profile. Avoid fitting an hour cutoff on these dates.
