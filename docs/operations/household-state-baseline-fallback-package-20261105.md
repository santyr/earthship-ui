# Immutable baseline fallback and forward recovery candidates

The separately qualified baseline computation fallback now has an immutable
same-model package, between fresh forward and forward-recovery packages. All
three normal read-only family preflights pass. Nothing was installed or selected;
runtime approval and actual ownership/cadence qualification remain open.

## Source and model boundary

Forward and recovery use `d346c97`; fallback uses the separate `c3299fb` branch.
Each package has 619 runtime sources. Forward and recovery source manifests are
identical. Only `openhab/scripts/household/source_handoff_worker.py` differs in
the fallback, matching the source qualified in
`household-state-baseline-fallback-20261105.md`.

The fallback restores baseline preparation and predecessor behavior while
retaining current capture, monitoring, custody, quota and worker safeguards.
It keeps the short owner exclusion throughout computation. This is a compatible
baseline computation fallback; the literal original writer remains incompatible
with observation custody and is not admitted as a downgrade.

Normal retraining had selected a newer native model before this preparation.
The fresh chain preserves that actual incumbent artifact:
`a5e3bfba36bd53780849383195da0d6de7e456519bd9905af2c6f993da1672e9`.
Its original verification receipt, forecast configuration bytes, native and
protected source maps are unchanged across all three packages. The preceding
`17b58e6e` scheduling-chain artifacts remain unchanged.

Evidence is under
`artifacts/shared-baseline-fallback-chain-20261105.local/`:

| Role | Directory | History references | Deployment SHA-256 |
| --- | --- | ---: | --- |
| Forward | `candidate-d346c97/final` | 61 | `14338eb6f1e0e925f66276c9c62c2f4276a6734f772093992e2b40e7936273db` |
| Baseline fallback | `fallback-c3299fb/final` | 62 | `d2e9bb5c682406f2bffbbe5a7ff8b8d582c9e0f6c2d72ee75199bbaa974a9b3b` |
| Forward recovery | `recovery-d346c97/final` | 63 | `ab7c2ed96eaa234459cc24f43b928240b5fd3b29031abd71ce646221e69d81d3` |

The forward dispatch omits two independently eligible nonincumbent references.
Every original remains on disk; the incumbent is retained. Fallback inherits
every forward reference and its stage, and recovery inherits every fallback
reference and its stage. The existing 63-reference limit is unchanged.

## Independent qualification

Seven cold-stage groups pass **260 distinct cases**, without skips or checkout
production-code imports. They cover actual fallback preparation/exclusion/race
behavior, process restart, producer and source ownership, observation and
checkpoint custody, weather recovery/Astro, thermal replay and common products,
and storage/source-transition gates. All staged source hashes are rechecked.
This is separate from the earlier 296-case branch-source qualification.

An initial custody group had one missing fixture-path failure. Its staged
production imports and hashes were intact. The private harness was corrected to
use the repository fixture working directory; all 46 custody cases then passed
with production imports still confined to the immutable package. Both results
are retained. An older review script's missing report-path diagnostic is also
retained alongside its corrected role-specific execution.

Each native family and component profile is prepared and verified from its own
exact target namespace. Component model fields remain unchanged while each
profile binds its own component runtime. Source/model/storage gates pass for
forward, explicit schedule removal on fallback, and restoration on recovery.
The exact executing-source gate remains intact; no filename capability or
cross-runtime whitelist was introduced.

All normal `_verify_family` preflights pass:

| Role | Elapsed seconds |
| --- | ---: |
| Forward | 12.429 |
| Baseline fallback | 11.398 |
| Forward recovery | 13.460 |

These use the existing 20-second worker and 24-second leaf, 256 MiB and 24 tasks.
Their private parent requests reserve conservative child headroom. No activation
reservation, installed-state readback or natural-operation credit follows.

A separate subprocess probe executes the literal forward, fallback and recovery
publisher namespaces against one disposable synthetic observation store. It
preserves exact snapshots/forecasts, observation declarations, original marker
bytes/mtime and quota accounting across both transitions. Every package's source
hashes are checked. It opens no production shared store and proves no installed
owner exclusion or historical numerical replay.

Cold groups peak at 218,914,816 bytes, with zero memory/task limit events. The
final metadata/history audit peaks at 102,961,152 bytes and finishes in 38.975
seconds after ordinary admission wait. The identified competing scopes finished
naturally. No job, timer, host reserve, work-pool ceiling or memory limit changed.

## Current history and review inputs

The first closing revalidation correctly refused the original staging proof.
Independent diagnosis found exactly one changed mutable index:
`profiled-energy-outcomes/samples.json`. No immutable dependency disappeared or
changed, and all directory identities matched. Existing `refresh` followed by
strict `revalidate` derives current custody, preserving the original proof and
every immutable package byte. The final audit independently revalidates the
derived proof and both omitted references. No index, archive or forecast clock
was rewritten by this work.

Both forward and baseline shared-runtime review scopes remain explicit and
pending. The original 25 numerical weather sources, eight model/admission pairs
and ten gate artifacts are rechecked unchanged. Each role has its own pending
release/configuration descriptors; no original approval is transferred and no
reviewer or review timestamp is invented. The actual weather owner refuses the
pending release identity. Each candidate's shared scope has 65 differences from
the retained incumbent; the baseline's distinct adapter/runtime is bound
separately.

`QUALIFICATION.private.json` binds 82 evidence files, package identities, source
and profile checks, cold results, preflights, source probe, original/derived
history proofs and preserved main/original checkout fingerprints. Its SHA-256 is
`b1f05df479e30453269d0b40823625815169f0751bef0c46dc7d716f0bdb4a5b`.
The active closing stdout log is excluded from that manifest so writing the
final result cannot invalidate its own evidence hash.

## Remaining acceptance

External runtime review and approved combined descriptors remain required.
Qualification of installed paired writers, effective manager readback,
drain/restoration, actual expiry/latency and natural coupled operation remains
open. Actual handoff must reassess the current selection and derive/revalidate
history under its existing paused-scoring lifecycle. These unselected packages
do not authorize installation or stand in for those checks.

No live unit, timer/path, selector, Item, shared pointer or equipment state was
changed. All wider revision-4 requirements remain open.
