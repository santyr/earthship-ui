# Source review and evidence index

**Date:** October 26, 2026. Main was re-read through the connected GitHub tool and resolved to `5c41b407bcb1e15fc337fca2a19db21c90bcd22c`. This is a targeted planning review, not a claim of a complete repository audit or live deployment inspection. No application tests or physical operations were run. Earlier forecast/charging findings are retained from the supplied revision-2 and revision-3 planning documents at the same source pin.

## Fresh source findings

| Ref | Source | Confirmed meaning | Planning consequence |
|---|---|---|---|
| R01 | `openhab/scripts/household/snapshot.py` | Immutable `HouseholdSnapshot`; canonical digest; four domains; bounded observations; per-role age and completeness/skew checks; authority none. | Extend this foundation, not a second unrelated snapshot collector. |
| R02 | `openhab/scripts/household/evidence.py` | Frozen evidence references with observation/receipt/availability/expiry clocks; base role vocabulary and scalar numeric observation type. | Add versioned multi-entity/enum semantics without relaxing old replay validators. |
| R03 | `openhab/scripts/household/model_snapshot.py` | Source/model-bound snapshot, native thermal measurements and confidence; restoration dispatch for snapshot versions 1 and 3–6. | Preserve historical version dispatch and source identity; plan next schema only after local reconciliation. |
| R04 | `openhab/scripts/household/planning.py` | Pure bounded shadow coordination, eight candidates, owner/source gates, a 10% minimum reserve and automatic actuation false. | Reuse gates; do not turn human advice into executable intents or relax owner checks. |
| R05 | `README.md` | Tablet 1340×800 and laptop 1280×720; six screens; live/release distinction; 26 shade preview slots pending mapping/commissioning; standard hold interaction. | Test actual supported layouts; verify hardware locally; do not infer production from a checkout. |
| R06 | `src/lib/household/recommendations.js` | Vent advice is qualification-gated; shade trajectory markers are not explicit action schedules; no automated intent builder. | Shared advisory work needs real candidate/action contracts, not marker reuse. |
| R07 | `santyr/Solar_PV/docs/architecture/current-system.md` | Four AES modules, 20.48 kWh; 4.2 kW array; XW Pro inventory; source-labeled engineering topology, dates and measurement boundaries. | Read engineering configuration/epochs; do not import obsolete AGM or inverter assumptions. |
| R08 | `docs/operations/2026-10-19-historical-model-learning.md` | Existing target-specific learning, chronological comparisons, demand/capacity refinements sometimes rejected, and action effects remain limited. | Keep proven baselines and evaluation machinery; shared data does not automatically justify model promotion. |

The historical learning document contains evolving checkpoints and later supersessions. It is evidence of methods and recorded findings, not proof that every named version is the one installed now. Similarly, Solar_PV's firmware inventory is explicitly dated and must be locally reverified before firmware-dependent work.

## Inherited revision-2/3 findings to verify locally

The Energy view can choose calibrated/learned-load SoC while adjacent PV/curtailment use raw/current-load products. Daily PV has an independently publishing worker. Weather selection intentionally supports separate near/extended origins. Original forecast schemas have product-specific horizons and expiries. The nominal storage model clips initial energy at reported SoC×capacity and does not model taper. Runtime time-to-full fallback has a below-99% condition and legacy zero sentinel. These are source findings, not measured live failures.

The user adds two material requirements beyond that inventory: use a system state broader than forecasts, and use cross-domain history to improve learning and coordination for thermal, ventilation, shades and energy. Revision 4 supersedes earlier transport/ownership prescriptions and preserves their numerical/safety qualifications.

## Repository source references

All Earthship links below are pinned; replace the placeholder in this URL pattern with each path listed above or in the implementation file map:

`https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/<path>`

Concrete reference links:

- R01: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/openhab/scripts/household/snapshot.py
- R02: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/openhab/scripts/household/evidence.py
- R03: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/openhab/scripts/household/model_snapshot.py
- R04: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/openhab/scripts/household/planning.py
- R05: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/README.md
- R06: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/src/lib/household/recommendations.js
- R07: https://github.com/santyr/Solar_PV/blob/main/docs/architecture/current-system.md (retrieved blob SHA `69b378b048d473808c32708fb68a6e5e05cb41ab`; branch reference is mutable).
- R08: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/docs/operations/2026-10-19-historical-model-learning.md

Original detailed forecast-path review is in the preceding revision-3 package. The fresh local inventory required by Task S00 is the authority for implementation changes, including any work completed after this reviewed commit.

## External primary references

These sources support narrowly stated engineering principles, not measured effectiveness at this home. No new library is required because its documentation is referenced.

**E01 — OpenHAB Event Bus:** https://www.openhab.org/docs/developer/utils/events.html . Documents distinctions between command, state-update, state-change and predicted-state events. Inspect the installed binding/version for physical source meaning; event delivery alone is not motor confirmation.

**E02 — Feast point-in-time joins:** https://docs.feast.dev/getting-started/concepts/point-in-time-joins . Supports reconstructing features at a historical timestamp with TTL. This plan additionally requires explicit availability/version cutoffs so later backfills cannot leak into old decisions. Feast is a reference, not a proposed dependency.

**E03 — scikit-learn TimeSeriesSplit:** https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html . Supports chronological splitting and a gap; this plan adds episode grouping, interval overlap purging and maturity checks. No library upgrade is prescribed.

**E04 — Google, monitoring production ML pipelines:** https://developers.google.com/machine-learning/crash-course/production-ml-systems/monitoring . Supports schema/feature tests, train-serving parity, leakage checks and evaluation by relevant data slices.

**E05 — Google, questions for production ML:** https://developers.google.com/machine-learning/crash-course/production-ml-systems/questions . Supports testing feature value against maintenance cost and accounting for feedback when predictions affect behavior.

Revision 2's manufacturer references remain relevant to absorption semantics; no charge settings are supplied or altered here. Any future numerical charge model must verify the installed Discover/Schneider integration rather than infer a profile from general documentation.
