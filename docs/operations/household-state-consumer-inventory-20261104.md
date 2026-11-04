# Installed rule and Item inventory refresh

Authenticated read-only OpenHAB capture at 14:27 UTC records 44 installed rules
and 467 Items with reduced identity metadata. Originals remain private; no
credentials or full rule bodies are published in repository documentation.
The UI proxy correctly denied the rule-inventory route; the existing native
connection/configuration supplied the authenticated GET instead. No rule,
Item, hardware setting or source was changed and no command was sent.

Ten rules use opaque `jsr223.ScriptedAction` callbacks whose action source is
absent from REST. The actual installed `/etc/openhab/automation/js` directory
contains eleven JavaScript files totaling 42,811 bytes. A source capture pins
every original and file signature; all ten opaque rule UIDs have literal source
matches. The extra file is the shade-provider history helper. Literal matching
is evidence of a declaration, not proof of callback execution or action effect.
The protected sensor-supervision file was read narrowly without changing its
permissions. The first interrupted capture is retained; the separate v2
capture completed all eleven files.

An Acorn syntax-aware audit parses 27 inline JavaScript sources and all eleven
installed files. Its method fixture verifies comments and payload arguments
cannot become Item targets. The one inline DSL source needs separate analysis.
The report distinguishes module dependencies, Item lookup versus state read,
postUpdate and sendCommand call sites, and unresolved dynamic targets. It finds
no missing literal Item operation targets, but **164 dynamic operations remain
unresolved**. Neither zero missing literals nor complete file capture proves
all consumers migrated. Dynamic binding/call-graph qualification, the DSL rule,
installed service/HTTP/analytic consumers and retirement acceptance remain open.
No target source was executed during the audit.

Private evidence is in `artifacts/shared-consumer-inventory-20261104.local/`:
`CAPTURE.json`, `RULES.original.json`, `ITEMS.original.json`,
`RULE_ITEM_REFERENCE_SUMMARY.json`, `FILE_RULE_SOURCE_INVENTORY_V2.json`,
`installed-js-originals-v2/` and `AST_CALLSITE_INVENTORY.json`.
This advances S00/S19/S21 inventory; it does not close those tasks or authorize
retiring an operational producer or deleting retained originals.


## Immutable string bindings and closed DSL disposition

A reusable offline source-audit helper now resolves immutable lexical string
constants and bounded string concatenation/templates. Its declaration pass
respects block/function/catch/class scopes, parameter shadowing and hoisted
`var`. Mutable bindings, object properties, runtime calls, cyclic definitions
and oversized targets remain unresolved. Proof records retain declaration line
and scope. The tool does not evaluate target JavaScript or infer physical
execution from a possible lookup/update/command site.

Seventeen test bodies first failed because the helper was absent (the initial
raw report uses Node's default spec format). The first implementation passed
17 tests. The final bounded version passes 18, including expanding aliases,
source isolation and non-execution. Run the maintained suite with
`npm run test:consumer-bindings`. Acorn 8.17.0 is now an explicit development
dependency at the exact already-locked version; every locked package record
is unchanged and no new package was downloaded.

The final retained-source run accounts for **50 of the original 164** dynamic
operation records. **114 original records remain unresolved**. Matching uses
the same source/module/line/operation groups; any still-dynamic match keeps all
original matches unresolved. New state-read diagnostics have broader coverage
and total 134 unresolved records, so that number is not compared directly with
164. All resolved operation targets exist in the captured Item registry.

The single DSL source is the native MPPT status mapper. An exact closed-source
shape check accounts for its sole input (`MPPT60_Native_ChargerStatusCode`),
21 code labels 768–788, explicit `Unknown Status` default and sole output
(`ChargerStatus`). Captured Item declarations confirm numeric input and String
output. This is actual source integration to preserve, not a prediction reader
to migrate. No status code, Item, forecast or rule was changed or executed.

Final private receipts are in
`artifacts/shared-consumer-bindings-20261104.local/`: `FINAL.tap`, `FINAL.json`,
`RETAINED_BINDING_FINAL.json`, `RED_METHOD_ASSESSMENT.json` and
`DEPENDENCY_REVIEW.json`. Earlier reports are retained with their exact method
hashes. The 38 JS sources plus the reviewed DSL source do not prove complete
call-graph, callback, service/API or retirement acceptance. The remaining 114
original operations and all other S00–S22 gates remain open.


## Immutable Item receivers

The completion successor follows direct `getItem` results through bounded
lexical `const` receiver aliases, preserving both the receiver declaration
chain and target-string proof. State reads through those same receivers are
reported separately. Function parameters, mutable bindings, object properties,
unknown factory calls, cyclic aliases and chains beyond 32 steps remain
unresolved. Target source is parsed, never executed.

All 24 method checks pass, including six receiver cases. Reanalysis of the
same hash-verified 39 retained sources accounts for 67 of the original 164
dynamic records: 17 additional records resolved and 97 still unresolved.
Expanded diagnostics retain 117 unresolved records; this broader number is
not directly comparable with the original 164. Every resolved operation target
exists in the captured Item registry. The source and registry captures remain
dated evidence, not a fresh installed-version assertion.

Private evidence: `artifacts/shared-consumer-receivers-20261104.local/`,
`TESTS_ABSOLUTE.log`, `RETAINED_BINDING_FINAL.json` and
`qualify-retained-receivers.mjs`. The first launcher attempt lacked service-bus
access; the next supplied a relative executable and was refused before spawn.
The admitted check used the required absolute executable and the existing
768 MiB minimum / 1536 MiB preferred request, 24-task and 90-second limits.
No resource guard, installed source, model, Item or equipment setting changed.
Complete call-graph, service/API, migration and retirement qualification remain
open; this result does not close S00, S19 or S21.
