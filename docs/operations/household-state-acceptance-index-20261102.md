# Normative acceptance discovery index

`scripts/audit-shared-state-acceptance.py` checks the supplied v4 plan against its
original manifest and indexes every S00–S22 section, Q01–Q34 row and G0–G7 gate.
It extracts literal Python test/file names and locates syntactic candidate
definitions in the integration worktree's `openhab/scripts`, `scripts` and `tests`
trees without importing or running target code. Each candidate has a file byte
pin and line number. Bounds are 1,000 files, 1 MiB per file and 16 MiB aggregate
source/output; changed sources invalidate capture.

The observed corpus contains 782 Python test files / 5,922,109 bytes with zero
syntax parse issues. The plan names 107 Python checks across its task sections;
85 lack a direct name match and need semantic review against existing tests.
Different names, helpers, class structure and semantic equivalents require
explicit mapping. Names found in source also need collection, assertion-scope,
current-source test-run and live/scientific evidence review. JS/UI and external
runtime tests are outside this Python syntax discovery scope. Every acceptance
status remains unproven; no test or goal is marked passed by the index.

The final source-pinned capture is
`artifacts/shared-multiday-consumers-20261101.local/ACCEPTANCE_NAME_INDEX_20261102T0107Z.json`.
Earlier discovery captures remain distinct. Replay with a new private output:

```sh
python3 scripts/audit-shared-state-acceptance.py --output /tmp/shared-state-acceptance-index.json
```

The output is created exclusively rather than overwriting previous evidence.
Review proceeds against the original whole-plan checklist and concrete source,
assertion and runtime evidence. The index is an aid for that completion audit;
it confers no implementation, deployment, physical, scientific, lifecycle or
collection qualification.
