# Retained thermal input reconstruction, 2026-11-04

This continues S10/S13 of the complete v4 shared-state plan. Five previously
pinned shared thermal score revisions now join to their original input
snapshots. The earlier dataset had zero rows because no original-origin feature
vectors were supplied. The new dataset has five rows, each with air, mass-proxy
and outdoor receiver-temperature context. This is an as-known reconstruction
with a newly declared transform, not proof that these vectors were served.

The implementation reuses the existing receiver-context binder. It retains raw
source availability, first-receiver observation, original expiry, source and
mapping epochs, and the actual reconstruction interpretation clock separately.
Physical measurement clocks remain unknown. No history facts are created or
backdated. A regression using the actual HistoryStore confirms that facts
interpreted later stay invisible at the old cutoff, even when original retained
raw input bytes independently support a reconstructed predictive context.

`scripts/reconstruct-household-thermal-features.py` reads an explicitly pinned
compressed-score manifest, confirmed archived state roots and original forecast
input capsules. It verifies the original input snapshot, preparation and bundle
identities. It never substitutes a later published-state snapshot. Its explicit
binding policy assigns each thermal role to measured as-known history, the
registered receiver context, or an unbound reason. The optional history store
opens read-only; positions and durations still require physical measurements.
The v3 vector retains both input classes and their provenance. Existing v1/v2
transforms retain their original bytes.

The CLI retains original compressed scores, declarations, vectors, dataset and
parent references in a private immutable output directory. Replay requires the
referenced retained archive capsules and their original file signatures. Source
and output byte budgets, a 75-second body deadline and the existing job launcher
bound the operation. Optional solar geometry must come from the original native
series, be known at the input cutoff and have an exact origin instant. Declared
glazing orientation is separate from PV-array geometry.

The retained diagnostic policy binds only the three receiver-context roles.
Wind, glazing irradiance, physical shade/vent position and fan power remain
explicitly unbound. Position durations remain unavailable. Geometry was not
requested by this policy; this does not establish that retained geometry or
other historical sources are absent.

The dataset cutoff remains `2026-11-04T01:24:08.621250+00:00`; the recorded
reconstruction interpretation is `2026-11-04T21:25:31.298102+00:00`.
Dataset identity is
`7c796585c4a4b1bf1093fe651860a0a060e9d8bed501531310091e5f01a7c318`.
All five original score pins remain unchanged, all five vectors have the three
context values, and there are no dataset source exclusions. A second fresh
interpreter run accepted the same immutable output bytes.

The unchanged compatible-baseline-family residual protocol produces experiment
`3a62b29cad64e4f732c8548831411b0f8b8b6ff48c8164897a243711dce882af`.
H02 and H03 each retain five rows across five qualified comparison cohorts, but
have zero held-out matches and execute no fit. Each row lacks the relevant
action inputs; the decision remains `retain_baseline`. Independent episodes,
later-season support, frozen promotion policy, mass and AC targets, H05 effects,
physical calibration and full scientific acceptance remain open.

Verification is retained under the ignored private directory
`artifacts/shared-thermal-reconstruction-20261104.local/`:

- Twelve receiver-context checks first failed against the missing API; eight
  adapter checks failed against the retained prechange parser. Their passing
  regressions cover original clocks, expiry, identity, epochs, late history,
  physical position refusal, explicit unbound roles and detached callback input.
- The final affected group passes 89 tests and four subtests, including the
  score-to-CLI join, immutable replay and wrong original byte-pin refusal.
- Three existing v1/v2 synthetic vectors remain byte-identical to pre-refactor
  golden bytes. The synthetic archive fixture uses its existing file-clock
  adapter in process; both actual archive runs use a fresh unmodified interpreter.
- Initial failed test runs are retained: the fixture adapter did not cross a
  subprocess boundary, and one requested test filename did not exist. Neither
  failure changed production guards or original evidence.
- Resource admission deferred jobs while other reserved scopes were active,
  then completed them under the unchanged 3 GiB host reserve, 6 GiB pool and
  no-swap audit policy. No production memory ceiling changed.

This is a source and read-only retained-data qualification. No provider/query
replay, acquisition, forecast inference, selected model change, production
deployment, equipment command or physical action occurred. It closes only the
concrete reconstruction slice; the complete original S00-S22, Q01-Q34, H01-H06
and G0-G7 obligations remain authoritative wherever not independently proven.
