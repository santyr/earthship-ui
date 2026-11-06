# Separate feeder receiver inventories

Eight original operation groups resolve through exact-source reviews of two
distinct REST rule definitions. `88bd9ec4de` / `earthship-feeder-owner` matches
the repository's legacy source, SHA-256
`730053e0f3245cb83461e3fe6e3b05d49c8b508631e8cdb4a889c8be8d915978`.
`lightning_goats_owner_v2_fixture` / action `2` matches SHA-256
`4f02d5ad19635c9842c83256cdb024107e38547eb8bd58eb7796960ed3b23053`.
No pulse, request or controller code is executed by this work.

The same retained 164-group inventory now has **148 resolved, 9 source-inactive
and 7 unresolved** original groups. Expanded diagnostics separately contain
8 unresolved operations and 12 inactive operations. All 39 retained sources
remain present.

## Source domains and preserved differences

In the legacy definition, the nullable actuator has one Item assignment and
retains that target through ON, timer OFF and both `safeOff` callers. Its counter
likewise has one fixed lookup before callback use. Their potential identities
remain `Goat_Plugs_Outlet2_Switch` and `GoatFeedings`. The durable ledger remains
on `GoatFeeder_ManualRequest`, with its separate result Item.

In the v2 fixture definition, the ledger receiver has one assignment before
parse/write/closure use. The actuator has one fixed lookup, retained by the
failure closure and timer; the counter is const. These paths retain only the
`LightningGoatsOwnerV2Test*` namespace. Ledger state is separate from the request
event. The v2 definition's Java-identity ownership guard and completion handling
remain unchanged.

The review never transfers evidence across these UIDs or source hashes. The
legacy v1 ledger format/finite-counter check and fixture v2 ledger format/
nonnegative-safe-integer counter check are preserved separately. It does not
upgrade the legacy check or authorize v2 activation. Request/result/ledger
contracts require String, actuator Switch and counter Number declarations.
Names and reduced metadata do not establish physical linkage or isolation;
even a test-named actuator is never pulsed as part of inventory qualification.

The generic analyzer omitted three legacy counter state reads and three v2
ledger state reads because their receivers were not typed. The exact-source
review adds these six reads while retaining every ordinary operation. Historical
`previous.state` data are not relabeled as current Item state. The legacy source
now has 23 potential operation records over four Item targets; v2 has 16 over
four directly accessed targets, plus its separate String request-event contract.
Potential commands and counter updates are not physical-feeding evidence.

## Verification and current inputs

Ten new cases fail before implementation. The final combined suite passes
**198 cases**, without failures, cancellations or skips. Coverage includes fixed
and nullable receivers, omitted reads, namespace/UID/hash separation, preservation
of existing operations/dependencies, distinct ledger/counter semantics, changed
commands/targets/timing/guards, malformed metadata, exact types and nonexecution.
Any source byte change, including comments, requires a fresh review.

All four original capture references and 39 retained sources are rechecked.
Every prior resolved group/target, inactive proof and module/Java-host/loader
record remains present. Only the two feeder source results change. The eight
new original resolutions and six additional reads remain separate counts.

Six fixed local GETs capture both definitions and reduced Item metadata twice.
Current action/trigger definitions match their originals; both 467-Item metadata
snapshots agree. Independent current-input analysis reproduces both inventories
exactly. The v2 source is retained as a portable text-only review fixture, not a
new owner or install template.

## Resources, deployment and remaining gates

Recorded capture/analysis scopes peak at **60,055,552 bytes**, with zero memory
or task limit events under unchanged 256–512 MiB, 24-task, 90-second admission.
Existing reserve/pool/swap guards remain in force. Main and original
implementation checkout status/index fingerprints and legacy controller bytes
remain preserved.

No source under review was executed, enabled, replaced or migrated. No OpenHAB
command or update, service/configuration/model/policy/UI selection change or
physical pulse was requested. Loaded host/API objects, fixture linkage/isolation,
physical effects, upstream request generators, broader service/persistence
consumers, full roots, migration and retirement remain separate gates.

Evidence: `artifacts/shared-feeder-consumer-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`411a2f3357be6abf7dc009d8c9c40edff55e62dc9d89948cd3b7897fe9102b5b`.
The broad consumer task and full shared-state plan remain open.
