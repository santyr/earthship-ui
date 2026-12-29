# Comparing issued household weather corrections

The standalone production queue and the shared household queue record
different publications. A recent standalone report can still contain the
previous model generation. Match the selected admission's model digest
against each cohort's artifact diagnostics before interpreting results.

Use `weather_learning.production_reporting.summarize_shared_weather_scores`
for retained `earthship-confirmed-shared-weather-score/v1` rows. This offline
reader has no service, fitting, publication or selection side effects.

1. Fix the evidence cutoff, target window, admission set and comparison
   policy in advance. Keep the exact policy file and its digest.
2. Open the existing production scoring database read-only. Select one
   shared scoring scope. Join `shared_weather_scores` with
   `shared_weather_targets` by target ID. Check the emission, row and target
   clock against the original score. Order by target time and ID. Keep each
   score's original issue, publication and assessment times.
3. Use only evidence available at the cutoff. Retain the query parameters,
   excluded and pending counts, and a digest of ordered score identities.
   Do not pool scopes or treat missing measurements as zero error.
4. Supply an iterator of original decoded score documents, the existing
   marginal calibration policy as `policy`, the retained shared target
   policy digest as `score_policy_id` and the worker's deadline check as
   `guard`. The reader refuses mixed publication types, changed identities,
   repeated issue and row pairs, and inconsistent outcome maturity.
5. Preserve the resulting `earthship-shared-weather-comparisons/v1`
   report separately from legacy reports. The original record and byte
   budgets apply. If the requested population exceeds either budget,
   declare separate complete windows and report each window's coverage.
   Do not silently truncate or average their summary metrics.

The reader reuses the standalone metric calculations and weights. The
active-policy metrics include native fallback. Matched metrics compare
only rows with a local prediction and a compatible observation. Wind
targets are local hourly means. The native boundary mean is an approximation.
Check subgroup regressions and date support even when average errors fall.
No score confers independence, probability calibration or promotion approval.
Expired admissions remain expired. Renewals require new evidence and the
existing selection owner's authorization.
