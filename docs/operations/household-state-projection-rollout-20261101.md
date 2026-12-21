# Observational OpenHAB projection qualification

The v2 read projection carries committed state, bundle, selected storage-product and advisory identities. It preserves original publication/advice expiry and includes initial SoC in the horizon minimum. V1 remains available for compatibility. This projection selects no model, changes no source clocks and grants no control authority.

`Household_State_Projection_JSON` is a file-owned observational String Item with autoupdate disabled and no channel link. Installation at 04:50:19 UTC initially inherited the private installer's 0600 umask; the service could not read it. The verified file was corrected to standard 0644 without changing bytes. The installed parser/provider/type/tag and absence of channel links passed read-only transport preflight at 04:50:52 UTC. Existing Items and their histories were not changed.

Transport reuses the existing bounded loopback implementation and OpenHAB identity. Four requests over ten seconds cover Item/type/owner preflight, complete channel-link preflight, fixed state PUT and exact state readback. The existing publisher's guard/deadline still applies; no extra service, timer, equipment command, arbitrary Item target or model inference is introduced. Readback uncertainty, pointer supersession and expiry are distinct from confirmed delivery. Failures after state commit do not erase that publication.

The actual selected production state was projected once at 04:56:18 UTC while holding the existing writer lock. Exact readback was confirmed in 3.148 seconds, with no source selection or numerical inference. This is a one-off observational qualification, not continuous publisher activation or migrated-consumer proof.

Immutable package `e98b5e088a3ee92b2e7c3b5e427b391bd4a9e0c7` passed 89 affected checks plus 12 malformed-policy subtests in 11.15 seconds under the unchanged 256–768 MiB, 24-task, 90-second admission. Its component numerical runtime manifest differs only in `component_household_worker.py`; the profile changes only its runtime pin. The selected fit/configuration bytes and weather runtime remain unchanged. Projection/policy/read-model source changes are retained in the package manifest and are separately tested; numerical-manifest parity does not imply they are absent.

Private originals and scripts are in `artifacts/shared-projection-rollout-20261101.local/` and `artifacts/shared-rule-resolution-20261101.local/`. The prepared installation preserves all 31 prior replay roots and adds one under the unchanged 32-root bound. No prior root is evicted. Future releases need a reviewed replay-authority lifecycle rather than an automatic limit increase.

Complete-worker qualification, guarded source selection and natural projection-off/on cycles are verified below. Identified consumer migration remains a separate acceptance step. S19 and the full S00–S22 plan remain incomplete.

The outcome-only compact-report fix was independently selected at 04:55:20 UTC on source `8c1e5ff8cd40ed5ea6adddab60fec5cf99ec740f`; original scoring sources, timer and limits are unchanged. The next natural report is still required to prove its corrected compact identity/completion metadata. The 04:52 report remains immutable failed-identity evidence.

The private complete worker finished on the 05:00:15 original issue in 40.581 seconds. All nine numerical products exactly matched the contemporaneous operational state. Original advice replay/confirmation and weather custody/confirmations passed. At 05:01:55 UTC the existing path owner selected this immutable package through idle-process and writer-lock guards, with baseline advice preserved and projection delivery **off**. All 31 previous replay roots remain; the configured count is now 32. The service was not manually started or restarted. The next natural selected-source publication and original-version dispatch are required before enabling continuous projection delivery.

The natural projection-off issue at 05:05:15 UTC passed original advice/policy replay, confirmation, all nine products, configured source dispatch and served API readback; the service exited successfully at 05:06:11 UTC. Only the projection flag was enabled at 05:06:26 UTC under idle-owner/path/lock guards.

The enabled natural issue at 05:10:15 UTC exited successfully at 05:11:15 UTC. Independent verification at 05:11:16 UTC confirmed exact actual OpenHAB Item projection replay, same committed state/bundle/advice identities and served API agreement. Original advice confirmation and expiry were preserved; no equipment authority was added. `NATURAL_OBSERVATIONAL.json`, `PROJECTION_ACTIVATION.json` and `NATURAL_PROJECTION.json` retain the evidence privately. Required mutable reports were refreshed from actual effective unit observations, with originals backed up and completion still false. Complete rule/consumer migration, retirement and remaining full-plan requirements remain open.

## Consumer validation and MainUI expiry gate

`household/state_projection_reader.py` validates the bounded v2 Item envelope, identities, same-bundle advice and original clocks at consumer use time. It returns current availability separately from the unchanged as-issued body, so expiry does not rewrite a report or turn unavailable storage into zero. Advice can expire while storage remains independently available. Identity verification establishes content consistency; authentication remains with the existing fixed OpenHAB owner/transport and grants no actuator authority.

Sixteen reader/projection checks pass, including independently resealed mixed-bundle and renewed-advice rejection. A three-request read-only check at 05:36:51 UTC passed against the actual published Item, preserving original 05:50:15 UTC expiry. This qualifies the reader on live input; no operational consumer was rewired by that check.

MainUI migration must separately prove automatic expiry when the projection Item stops updating. The official expression documentation supports JSON parsing and dayjs and describes reevaluation when referenced Item state changes: https://www.openhab.org/docs/ui/widget-expressions-variables . A date comparison alone does not establish that reevaluation occurs at expiry. No independent qualified UI clock was identified in the bounded inventory of 467 Item names/types. Do not publish a held numeric forecast as indefinitely current or substitute an unrelated measurement timestamp for its original expiry. The read-only browser preview and stalled-input expiry gate remain open.

## Storage validity in the compatibility Item

The Item has a bundle expiry and a separate advice expiry. It cannot
represent an earlier deadline for the battery minimum. A reader can
retain the same Item in silence until the bundle expires. Only include
the minimum if the bank product remains valid for that entire period.
The forecast keeps its original status and deadline. Independently
applicable advice keeps its own expiry.

Use the advisory selector's unique nominal battery bank, percent and
point semantics. A complete trajectory requires a valid initial value,
finite percentages from zero through 100 and contiguous coverage from
the original issue through the declared horizon. Withhold storage on
unknown explicit applicability or a missing, incompatible, delayed or
short-lived product. Keep the v2 minimum inclusive of the initial
sample. An absent minimum never supplies a zero or an alarm clearance.

The source change was verified offline on HOME against a 2,187-byte
openHAB readback and 18 confirmed publications spanning ten bundles.
All matched the installed projection at the sampled original clocks and
at expiry. Earlier expiry and invalid scope are synthetic test cases.
The installed writer includes state_views.py in its release manifest.
Use a qualified paired release and fresh selection checks to activate
or withdraw the change. Never patch the installed file or reset an Item.
