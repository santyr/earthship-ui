# Same-bundle baseline thermal comparison

Baseline comparison and original custody are selected and naturally observed;
effective policy files and fitted models are unchanged. Full S15/S16 acceptance
and real qualified action schedules remain open. See
`household-state-advice-rollout-20261101.md` for selection/readback evidence.

`household/state_scenarios.py` reads the selected baseline's hallway air-temperature
product, original bundle/input/product identities and existing human thermal
preferences. It does not acquire observations, invoke thermal/PV/storage kernels,
select another forecast or issue equipment requests. Hourly future points provide
comfort crossings and extrema; the text identifies the hallway and includes the
local timezone abbreviation to distinguish repeated DST hours. It never describes
latent mass as measured temperature or asserts a physical shade/ventilation benefit.

The adapter requires the actual hallway/model-state/degF/point semantics, complete
remaining native-grid coverage, available original clocks and the same input
snapshot. Unsupported scope, changed product bytes, future/expired source,
missing preferences and incomplete head/tail coverage cannot produce a supported
comparison. A supported result has an explicit empty action schedule and false
action-effect/automatic-actuation flags. An approved shared comfort policy takes
precedence over provisional limits and caps expiry. An inactive/expired shared
comfort policy cannot silently restore the old provisional band. This adapter
still requires the existing thermal opt-in/timezone context; shared-policy-only
scenarios remain separate integration work.

The common coordinator now consumes this baseline when no qualified alternative
is selected. It retains separate energy approval: the thermal opt-in neither
creates a reserve policy nor schedules an OpenHAB task. A real forecast cutoff
risk remains visible without invented green status. Fresh measured critical SoC
precedes the thermal text. Original forecast/product/policy expiry is never renewed.
Reasons expose the retained baseline and unqualified action effects; the primary
Home line remains suggestion text only.

## Verification and actual retained inputs

The new module first failed collection while unimplemented; after implementation,
a test reproduced the missing coordinator connection. Initial synthetic metadata
had the older home/thermal-model labels; the fixture was explicitly resealed under
the actual hallway/model-state binding, rather than broadening production matching.
An initial expectation also incorrectly treated the fixture's 9% trough as
unavailable: the test was corrected to retain real cutoff risk, with an independent
80% case proving no reserve/no-green behavior. No production guard was weakened.

At 2026-11-01T02:52:36 UTC, read-only evaluation of actual issue 02:50:15 and the
existing 70–76°F preferences produced the original hourly hallway range
68.430873–77.426970°F. The message identified cooling below 70°F around Sunday
1:50 AM MST followed by heating above 76°F around 12:50 PM MST. All numerical
forecast bytes and original expiry (03:05:15 UTC) remained unchanged. Energy
approval remained false and outlook unavailable rather than green. The original
state/preference bytes, derived policy identity, comparison and private shadow
are retained under `artifacts/shared-baseline-advice-20261101.local/`.

`ORIGINALS_REPLAY_VERIFIED.json` verifies original preference bytes and policy
identity plus exact comparison/shadow reconstruction without database/provider
access or inference. `BROWSER_READER.json` records strict browser acceptance.
The private `baseline-shadow/browser.json` run passed all six pages at 1340×800
and 1280×720 with exact Home suggestion text, visible effect limitations, matching
bundle/weather IDs, weather icons, thermal charts and no overflow, runtime errors,
retired forecast reads or equipment mutations. The 1280-pixel details screenshot
was inspected. The preview used the selected UI's precompiled assets and exact
shadow bytes under the original 256–1024 MiB / 96-task / 300-second cap.

Private evidence is not operational publication. The shadow's original snapshot
and numerical provenance stay original; executing source hashes are recorded
separately in `RETAINED_REPLAY.json`. Continuous original policy/comparison custody
inside the bounded operational archive, real coupled nonbaseline adapters,
commissioning/override/safety/effect evidence and guarded source selection/natural
readback must be completed before claiming live coordinated scenario advice.

## Offline coupled comparisons

The separate evaluator in `openhab/scripts/household/scenarios.py` takes
one shared snapshot and up to eight prescribed schedules including the
unchanged baseline. Keep charge context, flow inputs and storage inputs in
the common selected data. An alternative cannot replace them, introduce
an advice input or suppress the baseline. All actions for one alternative
use a single ordered schedule. The forecast graph reuses unaffected
numerical inputs and evaluates the combination directly.

For example, a fan change requires both a demand model and a thermal
model downstream of that schedule. Even if the schedule passes the
initial checks, an absent, failed, null or explicitly unavailable required
product on either side withholds the alternative. A valid numerical zero
is still a result. `joint_effect_unqualified` indicates a missing or
unqualified coupling before evaluation. `joint_effect_unavailable`
indicates a required result could not support the comparison. Neither is
zero savings. Preserve the baseline and never combine independent savings
to replace the missing result.

Before generating an explanation, the evaluator checks the joint result
on both the baseline and the alternative using the advice coordinator's
numerical validation. A finite numeric value can be zero or negative.
An empty object, boolean, string or missing nested value leaves the effect
unavailable. A successful outer status alone cannot establish the effect.
The baseline's physical products remain available when comparison fails.

These checks operate on declared model dependencies. Model adapters
remain responsible for validating physical inputs, missing observations
and the meaning of their returned values. The evaluator cannot establish
that a declared action effect is real. Its synthetic winter, summer,
unfinished absorption and already-off cases test routing only. It is not
selected for live advice, provides no equipment permissions and does not
add shades to the fitted thermal model. Run the focused checks from the
repository root with the project Python environment.

    python3 -B -m pytest -q openhab/scripts/test_household_state_scenarios.py
