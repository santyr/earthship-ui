# Empty sensor-policy consumer evidence

The installed `earthship-sensor-supervision.js` still matches retained SHA-256
`a834cc0c16767f3e5d16e6b3bc3baf7e6ed8d723928f710ea203d9e7900a6c0e`.
Its policy is the literal `const policies = {};`, rather than a configuration
import. The physical-device policy loop consequently has no iterations under
the source analyzer's standard intrinsic contract. This is an intentionally
empty LoRaWAN sensor placeholder described in the October 16 activation record;
it does not establish supervision of the RTL-SDR weather station or commission
any physical sensor.

## Implementation and tests

The nonexecuting analyzer now emits `inactiveOperations` separately from both
resolved Item operations and unresolved targets. Each record preserves the
operation and original line, with the empty record's lexical name, declaration
line, loop line and enumeration method. It creates no target identity and
explicitly leaves `intrinsicRuntimeQualified` false.

Only synchronous `for of` bodies with the existing supported const identifier
or two-identifier entry pattern qualify. The directly enumerated record must
be a closed, empty literal declared before the enumeration. Mutation, escape,
export, dynamic evaluation, shadowed/replaced/escaped intrinsic namespaces,
unsupported patterns and early references refuse this proof. Header operations
are retained. The proof does not cross a deferred function or class boundary;
an independently callable body cannot disappear because of an outer loop.
Module and host references remain a conservative source inventory.

Eight new cases fail before the implementation. The combined affected suite
then passes **160 cases**, with no failures, cancellations or skips. Tests cover
both accepted loop shapes, retained literal targets outside the loop, closure
boundaries, lexical shadowing and the refusal paths above.

## Retained inventory and current observation

All four original capture references and 39 retained sources are rechecked.
The same 164 original dynamic operation groups are now reported as **121
resolved, 9 source-inactive and 34 unresolved**. Source-inactive groups are not
counted as resolved targets. The expanded source diagnostics separately contain
12 inactive operation records and 41 unresolved operations. Previously resolved
groups and targets, module references, Java host references and loader probes
are preserved. Only the sensor-supervision source's substantive result changes.

Two bounded local GETs return matching reduced metadata for 467 Items. The two
remaining literal targets, `Earthship_Sensor_View_JSON` and
`Earthship_Sensor_Service`, are declared String Items. Independent analysis of
the installed source and current metadata exactly reproduces the retained
result. Source bytes and full filesystem identity are checked again from the
same host metadata view at final qualification.

The recorded capture and analysis scopes peak at **62,705,664 bytes**, with zero
memory or task limit events. The existing admitted 256-MiB minimum/512-MiB
preferred, 24-task, 90-second profile suffices; no limit was raised. Main and
original implementation checkout status and index fingerprints remain unchanged.

Evidence is retained under
`artifacts/shared-empty-policy-bindings-20261105.local/`.
`QUALIFICATION.private.json` binds source/test bytes, reports, original/current
inputs and preservation checks; its SHA-256 is
`666b29684abcebb5e59db63498ea32a8be12d6b91e816b6ff7b29166aee4ec4c`.

## Deployment and remaining work

No source under analysis was executed. No service, Item, policy, runtime
selection, resource limit or equipment command was changed. Standard intrinsic
behavior and callback eligibility in the loaded host remain unqualified. The
empty LoRaWAN policy provides no evidence that weather outage handling works.
Remaining dynamic consumers, full service/API/artifact roots, migration and
retirement still need independent evidence; S00/S19/S21 and the full plan stay
open. The existing remaining-consumer task stays unchecked.
