# Observation scheduling through source-only activation

The existing source-upgrade caller now carries explicit observation scheduling
through the existing reservation, quiesce, v5 handoff and installer. This closes
a source integration gap: the earlier caller accepted only native selection and
optional intake transition, and supplied neither observation schedule to handoff.
Source qualification passes 408 distinct cases. No release or service changed.

## Explicit scope and original custody

`activation-input.json` retains its existing `selection` and `previous` fields.
Optional `observation_schedules` has exactly `previous` and `selected`, each an
original `{path, sha256}` manifest reference or null. First enablement has null
previous; removal has null selected. Two nulls are not a transition. Ordinary
activation retains its original context and empty quiesce/handoff kwargs.

The explicit scope must match `manage_observations` in the attached external
reservation and its exact previous schedule reference. Small byte-bound checks
verify each original manifest/unit pin, the corresponding native family hash
and its native deployment selection. These checks do not replace full validation:
the existing admitted leaf and v5 handoff/installer still verify/reconstruct
complete families, schedules, ownership, inactive actors and installed state.

The caller supplies the selected schedule to quiesce and both original schedules
to handoff. Once quiesced, its selected reservation reference must equal the
original declared target. Manifest, family, unit and activation-input changes
refuse before installation. The complete original activation-input bytes are
rechecked before quiescence, within the existing geometry guard and after
handoff preparation. Original source, geometry, history, paired writer revision
and original selected-model checks remain mandatory.

## Schedule-only presence reversal

Explicit enablement or removal can preserve identical source manifests. This
uses the existing exact artifact, model runtime, protected/native source maps,
native originals, original verification receipt and forecast-configuration byte
checks. It creates no fit, model approval or renewed freshness.

Preserving a schedule alone still requires an actual changed source package;
two absent schedules, open references or a no-op cannot disguise an upgrade.
The existing explicit intake-transition path retains its independent checks.
This permits a coherently prepared same-model scheduling reversal without
weakening numerical or installation authority. It is not an approved rollback
release or evidence of real trigger operation.

## Qualification

New cases initially reproduce 19 failures with three passing refusal/ordinary
cases. The first caller implementation passes 66 affected source/history checks.
The identical-source toggle cases initially fail all nine. A subsequent run has
74 passes and one fixture failure: the receipt mutation wrote its existing hash;
the corrected fixture changes the hash and verifies refusal. All preliminary
logs remain retained.

The final focused suite passes 132 cases, including actual activation-caller and
quiesce control flow with numerical/manager/install boundaries explicitly
doubled. It checks first enablement, preservation, removal, ordinary kwargs,
reservation mismatch, changed input before/after pause, changed schedule units
after handoff preparation, model/configuration/receipt refusal and the no-op
gate. Existing lifecycle groups pass another 296 executions. Twenty schedule
cases overlap, so the complete final result is **408 distinct passing cases**
across seven groups, without skips.

All checks use the supported retained Python 3.12 environment and normal
256-MiB minimum/512-MiB preferred, 24-task, 90-second group admission. These
results are source/fixture evidence, not actual systemd rollout or numerical
execution. No resource, reservation expiry, safe-window or equipment limit
changes. Main and original worktree status/index hashes remain unchanged.

Private evidence is in
`artifacts/shared-source-observation-activation-20261105.local/`.
`QUALIFICATION.private.json` binds final source/XML and preserved-checkout hashes;
its SHA-256 is
`891bbecd3a81002bcd8595e3c844ba34445f9463db127f31d1c3db541bb4e202`.

## Remaining release work

The earlier calibrated immutable package retains its original source-upgrade
caller. Fresh packaging, coherent descriptor review, compatible paired reversal,
actual owner/effective readback and natural coupled cadence remain required.
No trigger, service, selector, Item or equipment command was changed.

The initial consumer-runtime investigation reused the earlier installed-module
audit rather than duplicating it. A read-only current hash check confirms cache
bundle 301 exactly matches its retained 5.2.3 scripting archive. Loaded in-memory
objects and the remaining consumer/host call graph are still unqualified; this
does not close S00/S19/S21 or any broader revision-4 milestone.
