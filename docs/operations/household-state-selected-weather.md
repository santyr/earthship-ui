# Selected condition-rich weather

This is source implementation for S07/S09, not an installed weather migration.
The live UI still reads its existing native hourly/daily weather publication.
Do not remove those consumers until the versioned shared weather contract, the
selected publication owner, browser readers and rollback are deployed together.

`weather_learning.selected_publication.load_selected_publication_forecast`
prepares existing condition-rich hourly, seven-day and ten-day detail payloads
from the numerical cycle's retained native forecast capsule. It validates that
capsule, reconstructs its full original and keeps that exact original as the
near-term parent. It never independently selects another short forecast.

The extended profile uses the existing archive's selection at the native
`available_by` cutoff, with coverage through the original origin plus 336 hours.
It revalidates availability and complete hourly condition coverage. The common
provider composer retains independent near/extended source identities and the
original issue clock. Sources arriving after acquisition cannot enter either
profile; later publication cannot renew a source's original acquisition clocks.
Astro context must also have been available at that acquisition cutoff.

Missing near condition variables withhold that profile without replacing its
numerical parent. Missing extended coverage leaves valid near weather available.
There are no external requests, Item reads/writes, fitting or device operations
in this adapter. The caller remains responsible for retaining originals and
binding the resulting weather product to its input snapshot and selected bundle.

## Verification

Focused synthetic tests cover the exact selected parent despite newer eligible
short runs, exclusion of later extended runs, ten-day preservation, independent
profile failures, both native capsule versions, tamper refusal before selection,
original Astro custody, incomplete coverage and unchanged existing composition.
These tests do not establish live publication or predictive skill.
The final affected run passed 51 tests and 47 subtests under the existing
256–768 MiB, 24-task, 90-second admission guard. Strict OpenSpec validation and
`git diff --check` also passed.

A read-only reconstruction of the actual 2026-10-31T22:15:15Z selected issue
used the original 22:14:46.668770Z acquisition cutoff. Both profiles were
available: 14 hourly rows, seven compact daily rows and ten detail days; the
detail payload was 57,995 bytes. Near solar was exact; existing independent
temperature and wind conversion expressions differed by at most
7.105427357601002e-15 degF and 8.881784197001252e-16 mph. The initial strict
temperature equality assertion failed on that floating-point difference; the
subsequent diagnostic explicitly used 1e-12 tolerances. This does not prove a
single numerical conversion owner or exact-bit common-cycle reuse.

Private immutable packet, including selected native capsule, reconstructed
provider, full source originals and payloads:
`artifacts/shared-selected-weather-20261031.local/399bab3b73a113da06b8b70920a2413c59f0d2d22a9601ca1333b6089bfa6122.json`.
This is retained-source reconstruction, not an as-served shared weather issue.

## Remaining acceptance

Retain originals through the existing acquisition/publication owner;
migrate Home, Weather and modal readers atomically; verify source identity,
near-interval alignment, all ten days, symbols, expiry and unavailable states.
Then rehearse rollback and retire the redundant weather publication after its
remaining consumers migrate. Common numerical ownership, multiday energy and
the other S00–S22 acceptance criteria remain open.

## Versioned bundle contract

`earthship-forecast-bundle/v2` adds an identified
`earthship-selected-weather-view/v1` under `weather`; legacy v1 bundles retain
their exact closed shape and default construction. The weather view binds the
shared input snapshot, scenario, original numerical forecast and source hashes,
acquisition cutoff, computation, availability and expiry. Its detail payload is
limited to 64 KiB inside the existing 512 KiB public root. Neither original
capsules nor private source coordinates/paths enter the projection.

The validator closes source/profile/day/hour fields, checks independent source
availability and identity, rejects switched near parents and mislabeled near
hours, enforces contiguous native hours including DST, and preserves nullable
codes, probabilities, PV and unqualified daylight. Expiry cannot exceed the
existing issue plus 15 minutes. `bundle_from_energy` additionally binds the view
to the original forecast capsule inside the plan's retained weather context;
matching origin strings alone are insufficient.

The final affected backend run passed 50 tests and 14 subtests under unchanged
admission. A separate actual-parent reconstruction at 22:23:07 UTC produced a
183,587-byte root with nine numerical products and ten weather days. A validly
re-identified view carrying another numerical forecast ID was refused by the
plan binding. Final source hashes and the unpublished state are retained in
`artifacts/shared-selected-weather-20261031.local/9819b22552fea583c8ad30b36cf356adfeac258f982ff5e9f9274ff176607266.bundle.json`.

This initial view explicitly describes raw weather (`UNTRAINED`, no release
grant), distinct from the existing selected local weather correction models.
The live Weather UI can consume `production_payloads` version 3. Before its
migration, extend the shared view to carry that selected fitted/raw-fallback
contract and original model/context evidence; do not silently replace corrected
weather with this raw projection. No frontend reader, service selection or
operational pointer was changed by this contract implementation.
