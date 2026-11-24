# Shared-state rollout, ownership and rollback

This is a planned operating procedure. Installed names/paths and permitted changes come from S00. Do not run a first-install script against an already installed model service, restart OpenHAB to deploy a browser change, or treat a Git checkout update as production deployment.

## 1. Ownership model

OpenHAB remains the source integration and deterministic device-owner environment; BMS/inverter protections remain authoritative. Existing collectors acquire evidence once. The existing selected household coordination owns the current state/forecast publication. Learners create immutable candidate artifacts under their existing schedules. The advisory coordinator has no equipment transport. The UI and compatibility outputs are projections only.

`automatic_actuation=false` and `model_actuation_authority=none` describe the new model/advice outputs. They do not assert that all pre-existing household timers or commissioned owner rules are disabled. Those rules are inventoried and preserved, not silently stopped or delegated to the new object.

Use least-privilege access: read-only native/telemetry queries for analysis; an app-owned private ledger/index for new observational evidence; explicit owner-approved projection writes if needed. Production credentials stay in private service configuration, not browser files, model artifacts or Git.

## 2. Change stages

**Stage A: source and evidence rehearsal.** Develop on an isolated branch/worktree. Run contracts and replay against retained/synthetic fixtures. Collect new action/phase evidence only through an approved observational change. Existing outputs remain selected.

**Stage B: shadow assembly.** Produce candidate HouseholdState artifacts in a separate shadow namespace. They must not overwrite the production current pointer or become another active current writer. Compare original selected numbers, dependency lineage and resource cost. Shadow is a temporary validation role with an exit criterion.

**Stage C: read-only shared display.** After G1–G3, deploy a verified immutable package and switch selected publication ownership atomically under an attended procedure. Update UI consumers with the previous display available by reversible flag. Verify HTTP content, source/model IDs, expiry while idle, data completeness, actual BMS warning precedence, supported layouts and zero new command traffic.

**Stage D: coordinated human advice.** After approved policy and G5, expose energy/thermal/vent/shade suggestions at their actual evidence level. Retain unavailable/conditional wording. No automatic device permission changes. Human annotations enter the journal through approved mechanisms; acknowledgement does not become execution.

**Stage E: scientific refinements and horizons.** Promote each candidate separately after G4/G6. Pin selected artifacts and feature/configuration epochs. Re-evaluate shared downstream products coherently; preserve the previous selection for rollback and scoring. Changing a weather correction does not automatically authorize a new battery or shade model.

**Stage F: retire redundant writers.** Confirm all consumers use the new authority/projection; disable old production writers under an explicit registry. Preserve independent replay and historical artifacts. Remove temporary adapters only when the consumer map demonstrates they are unnecessary.

## 3. Artifact and archive controls

Retain immutable releases and an atomic pointer. Same-source numerical products are referenced/reused rather than copied into every release. Keep a rebuildable index for query efficiency; the index is not the only original record. Private artifact permissions and maximum sizes follow existing safeguards plus the new 512-KiB public bound.

Before rollout, S00 sets approved retention budgets using measured existing volume and required replay/model windows. Minimum rule: never delete an original needed by an active selected model, retained scored issue, or approved rollback release. Stop optional ingestion/publication before exhausting disk; do not erase evidence to satisfy a throughput target. Purging must be dependency-aware and audited, not blind by filename age.

No training on the API request path; no shared-state update should launch all models unnecessarily. Admission/deadline failures publish scoped unavailability rather than bypass pressure guards. Large histories and private action records are absent from the public envelope.

## 4. Withdrawal versus rollback

**Withdraw applicability** when a source expires, required observation disappears, configuration changes, or the current state materially contradicts the scenario. Retain the issued artifact for history; do not mutate its values or issue time. Current alarms and local owners continue.

**Roll back presentation** by reverting the selected UI feature/package; this must not affect physical control rules.

**Roll back a model** by selecting the previous qualified artifact through the central registry. That creates a new identified forecast issue; it does not rewrite old scores or pretend the old artifact was newly trained.

**Roll back publication ownership** by stopping/unselecting the new writer before reselecting the old one through the tested procedure. Never run both against the same current artifact. Verify configuration, observations and expiry after the change. Restored observations remain historical until re-observed from qualified sources.

Restore tests include interrupted writes, disk pressure, stale model/source, out-of-order completion, malformed root, missing domain, lost local index, and lost UI connectivity. Physical device state is never rolled back by writing a snapshot value into an Item.

## 5. Operator interpretation and closure

Document how to read current SoC versus energy outlook, absorption versus completion, normal cloudy behavior versus extra conservation, actual shade position versus preview, and qualified versus conditional effects. Explain forecast horizon and data age in the interface, not only in this runbook.

The final deployment record lists each selected immutable package/model, owner/timer, actual verification result and rollback command/path under the real installation. The planner must not prefill guessed service names or commands. No production execution occurred when this document was generated.

Keep an explicit five-column capability status: implementation, deployment, physical commissioning, predictive qualification, action-effect qualification. An energy predictor may be deployed while shade effects remain unsupported; the status must say that directly. The next task for missing evidence is a bounded collection/inspection item, never a requirement to purchase hardware or wait an arbitrary number of days before delivering the rest.
