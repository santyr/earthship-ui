# Observation consumer target review

Five more original operation groups resolve across four exact source definitions:
`hex_schneider_safety`, `lightning_goats_held_canary_bootstrap`,
`lightning_goats_held_canary2_bootstrap`, and
`/etc/openhab/automation/js/battery-icon.js`. The unchanged 39-source inventory
now contains **153 resolved, 9 source-inactive and 2 unresolved** original groups
out of 164. Expanded diagnostics retain 2 unresolved and 12 inactive operations.
The two remaining groups belong to `shade-provider-history.js`.

## Source and contract scope

The Schneider state helper has thirteen targets: six numeric telemetry inputs,
three status strings and four DateTime clocks. Its event tables have ten entries;
the three event-only voltage/current/power entries are not fabricated state
reads. Existing timestamp throttling and freshness semantics remain unchanged.
The review preserves ordinary operations and adds only the helper's known
lookup/read targets. The source fixture is text for inspection, never a new
controller or installation template.

Each canary loop has three literal lookup targets, separately bound to its
original UID and SHA-256. Count is Number, Journal String and Fault Switch.
Three JDBC persistence references per loop are retained as nonexecuted source
calls; no persistence operation is requested. Names alone establish neither
physical isolation nor loaded runtime eligibility.

Both battery receiver declarations select the same String Item, `BatteryIcon`.
The review resolves its two updates and restores two omitted state reads.
`BMS_SOC` remains Number, `DCData_Current` Number:ElectricCurrent and
`BatteryChargingStatus` Switch. The literal registration ID is recorded without
qualifying that registration as loaded. Neither file presence nor its staged
comment establishes the active writer. Managed/file writer ownership remains
separate work, with charging hysteresis unchanged.

All four source identities require exact bytes and separate source identifiers.
Changed targets, thresholds, clocks, backend names or comments require another
review. This module never executes inspected source or broadens the generic
analyzer's inference rules.

## Tests and captured inputs

The baseline run finishes with 198 passes and ten missing-module failures.
After implementation all **208 cases pass**, with no failures, skips or
cancellations. Tests cover exact-source/namespace separation, missing and wrong
Item types, dependency preservation, omitted reads, persistence references,
changed source, bounds and nonexecution.

Eight fixed local GETs capture three rule definitions and metadata twice.
Both 467-Item metadata snapshots agree; all action and trigger definitions match
the retained originals. Battery bytes and full file signature remain stable
through capture and the final host-view check. Captured-input analysis reproduces
all four retained source results exactly. This is point-in-time evidence from
2026-11-06T00:37:26Z, not ongoing monitoring or loaded callback qualification.

Every earlier resolved target, inactive proof and module/host/loader reference
remains present. Only the four reviewed source results change. The five original
groups and two recovered battery reads are separate counts. Main and original
implementation checkout status/index fingerprints remain preserved.

## Deployment and remaining work

No runtime source, service, Item, model, configuration, UI selection or
persistence state changes. Inspected code is never executed. Recorded capture
and analysis scopes peak at **61,120,512 bytes**, with zero memory/task limit
events under unchanged resource admission guards.

Evidence: `artifacts/shared-observation-consumer-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`ba676cbd46c8117557b68d8df37b36942fea8de28cf478651e32ac1f8c3f4ba2`.
Remaining factory bindings, service/API consumers, loaded ownership/eligibility,
migration, full root coverage and retirement remain open. This source review
does not close the broad consumer task or the full shared-state plan.

## Follow-up: installed JavaScript root

The two remaining shade-history references take targets from validated external
mapping rows. The empty prepared mapping prevents the file's own automatic
registration, but exported callers can provide different rows. No target names
or inactivity qualification are inferred from that default.

A subsequent bounded, read-only scan covers all eleven regular `*.js` files
under `/etc/openhab/automation/js`, totaling 42,811 bytes. File lists, full file
signatures and bytes are rechecked for stability. All eleven hashes match the
retained file inventory; only `shade-provider-history.js` contains the explicit
factory/mapping-reader/path/rule-prefix references searched. This lexical
evidence does not prove absence of aliased, computed, REST or external callers.
The first unprivileged scan stopped on the installed supervision file's read
permission; a privileged read-only scan then completed without changing modes,
ownership or source. No inspected JavaScript was executed.

Evidence: `artifacts/shared-shade-factory-root-review-20261105.local/`.
`CURRENT_JS_ROOT.private.json` SHA-256:
`21b357dcfd7c9bd6b640af58267146bd270d1b1e47b7d1fab1cee8ff86c7f8bc`.
Both dynamic groups and the broader consumer/retirement task remain open.
