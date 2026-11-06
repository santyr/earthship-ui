# Corrected observation fallback and recovery chain

The baseline fallback now includes the same observation-discovery race repair
as the forward candidate. Its source commit is
`2d156d567a91285794b4cab18b9766709d261710`, based on `c3299fb`. Only the discovery
helper and its regression tests change; the qualified baseline computation
worker bytes remain identical. All 125 affected source cases pass.

## Immutable packages

| Role | Source | Historical references | Deployment SHA-256 |
| --- | --- | ---: | --- |
| Forward | `c4d0b95` | 61 | `1c1d7b24f82c15633c74f8a17c5cfc6573d042d21c4ec6a2b24536dd336205e5` |
| Baseline fallback | `2d156d5` | 62 | `73220c3d3d6732689efea33118619959b32208f7b10b94f00db32a907d533a65` |
| Forward recovery | `c4d0b95` | 63 | `69147bb1ce9fd9bfc639e551c1b1c42626f8bf2da2117cd6b1493956a2a2dc42` |

Each package has 619 production sources. Recovery matches the forward source
manifest exactly. Fallback differs only in
`openhab/scripts/household/source_handoff_worker.py`; its baseline preparation
and locked consumer match the original computation AST. All three carry the
corrected observation-training helper. This preserves the newer custody,
archive, capture, health and storage gates rather than reverting the whole
writer to the incompatible historical source.

All roles preserve incumbent native artifact
`a5e3bfba36bd53780849383195da0d6de7e456519bd9905af2c6f993da1672e9`,
its original receipt/runtime/configuration and protected/native source maps.
Fallback retains every forward history reference plus the forward stage;
recovery retains every fallback reference plus the fallback stage. The existing
63-reference limit is unchanged. Closing refresh/revalidation preserves the
original proof and confirms the two earlier eligible omissions from the
unselected forward dispatch. No original is deleted or operational dispatch
changed. Older immutable chains remain untouched.

## Cold, metadata and source-transition checks

Eight cold groups pass **379 distinct cases**, with no failures or skips:
controller/retry/schedule, baseline/restart, producer, custody, weather,
thermal, common and storage gates. Production imports stay in the exact fallback
stage, including the dynamically loaded daily subject. All 619 hashes are
rechecked per group. The 125 source cases are a separate earlier execution,
not 125 additional distinct cold cases.

The literal forward, fallback and recovery publication modules also execute in
separate processes against one disposable synthetic observation store. They
preserve exact snapshot/forecast fields, original marker bytes and modification
time, and quota accounting. This fixture contains no operational numerical
forecast; it does not prove historical numerical replay, installed owner
exclusion or physical effects.

Each role has matching component/runtime/family metadata. Fallback explicitly
removes observation scheduling; recovery reconstructs it from the retained
options. Original model fields and common-store identity remain unchanged.
All three normal admitted `_verify_family` preflights pass:

| Role | Elapsed seconds |
| --- | ---: |
| Forward | 12.423 |
| Baseline fallback | 11.405 |
| Forward recovery | 13.453 |

These use the original 20-second worker/24-second leaf, 256 MiB and 24 tasks.
Private parent admission reserves child headroom. No activation reservation,
installed effective-readback or natural-cadence credit follows from a preflight.

## Retained diagnostics and final audit

The first disposable probe omitted its existing analytics import path and left
a partial private store. The next attempt correctly refused reuse of that store.
Both failures and that store remain. The unchanged production assertions then
pass with the required dependency path and a distinct disposable store.

Recovery preflight first refused group-writable source files created by the new
detached checkout's default umask. Only write bits on its 608 owner-source files
were normalized; every byte and Git status remain unchanged. No installed file
mode changes. A rerun launcher also refused an existing log filename before
starting work; the successful rerun uses a distinct log. Ownership guards remain
unchanged.

The initial aggregate closing audit reached its 80-second guard while repeating
deep family/history checks; it receives no passing credit. Identical checks then
complete in separate bounded role/history phases. The history phase takes
42.45 seconds. The final seal checks exact phase outputs, all original bindings
and source bytes, current selection, reports and checkout fingerprints. The
original guard and 90-second scope limits remain unchanged.

Recorded successful staging, family, cold-test, disposable-probe and audit scopes
peak at **219,897,856 bytes**, with zero memory/task limit events. Existing host
reserve, shared pool and no-swap guards remain unchanged.

## Review and deployment boundaries

Fresh per-role review scopes bind all 65 source differences from the incumbent,
including the corrected helper. Weather/component/shared runtime identities
remain distinct. Each role's weather release remains explicitly pending with
no reviewer or review timestamp, and no prior approval transfers to these bytes.
The actual weather owner still refuses the pending descriptor. The existing
original numerical/model/gate review inputs remain retained separately.

Evidence: `artifacts/shared-corrected-fallback-chain-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`7a2c0d0285c59bfc35b8b2e1ad931d03d0848cd0a3a68818b763e57f7f276f59`.
The forward package remains in its original corrected-controller evidence root;
fallback and recovery occupy new directories in this chain root. Main and
original implementation checkout status/index fingerprints are preserved.

Complete runtime review, approved combined descriptors, real paired-owner
activation/drain/restoration, installed effective readback, original expiry and
natural coupled cadence remain open. No live unit, selector, pointer, Item,
persistence state or equipment changes. Package compatibility does not qualify
an installed rollback or full-plan acceptance.
