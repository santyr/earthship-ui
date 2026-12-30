# Project workflow

Use the current task and its repository documentation to plan and track work.
For shared solar forecasting, start with the
[HOME agent prompt](docs/plans/earthship-solar/HOME-Earthship-Solar-Agent-Prompt.txt)
and follow the [master goal](docs/plans/earthship-solar/Earthship-Solar-Thermal-PV-and-Shades-Master-Goal.md).
Treat earlier workflow files as historical context. Preserve outstanding repair
work and record progress alongside the relevant project documentation.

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
