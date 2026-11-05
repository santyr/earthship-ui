# Native quantity consumer bindings

The installed `hex_mppt60_native_quantity_scaler` has a bounded source review
covering its 30 raw-to-quantity mappings and diagnostic Item. This resolves four
previously unresolved groups in the original consumer inventory. The retained
denominator remains 164: **117 resolved, 47 unresolved**. Consumer migration,
loaded runtime confirmation and producer retirement remain open.

## Source-review contract

`scripts/household-native-quantity-bindings.mjs` parses source without evaluating
it. Only a bounded literal table may differ from the reviewed complete algorithm
AST. The table must contain 1–64 unique mappings with literal fields, matching
native/destination names, declared raw `Number` Items and the corresponding
quantity Item type. The accepted suffix/unit/scale combinations are:

| Native suffix | Published unit | Scale divisor | Destination type |
| --- | --- | ---: | --- |
| `mV` | `V` | 1000 | `Number:ElectricPotential` |
| `mA` | `A` | 1000 | `Number:ElectricCurrent` |
| `W` | `W` | 1 | `Number:Power` |
| `Wh` | `Wh` | 1 | `Number:Energy` |
| `sec` | `s` | 1 | `Number:Time` |

The fixed algorithm includes finite-number filtering, division by the literal
scale, its existing rounding/formatting and changed-value-only publication.
The review retains read, lookup and post-update locations, per-row provenance,
declared types and formatting. The current table yields 153 potential operation
records over 61 declared Items. These are conditional source edges, not proof
that every read/update occurred.

Any additional statement, mapping mutation/escape, dynamic target, altered loop,
arithmetic, finite check, rounding, diagnostic target or publication condition
refuses the complete review. Accessors, spreads, duplicate destinations, cross
wiring, unsupported units/scales and missing/ambiguous/wrong Item declarations
also refuse. Existing general Item/module-binding analysis is unchanged.

This source-specific contract does not make mutable global receivers generally
safe to infer. It does not qualify host object selection or physical conversion
accuracy. The source publishes time quantities with explicit `s`; a
`Number:Time` declaration alone is not a reason to relabel them as hours.

## Tests and retained-source reanalysis

The initial 17 method cases fail before the implementation exists. Implementation
passes all 17 plus the existing 105 consumer-binding cases. Added bound and
non-execution checks bring the final suite to **124 passing cases**, without
failures or skips. Negative cases cover changed algorithms, opaque evaluation,
dynamic mappings, unit/type errors, alias/escape and capacity limits.

The same four original capture references and all 39 retained sources are
rechecked. All results for the other 38 sources are exactly equal to the prior
analysis. The original scaler inventory contains four unresolved groups; its
fifth expanded diagnostic is separate. An initial comparison assertion expected
five original groups and correctly failed; the corrected report preserves the
164-group denominator. Expanded unresolved diagnostics fall from 63 to 58,
while original unresolved groups fall from 51 to 47. Missing resolved targets
remain zero. No other unresolved helper or runtime target is inferred away.

## Current read-only observation

A completed capture performs four fixed local GETs: the named rule and reduced
Item name/type metadata, each twice. Definitions and all 467 Item types remain
stable across those passes. The scaler source and triggers match the retained
originals. Independent offline review reproduces every one of the 30 mappings
and all 153 operation records using the current metadata.

Two retained harness diagnostics used an object-only decoder for array payloads.
The initial attempt retained two responses. The corrected capture retained all
four responses before its offline original-array comparison refused. Validation
then finished from those immutable responses with no further requests. Both
failures and all raw responses are preserved. No rule was run and no Item update,
command, notification, installation or service change was requested.

Method/reanalysis jobs use the existing 256-MiB minimum/512-MiB preferred,
24-task, 90-second admitted profile and retained supported Node runtime. The
successful retained/current analysis scopes peak at 38,162,432 bytes, with zero
memory/task limit events. Main and original dirty checkout fingerprints remain
unchanged.

Evidence is under `artifacts/shared-native-quantity-bindings-20261105.local/`.
`QUALIFICATION.private.json` binds method/test bytes, original/current capture
references, reports, diagnostics, resource counters and preservation checks.
Its SHA-256 is
`9ba97c1b2cbeacb67823e926b9184645e216afef2b037e790a442ac35e22cd70`.

## Remaining boundaries

The other 38 analyses remain retained-source results; this live refresh covers
the named scaler only. Loaded callbacks/API objects, other dynamic targets,
complete service/API/artifact roots, migration and rollback/retirement still
require their own evidence. The quantity path remains an existing dependency
to preserve during forecast migration. This review grants no retirement or
equipment authority and does not complete S00/S19/S21 or the full plan.
