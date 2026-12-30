# Immutable input bindings in point verification

The previous genuine process-kill recovery succeeded at 89.593 of 90 seconds.
Sustained recovery/resource headroom is still open. Prior read-only measurements
found full immutable-intake JSON decoding cost about 1.96 ms per call, while the
weather path invokes its guard about 2,191 times.

`QualifiedForecastIntake.verify_source()` currently decodes the entire immutable
capsule each time solely to recover the same one or two input-blob paths and
signatures. Those references are already byte-validated by the private factory.
Store their paths and five-field signatures in an immutable tuple at that point.
Every point check must still invoke the original source checker and freshly stat
every bound file. Preserve device/inode/size/mtime/ctime comparisons, factory
validation, original evidence bytes, reference-copy semantics, clock checks,
refusal propagation and all numerical/model/resource limits.

This changes no input schema, model, selection, kernel, numerical cache key or
serialized qualification evidence. Full input parsing remains mandatory before
qualification and where actual model/lineage values are consumed; point guards
no longer parse bulk model input merely to rediscover unchanged metadata.

- [x] Implement one-time immutable binding extraction after actual retained-byte validation.
- [x] Verify live source checks, defensive reference copies and outer/nested file mutation/replacement refusal.
- [x] Verify numerical preparation and original restart/refusal behavior.
- [x] Measure metadata cost and qualify cold source, a new genuine issue and real process recovery under unchanged limits.
- [ ] Integrate existing independent thermal preparation and complete every remaining original revision-4 gate.

Source checks passed 12 preparation cases and 19 restart/opportunity cases.
The metadata-only comparison on the actual retained 19:25 capsule performed 400
fresh signature checks in each branch: 200 previous checks averaged 2.038 ms,
and 200 immutable-binding checks averaged 0.0122 ms. This excludes unchanged
source/runtime/ownership verification from both branches; it is not a total
publication or recovery speed claim. Evidence is retained in
`artifacts/shared-qualified-input-bindings-20261102T1950.local/`.

Focused signed source `7c2402d3f55173ac8319e468d3b4b17fdcb0be02` is packaged with
2,959 file pins under
`artifacts/shared-independent-input-bindings-20261102T1954.local/`.
The original fitted PV artifact and actual released weather owner/eight models
verify unchanged. The runtime-only private component profile SHA is
`8635a84a5d73311affdbb5547068aa3f5ed495d4952ceabf0346d5e2f6c88010`.
All 12 affected preparation cases also pass from the cold package.

The genuine 19:55:15 UTC issue retained its input at 19:55:12.870173 and privately
published all five energy products and ten weather days. Fresh-process reuse
executed no forecast kernels and preserved committed bytes. Explicit separate
cold numerical replay and the selected deployed UI parser both passed.

The 20:00:15 UTC process-kill case killed actual child PID 701922 after durable
preparation and before pointer replacement, observed return code -9, restored
and committed the original forecast without ten monitored kernel entries, and
preserved original physical facts/files. The same local-monitor control was
observed once. Cold replay and deployed consumer parsing of the recovered result
also passed. The harness completed in 84.383758 of its original 90 seconds,
compared with 89.593058 for the preceding source's successful sample. This is an
observed comparison of two samples, not sustained headroom qualification or a
claim that all wall-time difference is caused by this optimization.

`ENERGY_WEATHER_QUALIFICATION.json` seals source/model/profile/original-byte
preservation, both issue/replay/consumer paths and this actual recovery. The main
checkout index, live source/model/UI selections, limits and the 31-entry registry
are unchanged. Production has not selected this package. Additional sustained
resource/capacity/retention work and the full thermal/common-graph/migration,
scenario/advice/learning/retirement/handoff requirements remain open.

The source-audited next thermal boundary is in
`independent-thermal-intake-design.md`. It identifies existing raw collection,
original model constructors, exact kernel reuse and the required transition to
one collector. That design is not thermal implementation or qualification.
