# Installed JavaScript import boundary

The earlier whole-operation index retained 37 literal `require('openhab')` calls
but did not capture the imported runtime package. `household/consumer_modules.py`
now captures the installed JavaScript add-on as literal bytes without loading its
Java classes or executing any target JavaScript. Archive bounds remain 16 MiB,
2,048 entries, 512 KiB per entry and 2 MiB expanded, matching the existing source
capture envelopes. Entry aliases/traversal, duplicates, oversized expansion,
encrypted entries, invalid class-pool inputs and changed originals are refused.

The class reader records UTF8 constant-pool strings only; it is not a bytecode
control-flow verifier or class loader. Unsupported modified-UTF8 entries remain
explicit rather than being silently reinterpreted. The actual bundle had none.

## Current observations

At 2026-11-01 17:54:18 UTC the bounded read-only capture observed:

- Installed `org.openhab.automation.jsscripting` 5.2.3, 224,295 archive bytes,
  829,876 expanded bytes, three JavaScript modules and 28 class files.
- One byte-identical framework-cache copy, at cache bundle 301, after examining
  361 bounded cache entries. Add-on metadata reports installed; service
  `org.openhab.jsscripting` is listed and its returned configuration is empty.
- The default `/etc/openhab/automation/js/node_modules` directory is empty.
- All 44 current rule objects match the original retained rule capture, and all
  eleven installed application JavaScript files match their retained source bytes.

The four fixed/adaptive read-only metadata requests (add-on, services, rules and
the uniquely identified scripting service configuration) returned HTTP 200.
Credentials remained private. Capture took 0.290 seconds under the original
256–768 MiB, 24-task, 90-second profile. A first report assembler used an
object-only decoder for REST arrays and refused; its originals/controller remain
retained. Only report parsing changed, with no decoder or source-guard relaxation.

Archive SHA256:
`1d66db03198d55b0a0998eb7a22b847a9c264cdf4bd1c209e2b62ef53d5370c1`.
Capture helper SHA256:
`17ab2568c5e862c4eca0e8789f6f70cfa7f0ad12222470d429856a09a052ea2c`.

## Proxy and API review

The bundled Item API is exported through a JavaScript Proxy. Its property getter
returns an existing API property or calls `getItem(propertyName, true)`. Thus
`items.Some_Item` can look up an Item without an explicit application `getItem`
call. Both bundled API export definitions are linked to their literal API objects
by scoped static analysis. The standalone module's lookup wrapper delegates the
caller-provided name to the registry and wraps the result; suppress-errors mode
returns null. State, command and update access remain on the wrapper's Item.

Acorn 8.17.0 parsed all three frozen modules without evaluating them. The modules
refer to five runtime imports: `@runtime/osgi`, `@runtime`, `@runtime/provider`,
`@runtime/cache` and `@runtime/RuleSupport`. No household forecast-prefix literal
candidates were found in the parsed module strings. This is a literal observation,
not proof that dynamic paths or runtime bridges introduce no consumers.

A separate conservative per-source name-union review of the current-matched
application capture found zero supported Proxy shorthand lookup candidates and
122 possible Item API calls, all `getItem`. Its 39 sources include 38 parsed
JavaScript sources and the previously separately reviewed native DSL mapper.
Explicit syntax-site, inferred API-call and unique runtime consumer counts are
different measures. The model is deliberately incomplete for lexical shadowing,
returned aliases, arbitrary reflection and interprocedural flow; no retirement
or whole-inventory absence claim follows from the zero candidate count.

Eight capture unit tests plus all existing ownership/partition/archive checks
passed: 124 checks in 2.29 seconds. Two Node extractor self-checks use deliberately
throwing source fixtures to verify non-executing parsing, including minified Item
classes, scoped Proxy exports, alias/destructuring and reflective lookup sites.

## Evidence and remaining work

Evidence is `artifacts/shared-consumer-module-boundary-20261101.local/`: LATEST.json,
exact archive/cache copies, BUNDLE.json, raw metadata responses, current-source
comparisons, MODULE_AST_V3.json and PROXY_REVIEW.json. Earlier extractor versions,
their reports, exact parser/extractor hashes and the refused capture are retained.
The existing source map adds this observation without replacing earlier stages.

An installed bundle, matching cache and registered configuration descriptor do
not prove the exact classes/objects selected in every live script engine. Loaded
object confirmation, native runtime bridges, assignment-sensitive receiver flow,
artifact/API/system-service consumers and full S00/S19/S21 acceptance remain open.
No rule or package was evaluated, no Item command/update or notification was sent,
and no source selection, service, configuration, model or device behavior changed.
