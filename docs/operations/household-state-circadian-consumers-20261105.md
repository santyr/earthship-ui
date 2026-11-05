# Circadian consumer source review

The exact retained and current `hex_living_room_circadian` action matches the
canonical `openhab/rules/living-room-circadian.js`, SHA-256
`443da6c416ed6f456d9b81b90c95fdb365177a0140765e0ecb62f48e75becd67`.
Its remaining six original dynamic Item groups resolve to the three literal
bulb records and two literal status targets. The source inventory now has
**127 resolved, 9 source-inactive and 28 unresolved** original groups, retaining
the same 164-group denominator. Expanded diagnostics separately contain 31
unresolved operations and 12 inactive operations.

## Reviewed mechanism

`BULBS` has three literal records, each with a Thing UID, Switch Item and numeric
actual-temperature Item. The filter at line 79 and loop at line 105 supply only
these records. The four `b.switchItem` read sites therefore resolve to the three
declared Switch Items. `publishActual` receives the loop's same record at lines
134 and 154. Its post at line 65 and the direct posts at lines 109, 116, 122,
137 and 166 target the three declared numeric actual-temperature diagnostics.
The other post-helper callers target only numeric `LivingRoomCircadian_TargetK`
and String `LivingRoomCircadian_LastResult`. All five potential helper targets
are retained for its lookup, state comparison and update operations.

The new nonexecuting review function accepts only the exact reviewed bytes and
the required current Item types. Changing the algorithm, source comments,
policy/freshness constants, hardware identity or target names invalidates this
review rather than transferring approval. It preserves the ordinary analyzer's
existing operations, module references, Java host references and loader probes.
No source is evaluated or imported as executable code. The complete recognized
Item syntax now has 43 potential operation records over ten declared targets.

The rule also uses raw TP-Link device requests. These are explicitly recorded
outside the Item operation inventory: action lookup at line 129, dispatch at
line 51, service `smartlife.iot.smartbulb.lightingservice`, methods
`get_light_state` and `transition_light_state`, and the three literal Thing UIDs.
The transition request at line 152 includes only `ignore_default`, `color_temp`
and `transition_period`. This source review neither invokes those requests nor
qualifies hardware behavior, loaded callbacks or provider API availability.

## Verification and current observations

Nine new source-review cases fail before implementation; the final combined
suite passes **169 cases**, without failures, cancellations or skips. The first
parallel run hit the existing 24-task limit during Node thread creation and is
retained separately. Sequential test files pass under the unchanged resource
limits. Tests reject changed commands, policy, callbacks, targets and Thing
identities, missing/wrong Item types, malformed/duplicate/oversized metadata,
unreviewed byte changes and executable supplied source.

All 39 retained sources and four original capture references are checked again.
Only the circadian source's result changes. Every previous resolved target,
inactive proof and module/host result is preserved.

Four fixed local GETs captured the rule definition and reduced Item metadata
twice. The capture helper then failed because it expected action id `script`;
this rule's observed and retained action id is `1`. That terminal failure and
all four responses are preserved. Independent offline qualification uses id `1`,
checks both action/trigger definitions against the original, checks matching
467-Item metadata snapshots, and exactly reproduces the retained source review.
No replacement GETs or successful capture-helper timing claims are substituted.

The successful analysis scopes peak at **38,883,328 bytes**, with zero memory or
task limit events. Main and original implementation checkout status/index
fingerprints remain unchanged. This does not erase the initial parallel test
resource failure or claim complete process-group resource qualification.

Evidence: `artifacts/shared-circadian-consumer-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`4403952deae46b243d837613c41125b5a63fbe53204581d79807c7f6835a3d16`.

## Deployment and remaining gates

No rule, Item, service, runtime selection, resource limit or equipment state was
changed. This source review does not authorize device commands or migration.
Remaining consumers and full service/API/artifact roots, loaded runtime,
migration, producer retirement and all broader S00–S22 gates remain open.
