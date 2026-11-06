# Installed SouthOutlet consumer target review

Six more original operation groups resolve through an exact-source review of
the current REST definition of `hex_southoutlet_cycle`. The retained and current
action `earthship-southoutlet-owner` match SHA-256
`4c34780e544d80af8eb36d047a949fa30e0198bb50fa57650285052db3c52d9b`.
The same 164-group corpus now has **140 resolved, 9 source-inactive and 15
unresolved** groups; expanded diagnostics separately contain 16 unresolved
operations and 12 inactive operations.

## Preserve the source variants

The repository's `openhab/rules/southoutlet-cycle.js` is a different, older staged
single-pump rewrite, SHA-256
`0c26398e2099544ff5c3447b6f04d11f389bf8d6115eb7b91b7e040c50f28081`.
Its source describes a five-minute cycle, 230-minute gap and held SoC Item.
The current captured definition instead names two alternating pump targets,
15-minute cycles, a 60-minute start gap and an atomic SoC receipt reader.
These are source observations, not new policy approval or physical timing
qualification. Neither controller version was changed or installed.

A portable text fixture preserves the exact current action for nonexecuting
tests. It contains controller code/logical Item names without private
connection settings. It is explicitly not a runtime owner or install template.
The reviewer refuses the older staged file rather than transferring the
current definition's target, timing or receipt assumptions to it. Any future
source consolidation or controller replacement still requires its own owner
and installation qualification.

## Reviewed paths

The state helper has ten potential target identities, including the atomic
receipt, voltage/comms/cutoff/sky/Astro inputs, cycle clocks and the two pump
Switches. Numeric forwarding retains its original property/caller paths.
The command helper addresses only the two declared pump Switches.

`selectedPumpItem` at line 153 returns one of two literal CFG values. The sole
automatic/manual `beginCycle` callers at 737/863 both pass that selector at
743/871. The timer captures the same const pump at 550 and Item receiver at
571. Its normal OFF at 581 and `safeOff` call at 605 therefore retain the same
two-target domain. Request payloads and status labels do not select an actuator.
The pump stop/filter/every loops use the same two CFG names.

The review preserves the existing atomic receipt reader, source clocks/expiry,
timer ownership check at 570, interlocks and literal timing expressions. It
does not qualify their physical effects or runtime callback eligibility.
All 14 target declarations are checked, including actual voltage/angle
dimensions, the String receipt and LastCycle Items, DateTime start/last-run
Items and two Switch targets. The held `BMS_SOC` Item is not substituted.

The resulting recognized source inventory contains 62 potential operation
records over those 14 Items. Thirty records supply proof for the seven expanded
diagnostics; all ordinary analyzer operations and dependencies remain intact.
Potential commands are source paths, not evidence of a pump start or stop.

## Verification and current observation

Ten new cases fail before implementation. The final combined method suite
passes **188 cases**, without failures, cancellations or skips. Coverage includes
complete helper/receiver domains, both callers, exact type contracts, retained
receipt/timing boundaries, staged-variant refusal, changed selectors/commands/
interlocks, metadata bounds and nonexecution. The full source hash requires
review again for any byte change, including comments.

All 39 retained sources and four original capture references are rechecked.
Every prior resolved target, inactive proof and module/Java-host/loader result
is preserved; only the SouthOutlet result changes. Original groups and expanded
diagnostics remain separate denominators.

Four fixed local GETs capture the current rule definition and reduced Item
metadata twice. Both action/trigger definitions match the original and both
467-Item metadata snapshots agree. Independent current-input analysis exactly
reproduces the retained review. The text fixture's bytes match that captured
source, not the older staged file.

## Resources, deployment and remaining gates

Recorded capture/analysis scopes peak at **60,063,744 bytes**, with zero memory
or task limit events under unchanged 256–512 MiB, 24-task, 90-second admission.
Existing host reserve, shared pool and swap guards remain in force. Main and
original implementation checkout status/index fingerprints and their staged
controller file bytes are preserved.

No controller source was executed, replaced or enabled. No service, Item,
configuration, model, equipment policy or UI selection changed; no OpenHAB
commands or updates were sent. Loaded host/API objects, upstream input/request
owners, remaining consumers/roots, migration and retirement remain separate
work. This source review does not complete the broad consumer task or full plan.

Evidence: `artifacts/shared-southoutlet-consumer-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`b4d1c8b199a8e4c0a718514fe2ac47c962f241503963bf37849377512453cbd3`.
