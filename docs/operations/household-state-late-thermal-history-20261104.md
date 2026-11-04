# Later initial-temperature acquisition in the common owner

The retained 06:20 issue exposed an initial mass-temperature receipt expiring
23.608 seconds after issue, while an earlier successful thermal handoff took
27.067 seconds. The existing common owner acquired its history/initial points
about 47 seconds before issue and then waited for late power. Original receipt
expiry correctly refused the result. The diagnosis and immutable comparison
are recorded in `household-state-scorer-conditioning-dispatch-20261104.md`.

The source repair moves the same single raw history/point query to **25 seconds
before issue**, using the existing idle interval. It keeps the ten-second query
lease and releases the native source lock before the power phase at **15
seconds before issue**. The actual later query assessment and its original
receipt clocks enter both physical and thermal inputs. No query is repeated,
no old capsule is changed, and no receipt validity or model clock is extended.
The whole preissue deadline and existing warm timer remain unchanged. The
source lock's release boundary changes from issue minus 32 to issue minus 15;
this phase change still requires actual complete-owner timing qualification.

Two regressions first reproduced the old early cutoff and acquisition before a
wait-time guard failure. The repair passes **112** affected collection, raw
custody, physical driver and phase checks in **22.85 seconds**, under the
original managed 256–512 MiB/24-task/90-second request profile. Cases include
one query, actual cutoff after a boundary-crossing callback, nonnegative sleep,
release before power, configuration/runtime drift and original partial-domain
handling. The existing native read budget starts its tighter ten-second lease
at acquisition; no expired detached lease is renewed.

Recovery/dispatch qualification then passed **155** checks in **12.21 seconds**,
with **120,647,680-byte** peak and zero memory/task limit events. The first run
preserved a stale fixture refusal: its simulated writer lacked the now-required
paired flags/revision. The fixture was corrected to supply that real contract;
production validation was unchanged. Both results remain in
`artifacts/shared-thermal-late-history-20261104.local/` as the original and v2
recovery reports/logs.

## Bounded historical scoring inventory

The selected release has 63 historical stages. A new package must preserve the
existing dispatch bound and prove any removal from operational rotation using
actual consumers. A byte-pinned census of the 64 historical/current manifests
found two older stages with every retention-policy source equal except the
scorer coordinator from before the conditioning dispatch repair. The reviewed
`9effd7b` to `264805d` source diff changes compatibility checks only; no consumer
window, index interpretation, issue clock or cutoff changed.

Retirement assessment recognizes only this exact full-source pair:

- Prior scorer: `6b52035c222e986513f1f5f74981610bec1adb2d0934498d185bcd97349a0f5e`.
- Current scorer: `cec36311ba9faadab0c3e79768fb66651f6bbf86d86876667524d2abc0d79c0b`.

Every other policy source must match. Unknown policy sources and future current
coordinators remain protected. This equivalence applies only to eligibility for
the complete dependency assessment; it grants no numerical interchangeability,
retirement without original evidence or archive deletion. **71** retirement,
consumer-boundary and scorer-lifetime checks passed in **56.02 seconds**,
including changed/missing dependencies, future current sources and unknown
policy rejection. The original seven-day and native-origin boundaries remain.

The actual assessment then inspected all **64** references and **2,722**
original files in **13.10 seconds** under the original thirty-second inventory
bound. It retained 61 and found `933649c`, `9effd7b` and the current `264805d`
eligible for retirement from rotation. Packaging must still append the current
incumbent, giving 62 historical selections. Peak was **521,224,192 bytes**, with
zero limit events under the requested 512 MiB ceiling. The specific sibling
scope responsible for the first admission deferral was confirmed inactive
before retry. No archived record or selected service changed.

Evidence: `HISTORY_POLICY_GROUPS.json`, `ACTUAL_HISTORY_ASSESSMENT.json` and
`ACTUAL_HISTORY_ASSESSMENT_RESULT.json`. This is a dated inventory; fresh
dependency revalidation remains required at packaging and handoff. Source-only
activation now forwards the optional original `score-history-window.json` to
the existing handoff validator, as normal learner activation already does.
The validator still binds the exact previous dispatch, retains the incumbent
and refuses any retired selection with a new dependency. An absent proof keeps
the original full-backlog requirement.

All **91** source-upgrade, handoff and rollback regressions passed in **70.23
seconds** under the unchanged managed request profile. Actual cold preparation
of the filtered source-only handoff remains required; fixture success is not a
production retirement or selection receipt.

## Proof freshness after staging

Normal scoring advances the four mutable indexes between staging and an
attended handoff. Source-only activation now refreshes the staged history proof
after its reservation has drained/paused scoring. It writes a separate
`source-score-history-<nonce>.json`; the original `score-history-window.json`
remains byte-identical. The handoff independently revalidates the derived proof.
The ordinary refresher preserves all immutable dependencies and refuses any new
dependency on a previously retired stage. No expiry policy or resource bound
changes.

Six tests passed in 1.33 seconds using actual index advancement and the real
history refresher. They cover normal advancement, immutable-file drift, a new
dependency on a retired stage, staged-proof drift during refresh, initial guard
failure and the original absent-proof/full-backlog contract. The initial
regression failed because source-only activation had no refresh boundary.
This refinement requires a new immutable source package; the earlier unselected
`a91bb61` package and all its cold evidence remain preserved.

The phase repair and retirement-policy recognition are source-qualified only.
Production still selects `264805d` with the earlier acquisition phase. A complete
bounded real history proof, signed same-model package, runtime descriptor
binding, cold qualification, guarded handoff and natural full-domain operation
remain required. The full S00–S22/Q01–Q34/G0–G7 plan remains active; scientific,
physical, lifecycle and collection gates are unchanged.
