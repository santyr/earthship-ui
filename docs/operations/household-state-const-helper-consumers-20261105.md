# Consumer bindings through const helpers

The existing source analyzer now follows closed calls to arrow functions and
function expressions assigned directly to const identifiers. This resolves the
remaining recognized Item lookup in the shade recommendation policy source:
the helper at line 27 reads `OverrideSwitch`, called with that literal at line
76. The retained inventory is **121/164 original groups resolved, 43 unresolved**.
Expanded unresolved diagnostics remain a separate 53.

## Implementation

Const function initializers receive the same complete-reference/caller proof
as function declarations. Parameter evidence carries the lexical binding name,
actual function scope type and original call location. Caller/record contexts
remain correlated through helper chains.

Typed Item returns may use an expression arrow or a single-return block. The
returned expression must independently qualify as an Item receiver. Strings,
arbitrary objects and unknown receivers do not gain Item authority. Async,
generator, conditional and multiple-statement return paths remain unqualified
for receiver use.

Mutable function bindings, reassignment, escapes, aliases, optional/spread calls,
exports, recursion, early references, dynamic evaluation and mutated parameters
refuse closed-call qualification. Existing string, source, AST, depth,
resolution and 64-caller/alternative bounds remain unchanged. Inline anonymous
callbacks are not inferred as closed helpers by this change.

## Qualification

Six of twelve new cases fail before implementation; prior general cases remain
passing. The final combined suite passes **152 cases**: 140 previous cases and
12 const-helper cases. These cover lexical shadowing, named-expression parameter
collisions, typed receivers, all-caller closure, export/escape/mutation refusals,
and both passing short and refused deep initialized helper chains. There are no
final failures or skips.

Reanalysis checks the same four original capture references and all 39 retained
sources. Every previously resolved original group and target remains present.
Module, Java host-class, loader-probe and unresolved-module results are unchanged.
Only `shade-recommendation-policy.js` changes its result. The new group is a
lookup/read path; no override write is introduced. Its recognized Item syntax
now has 30 potential operation records over seven declared targets and zero
unresolved operations. This does not prove a complete host/runtime call graph.

## Current observation and preservation

The installed file still matches retained SHA-256
`4b275b6ba63e72d52f2a405b20fafdbfc664acecbf42e8bbccdc538a17205d6c`.
Its full identity and literal bytes are checked around two fixed local GETs for
reduced Item metadata. Both 467-Item snapshots agree; `OverrideSwitch` and all
four recommendation-automation policy Items are Switch declarations.
Independent analysis of these current inputs reproduces the retained result
exactly. The original host metadata view is used for the closing identity check.

The recorded capture/analysis scopes peak at 58,761,216 bytes with zero memory
or task limit events, under the existing 256-MiB minimum/512-MiB preferred,
24-task, 90-second admitted profile. Main and original dirty checkout status and
index fingerprints remain unchanged. No limits were raised.

Evidence is `artifacts/shared-const-helper-bindings-20261105.local/`.
`QUALIFICATION.private.json` binds implementation/test bytes, original/current
inputs, reports, resource counters and preservation checks. Its SHA-256 is
`2ee28153865adc45ec5a448ecdcd93eeb8baaea19dc90e1ed18487a5543b43d7`.

## Remaining gates

This work executes no target code and requests no command, Item update,
override write, policy enablement, service change or physical action. Loaded
callbacks/API objects, remaining dynamic targets, complete service/API/artifact
roots, migration and producer retirement still require their own evidence.
This source qualification does not complete S00/S19/S21 or the full plan.
