# Explicit advice constraints and measured-alarm precedence

Arbitration source is selected in bba96d6; baseline comparison/custody has natural
readback. Policy files, equipment permissions and actual OpenHAB alarms are
unchanged. Full S16 acceptance remains open for real coupled scenarios, typed
capability/safety bindings and consumer integration.

Regression cases reproduced five defects: unknown/manual-override and truthy
commissioning flags passed; a caller's constraint list could omit mandatory
checks; protected entities were not checked independently; expired/future
scenarios could remain selected; and measured critical SoC left optional-load
scenario suggestions intact. Selected suggestions also inherited the full bundle
lifetime rather than their shorter original scenario expiry.

The coordinator now requires explicit true commissioning, false manual override
and false protected status plus the independent policy protected-entity list.
Protected-load, override, commissioning, safety-input and policy constraints are
mandatory; additional policy constraints cannot remove them. A selected scenario
must bind the original input snapshot/bundle and be actually available and
unexpired. Advice is capped by original scenario, forecast, storage, policy and
measured-alarm validity as applicable. Suggestion values are detached from caller
objects. Unknown capability state cannot pass as an idle or unprotected device.

A fresh measured SoC at or below 12% takes precedence over optional scenario
advice. The coordinator withdraws that scenario and emits a human-only measured
warning to preserve essential loads and defer discretionary use, without requiring
approval for a new discretionary task. It does not issue a device command, invent
a charge-completion state, change equipment settings, extend original clocks or
replace OpenHAB's independent actual alarms. Unapproved/expired policy cannot
select discretionary actions or invent an energy reserve.

All 46 affected arbitration/advice/scenario/state/contract/policy checks passed in
10.33 seconds through the original 256–768 MiB / 24-task / 90-second wrapper.
The five initial regression tests failed before correction. Positive selection,
original shorter expiry, detached inputs, future/expired scenario refusal,
nonboolean/expired policy refusal and unapproved-policy critical warnings are
covered. Synthetic scenario/capability fixtures prove control flow, not actual
commissioning, action effects, preference approval or physical benefit.

Remaining work includes real typed capability/override/safety bindings, qualified
same-bundle scenario adapters, energy/thermal trade-offs, original source custody,
UI integration and natural deployment/readback. No uncommissioned shade becomes
actionable, and missing real action support is not closed by these tests.


## Distinct UTC issue history

A regression reproduced premature de-escalation when an original issue was
delivered with equivalent offset timestamp spelling: `12:00Z` versus
`07:00-05:00`. The former key hashed raw origin text and original snapshot ID.
The current source already avoided counting different bundle IDs as independent
issues; this correction addresses clock normalization, not bundle-ID reuse.

The coordinator normalizes the original origin through the existing UTC parser
before identity construction. Its bounded issue references now carry
`forecast_issue_utc_v1:`. Old opaque pending-improvement references cannot prove
distinct UTC issues under this policy: severity is retained while the pending
improvement clock/count restart conservatively. Caller history remains unchanged.
A later original issue can still clear after two distinct valid issues and ten
minutes; identical delivery does not count, and a renewed cutoff forecast resets
progress. No source clock, numerical product, physical alarm or original expiry
is changed.

The initial regression failed before correction (one failed, two passed). The
final affected run passed 39 checks plus eight subtests in 10.41 seconds under
the unchanged 256–768 MiB / 24-task / 90-second wrapper. A separately reidentified
synthetic wire fixture passed both backend and browser readers with versioned
issue history; no operational object was changed. Evidence is retained under
`artifacts/shared-advice-issue-20261101.local/`. This source is not selected in
the component publisher; real scenario/capability/safety integration, deployment
and natural outcome readback remain open.
