# Match advisory semantics across publication and display

Source implementation only. Selected publisher/UI sources and policy files remain
unchanged; the full shared-state plan remains open.

The browser previously checked an advisory's wire identity and bundle reference
but did not fully validate suggestions, outlook values, input-snapshot/scenario
binding or expiry against the parent forecast. An internally reidentified but
malformed report could therefore reach the renderer. The reader now checks the
closed human-only schema, parent identities, original clocks, bounded suggestions
and domains, stable reasons, numerical SoC minimum and bounded outlook history.
Selectors also refuse malformed cached values, invalid parent clocks, future
advice and exact-boundary expiry without waiting for another stream event.

Backend publication adds the corresponding numerical/outlook-history checks;
boolean SoC minima cannot become numerical percentages. Wire validation continues
to use original Python bytes, preserving float spelling and original identities.
New fixtures deliberately reseal only synthetic advisory/root fields while
preserving every original product/snapshot byte, proving semantic refusal rather
than merely failing a checksum. Existing advice-contract tests remain unchanged
and run alongside the separate new shared-advice suite.

The details popover now reports the actual selected/parent scenario rather than
hardcoding baseline, with bounded wrapping. The primary suggestion wording and
page layout are unchanged. No measured state, forecast, expiry or model is rewritten.

Final frontend validation passed 47 checks across five suites in 655 ms; backend
validation passed 41 checks plus eight subtests in 10.35 seconds. The shared-state
production UI build passed in 1.51 seconds under its original resource wrapper,
with pre-existing Home accessibility and chunk-size warnings. A backend import
editing typo caused the first collection failure and was corrected without
weakening tests. A test filename collision was also corrected by restoring the
original legacy suite byte for byte and naming the new suite separately.

Both final readers accepted actual operational issue 2026-11-01T02:20:15 UTC.
The immutable state ID and final browser source hash are retained in
`artifacts/shared-advice-contract-20261101.local/OPERATIONAL_READER_FINAL.json`.
No operational state was modified. Deployment, live browser/geometry readback
and real same-bundle scenario/advice integration remain separate gates.
