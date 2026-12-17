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

The raw view remains v1. The subsequent source extension below retains the
selected fitted/raw-fallback detail; neither version is operational yet.

## Existing selected local models and consumer migration

`earthship-selected-weather-view/v2` additionally retains the existing
`production_payloads` version-3 detail and closed model lineage. Native
temperature points/quantiles, fitted points/quantiles, training support and
original model/admission/procedure identities remain separate. Native wind
stays instantaneous; fitted hourly-mean wind is a separate field and does not
cover a partial hour. Original per-target fallback reasons survive. None of
this confers local interval coverage, probability, physical or actuator authority.

`origin_contexts_from_weather` reuses the validated native capture's outdoor
receipt, grid target and input-collection completion clock. The selected weather
owner accepts this immutable context explicitly; its original capture path and
default behavior remain intact. This avoids another sensor/database acquisition.
The original raw-weather cutoff and later native collection-complete clock are
distinct public fields. Model validity bounds the view's original expiry.

Home, Weather, modal and expanded experimental production-range source readers
now consume this same validated bundle in shared mode. They verify original
Python wire identities, retain ten days and fourteen hourly slots, use one cached
normalized view, expire on original bundle/product clocks and refuse a legacy
fallback. Expanded production ranges use the shared lineage, with a test that
throws if the old production store is subscribed. Legacy mode remains available
for rollback. Deploy this source only with a publisher that supplies bundle v2;
the currently selected UI still uses its native-weather compatibility reader.

The actual retained 22:40:15 UTC issue was reconstructed with its original
22:39:46.689130 UTC weather cutoff and 22:40:09.145510 UTC collection completion.
A disposable profile changed only its executing-source hash; all eight registered
models and original admissions remained identical. The result retained 720 fitted
rows out of 724, ten days and exact existing production-detail parity. Detail was
58,407 bytes and the complete public state, including ranges, was 491,382 bytes
under the existing 512 KiB bound. Retained packet and exact source hashes:
`artifacts/shared-selected-weather-20261031.local/df85e6f95dabb0e5f016c374b6e56431bcc25c9b04822dfc471376bc64491dd5.production.json`.
An earlier attempt correctly refused a changing selected-publication pointer;
the subsequent reconstruction used a stable natural issue, without restarting
any producer. No fitting, new acquisition, transport or source activation occurred.

Focused verification includes 26 backend weather-view tests/14 subtests plus a
final 53 selected-owner/native-weather/state/worker checks; 76 frontend/parser/
range/chart checks; 82 legacy geometry cases and two shared-mode browser cases.
The later requested Home presentation was independently verified in four
normal/long fixture cases and all six live pages at both tablet sizes, and was
then carried into integration before the final two shared browser checks. Tests are source
evidence, distinct from deployment. Full common-cycle ownership, original retention
and publisher integration, atmospheric diagnostic migration, native reverse
rollout, one-owner retirement and the rest of S00–S22 remain open. The public
range metadata is close to its size bound; normalize repeated point references
before extending the public root further.

## Lossless compact lineage for bounded publication

The optional compact representation is
`earthship-selected-weather-model-lineage/v2`, carried inside the existing
weather-view v2 and forecast-bundle v2. Default construction and original expanded
lineage v1 validation remain unchanged for replay. Source/model/admission triples
are stored once in a sorted, unique table (at most 32 entries). Each displayed
point references one entry with a bounded integer. Unused, duplicate, unordered,
unknown and malformed references are rejected before the original point/model/
source/clock checks. Nothing is removed from raw or local values and quantiles.

Both Python validation and browser readers expand the references losslessly.
The browser verifies the original wire identities first, keeps the wire object
unchanged, and caches the validated expanded interpretation. Weather and
production-range readers keep the original IDs and expiry; expiry withholds
both views without a legacy fallback. Native range ordering is now checked in
the browser as well as Python.

The retained **22:40:15 UTC** production issue was rebuilt from its exact original
component receipt, numerical parents, prepared production product and provider.
It used its original computation/publication clocks. The complete root shrank
from **491,382 to 393,232 bytes**, saving **98,150 bytes**, with all 447 displayed
points and eight existing models retained. Its ten references expand exactly to
the original lineage. Detail, source/model clocks, all numerical products and the
snapshot are exactly equal. This is a representation replay, not a new forecast,
new model, sensor acquisition or production publication.

The actual retained root also passed the browser wire parser and weather/range
selectors: ten weather days, 447 range rows, eight models, cached expanded detail
and original expiry. Private replay packet:
`artifacts/shared-selected-weather-compact-20261031.local/ed4b17ade3fd7b5a5f43d92c52f2e07c93a62f70869118101a74b1dab146142d.compact-replay.json`.
The Node consumer result is retained alongside it as `CONSUMER_REPLAY.json`.

Verification passed 42 backend tests and 14 subtests in 71.97 seconds under the
existing 90-second admission, and 76 frontend weather, wire identity, range,
chart and detail checks. The Python-generated compact fixture additionally
covers original float encodings and malformed-but-reidentified references.
No resource bound was enlarged. This completes the metadata-normalization
subtask, not publication-owner integration, live migration or writer retirement.

A second unpublished reconstruction used the actual charger-aware **23:40:15
UTC** native parents. It retained all eight registered models (720 fitted of
724 total original rows), exact existing production-detail parity and ten days.
The complete compact root was **391,899 bytes**. Its browser wire-reader replay
verified 445 displayed range rows and the original Float derived field/expiry
as well as eight models, ten days and original weather expiry. The first current
consumer probe incorrectly reused the earlier origin's 447-row expectation; it
was retained, and a second probe checked membership against the current issue's
actual displayed temperature/wind-mean targets. No model or public source was
changed by that correction.

The current-parent packet is
`artifacts/shared-selected-weather-compact-20261031.local/0775dd09e9698de57fffa8ec9d316b185a5e926926f86e56b4a675a43e93fd30.production.json`;
`CURRENT_CONSUMER_REPLAY.json` records the consumer check. This is still source
reconstruction evidence. Current production source selection and the shared
weather publication owner have not changed.
