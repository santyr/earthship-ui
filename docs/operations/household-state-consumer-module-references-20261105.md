# Retained consumer module references

The existing non-executing Item-binding analyzer now also inventories source
module references, Java host-class references and native-loader availability
probes. This advances the open installed-helper review for S00/S19/S21. It does
not qualify a complete loaded call graph, consumer migration or retirement.

## Method

Static imports/re-exports, dynamic imports and native `require` calls retain their
literal or bounded immutable-string targets and original binding evidence.
Closed helper parameters retain every known caller; one unknown caller prevents
partial closure. Java class references remain separate from file modules.
`typeof Java` and `typeof require` are availability probes, not proof of a loaded
namespace. Shadowed loaders, escaped aliases, unsupported loader properties,
dynamic paths and opaque evaluation remain explicit unresolved records.

The analyzer neither loads a module nor runs captured code. Specifiers do not
prove installation, actual resolution, class availability or execution. Existing
source/string/AST/resolution bounds remain in force. The operation and binding
results of the earlier Item analyzer are unchanged.

## Qualification

The first test run passes the original 87 cases and fails all 12 new module
cases. Implementation passes all 99. Three further cases expose the actual Java
availability-probe classification and unsupported loader-property paths; the
corrected implementation passes 102. Final closed-helper, unknown-caller and
invocation-isolation checks bring the suite to **105 passing cases**, with no
failures or skips. All runs use the supported retained Node runtime under
256-MiB minimum/512-MiB preferred, 24-task, 90-second normal resource admission.

Reanalysis verifies the same four original capture references and 39 source
hashes, including the separately reviewed DSL source. The final inventory finds:

| Source references | Count |
| --- | ---: |
| Module references, all to `openhab` | 37 |
| Java host-class references | 66 |
| Distinct Java classes | 19 |
| Native Java availability probes | 10 |
| Unresolved recognized loader references | 0 |

The same original Item comparison, operations, unresolved diagnostics and
related constants are exactly equal to the preceding qualification:
113/164 original operation groups resolved, 51 unresolved, 63 expanded
diagnostics and zero missing resolved targets. The separate native MPPT review
is preserved rather than silently changing this denominator.

Private evidence is retained in
`artifacts/shared-consumer-module-references-20261105.local/`:
`MODULE_INVENTORY.private.json` binds each reference to its original source hash,
module and line; `RETAINED_BINDING_FINAL.json` retains the complete comparison.
Original input and method bytes are checked again at closure.
`QUALIFICATION.private.json` SHA-256 is
`79154b6e27ff33427a8e43f3f1d6a01a81658c492f9b82125290bbb874015512`.

## Remaining boundaries

No additional file-helper import appears in the recognized references of these
captured sources. This does not prove absence of arbitrary runtime bridges or
indirect host behavior. Java/OSGi service access, the actual bundled `openhab`
namespace, dynamic Item targets, loaded callback/owner paths, other service/API
consumers and dated live source continuity still need their own qualification.
The usual local `node_modules/openhab` paths are absent; their absence does not
prove the bundled scripting API unavailable. No installed owner, service, Item,
policy, forecast selection, immutable release or equipment state changed.
