# Project workflow

Use the current task and its repository documentation to plan and track work.
For shared state, forecasting and household decisions, start with the
[HOME agent prompt](docs/plans/earthship-solar/HOME-Earthship-Solar-Agent-Prompt.txt)
and follow the [master goal](docs/plans/earthship-solar/Earthship-Solar-Thermal-PV-and-Shades-Master-Goal.md).
Use the [acceptance register](docs/plans/earthship-solar/shared-state-acceptance.md)
to reconcile revision 4 with current evidence. For prior work, check the [outstanding work guide](docs/plans/outstanding-work.md)
and [engineering records](docs/operations/records/README.md). Reconcile older
checklists against later evidence before acting. Record progress in the
relevant project documentation.

Do not invoke Superpowers skills or use its workflow. Existing `.superpowers/`
files are historical evidence, not current workflow instructions. This reflects
the user's explicit instruction of 2026-10-28.

The project has dirty live checkouts and separate runtime worktrees. Preserve
unrelated changes, private configuration, retained evidence, and immutable release
artifacts. Verify which checkout and release own the affected behavior before editing.

Record implementation, test results, deployment, and live observations separately.
Do not claim completion from source tests alone. Normal functional checks and
existing resource and equipment-control limits still apply; do not introduce
security-scan or hardening work into these repairs.
