# Observational OpenHAB projection qualification

The v2 read projection carries committed state, bundle, selected storage-product and advisory identities. It preserves original publication/advice expiry and includes initial SoC in the horizon minimum. V1 remains available for compatibility. This projection selects no model, changes no source clocks and grants no control authority.

`Household_State_Projection_JSON` is a file-owned observational String Item with autoupdate disabled and no channel link. Installation at 04:50:19 UTC initially inherited the private installer's 0600 umask; the service could not read it. The verified file was corrected to standard 0644 without changing bytes. The installed parser/provider/type/tag and absence of channel links passed read-only transport preflight at 04:50:52 UTC. Existing Items and their histories were not changed.

Transport reuses the existing bounded loopback implementation and OpenHAB identity. Four requests over ten seconds cover Item/type/owner preflight, complete channel-link preflight, fixed state PUT and exact state readback. The existing publisher's guard/deadline still applies; no extra service, timer, equipment command, arbitrary Item target or model inference is introduced. Readback uncertainty, pointer supersession and expiry are distinct from confirmed delivery. Failures after state commit do not erase that publication.

The actual selected production state was projected once at 04:56:18 UTC while holding the existing writer lock. Exact readback was confirmed in 3.148 seconds, with no source selection or numerical inference. This is a one-off observational qualification, not continuous publisher activation or migrated-consumer proof.

Immutable package `e98b5e088a3ee92b2e7c3b5e427b391bd4a9e0c7` passed 89 affected checks plus 12 malformed-policy subtests in 11.15 seconds under the unchanged 256–768 MiB, 24-task, 90-second admission. Its component numerical runtime manifest differs only in `component_household_worker.py`; the profile changes only its runtime pin. The selected fit/configuration bytes and weather runtime remain unchanged. Projection/policy/read-model source changes are retained in the package manifest and are separately tested; numerical-manifest parity does not imply they are absent.

Private originals and scripts are in `artifacts/shared-projection-rollout-20261101.local/` and `artifacts/shared-rule-resolution-20261101.local/`. The prepared installation preserves all 31 prior replay roots and adds one under the unchanged 32-root bound. No prior root is evicted. Future releases need a reviewed replay-authority lifecycle rather than an automatic limit increase.

Complete-worker qualification on a fresh natural issue, guarded source selection, first default-off cycle, enabled natural delivery and identified consumer migration remain separate acceptance steps. S19 and the full S00–S22 plan remain incomplete.

The outcome-only compact-report fix was independently selected at 04:55:20 UTC on source `8c1e5ff8cd40ed5ea6adddab60fec5cf99ec740f`; original scoring sources, timer and limits are unchanged. The next natural report is still required to prove its corrected compact identity/completion metadata. The 04:52 report remains immutable failed-identity evidence.
