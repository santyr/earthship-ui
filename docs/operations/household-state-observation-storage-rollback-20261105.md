# Observation storage and publication ownership rollback

## Verified failure boundary

The previously selected native package contains 588 sources; the unselected
`a8101cf` observation package contains 616. Both actual retained packages were
verified and every source hash rechecked during a bounded private audit.

The older publication module was executed in a separate interpreter against
disposable synthetic observation state produced by the new implementation.
It successfully read that state's public shape. Its following same-snapshot
publication nevertheless dropped `component_status.observation_original`.
Its archive inventory also omitted the existing observation-original marker.
The original marker and all preceding immutable state/capsule bytes remained
unchanged, but the operational continuation no longer declared that dependency.
This is an executed negative compatibility result, not production rollback.

The probe used the literal old package module, with no checkout production
fallback. It opened no production shared store, changed no selector or unit,
and issued no device command. Its state and source evidence are retained under
`artifacts/shared-observation-storage-handoff-20261105.local`.

## Source correction

Native handoff preparation and independent readback now enforce a shared-storage
compatibility check after the target stages have been verified. It:

- Preserves the existing shared publication store instead of dropping or
  redirecting it during an ownership transition.
- Requires compatible sources when the preceding stage already carries the
  observation producer, protecting the interval before its first write.
- Also requires them if observation marker/control namespaces or a current
  observation declaration exist. Empty directories, interrupted metadata and
  broken control links remain conservative evidence of the storage contract.
- Accepts only the exact currently qualified component runtime source closure
  in the target's verified manifest. Mere module presence does not qualify an
  older or changed writer. Other compatible closures require separate evidence.

The existing stage/model/family, source, historical dispatch, writer ownership
and installation guards remain mandatory. The gate changes no archive bytes,
source clock, quota, resource request, model selection or collection authority.
Preparation refuses before creating its handoff output; verification reevaluates
the check rather than trusting the previously sealed proposal.

## Qualification and limits

**65 source/fixture checks pass**: 46 storage/handoff/preparation checks and 19
existing activation/serving/window checks. This includes 21 new storage cases.
The source suite checks intact compatible targets, modified implementation pins,
old targets, missing marker directories with current declarations, pending and
broken control metadata, store redirection/removal and final owner-guard failure.
Integration cases enforce the check during preparation and readback.

The actual retained-source audit additionally confirms the old target is refused
before changing its disposable state, while the complete candidate writer
closure is accepted. The audit scope peaked at 117,886,976 bytes with zero memory
or task limit events. Admission retained the 512-MiB minimum, 1-GiB preferred,
24-task and 90-second audit bounds, original host reserve/pool ceiling and swap
policy. Source tests and the actual-source probe are separate evidence classes.

`QUALIFICATION.private.json` binds the implementation/test source and retained
test/probe evidence hashes. Its SHA-256 is
`0b834e3d4a6fff2e58b14e6d4d7be5f466cdd7f6978af524c7ab4618b830ab95`.
`ACTUAL_SOURCE_COMPATIBILITY.private.json` retains the exact package references,
negative old-writer result, missing inventory object and resource counters.

This correction is committed source work. The earlier immutable `a8101cf` stage
is unchanged and does not contain the new controller gate. A fresh immutable
package and actual compatible rollback procedure still require qualification.
The 63-reference scoring limit, preserved history, weather runtime review,
paired descriptors/selection and natural coupled-operation gates remain open.
The accepted candidate writer closure alone is not a fully qualified rollback
release. No production installation or ownership rollback occurred.

Subsequent immutable packaging, rebasing on normal retraining and dated scoring
capacity evidence are recorded in
`household-state-observation-rebased-release-20261105.md`. The complete rollback
and operational gates remain open.
