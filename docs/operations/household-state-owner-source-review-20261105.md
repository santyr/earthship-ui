# Shared owner, acquisition and weather source review

Fourteen further runtime paths are reviewed against the exact staged forward,
fallback and recovery sources. They cover the component worker, dispatch,
physical acquisition/normalization, numerical graph observations, forecast
checkpoints, weather/Astro custody, projection validation and source packaging.
The scoped review identifies no additional runtime correction. Existing native
lifecycle and admission findings still require correction before release.

## Owner and numerical behavior

The forward/recovery worker retains the original forecast-worker exclusion
throughout. For common numerical preparation, it releases only the short shared
state-owner exclusion after retaining the durable preparing checkpoint. Original
source/resource/opportunity checks continue during computation and bounded
reacquisition. A failed reacquisition is sticky and cannot publish completed
in-memory results. Publication requires the state-owner exclusion again.

Before a candidate is durable, a verified bounded observation-only successor
chain may supply the current physical predecessor. This changes neither original
forecast inputs nor their clocks. The prepared checkpoint retains the exact
successor identities, and readback verifies the same chain. Already retained
candidates keep their original predecessor/advice. Publication CAS, native
ordering, original opportunity expiry and source bindings remain required.

The fallback deliberately keeps the exclusion during all numerical preparation
and keeps its original strict predecessor behavior. Its worker bytes differ from
forward/recovery, so the review does not pretend all three files are identical.
The difference is confined to four reviewed functions. AST comparison proves:

- The original numerical statement body is unchanged in forward, recovery and
  fallback, including original thermal-first preparation and availability.
- The fallback locked consumer matches the original exactly. Its publisher
  matches the original except for the explicit publication-owner guard.
- The graph kernel matches its original after removing only inspected
  measurement branches. Existing tests also compare values, cache keys and
  guard order with plain versus observed caches.
- Component PV implementation AST is unchanged outside `runtime_manifest`.

These proofs address the inspected source transformations. They do not approve
models, qualify scientific performance or prove actual scheduling latency.

Graph measurements are bounded, process-local observations. They retain
unknown API/source counts and require mature matched outcomes for scientific
claims. Worker monitoring has a separate bounded report and result-file ceiling;
inspection failure cannot erase or relabel durable publication. Projection
validation requires original advice identity and expiry together.

## Acquisition, Astro and packaging

Observation acquisition reuses original native receipt/configuration capture
under its existing ten-second allowance and wall-clock checks. It omits
forecast-only load-model/measured-weather context and does not fabricate a
forecast issue. Optional incomplete-source retention preserves unavailable
evidence without inventing absent physical clocks or source digests. Legacy
default behavior remains unchanged. Mixed observation/forecast dispatch modes
refuse before claim/admission.

The Astro adapter makes one bounded read of the existing local Item before
native numerical intake. It validates original availability, site and solar
schedule. Optional bad/network data remains unavailable; source/resource guard
and private configuration failures remain fatal. Frozen weather v2 retains the
original Astro bytes, while v1 replay remains unchanged and never consults a
current Item. Repeated capture cannot change Astro presence or bytes.

Archive inventory includes the fixed observation metadata and marker bucket in
the existing aggregate budget. The staged-source count ceiling is 640 for the
actual 619-source package; per-file/archive/model checks remain unchanged.
Explicit component runtime bindings include the new observation/acquisition
dependencies. No runtime source or installed resource limit changes in this
review.

## Execution evidence and remaining scope

All **316 distinct cases pass**, with no failures or skips:

| Batch | Passing cases |
| --- | ---: |
| Owner exclusion, checkpoint, graph and worker/field monitoring, projection | 86 |
| Original acquisition and dispatch | 51 |
| Astro adapter and cycle weather | 29 |
| Frozen weather inputs | 48 |
| Original weather custody | 11 |
| Source packaging and component PV runtime | 54 |
| Retained intake and restart | 37 |

The initial combined Astro attempt reached its 90-second scope runtime limit
without a terminal JUnit report. Its partial log and actual manager timeout are
retained, and it is not counted as a pass. The split frozen-input batch completed
in 88.85 seconds, near the existing bound; future cold qualification should split
that batch further rather than assuming this margin is repeatable. No passing
test is repeated here to improve timing. Packaging initially deferred admission
against actual pool usage, then passed through the existing bounded wait.
Memory/task/runtime requests remain 256/512 MiB, 24 tasks and 90 seconds, with
the original shared pool, host reserve and no-swap checks. Direct logs do not
provide cgroup peak/event samples; no new peak/event count is claimed.

The cumulative 65-path ledger now contains 30 scoped reviews (13 previous
observation/publication, 14 here, three standalone weather), six partial
lifecycle reviews and 29 pending paths. Those categories are review coverage,
not acceptance of corrected releases. Full runtime review remains incomplete
and the overall decision remains **SOURCE_CORRECTION_REQUIRED**. Finish that
review before coherently packaging every required correction into the three
release roles. Approval, effective installation, actual source rollback,
natural cadence and broader plan acceptance remain separate open requirements.

Evidence: `artifacts/shared-owner-source-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`ab2f64c041d516348082ccabaa4234ea766ddca055b45fd2c5acd45e12b548d2`.
It binds exact source roles, limited AST proofs, per-file review notes, the
cumulative ledger and terminal reports. It also rechecks every reference in the
previous 260-case observation review and preserves main/original dirty checkout
status/index fingerprints. No package, installed unit, selection, Item, model or
equipment state changed.
