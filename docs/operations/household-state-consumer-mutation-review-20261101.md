# Item binding mutation review

The installed module review exposed the Item Proxy boundary, but its per-source
name union did not qualify assignment-sensitive bindings. A separate non-executing
Acorn pass now records lexical/function scopes, declarations, identifier writes,
member writes, possible mutators, local helper parameters, default arguments and
callback/loop binding dependencies. Value dependencies are kept separate from
object alias identity. The potentially injected `items` namespace is represented
as an external binding, not asserted to be a known live object.

This is a mutation-exposure review, not a complete JavaScript value or alias
analysis. Nested container aliases, unknown calls, reflective effects, implicit
native callbacks and full control-flow/dominance remain unqualified. No global
absence or retirement conclusion follows from a clean supported footprint.

## Recorded-source results

The final pass covers the same 39 source representations, with 38 parsed and the
previously reviewed native DSL mapper separate. Source observations remain dated
2026-11-01 17:54:18 UTC; review qualification completed at 18:35:47 UTC. Neither
clock is substituted for the other.

- 334 assignment/update sites agree with the independent whole-operation index.
- 368 write candidates include an additional 34 possible mutation API sites.
- 123 getItem expression sites agree with that independent index.
- Eight arguments have supported mutation exposure; zero receivers do.

The other 115 calls having no supported mutation exposure does not establish
complete argument resolution. File/rule representations can describe the same
logic; these counts are not unique active owners or actual event executions.

Every exposed argument was checked against exact captured source and independent
literal/guard assertions:

| Source | Sites | Reviewed domain |
| --- | ---: | --- |
| MPPT native quantity scaler | 2 | Thirty fixed raw/scaled mappings selected by the bounded loop index; no mapping writes. Retain measured-unit conversion and status updates. |
| SouthOutlet owner | 3 | Fixed configuration and two pump names. Both actual beginCycle callers use the two-branch selector; the timer captures the selected pump. Existing safety, ledger and ownership guards remain. |
| NightLoad owner | 2 | Three declared device keys with an own-key check before accepted device selection. Ledger/request mutation does not introduce an arbitrary command Item. Existing matrices remain. |
| Prepared shade provider history | 1 | Empty default registration, constrained status-Item pattern and no matching registered provider rule IDs in the captured rule set. External invocation and physical commissioning remain unqualified. |

The two protected owners' earlier manual source reviews remain part of this scoped
argument review. These findings call for preserving those owners, not changing
their controls or granting new advisory/device authority. The scaler does not
turn DC-bus energy output into battery-only charge. The prepared shade adapter
does not establish shade positions, physical feedback or trained action effects.

## Verification and retained diagnostics

Nine redacted synthetic fixtures passed without evaluating their JavaScript:
identifier rebinding, object aliases, lexical shadowing, helper mutation,
assignment-created aliases, default parameters, nested call ranges/fresh JSON
objects, receiver rebinding and injected-namespace alias writes. Every fixture
starts with a deliberate throw so evaluation cannot substitute for parsing.
They are committed at `tests/fixtures/household-consumer-flow.json`.

The first diagnostic pass incorrectly joined nested calls by start offset alone
and propagated parsed-value dependencies as object identity. It overcounted calls
and exposures. Both issues were corrected before accepted results: expression
joins use start and end, while mutation propagation uses separate alias edges.
Initial reports/extractors remain distinct from accepted v3 evidence. The nested
call/fresh-object fixture specifically reproduces those mistakes.

The final fixture/review qualification used the unchanged 256–768 MiB, 24-task,
90-second household profile. Parser Acorn 8.17.0 bytes match the prior import
review. The qualifier verifies independent index counts, source observation pins,
all eight domain reviews and exact extractor/verifier/fixture hashes.

Evidence is `artifacts/shared-consumer-flow-20261101.local/`: LATEST.json,
FOOTPRINTS_V3.json, DOMAIN_REVIEW_V3.json, retained extractor/verifier versions,
and immutable verification/source/fixture copies. Final extractor SHA256:
`d1f5ea1097781397fb54f27ebf5daaf68e55398fb50c4c8f9926e3d263af6650`.
Fixture SHA256:
`45273021b220472f9e0032cdbc979898eab3e3b6706b5695595c554ccc4e779d`.

No operational rule, Item, control, model, configuration, notification, service
or production selection changed. Full consumer coverage, remaining native/runtime
bridges, artifact/API/service consumers, migration/retirement and the rest of the
shared-state plan remain open.
