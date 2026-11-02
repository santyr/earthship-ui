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
- [ ] Measure actual guard cost and qualify cold source, a new genuine issue and real process recovery under unchanged limits.
- [ ] Integrate existing independent thermal preparation and complete every remaining original revision-4 gate.

Source checks passed 12 preparation cases and 19 restart/opportunity cases.
The metadata-only comparison on the actual retained 19:25 capsule performed 400
fresh signature checks in each branch: 200 previous checks averaged 2.038 ms,
and 200 immutable-binding checks averaged 0.0122 ms. This excludes unchanged
source/runtime/ownership verification from both branches; it is not a total
publication or recovery speed claim. Evidence is retained in
`artifacts/shared-qualified-input-bindings-20261102T1950.local/`.
