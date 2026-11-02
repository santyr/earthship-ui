# Healthy native source handoff

The independent writer needs the actual native source packet before its original
issue time. On November 2, healthy packets were collected at 16:50:08 and
16:55:08 UTC for 16:50:15 and 16:55:15 issues, but their completed-cycle originals
were persisted after issue. The source-only pointer still referenced 15:50:15.
The coordinator retained source-only handoffs only on failure or deferral.

Retain the existing successful collection immediately when it returns, before
prediction. Use the original source bytes, producer, runtime, issue and collection
clocks. Cache the retention result so a later forecast failure or deferral cannot
repeat collection or retention. Retention failure remains local and does not
discard valid native forecast inputs. The existing opt-in, locks, storage quota,
resource limits and collection ordering remain authoritative.

- [x] Implement immediate successful-collection retention and once-only routing.
- [x] Cover callback ordering and retention/prediction failure combinations.
- [x] Verify real persistence and writer runtime verification for healthy and
  failed native publication with plain and compressed handoffs.
- [x] Complete native family, source/archive and deployment regression checks.
- [ ] Stage an immutable same-model source release and verify unchanged model,
  protected runtime, configuration, historical score stages and resource limits.
- [ ] Select through the existing guarded source-only activation workflow and
  preserve ordinary learner source continuity.
- [ ] Observe actual ordinary healthy preissue publication and qualify the
  independent writer against those genuinely retained inputs.

Synthetic orchestration checks do not prove live preissue opportunity. The
independent writer's numerical, weather, capacity, recovery, ownership, consumer
migration and full revision-4 acceptance requirements remain open.

Evidence: `artifacts/shared-independent-publisher-20261102.local/` retains
`NATIVE_PREISSUE_HANDOFF_FINAL.log` (64 coordinator checks),
`CROSS_PACKAGE_HANDOFF.log` (26 checks in a disposable cold-writer copy with the
exact changed coordinator and tests), and `NATIVE_PREISSUE_DEPLOYMENT.log` (80
source-upgrade/family/deployment/serving-handoff checks). The initial attempt to
run writer-specific tests inside the intentionally smaller native package is
retained as `NATIVE_PREISSUE_REAL_HANDOFF.log`: 75 passed, 15 missing-module
failures. Those dependencies belong to the writer, not the native archive; its
480-source bound is unchanged.
