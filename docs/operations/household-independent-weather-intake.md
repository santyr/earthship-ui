# Independent weather intake: source qualification

The deployed source-only route can publish current facts while retaining an
unexpired forecast. It cannot yet publish a fresh independent numerical weather
release. This change supplies the pre-issue input and preparation interfaces
needed to remove weather's completed-thermal-plan dependency, while leaving the
existing operational adapter unchanged.

`CycleWeather.capture_inputs` retains in an immutable private capsule the exact
selected native near parent, original extended source, supplied measurement
context, snapshot/receipt references, and selected configuration, gate, model,
admission and runtime identities. Source/profile drift, late capture or future
measurement context is refused. Capture runs neither models nor a collector.
The capsule must finish validation before issue; selection starting before the
issue does not make late completion acceptable.

`prepare_inputs` rederives provider data from those originals and gives the
existing registered-model owner a frozen source reader. It does not access the
live archive or prepare thermal geometry. It uses the existing 85-second
publication opportunity and retains model/admission checks. Missing temperature
context keeps the existing explicit raw fallback without erasing independently
supported wind predictions. Cached return values are detached and retain their
original computation and expiry clocks. The result is identified private
preparation, not a publication receipt or equipment authorization.

The source was verified in three bounded runs: 31 core checks in 40.59 seconds,
18 registered-owner/original-selection checks in 10.08 seconds and 27 existing
weather-view/parity checks in 69.27 seconds. Two previously passing cases were
strengthened and rechecked in the final run. Actual fitted synthetic models
exercise the arithmetic and admission owner. The frozen reader's numerical
product equals the default reader's product exactly. Tests also cover native
solar-component parents, missing/invalid extended sources, corrupted originals,
reidentified projections, unavailable context, runtime/model drift, capture
crossing the issue, preparation expiry and repeated-call identity. These are
software tests, not genuine-input, deployment or physical qualification.

The first combined run reached its existing 90-second manager limit without a
test failure reported before termination. The terminal manager record identifies
`earthship-job-b3a8288d5a3545078bb887b5e25c1ffe.scope`. Smaller runs used the
same 256–768 MiB, 24-task, 90-second admission; no budget was raised. Evidence:
`artifacts/shared-intake-recovery-20261102.local/FROZEN_WEATHER_REGRESSIONS.log`,
`FROZEN_WEATHER_CORE_FINAL.log`, `FROZEN_WEATHER_OWNER_SELECTION.log` and
`FROZEN_WEATHER_VIEW_PARITY.log`. Earlier iteration logs remain retained.

The capsule uses the existing 16-MiB weather-original bound. Native source
handoff remains limited to 1 MiB. Retention must use compatible original custody
under the existing owner/quota rather than embedding the larger capsule there.
Retention, original input-snapshot binding, compatible weather-original replay,
partial-bundle publication/readback, cold packaging, compatible configuration
pins, actual recovery and natural operation remain required before activation.
No fitted artifact, model selection, service, timer or equipment setting has
been changed by this source qualification. Full S00–S22/Q01–Q34/G0–G7 acceptance
remains incomplete. See the [independent weather intake design](records/shared-household-state/independent-weather-intake-design.md).

## Cold package and compatibility checkpoint

Writer candidate `5550c8d92766d1958a18c0d6a00baca98b3e6057` was isolated from
the deployed 60caccab source. Its eight-file scope includes this interface, the
previously qualified graph-guard repair and their tests/documentation, without
inheriting newer native lifecycle source. The immutable package contains 2,925
pinned files. All prior original package files and the original checkout index
were verified unchanged. Cold execution passed 75 core/publisher/graph tests
plus two subtests in 45.68 seconds, 18 owner/selection tests in 10.32 seconds,
and 23 weather-view tests in 59.82 seconds, under the same bounded runner.

An unselected component profile passed its actual `ComponentOwner` validation.
Only `runtime_sha256` changed, accounting for the graph-guard source; the actual
fitted PV model and prior profile stayed byte-identical. The new profile digest
is `2977526417cdbeb798c8cf1a017d6cfabf3799a45538edbd10876ecc1c10f190`.

Live readback at 2026-11-02 10:25:10 UTC still selects the original 60caccab
publisher and the qualified f496ce3 native family. The existing selected weather
configuration correctly requires a separately qualified runtime update for
`weather_learning/production_selection.py`. Its old bytes and gates have not
been reinterpreted as approval of the new runtime. No configuration was selected
or service started by this qualification. Private evidence is
`artifacts/shared-independent-weather-20261102.local/SOURCE_QUALIFICATION.json`;
the eight required handoff/owner/model/resource records were refreshed with
their original bytes backed up. Retention, genuine-input flow, versioned custody,
partial publication, recovery and natural operation remain unqualified.
