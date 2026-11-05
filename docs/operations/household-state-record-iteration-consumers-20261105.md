# Consumer bindings through record iteration

The existing non-executing Item analyzer now follows bounded iteration over
closed records of strings. Reanalysis resolves three further original operation
groups in the installed shade recommendation policy source. The retained
inventory is now **120/164 resolved, 44 unresolved**, with no previously resolved
group lost. Full consumer inventory, migration and retirement remain open.

## Method boundary

Recognize direct, unshadowed `Object.values(record)` and `Object.entries(record)`
over a const scalar record. Only const loop names, or a two-name const entry
pattern, qualify. Every row must resolve to bounded strings; a mixed, unknown,
cyclic or excessive alternative refuses the complete loop proof. Values cannot
masquerade as Item receivers: a typed receiver still needs a qualified
`getItem` path.

Entry keys and values retain a common row context. Combining them cannot invent
cross-row targets, while independent nested loops keep their own contexts.
Closed helper callers preserve their original invocation contexts and limits.
The existing source/string/AST/depth/resolution/64-alternative bounds remain.

Native enumeration creates a copy rather than exposing the original record.
The original record must still have complete reference closure. Mutation,
escape, dynamic evaluation, unsupported loop patterns and optional/indirect
enumerators refuse. Source references that shadow, replace or escape relevant
native namespaces, or use recognized prototype/reflective/iterator paths,
invalidate enumeration proofs. Unsafe enumeration also invalidates subsequent
direct-property proofs of an exposed record. Eligibility is isolated between
analyzed sources.

This is source analysis under the recognized JavaScript forms. It does not load
the host's `Object`, iterator, Item API or callback namespace, and does not prove
those runtime objects or arbitrary indirect call graphs. That qualification
remains separate.

## Tests and original-source comparison

Before implementation, six of ten new iteration cases fail; the existing 105
cases remain passing. Implementation and added prototype, scope, isolation,
alternative-bound and typed-receiver checks produce **140 passing cases**:
105 existing general cases, 16 iteration cases and 19 native quantity cases.
There are no final failures or skips.

All 39 retained sources and the four original capture references are rechecked.
Every previously resolved original group and target remains present. Module,
Java host-class, loader-probe and unresolved-module results are unchanged.
Only `/etc/openhab/automation/js/shade-recommendation-policy.js` changes its
analysis result. Its newly resolved original groups are:

| Source line | Operation | Qualified target set |
| ---: | --- | --- |
| 36 | lookup | Four recommendation-automation policy Items |
| 41 | postUpdate | The same four policy Items |
| 54 | lookup | The same four policy Items |

The four targets are `Shade_Bathroom_RecommendationAutomation`,
`Shade_Bedroom_RecommendationAutomation`,
`Shade_Kitchen_RecommendationAutomation` and
`Shade_LivingRoom_RecommendationAutomation`. They are Switch declarations.
These are potential conditional source edges; no policy write was executed.
The separate arrow-helper lookup remains unresolved. Expanded unresolved
diagnostics are 55, separate from the 44 original unresolved groups.

## Current source observation

A bounded read retains the installed file with identity and byte checks around
two fixed local GETs for reduced Item name/type metadata. The file matches its
retained SHA-256:
`4b275b6ba63e72d52f2a405b20fafdbfc664acecbf42e8bbccdc538a17205d6c`.
Both snapshots contain 467 Item declarations and agree exactly; all four targets
are Switch Items. Independent analysis of those current inputs exactly
reproduces the retained operations, unresolved diagnostics and module references.

An initial closing metadata check used the restricted observer namespace, which
presented the file owner as unmapped UID 65534. The original host capture records
UID 112. Rechecking in the same host view passes the complete original signature;
no metadata field or source guard was ignored. This diagnostic is retained.

The recorded capture/analysis scopes peak at 59,617,280 bytes with zero memory or
task limit events, under the existing 256-MiB minimum/512-MiB preferred, 24-task,
90-second admitted profile. No resource limit changes were needed. Main and
original dirty checkout status/index fingerprints remain unchanged.

Evidence is `artifacts/shared-record-iteration-bindings-20261105.local/`.
`QUALIFICATION.private.json` binds method/test bytes, retained/current inputs,
reports, metadata diagnosis, resource observations and preservation checks. Its
SHA-256 is
`a83982e7f24a1bc6a8bc4b5ef0a738a7c1731668bc52f31d1d537334939d3ebe`.

## Remaining acceptance

Current file identity does not establish a loaded callback or enabled policy.
This work executed no target code and requested no rule run, command, Item
update, policy enablement, service change or physical action. Remaining dynamic bindings, service/API/artifact
roots, loaded runtime, migration and producer retirement retain their own gates.
This scoped result does not complete S00/S19/S21 or the full revision-4 plan.
