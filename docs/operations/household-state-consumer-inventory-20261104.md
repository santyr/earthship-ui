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
