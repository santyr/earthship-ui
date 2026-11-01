# Indexed calibrated score and pending-outcome custody

`household/state_archive_scores.py` binds an explicit original calibrated-outcome
index snapshot to its sampled forecast files, original native parents, complete
compressed scores and derived samples. It uses the existing bounded private-file,
literal custody and outcome validators. It does not acquire telemetry, execute
forecast inference, change scores, select models, change services or delete files.

Each batch selects at most sixteen known origins (the actual qualification used
eight). Index identity, original issue, calibration/procedure, component cohort,
score/forecast/parent identities and complete score/sample equality are checked.
The score validator rederives outcome arithmetic from retained measurement packets;
it does not rerun the forecast. Native parents are transitive dependencies of the
legacy forecast as well as the named consumer root. Pending origins preserve
their available earlier score and remain distinct from completed scoring.
Opened-file pins and signatures, graph fanout/object/byte limits, bounded gzip
expansion and detached output remain enforced. Unknown lifecycle is protected.

The final actual qualification completed at 2026-11-01 16:36:11 UTC. Twelve
bounded children resolved every origin in the exact retained index:

- 94 sampled origins; 24 pending origins; 93 existing complete score/sample pairs.
- 588 physical files / 248,614,128 bytes and 94 consumer grouping nodes.
- Maximum child time 1.421 seconds; total controller time 31.482 seconds.
- Unchanged child profile: 256–768 MiB, 24 tasks, 90 seconds.

Index SHA256 is
`d18273baa84e48d9e449123776e08babf8d8bb5b7c8699675545ff1d322d55ae`.
Final source SHA256 is
`2c3196e0d8434398bbf0252a936521717048de51efe2f2fd948be236ddaae127`.
The merged custody bytes SHA256 is
`eafe5370d50fbeab657fd4fdc4627e2bb71c8c43fc0aa7882108561df3c12e94`.
Evidence is under `artifacts/shared-retention-catalog-20261101.local/score-roots/`:
`LATEST.json`, immutable batch inputs/proofs/source/index, merged `CUSTODY.json`
and `VERIFICATION.json`. Earlier source-specific scans remain separately retained.
All 77 score/runtime/lineage/catalog/retention checks passed in 40.45 seconds.
An initial fixture used non-private intermediate directories; only disposable
fixture setup was corrected. Another test run overlapped source editing and
correctly refused a runtime-manifest mismatch; final checks used stable bytes.

## Actual measured one-hour continuity

`MATURE_ISSUE_20261101T163627Z.json` binds the genuine 15:00:15 UTC forecast to
its component-bearing shared publication under writer `9b22ba2`, all 48 declared
writer-runtime source pins, and its retained one-hour score assessed at
16:16:16.241093 UTC. The shared object is named by its state ID, while literal
file-byte SHA256 is separately recorded. Earlier native-only publication phases
are retained separately and are not asserted to contain the later component.

The 16:00:15 target has measured SoC 82%, calibrated prediction 82.2917196%
(error +0.2917196 percentage points), and hold-SoC error zero. Load coverage is
0.99993917; measured covered energy is 0.24659328 kWh and the learned-load error
is +0.02960425 kWh. This is one original operational point, not evidence of model
skill, action effects or longer-horizon qualification. Six-, twelve- and
twenty-four-hour targets were still immature in this original score.

Two initial continuity-helper assumptions (file names based on full-byte hash,
and all publication phases already containing the component) refused before an
accepted proof. Both helper versions are preserved. A later launch deferred at
the unchanged resource admission gate; the accepted launch followed terminal
completion of both prior bounded jobs. No forecast, score or service was restarted.

## Remaining acceptance

This is complete for the retained index snapshot, not for the current mutable
index or all historical/domain scores. A separate metadata inventory observed
873 retained calibrated score/sample pairs; older revisions outside the index
remain unqualified roots. The resolver exposes native/environment and score
runtime claims as an explicit frontier (111 claims in this union). Those sources,
other score domains, selected-fit provenance, experiments, explanations,
rollback and feature-store consumers still need full closure and approved
lifecycle binding. Global consumer inventory, original numerical replay,
collection/recovery and retirement remain unqualified. Production state,
original clocks, private configuration, model selection and equipment authority
were unchanged. The full S00–S22 plan remains open.
