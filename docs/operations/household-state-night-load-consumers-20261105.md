# Night Load Override consumer target review

The remaining seven original Item-operation groups in
`hex_night_load_override` now have an exact-source, typed target review. The
retained, canonical and currently captured source all match SHA-256
`fb41b43161fb6a69e55199d02d15c9f2645d76ddd61d4b327f8a06c3f366373e`.
No controller code is executed or changed by this review.

The same 164-group inventory now has **134 resolved, 9 source-inactive and 21
unresolved** original groups. Expanded diagnostics separately contain 23
unresolved operations and 12 inactive operations. This source's recognized
syntax has 140 potential operation records over nine declared Items. These
are possible source paths, not evidence that a command occurred.

## Target paths and authority

The `state(name)` helper's complete target domain is the three device-provider
Switches plus `OverrideSwitch` and `FeederOverride`. Callers comprise the
two-row override verification probe, fixed Shureflo probe, selected provider
alias, feeder-coupling check, override admission and selected-device health
check. The provider alias at line 706 retains the same parsed device key.

The two literal command matrices remain distinct. Override ON addresses only
`Dish_Washer_Power=OFF` and `ShurefloPump_Power=OFF`. Override OFF addresses only
`ShurefloPump_Power=ON`. Neither matrix addresses the camera. The separate
manual-device selector can address the dishwasher, Shureflo or camera Switch,
with command constrained to ON/OFF by the existing parser.

The device parser's own-key guard at line 279 precedes its fresh primitive-only
request copy. `handleDevice` assigns that parsed request at line 761; its command
at line 856 and sole verification call at line 857 retain that key. The reviewed
source neither mutates/exports the device map nor changes the copied device key.
The matrices have only their literal loops and the read-only verification probe.
These facts bound Item identities under the review's standard-intrinsic source
contract. Loaded host objects and callback eligibility remain unqualified.

All five provider/policy targets are declared Switch Items. The four request and
result targets are String Items. `FeederOverride` remains read-only in this
owner; the pre-existing camera coupling is not transferred into an override
matrix. There are no direct Forecast/Household/Thermal/Predicted Item targets
in the reviewed source. Upstream request generators and transitive consumers
remain separate inventory work. Preserve this existing policy/equipment owner;
absence of a direct forecast read is not retirement permission.

## Method and verification

The review function accepts only the exact reviewed bytes and required Item
declarations. Changes to guards, commands, targets, aliases, exports or even
comments require a new review. It parses literal device/matrix data, retains all
ordinary analyzer operations and dependencies, and supplies explicit proof for
the remaining eight expanded diagnostics at four source locations. It does not
weaken the general analyzer's unknown-target or intrinsic-namespace refusals.

Nine new method cases fail before implementation. The combined affected suite
then passes **178 cases**, without failures, cancellations or skips. Cases cover
the complete helper domain, exact matrix command pairs, separation of manual
camera commands/coupling reads, preservation of ordinary operations/dependencies,
changed-source refusals, required Item types, metadata bounds and nonexecution.

All four original capture references and all 39 retained sources are rechecked.
Every previously resolved group/target, inactive proof and module/Java-host/
loader result remains present. Only the Night Load Override source's result
changes. Original operation-group counts and expanded diagnostics stay separate.

Four fixed local GETs capture the rule and reduced Item metadata twice. Current
action/trigger definitions match the original, both 467-Item metadata snapshots
agree, and independent current-input analysis exactly reproduces the retained
review. The actual action id is `earthship-night-load-owner`.

## Resources, deployment and remaining gates

Recorded capture/analysis scopes peak at **59,760,640 bytes**, with zero memory
or task limit events under the existing 256–512 MiB, 24-task, 90-second admitted
profile. Existing host reserve, shared pool and swap guards remain unchanged.
Main and original implementation checkout status/index fingerprints are
preserved. No service, Item, controller, configuration, model, policy or UI
selection changes; no OpenHAB commands or updates are sent.

Evidence: `artifacts/shared-night-load-consumer-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`0b772344e1a8fa3e1898bf9c4483e1484f340f1557c47383505247d998f7eb9f`.

This completes the narrow source review. Remaining bindings, upstream/API/
service consumers, loaded runtime, full roots, migration, producer retirement
and wider shared-state gates remain open. The existing broad consumer task
stays unchecked; no physical-effect or controller-execution qualification is
claimed.
