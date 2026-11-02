# Intake recovery and pre-arm admission

This follow-up implements recovery for the retained physical-input intake. It
does not qualify the entire shared-state plan or change equipment authority.
Private evidence is under
`artifacts/shared-intake-recovery-20261102.local`.

## Explicit recovery contract

The older native scorer cannot safely replace the current scorer while newer
forecast receipts remain immature. Recovery must preserve that scoring backlog.
The new explicit intake transition disables intake in a cycle-v1 configuration
while retaining the archive-compatible operational source and the exact fitted
model. The earlier writer/reader can be restored only after qualification against
that selected configuration. Forward recovery selects the compatible reader and
writer before reenabling cycle-v3 intake.

`activation-input.json` remains closed. Its only new optional key is
`intake_transition`, with value `enable` or `disable`. A toggle must change the
enabled state, preserve all non-intake cycle inputs, use the same distinct owner
directory, and preserve the exact model artifact, numerical runtime, protected
and native source manifests, original fit references, model verification receipt
and forecast-configuration bytes. Ordinary source upgrades retain their existing
different-source requirement; only an explicit valid toggle permits unchanged
operational source. No implicit intake removal or no-op transition is admitted.

The private handoff is version 4 for this explicit mode. Its transition is bound
through readback and reassembly, with the same five owned files, previous-family
pin, complete scoring history, timer-enable identity, resource limits, and
rollback behavior. Default version-3 upgrades remain unchanged. Rejected direction,
missing/extra fields, resealed mode/version changes, changed inputs, removed
history, late failures and concurrent edits are covered by the tests.

Source `14947704a0f776ab20254f752afbf2bf6287b5a5` passed 72 transition/model/
source checks and 62 handoff/installation checks. The initial UTC-loader refusal
was caused by group-writable files in the new isolated worktree; its original
result is retained and only that worktree's modes were corrected. Two failing
tests plus one existing refusal reproduced the missing explicit transition API.

Actual intake-disabled family staging preserved all 479 sources under the
unchanged 480 bound, the current fitted model/configuration/receipt/interpreter
and 43 historical scoring stages. The earlier list-versus-tuple dispatch-API
refusal and its incomplete draft were retained. This stage was not selected.

## Actual pre-arm failure and reconciliation

The activation attempt `a5283303799745e2b960e4f93ea35d14` failed before arming.
The installed external owner could not admit its existing read-only verification
leaf because shared RAM headroom was unavailable. It had not yet saved a status
record. No native files or timers changed; the current c0c58ae selection remained.
The absence of a terminal receipt nevertheless blocked later reservations.

An explicit read-only audit verified the exact original lifecycle source hash,
terminal failed owner and completed recovery hook, dead mutation owner, unchanged
request/source closure, exact current family/commands/resources, five original
file hashes and timestamps predating the attempt, and unchanged active timer
transition identities. Nineteen tests checked the real proposal and rejected
changed or incomplete proofs. The exclusive terminal receipt
`earthship-native-prearm-reconciliation/v1` records `phase=restored` and
`verified_no_mutations=true`; it does not pretend that dispatch never occurred.
The original request, journal and source closure remain unchanged. A first audit
using installation-only inactive postconditions was refused and retained; the
final auditor observes definitions without stopping ordinary services.

The legacy attempt is now durably closed. The already scheduled 00:50 MST native
learning invocation `328cde18c845426da0dc6138fbccf2da` started normally; it was still
active at the last observation. It was not manually started or restarted.

## Durable pre-arm protocol

Source `f496ce3aede368032c42479c95e109e554d7f2fe` saves a complete `preparing`
baseline before the admitted verification leaf. Before arming, it rechecks source,
manager, request, dependencies, original files and timer identities. Recovery from
`preparing` can close the attempt without starting or stopping any timer only if
that exact baseline remains unchanged. Unknown or changed state requires
reconciliation. The original mutation-phase recovery and budgets remain intact.

The original code failed the new admission-failure regression with no durable
receipt. All 61 reservation/manager checks pass with the fix, including private
process cancellation/death and changed timer, target, source, definition, lock or
manager refusals. These fixtures are not live resource-fault qualification.

The paired owner/learner source-path update is prepared, preserving actual
commands, schedules and resource settings. It is not installed while the current
normal learning invocation is active: its lifecycle source hash must remain
matched to the installed owner. After that invocation finishes, install the
qualified paired source, rebase recovery staging on the latest selected model,
and complete ordinary prior/forward writer/reader operation plus original
preservation. Partial-source operation, recurring-family inheritance, full
retention/lease acceptance and all remaining shared-state requirements stay open.
