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


## Closed local helper arguments

The next source-only analyzer follows simple parameters of local function
declarations only when all source references to the function are direct calls.
Every caller argument must resolve; one unknown caller leaves the entire target
site unresolved. Proof records identify the parameter declaration, function
and caller line. Nested helper calls preserve argument correlation, so arguments
from different invocations cannot manufacture a target. Existing immutable Item
receiver aliases retain those caller proofs.

Escaped/reassigned/exported functions, mutable parameters (including closure and
destructuring writes), omitted/unknown arguments, recursion and more than 64
alternatives remain unresolved. Dynamic scope/arguments access and script-mode
block-function rebinding prevent closed-helper qualification. Resolution also
has a 200,000-step budget independent of the source/AST and string/depth bounds.
This is a closed **captured-source** call graph, not proof about reflection,
loaded module state, external consumers or actual callback execution.

The pre-change analyzer passes 29 and fails four of the first 33 method tests.
The final maintained suite passes all 35, adding script-mode and finite-work
cases. The final same-originals run verifies 39 source hashes and accounts for
90 of the original 164 dynamic operation records: 23 more resolved across
eleven sources, **74 still unresolved**. Expanded diagnostics retain 86
unresolved records. Every resolved target exists in the captured Item registry.
Neither number represents unique Items or observed executions.

Private originals and reports are retained in
`artifacts/shared-consumer-callgraph-20261104.local/`: `RED.log`, `FINAL.log`,
`RETAINED_BINDING_FINAL_V2.json`, `RETAINED_FINAL.log`, `QUALIFICATION.json` and
the exact replay script. Earlier iterations remain separate with their own
method hashes. Resource admission deferrals are retained; successful workloads
use the existing 768 MiB minimum / 1536 MiB preferred request, 24 tasks,
90-second job body, 3 GiB host reserve and unchanged shared pool/no-swap guards.
No installed rule, Item, device owner, model or service setting was changed.
Complete dynamic/loaded-module/service/API inventory, consumer migration,
retention lifetimes and retirement remain open.


## Spread-call refusal

The helper-call analyzer now refuses any caller containing a spread argument.
Previously `read(...unknown, 'B')` could incorrectly bind the helper's second
parameter to `'B'`, although the spread determines the actual position. A known
literal caller could also conceal this unknown caller. Literal-array spreads
remain outside the scalar transform rather than being evaluated or expanded.

Two added method tests reproduce both errors: the prior analyzer passes 35 and
fails two; the corrected analyzer passes all 37. Reanalysis verifies the same
four captured input references and all 39 source hashes. The retained source
result remains 90 of 164 original dynamic operations resolved, 74 unresolved,
86 expanded unresolved diagnostics and zero missing resolved Item targets.
Thus this is a method-correctness repair, not additional consumer migration.
Private red/green logs, exact replay script and final report are in
`artifacts/shared-consumer-spread-20261104.local/`. The target source was never
executed; no installed rule, Item, device, service or retirement policy changed.


## Closed scalar configuration records

The analyzer now follows an own string property of a lexical constant object
only after checking every captured reference to that object. The object must
have a bounded flat data shape, unique static keys and scalar initializer
expressions. Mutation, deletion, aliasing, export, passing the object elsewhere,
unknown/inherited/computed-key access and method/constructor/tag calls prevent
the proof. Accessors, spread, duplicate/prototype keys, nested objects and unknown
factories remain unsupported. Dynamic evaluation scope also prevents closure.
This is a closed captured-source proof; loaded objects, reflection and external
module behavior remain separate inventory requirements.

Numeric timing/Boolean expressions may coexist with string Item properties;
they are recognized structurally and never evaluated. Numeric expressions do
not become Item-name strings. Property proofs retain the record, key,
declaration scope and original scalar/helper caller chain. Item receiver aliases
retain those same proofs, and existing caller correlation prevents values from
different helper invocations from manufacturing a target.

The first 49-check suite passes 45 and fails four against the prior analyzer.
The initial implementation passes all 49 and resolves two additional original
operations. Inspection of the actual remaining configuration shapes then found
numeric multiplication in timing fields. Its added check first fails, and the
final complete method suite passes all **50** tests. The final same-originals
run resolves **100 of 164** original dynamic operation records: ten additional
records across `hex_schneider_safety` (two) and `hex_southoutlet_cycle` (eight).
**64 original records remain unresolved**, with 76 expanded unresolved
diagnostics. All resolved targets exist in the captured Item registry.

Private evidence is retained in
`artifacts/shared-consumer-records-20261104.local/`: original red/final logs,
sanitized expression/record-shape inventories, both retained-source reports,
exact replay scripts and qualification. The final report is
`RETAINED_BINDING_FINAL_V2.json`; earlier method results remain separate.
All 39 source hashes and the same four original capture references were
verified. No captured target source was executed and no installed rule, Item,
owner, device, model or resource limit changed. These hardware/measurement
owners remain intact. Full dynamic, loaded-module, service/API, consumer
migration and retirement acceptance remain open.


## Closed Item-return helper flow

The analyzer follows an Item returned by a closed synchronous function with
identifier parameters and exactly one return statement. It follows direct
receiver operations, state reads, nested single-return helpers and immutable
receiver aliases while retaining exact caller contexts. It does not turn a
returned string into an Item. Escaped, exported, mutable, recursive, asynchronous,
generator, spread/default-parameter and unsupported multi-statement functions
remain unqualified. The existing depth and resolution-work bounds apply.
Local functions named `getItem`, `postUpdate` or `sendCommand` are treated as
local functions rather than mistaken for native API calls.

The initial 60-test suite passes 55 and fails five against the previous method.
After implementation, review adds native-name shadowing, returned state/record
proofs and depth-bound cases; the shadow case first fails before correction.
The final complete suite passes **63/63** tests. Reanalysis of the same four
capture references and 39 source hashes resolves **106 of 164** original dynamic
operations, with **58 original records** and **70 expanded diagnostics** remaining
unresolved. The six newly resolved original operations are three each in
`lightning_goats_held_canary` and `lightning_goats_held_canary2`. The original
comparison record set is identical, no previous resolution regresses and all
resolved targets exist in the captured Item registry.

Private logs, replay script, final retained report and qualification are in
`artifacts/shared-consumer-item-returns-20261104.local/`. This is captured-source
analysis without executing installed target code. It does not change production,
prove loaded-runtime behavior, migrate consumers, authorize collection or retire
an owner. Remaining mutable receiver/parameter, module, service/API and full-plan
requirements remain open.


## Closed Item receiver parameters

The analyzer now follows a syntactically proven Item receiver passed to a closed
helper parameter, including existing Item-return helper calls and immutable
receiver aliases. Scalar-name and typed-receiver parameters share the same
bounded caller/context checks. A returned string or arbitrary runtime object
cannot become a receiver through this path. Missing/unknown/spread callers,
parameter writes (including default-argument/destructuring writes), escaped
helpers and recursive forwarding remain unqualified. Caller contexts remain
correlated when a parameter is returned through another Item helper. Unused
other default parameters do not hide a write to the target parameter.

This extends captured-source interpretation under the existing native lookup
assumptions. Loaded namespaces, callback execution, actual host objects and
service/device behavior still require their separate runtime qualification.
The 32-level, 64-caller/target and global resolution-work bounds are preserved.
State reads through typed parameters retain the same original source proofs.

The first 73-test suite passes 67 and fails six against the previous analyzer.
The implementation passes all 73; final caller-count/depth checks bring the
complete suite to **75/75**. The same four original capture references and 39
source hashes now resolve **111/164** original dynamic operations, leaving
**53 original records** and **65 expanded diagnostics** unresolved. The original
comparison sequence is identical, no prior resolution regresses and all resolved
Item targets exist in the captured registry.

The five new original resolutions are one each in `hex_southoutlet_cycle`,
`lightning_goats_held_canary2`, `88bd9ec4de`, `lightning_goats_held_canary` and
`hex_night_load_override`. Private red/final logs, exact reanalysis and
qualification are in `artifacts/shared-consumer-item-params-20261104.local/`.
No captured target code was executed and no installed owner, Item, rule, model,
service or control authority changed. Full consumer migration, loaded-runtime
and retirement acceptance remain open.


## Closed function-local Item aliases

A function-local `let`/`var` receiver can now retain the same syntactically proven
Item identity as a constant receiver. It needs one initialized declaration,
all captured references after the initializer within the declaration scope and
the same function, and no rebinding or duplicate declaration. Parameter/name
collisions, pre-initialization use, escape into a nested function, loop-created
bindings, static-block scope and dynamic evaluation remain unqualified. Mutable
scalar names and all global `let`/`var` handles remain unknown. This is source
identity evidence; path execution and actual loaded host objects remain separate.

The proof records declaration kind and function scope, follows typed helper
returns/parameters and local alias chains, and preserves the existing recursion,
caller, depth and resolution-work limits. Existing var hoisting cannot expose
an outer constant when the local value is unavailable. No declaration is changed
and captured rule code is never executed.

The initial 85-check suite passes 82 and fails three against the previous method.
After implementation all 85 pass; added hoisting/depth checks bring the final
suite to **87/87**. Reanalysis of the same four input references and 39 captured
source hashes resolves **113/164** original records. **51 original records** and
**63 expanded diagnostics** remain unresolved. The original record sequence is
identical; no previous resolution regresses and all resolved targets exist in
the captured Item registry. One new original resolution is in
`hex_dcdata_native_scale_side_by_side`; the other is in the captured
`/etc/openhab/automation/js/battery-icon.js` source.

Private red/final logs, reanalysis and qualification are retained under
`artifacts/shared-consumer-local-receivers-20261104.local/`. This changes neither
installed rules nor source/model selection, controls or runtime authority.
Loaded-module, consumer-migration, archive-root and retirement acceptance remain
open. The separately prepared live controller rehearsal still awaits explicit
approval after automatic review rejected its temporary timer pause before launch.
