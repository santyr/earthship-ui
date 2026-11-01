# Match advisory semantics across publication and display

The UI reader and backend semantic checks are selected; live geometry and
original baseline advice/custody have been verified. Policy files are unchanged
and the full shared-state plan remains open.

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


## UI rollout, 2026-11-01 UTC

Immutable UI source `805b89a1c66c61a511382c77d6dacffc057ba407` was selected at
02:39:14 UTC. Compared with the prior selected ee074b7 UI, only
`src/lib/household/state.js` and `src/lib/ui/HouseholdAdvice.svelte` differ in the
frontend. Vite/server configuration and public connection bytes are identical.
No numerical producer, model, policy or equipment permission changed. Previous
service override bytes and release remain available for source rollback.

The packaged five-suite reader/state/store/view run passed 37 checks in 956 ms.
The first invocation named two nonexistent suites and ran only three suites /
33 checks; it is not counted as five-suite verification. The shared-state-enabled
production build passed in 3.90 seconds with the existing accessibility/chunk
warnings. All checks kept the original 256–1024 MiB / 96-task / 300-second limits.

Development-preview compilation and Chromium exhausted the 96-task budget before
page checks, including a diagnosed Rust thread-creation failure. Precompiling
assets separated compilation from the browser workload within the same limits.
The initial static preview passed page checks but its temporary proxy mishandled
stream closure after the audit. The corrected private harness streams responses,
cancels disconnected upstream reads and closes all temporary connections; the
complete subsequent preview exited successfully. These harness failures are not
production faults or passing process checks.

The selected live UI separately passed all six pages at 1340×800 and 1280×720,
with no horizontal overflow, browser exceptions, equipment mutations or retired
forecast API reads. Home and Weather each rendered ten daily icons and fourteen
hourly icons; original weather details and thermal plots opened. Home retained
its single metadata line (14.07/13.44 px), actual `Not Charging` label and Energy's
predicted-low-SoC footer. The 1280-pixel Home screenshot was visually inspected.

Private evidence: `artifacts/shared-advice-contract-20261101.local/` contains
`UI_PACKAGE.json`, `UI_DELTA.json`, `UI_ACTIVATION.json`, `live/browser.json` and
`built-preview-2/browser.json`, with screenshots and original service bytes.
This verifies actual display compatibility and source selection. No qualified
nonbaseline real scenario was available for live selection; real same-bundle
scenario/advice integration and backend selection remain open.
