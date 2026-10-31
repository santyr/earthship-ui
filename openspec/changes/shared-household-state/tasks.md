# Implementation tasks

Specification: original revision 4 package; OpenSpec replaces its historical Superpowers workflow.

- [ ] S00 Establish the local baseline and implementation boundaries
- [ ] S01 Version the shared input and entity contracts
- [ ] S02 Bind actual observations and capability context once
- [ ] S03 Retain append-only state, action and outcome evidence
- [ ] S04 Make charge state and accounting explicit
- [ ] S05 Assemble the common household read model
- [ ] S06 Centralize forecast and model selection
- [ ] S07 Share numerical products and derive summaries
- [ ] S08 Commit one selected forecast inside shared state
- [ ] S09 Migrate UI and algorithm readers to the shared object
- [ ] S10 Create common features and point-in-time datasets
- [ ] S11 Implement cross-domain experiment and promotion reports
- [ ] S12 Evaluate behavior-aware electrical demand
- [ ] S13 Evaluate shared thermal, vent and shade features
- [ ] S14 Evaluate charge-aware storage/capture candidates
- [ ] S15 Evaluate bounded whole-house scenarios
- [ ] S16 Coordinate non-conflicting household advice
- [ ] S17 Present integrated advice without conflating observations or control
- [ ] S18 Qualify multiday trajectories through the same graph
- [ ] S19 Migrate OpenHAB/rule consumers with a single read projection
- [ ] S20 Add lineage, quality, drift and resource monitoring
- [ ] S21 Retire redundant operational producers, preserve replay
- [ ] S22 Verify end-to-end, release in stages, and hand over

## Verified initial source slice (not full task acceptance)

- [x] Preserve the original dirty checkout; create an isolated signed implementation branch.
- [x] Add typed immutable state, publication, evidence recovery and charge-accounting contracts.
- [x] Add selected component publication hooks and reversible read-only shared dashboard mode, both off by default.
- [x] Add point-in-time learning infrastructure and run the limited H06 comparison; reject the worse candidate.
- [x] Verify affected backend (175), full frontend (3,477), legacy geometry (82) and shared geometry (2) checks.
- [x] Document operating limits, staged retirement and rollback without changing production.

The main S00–S22 boxes remain open because their complete acceptance criteria are not met. See `docs/operations/household-state.md` for remaining software and qualification work. Private reports distinguish source checks, deployment, model qualification and physical evidence.
