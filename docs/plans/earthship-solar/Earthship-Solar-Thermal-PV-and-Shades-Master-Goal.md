# One WeatherNext solar forecast for PV, passive heating and shade control

**Master goal for HOME • 30 December 2026 • v1.1**  
Project [santyr/earthship-ui](https://github.com/santyr/earthship-ui) · Reference revision [83738905](https://github.com/santyr/earthship-ui/tree/8373890546f04902435f5783e97bee98441d4a3d) · Local calendar `America/Denver`

## Mission

**One WeatherNext issue → one site solar resource → two receiving surfaces.** Calculate available sunlight once upstream. Share the result across electrical and thermal forecasting, shade planning and the UI. Answer three electrical questions alongside the thermal outlook. How much electricity could the array produce? How much can we use or store? When will the battery recover? Evaluate a cloudy spell consistently across both systems. Improve the production forecast even if the thermal and shade work needs longer observation.

Help the household decide **how much sunlight to admit now to stay comfortable through the next night and the next stretch of cloudy weather**. Estimate solar energy arriving at the glass, heat entering the house, heat retained and later released, and the likely hallway temperature under alternative choices. Show how much we know, where uncertainty matters, and when to reconsider.

Build the first working system entirely with existing HOME data. Design the forecast, window registry and scenario engine now so that installing automated shades will add observed state and a controllable input to the same system. Eventually the agent should be able to manage shade groups proactively, learn from the outcomes and respect each household override. That later release requires physical commissioning, evidence and explicit owner authorization.

### What to deliver now

1. One versioned site sunlight model per household forecast, traceable to WeatherNext. Supply five-minute integration and surface projections where supported.
2. A physical PV forecast with separate estimates for available DC generation, controller delivery, load, storage, curtailment, overnight minimum battery SoC and recovery time. Evaluate this against current production and simple references.
3. A tested comparison with the currently selected hallway forecast. Learn nighttime cooling, daytime heat storage and later release. Carry the simplest useful model forward.
4. A read-only thermal outlook, including tomorrow morning’s low, overheating risk, expected solar collection and a conditional estimate of how long the house can stay comfortable. Show what remains unavailable.
5. A 26-window simulator and planner that compares holding position with alternative shade schedules in all four zones. Implement and test the future decision path with simulated feedback now. Record shadow decisions where suitable without dispatching them.
6. A replayable evidence record, performance report, operating guide, commissioning checklist and rollback procedure. Leave the current forecast and control owners working throughout.

**First useful result.** Reproduce one confirmed winter household forecast from original inputs, including PV, demand, battery and thermal products. Print an hourly table of horizontal radiation, sunlight on the glass, unshaded heat gain, sunlight on panels, potential DC, modeled capture, measured controller input/output where present, battery SoC, hallway forecast and observed hallway temperature. Include totals, gaps and source flags. Repeat on a contrasting day. Do this before investing in a larger learner or dashboard.

## 1. Working agreement on HOME

- Read `AGENTS.md` and use the stages in §9 as the implementation checklist. Keep one progress record with the work. Preserve unresolved repairs and link existing evidence where it applies. Do not invoke Superpowers.
- Verify the current branch, worktrees, running services, source revisions, selected thermal profile, writer, scorer, browser reader, weather inputs and active configuration before editing. The reference config names `.worktrees/production-weather-reuse-20261029` and an older numerical parent. Resolve differences against HOME and document which path actually serves the house.
- Use the current [Solar_PV electrical system reference](https://github.com/santyr/Solar_PV/blob/main/docs/operations/pv-forecasting.md) for electrical assumptions and measurement boundaries. Read its `AGENTS.md`, `docs/architecture/current-system.md`, `docs/architecture/cross-repo-contracts.md` and `docs/operations/pv-forecasting.md`. Verify live topology and active data ownership. Keep forecast development in `earthship-ui`. Respect the sibling repository’s workflow and permission boundaries for any cross-project work. Preserve BMS, inverter, charge controller, generator, loads, protection, feeder and scheduling configuration.
- Preserve unrelated edits, sensor identities and history, source clocks, accepted models, immutable releases, paired archives and rollback references. Keep private mappings, raw data and location details on HOME. Use synthetic fixtures or sanitized summaries in the public repository.
- Use the existing fitting opt-in, scheduler and admission checks for CPU, memory, swap pressure, disk, workers and deadlines. Start with one bounded offline comparison, reuse retained inputs and cache deterministic geometry by identity. Defer expensive work under pressure without delaying the live producer. Record elapsed time, peak memory and storage change. Avoid changing budgets, purging archives or creating a competing weather collector.
- Implement, test, replay and prepare the non-actuating release. Apply only within existing deployment authority and release procedures. Keep the current numerical selection during comparison. Never let this goal issue hardware commands, create a live movement queue, change an automation preference, or assume permission to commission devices. Existing manual controls and OpenHAB scheduling retain their owners.
- Track code, tests, installation, publication, actual observations and qualification separately. Continue independent work when a later stage needs hardware, a season of observations or authority. Report exactly which stage is waiting.

## 2. Establish one inventory and one source of truth

Record the following as a versioned physical configuration with units, source, confirmation date, uncertainty, effective time and content identity. Reconcile the existing private advice geometry. Preserve the strict v1 reader and earlier replay. Derive total area from individual records so that later measurements can replace assumptions without changing old forecasts.

| Input | Initial value | Meaning |
|---|---|---|
| Front glazing | 26 conventional clear double-pane units | Owner report. Assume equal apertures until individually verified. |
| Exposed size | 32 in wide × 88 in along the slope | Treat as clear area for now. Flag any later discovery that the dimensions include frames. |
| Area | 1.81677056 m² each, 47.23603456 m² total | One aperture per insulated unit. No second pane multiplier or tilt correction to area. |
| Orientation | 165° clockwise from true north, 64.5° above horizontal | Use the glazing plane separately from the PV plane. No front overhang reported. |
| Solar heat gain coefficient | 0.760 at normal incidence, 0.659 hemispherical | Engineering priors for clear double glazing, not measured product ratings. Keep the angle curve, uncertainty and source version. |
| Ground reflectance | 0.20 starting assumption | Compare snow-free and high-reflectance sensitivities. Treat snow cover as unknown unless an existing source supports it. |
| Location and time | Existing site-bound geometry and Denver calendar | Preserve UTC instants, original issue and receipt clocks. Use the exact configured site. |
| Terrain | Existing PVGIS skyline, 48 samples at 7.5° spacing | Map estimate. Local obstructions and diffuse sky visibility remain uncertain. |

**Shade registry.** Reuse the current catalog and stable IDs. Keep window identity, zone, physical location, exposed area, indoor/exterior placement, covering type, travel direction, limits, feedback capability, commissioning epoch and optional device binding separate. Support multiple windows per motor or group through explicit coverage mappings. Never count an aperture twice. Allow unknowns and revision history.

| Zone | Planned slots | Count | Approximate area | Existing permission item |
|---|---|---:|---:|---|
| Kitchen | 1–8 | 8 | 14.53 m² | `Shade_Kitchen_RecommendationAutomation` |
| Living Room | 9–17 | 9 | 16.35 m² | `Shade_LivingRoom_RecommendationAutomation` |
| Bathroom | 18–21 | 4 | 7.27 m² | `Shade_Bathroom_RecommendationAutomation` |
| Bedroom | 22–26 | 5 | 9.08 m² | `Shade_Bedroom_RecommendationAutomation` |

Slot assignments describe the plan. Confirm real channel order, position polarity, travel, grouping and one-to-one correspondence at installation. Use percent **open**, with 0 closed and 100 open, inside the model. Translate each provider convention only at a verified boundary.

### Inventory current measurements

Produce a coverage table for each input with units, source Item, actual sampling, persistence semantics, valid intervals, sensor or receiver epochs, freshness, gaps, availability clock and admissible use. Inspect existing data before assuming that a named Item is functioning.

| Existing source | Use | Constraint |
|---|---|---|
| Hallway air and north-wall readings | Initialize, fit and score air and mass response separately | A wall sensor is a local proxy. Hallway accuracy cannot establish bedroom comfort or floor temperature. |
| Outdoor temperature, wind and available humidity | Heat exchange, forecast uncertainty and ventilation context | Verify alignment and source quality. Unobserved ventilation stays unknown. |
| Original forecast solar fields and geometry | Predict energy from the weather available at each issue | Preserve direct/total support flags, source run, timing and transitions between forecast products. |
| `AmbientWeatherWS2902A_SolarRadiation` | Local timing and relative light checks | Lux-derived proxy. Verify conversion, cap and epoch. Do not infer absolute radiometer accuracy or apply conversion twice. |
| PV input, charge phase, battery state and load | Independent timing check and possible internal heat covariates | Separate potential, accepted generation and curtailed periods. Household consumption can include outside loads. Never equate PV watts with glazing input. |
| Existing journals, shade reports, opening, fan or occupancy records | Explain transitions and identify uncertain episodes | Verify actual evidence role. A switch, request, light change or receipt alone cannot establish airflow, occupancy, glass exposure or movement. |

No purchase, added sensor, new data subscription, manual daily logging or physical experiment is a prerequisite. When inputs are absent, return reduced confidence, a bounded scenario or an explicit unavailable reason appropriate to the affected output.
## 3. Build one shared WeatherNext solar resource

**One producer owns weather selection, source normalization, geometry, irradiance reconstruction, skyline masking, common solar uncertainty and any qualified site correction.** Make this a named component of the current household issue. The PV, glazing, shade and UI code consume it by reference. One shared library called separately by each consumer is still duplicate computation. The runtime must reuse one result.

| Layer | Owned calculation | Output |
|---|---|---|
| Existing household weather selection | Freeze the original WeatherNext near-term and extended runs, availability, intervals, site and clock | One traceable weather selection per issue |
| Site sunlight | Reconstruct GHI, DNI and DHI, apply common terrain once, estimate uncertainties and available direct-sun windows | One immutable time series with common scenario IDs |
| Shared surface projection | Apply the same transposition routine to each distinct orientation and local obstruction profile | Incident beam, sky and ground components for glass and panels |
| PV response | Module temperature, conversion, PV-specific losses, controller, household demand and storage | Potential and delivered electricity, curtailment and battery outlook |
| Glazing response | SHGC, individual shade optics, redistribution and building heat exchange | Conditional heat, temperature, reserve and shade outlook |
| Decision and UI | Compare results under the same issue and scenario | Advice with uncertainty, provenance, eligibility and next review |

### Producer and consumer contract

- Trace the installed WeatherNext intake through the original weather selection and PV component path. Extract or expose the already validated atmosphere calculation upstream of both branches. Extend the current compute owner, with existing source admission and receipt rules. Do not start a second WeatherNext download, station pipeline, forecast timer, database or UI-side model.
- Freeze a versioned `solar_resource_id` under the common forecast. Bind issue and availability times, provider runs by interval, source hashes and grid, site, geometry, skyline, weather selection, units, support and fallback rules, correction fit, scenario set and algorithm version. Reuse the existing identity and archive mechanisms. Keep the issue reference separate from any content cache key so identical input blocks can be shared safely.
- For each interval retain UTC start/end, elapsed seconds, original horizontal total and direct energy if supplied, sun elevation/azimuth, horizon angle, visibility, raw and site-adjusted irradiance components, terrain loss, quality, method and uncertainty. Reference air temperature, wind and other same-issue weather by the common selection. Store coverage and resolution, including coarser source periods. A fine integration grid does not imply fine weather observations.
- Produce the union of supported intervals once. Each branch consumes an exact time slice, even when the thermal horizon is shorter. Split at UTC hour and provider seams. Bind the near-term and extended WeatherNext profiles as selected at issue time. Require a complete, unique source for each instant. Prevent duplication, gaps disguised as zeroes and later revisions entering an earlier forecast.
- Use one bounded computation per unique input, interval set and scenario. Coalesce concurrent requests. Reuse the same retained result during retries and prepare it once for all shade schedules. Compute each distinct receiving plane once per scenario. For 26 identical apertures reuse the glass plane. Local obstructions may require separate surface factors. Keep position and motor changes downstream.
- Propagate the same plausible clear, cloudier and intermediate trajectories through both branches. Use retained ensemble members if actually available, otherwise use documented joint sensitivities or past-only coherent forecast residuals. Keep shared weather errors correlated in time and between consumers. Label sensitivities separately from calibrated probability intervals. Local glass and PV parameter uncertainties can vary independently.
- Store a single versioned resource or content-addressed reference with the confirmed state. Preserve original input snapshots, component lineage, literal replay and existing fallback contracts. Changed solar input invalidates dependent forecasts. A blind position change never invalidates the solar resource or PV potential. Changing panel efficiency never changes heat gain.
- When the common resource is stale, mismatched or absent, return explicit degraded status. A valid legacy forecast may continue under its own identity. A failed thermal response must not take down PV, or vice versa. Never merge outputs from different issues into joint advice. No silent branch-local sunlight reconstruction.

**Acceptance test.** Instrument a cold household cycle, parallel consumers, retries and a full shade search. Assert one site reconstruction per distinct source segment and solar scenario, identical resource IDs and shared interval values, zero extra provider calls, and zero repeated reconstruction per surface, consumer or schedule. Verify exact replay from originals without network access. Break a reference and prove the affected comparison refuses it. Measure peak memory, archive bytes and elapsed time against the incumbent. Keep historical implementations available to replay old releases.

### Reconstruct the common sunlight

Start at the original native weather and solar records upstream of PV conversion. Follow the active near-term and extended readers. Share their weather, time grid and geometry. Keep panel tilt, module temperature, electrical efficiencies, battery constraints and PV-specific learned gains out of the glass calculation. Preserve numerical equivalence of existing PV outputs if extracting common math.

1. Verify the interval convention, field units and reference plane. For an ending-hour energy in J/m², divide by the interval seconds for mean W/m². Preserve the integral across hour boundaries, changing forecast sources and partial hours. Do not turn an hourly average into twelve independent observations. Document the five-minute allocation, including sunrise and sunset.
2. Reuse `weather_learning/solar_components.py` and its `reconstruct_hour` wherever compatible. The present SSRD/FDIR path treats FDIR as horizontal beam energy and spreads diffuse energy across daylight seconds. Prefer qualified direct and total components from the same grid and run. Check whether direct is horizontal or normal before deriving diffuse horizontal irradiance (DHI) and direct normal irradiance (DNI). For horizontal beam energy use the integrated solar projection over the valid interval, with low-sun and physical bounds. Avoid dividing by a near-zero instantaneous sine. Verify horizontal closure before terrain correction.
3. If only qualified global horizontal irradiance (GHI) exists, use the repository’s supported total-only reconstruction or a documented bounded decomposition. Mark the fallback. Compare a simple isotropic sky with an anisotropic model such as Hay–Davies offline. Adopt added complexity only if it helps. Do not apply a second cloud percentage correction to all-sky radiation.
4. Use `household_solar_horizon.py` to validate the original site, availability and profile and interpolate through north. When the sun is below the relevant skyline, remove direct beam and its contribution to local ground illumination. Retain plausible diffuse sky light. Record whether each source already incorporates terrain, especially a station-calibrated forecast. Do not mask the same effect twice.
5. If terrain is unavailable, supply a labeled unobstructed sensitivity only where valid. Compare repeatable morning and evening residuals by azimuth using clear periods, station light and uncurtailed PV timing. Separate features common to both sensors from local shading. Require later independent dates before adding an obstruction correction. Preserve the original terrain profile.
6. At five-minute resolution, split by actual interval boundaries and integrate over elapsed seconds. Distinguish astronomical night, a blocked direct beam, missing data and actual zero radiation. Retain partial coverage explicitly. Keep source timestamps through both Denver daylight-saving transitions.

### Glazing energy calculation

For each aperture, let β be surface tilt, e solar elevation and Δaz the difference between solar and window azimuths. Evaluate the existing incidence function for the direct beam. In the simple isotropic reference calculation use consistent angle units.

```text
mu            = max(0, sin(e) cos(β) + cos(e) sin(β) cos(Δaz))
beam_W_m2     = visible_DNI × mu
sky_W_m2      = DHI × (1 + cos(β)) / 2
ground_W_m2   = local_GHI × albedo × (1 − cos(β)) / 2
incident_W    = area_m2 × (beam_W_m2 + sky_W_m2 + ground_W_m2)
open_gain_W   = area_m2 × [beam_W_m2 × SHGC(acos(mu))
                           + (sky_W_m2 + ground_W_m2) × SHGC_diffuse]
interval_kWh  = sum_over_apertures(gain_W) × elapsed_seconds / 3,600,000
```

Set solar gain to zero at astronomical night. Interpolate the direct SHGC from the referenced clear double-pane curve, bounded at grazing incidence. Document any treatment of circumsolar diffuse light. SHGC already includes heat released inward from absorbed sunlight. Avoid a second transmission or absorption multiplier. Model conductive losses separately over the full day and night.

Produce four distinct values for **incident sunlight**, **unshaded solar gain**, **gain conditional on a specified shade state**, and **net change in stored heat**. With unknown shade positions, show open potential and clearly identified scenarios. Never silently call potential the actual gain. If thermal capacity is unidentifiable, leave absolute storage unavailable.

### Reference checks

- Uniform 1,000 W/m² normal beam on all open glass for five minutes, no diffuse or reflection, gives 35.8994 kW and 2.9916 kWh thermal. A diffuse-only 100 W/m² already on the glass gives 3.1129 kW. Test additivity across all 26 units and the four groups.
- Independent clear-sky check for 21 December 2026 in Denver time. Using the repository site coordinates, assumed 1,950 m elevation, pvlib 0.16.2, one-minute apparent positions, Ineichen with Linke turbidity 2.309, Hay–Davies sky, albedo 0.20 and the referenced glass curve gives **about 245 kWh** with an open horizon and **241 kWh** with the repository skyline. For the second calculation keep the same diffuse sky and mask only direct beam and its ground contribution. Peak is roughly 39.5 kW near 11:19 MST. Reproduce this optional diagnostic separately from native production geometry.
- These are model scenarios. Do not train to them, require a different weather model to match them, or interpret them as the actual December 21 outcome. Test winter and summer solstices, equinoxes, overcast diffuse light, low sun, rear illumination, terrain boundaries, a missing interval, source switching and snow sensitivity.

## 4. Improve PV generation, capture and battery forecasts

**Treat this as an equal deliverable.** The repository already reconstructs components, models a tilted array and applies conditional gains. First reproduce that chain, including its selected and fallback modes, using the shared resource. Then test improvements against the actual serving path. Do not replace validated calculations with an untested parallel system.

### Physical baseline

| Property | Starting point to verify on HOME |
|---|---|
| Array | 12 Qcells × 350 W = 4.2 kW DC from the original quote. Exact module ID and string layout unverified. |
| Orientation | Approximately 165° azimuth, **57.4° above horizontal**. The recorded 32.6° used a 90° horizontal reference. |
| Power path | Schneider MPPT 60-150, DC bus, XW Pro 6848, household AC loads and Discover bank via LYNK II integration |
| Storage | Four Discover AES 48-48-5120 modules, nominal 400 Ah / 20.48 kWh. Use the actual hardware epoch and available capacity evidence. Exclude retired AGM assumptions. |
| Model assumptions | Current isotropic sky, Faiman temperature proxy, PVWatts-style DC estimate and empirically selected PV gain. Verify selected releases, topology, units and assumptions. |

1. **Array potential.** Project the shared components onto the panel plane. Preserve unadjusted, selected and fallback estimates. Reproduce the provisional equations below, with G in W/m² on the panel and wind in m/s. Keep the current 1 m/s missing-wind assumption flagged wherever used.

   ```text
   Tproxy_C = Tout_C + G / (25 + 6.84 × wind)
   Pdc_kW   = max(0, 4.2 × G/1000 × [1 − 0.004 × (Tproxy_C − 25)] × 0.86)
   ```

   The temperature coefficient and loss multiplier are provisional. Apply the selected learned PV gain only where the original support rules allow it. Keep it downstream of common sunlight. At a prescribed 25°C module proxy and 1,000 W/m², rated production before the loss multiplier is 4.2 kW and the raw estimate after it is 3.612 kW. The nameplate rating is a reference, not an unconditional clipping threshold.

2. **Physical challengers.** Compare the common sky model variants, then panel-only incidence losses, wind/temperature response, repeatable array shading and bounded seasonal loss or snow assumptions. Test one change at a time. Avoid applying a new loss already in the lumped factor or fitted gain. Use only mature, qualified, unconstrained labels to fit potential. Keep a separate test for whether a correction really applies to the entire site. A station lux residual or a controller shortfall alone cannot calibrate both surfaces.

3. **Accepted energy.** Distinguish available array DC, accepted MPPT input, controller output to the DC bus, battery-terminal flows, net change in nominal storage, AC delivered and estimated unused potential. Begin with the current frozen load profile and nominal storage replay. Test a versioned alternative with controller conversion and power limits, voltage-dependent current limits, battery acceptance, taper near full, inverter efficiency, standing DC overhead and measured external charging when supported. Treat hardware limits as read-only operating constraints. Do not invent limit curves from model names or chemistry. Keep poorly supported losses aggregated or scenario-based.

4. **Energy balance.** For each interval reconcile controller output plus other DC sources and battery discharge with inverter DC demand, battery charging, DC auxiliaries and an explicit residual. Convert AC through the inverter once. Express all terms at named meter boundaries. Track charge and discharge efficiencies consistently when updating storage. Prevent simultaneous modeled charge and discharge in a single net step. Keep source switching, generator input, meter gaps, clipping, curtailment and unavailable loads distinct. Never use battery deficit to increase predicted sunlight. Do not report an unknown residual as waste.

5. **Forecast usefulness.** Report remaining daylight potential and capture, anticipated time of first useful generation, peak power and time, overnight SoC minimum and time, next-day recovery, consecutive deficit days, and whether the agreed planning reserve is crossed. Verify the existing policy before using 10% as a planning endpoint. Keep it separate from device cutoffs. Report “not reached within coverage” for unreached recharge thresholds. Confirm the current 24/72-hour storage paths and calculate intermediate 48-hour results only with matching coverage. Separate local-day totals from rolling horizons. Preserve existing load schedules.

6. **Meter-aware evaluation.** Evaluate array potential against verified uncurtailed MPPT input on matched boundaries only. Check phase, headroom, clipping, other constraints and coverage. Bulk alone does not prove unconstrained operation. A full battery alone does not prove zero generation. Evaluate accepted energy across all qualified phases against the corresponding input or output meter after conversion. Score demand, battery energy and gauge SoC separately. Report coverage for excluded and uncertain intervals. In retrospective diagnostics substitute measured weather, then measured load, then starting state individually to locate error without leaking outcomes into real-time forecasts.

**Paired winter check.** The same one-minute, terrain-adjusted sunlight example as §3 projects about 6.84 kWh/m² onto the panel plane. With a hypothetical constant 2 m/s wind and air at −5°C or +5°C, the equations above give about 25.4 or 24.4 kWh DC potential respectively before any fitted gain, curtailment or storage. These are reproducible sensitivity examples with no claim about observed production.

**Required contrast.** Replay identical weather with a nearly full bank and a depleted bank. Potential and passive gain stay identical. Capture, spill and recovery may change. Increasing a verified AC load can increase capture even at high SoC. Test a charge-limited midday, a cloudy recovery day, missing wind, unknown charger state, a generator interval, a fully served load and a modeled energy shortfall. Do not train the sunlight model on the resulting demand differences.

## 5. Learn thermal storage and heat loss

Begin with a **two-state thermal resistance and capacitance model** for hallway air and effective accessible mass. Keep a separate observation equation for the north-wall proxy. Use °C or K internally, capacities in kWh/K, conductances in kW/K, power in kW and elapsed hours. Convert to household °F at presentation. A suitable initial balance is

```text
Ca dTa/dt = f × Qsolar + Qinternal + Ham (Tm − Ta) + Hao (To − Ta)
Cm dTm/dt = (1 − f) × Qsolar + Ham (Ta − Tm) + Hmb (Tb − Tm)
```

Here Ta, Tm and To are air, mass and outdoor temperatures. Tb is a documented boundary approximation. Start with the supported outdoor coupling or a constrained slow ground boundary. Fit only identifiable terms. Keep capacities positive, conductances nonnegative and solar allocation f between zero and one. Exchange between nodes must cancel in the summed energy balance. Use a stable time integrator and verify closure before observation updates. Account for assimilation corrections separately.

1. Fit night cooling against indoor–outdoor and mass–air differences first. Test wind dependence with held-out nights. Treat air leakage, glass conduction and openings as aggregate loss where observations cannot separate them.
2. Learn daytime gain allocation and lag using sunny, variable and cloudy intervals. Compare predicted afternoon peaks, evening release, pre-dawn lows and multi-day cool-down. Check for direct sun on sensors. Test internal heat terms only for plausible loads available at issue time.
3. Compare initialization from direct wall readings with the reconstructed mass state used when serving. Use the same causal state estimator and weather timing in training and forecasting for the new model. Measure the contribution of each change separately. Reinitialize from later observations only when a new forecast is issued.
4. Try additional slow states for floor, massive walls and deep earth, or a greenhouse air node, one at a time. Admit each only with stable fits and held-out gains. An inferred temperature remains latent. Do not assign a separately learned temperature to each room from one hallway outcome.
5. Last, compare a bounded residual correction trained on earlier out-of-sample errors. Examine persistent bias by season, solar angle and forecast lead. Keep physics-only output alongside it. Fall back on drift or missing support.

**Identifiability matters.** Similar temperature curves can arise from different assumed glass gain, losses and heat capacities. Test sensitivity to irradiance scale, SHGC, shade assumptions, initial mass, internal gains and exchange rates. Report parameter ranges and correlations. Constrain one scale from documented physical priors when necessary. If equivalent fits imply markedly different storage, report the temperature outlook and time constants first.

### Thermal reserve and autonomy

Use the current household comfort policy. The documented 70–76°F band is a reference to verify, not a new setting. Forecast first time below the lower bound, time above the upper bound, expected °F-hours of discomfort and next morning’s low. Distinguish the weather forecast from a stress case with no additional solar heat. If no crossing occurs, report “at least through [time]” for the supported horizon.

Build experimental thermal reserve from **accessible** heat over a stated horizon. Compare a constrained discharge simulation to the rough capacity-weighted estimate `Σ Ci (Ti − Tmin)`. Exclude deep energy unavailable on that timescale. For a percentage, define the empty and full reference states and use the same assumptions for both. Show excess heat and deficits separately. Keep absolute kWh and thermal SoC experimental or unavailable until stable under sensitivity tests and independently supported. Never combine thermal and electrical kWh in a battery total.

## 6. Prepare predictive shade automation now

Implement the planner as a pure, replayable calculation. It consumes frozen forecasts, a policy snapshot and observed or explicitly hypothetical shade states. It returns an expiring proposal plus alternatives. It has no transport to a motor. Preserve the same interface through commissioning so the model can later inform an authorized execution owner.

### Physical representation and evidence

- Track command request, acknowledgement, reported position, independent observed position, estimated state and preview separately. Record requested and measured percent open, movement, source, event and availability times, device and mapping epochs, freshness, actor if known and confidence. Missing feedback means unknown.
- Prepare for the planned **Dooya DD7066 P-Box** using the existing catalog, observation/history readers and policy owner. Verify actual hardware and capabilities when installed. Schema-v2 received-report continuity alone proves neither position at a specific time nor an intervention. Keep the observation path operational independently of automation preferences.
- Model uncovered and covered glass separately. For a verified top-down roller, map travel to exposed area using a documented geometry curve. Distinguish interior and exterior shades, beam and diffuse transmission, reflection, inward release of absorbed heat, and nighttime insulation. An interior shade can still transfer absorbed sunlight inside. Closing it never automatically means zero gain. Avoid learning an independent free coefficient for every motor from a single thermometer.
- With existing data, calculate open potential and illustrative low/central/high attenuation scenarios. Label hypothetical positions and parameters. Use sensitivity ranges for unsupported partial coverage. Keep the current weather-only hallway projection independent of actions. Its fitted coefficients may already absorb historical shade behavior. Never multiply that prediction by a position percentage.
- Keep existing production comparisons requiring fresh, independent, stopped, uniform endpoint observations across all 26 shades. Preserve their refusal of mixed or partial effects. Build the experimental per-window model under a different identifier. Promote only the zones, positions, seasons and effects actually supported by later data.

### Planner behavior

At each new eligible forecast or material change, compare **hold**, open, close, delayed movement, staged groups and supported partial settings. Start with the existing review windows. Evaluate a bounded set of zone-level schedules, then refine useful subsets. Avoid exhaustive search over 26 motors. Use the same initial thermal state and weather scenarios for every alternative. Reuse predictions for identical light exposure.

Apply hard constraints first. Respect privacy, manual operation, effective policy, current health, permitted positions, settling time, owner-approved dwell and travel limits. Then minimize overheat and cold degree-hours, excessive overnight cooling, uncertainty, needless motion and reversals through the forecast horizon. Include a terminal reserve term so a short forecast cannot spend tomorrow morning’s heat without consequence. Retain current advice thresholds as the reference. Require material benefit over hold across plausible conditions. When evidence is weak or the best action changes with small input changes, hold or request review.

Return the proposed first action, windows and zone, time, predicted effect versus hold, confidence, discomfort avoided, overnight consequence, rationale, inhibitions, expiry and next review. Future actions are a plan to reconsider. Do not replay them from a queue. Keep ventilation comparisons conditional on existing outdoor, wind, rain, smoke, security and manual checks. Include electrical effects only for separately supported equipment or load changes.

**Demonstrate in simulation** a clear cold morning before a cloudy night, a sunny day with warm mass and overheat risk, a fast cloud change, a summer afternoon, night heat retention, a partially unavailable group and a person moving a shade. In each case explain why admitting, rejecting or postponing heat wins or remains uncertain. Use the same solar resource across all schedules. Holding unknown positions means an uncertain reference, never fabricated state.

### Policy and transition to future operation

1. **Now, simulation and shadow only.** Test all zones using synthetic positions, offline schedules and existing policy fixtures. Record what the planner would have proposed, including hold and refusal. Expose any illustrative scenario as manual-only. Do not generate a real command from a preview, page load, restart, preference save or replay.
2. **Later, attended commissioning.** After separate authorization, verify exact module, firmware, motor mapping, travel limits, polarity, manual remote behavior, feedback independence, latency, stale detection, failure recovery and any supported stop capability. Observe each zone before enabling experiments. Start a new evidence epoch on mapping or hardware change.
3. **Observe and learn.** Collect verified pre/post positions, exposure duration, forecast and actual conditions, initial air/mass, outcome lags, concurrent actions and disturbances. Use matched episodes and whole-episode holdouts. Separate daytime attenuation from nighttime insulation. Repeated operator choices on hot days can confound apparent benefit. An unchosen alternative has no measured outcome. Design any future controlled trials for separate owner approval.
4. **Qualify advice.** Compare shadow decisions with manual outcomes and hold baselines. Validate coverage, both error directions, missed comfort limits and movement frequency. Show uncertainty when benefits cannot be distinguished. Lack of action evidence cannot block the solar, PV or weather-only forecasts.
5. **Future opt-in pilot.** Only after commissioning, qualification and explicit owner release, propose a reversible one-zone pilot before wider rollout. Use the sole commissioned owner and existing serialized inhibition checks. The forecasting service must never write directly to MQTT, the bridge or OpenHAB motors. This goal stops at readiness and the documented handoff.

**Non-negotiable owner rules.** Preserve each saved zone preference and its separate effective status. New preferences default OFF. Unknown or unreconciled authority cannot admit movement. Bathroom and Bedroom require authoritative `OverrideSwitch` OFF. ON or unknown pauses them at any hour, including when included in a group. Kitchen and Living Room remain governed by their own gates. Never create a replacement night timer.

For future admission, bind the exact issue, recommendation, membership, position evidence, policy generation and owner session. Recheck immediately before any dispatch. Expand groups, remove inhibited members and recompute effects for the remaining subset, retaining actual excluded positions or abstaining when unknown. Invalidate stale plans across ON → OFF → ON, reboot, manual movement, disconnect or changed feedback. No automatic reversal of a manual choice, blind retry or assumed STOP capability. Test these conditions with mocks and confirm zero hardware calls.

## 7. Prove which changes help

Freeze the evaluation policy before opening holdouts. Record the selected incumbent, metrics, minimum practical effect, tolerated regressions, required coverage by regime, resource limits, minimum independent episodes and decision rule in the progress record. Use household comfort and planning consequences to justify thresholds. Compare both the prediction error and the cost of a wrong decision. If support is inadequate, retain the incumbent and publish the reason. Keep separate qualification decisions for the common sunlight model, each physical response, temperature forecasts, storage, advice and control.

### Compare like with like

| Test | Required comparison |
|---|---|
| Original replay | Reproduce the original authenticated issue with its original runtime, input receipts and geometry before substituting any values. Preserve classifiers and fallbacks. |
| Shared sunlight | Compare native component reconstruction, total-only baseline and any proposed correction. Check pre-mask energy closure, terrain differences, sunrise timing, uncertainty and the effect on **both** receivers. |
| PV and electrical | Compare selected production, raw component estimate, total-only baseline, suitable persistence and each new physical variant. Evaluate the same meter boundary and time span. Repeat capture with the same demand assumption before changing load or storage. |
| Thermal | Compare persistence, stored recent-cycle prediction, selected horizontal model, separately refitted incidence proxy, physical gain with the same response structure, two-state thermal balance, added mass states and residual correction. |
| Shade planning | Compare hold and feasible alternatives under identical forecasts. Separate model-implied benefits from observed consequences. Preserve comparison coverage, action and control status independently. |

Use chronological rolling origins with a training cutoff before each holdout. Fit corrections and scalers inside each fold. Respect current minimum training coverage, sensor and mapping epochs. Use whole days and weather episodes for uncertainty estimates. Separate consecutive cloudy spells from independent events. Report sample counts, excluded reasons and coverage against **all** mature targets as well as paired cases. Report worst signed errors and episode-level intervals on skill differences. Keep clear, variable, overcast, recovery, cold, high-SoC, terrain-edge, snow-uncertain and seasonal results visible. Winter success alone cannot establish summer skill.

Separate three evidence tracks. **Retrospective diagnostics** may substitute later observed inputs one at a time. **Historical issue-time replay** uses only the weather and sensor knowledge available at that issue, with later model designs explicitly labeled. **Prospective shadow** freezes a new prediction before its outcome and scores it later. An owner measurement recorded today can support a reconstructed scenario for last week but cannot be presented as an original forecast. Never use the newest weather run, repaired future readings or later decisions to enhance an earlier as-issued score.

Revisit 20, 22 and 23 December 2026 where original evidence survives. Explain whether the 22 December high overestimate and 23 December early peak arose from cloud timing, exposure, storage, initialization or unresolved disturbances. Retain uncertainty. Respect the 21 December receiver transition and 24 December incomplete high. Keep the original December peak experiment distinct from the synthetic clear solstice check.

### Scorecard

- **Sunlight.** Interval energy residuals, fraction of native vs fallback reconstruction, terrain timing errors, light-proxy agreement and daylight variation. Treat station and qualified PV signals as diagnostics with different exposure. Agreement with an uncalibrated proxy cannot prove absolute irradiance.
- **Thermal.** Score hallway air and wall separately at 1, 3, 6, 12, 24, 48 and 72 hours where supported. Include MAE, RMSE, signed bias, daily high/low error, peak timing, overnight cooling, next-morning low, missed comfort crossings and degree-hours. Use matched time grids and bounded results for incomplete peaks.
- **Electrical.** Score power in W, interval and daily energy in kWh, SoC error in percentage points, trough and recovery timing, reserve misses, multi-day deficits, phase-specific errors and unexplained bus energy. Show both over- and underprediction. A false forecast of sufficient energy deserves separate attention.
- **Decisions.** Report available versus withheld proposals, reason, expected change versus hold, comfort and reserve risks, motion count, reversals, manual interruptions and privacy violations. Any forbidden automatic admission in tests blocks release. Evaluate actual effects only with appropriate evidence.
- **Uncertainty.** Report coverage and width of prediction intervals by lead when learned from prior outcomes. Until calibrated, show scenario ranges. Record missing conditions explicitly. Prefer simpler models when performance is indistinguishable.

Preserve the native hallway contract of up to 24 hours and native scoring leads 1/6/12/24. Add separate scoring support for 3 hours and a versioned extended thermal rollout for 48/72 hours only with the same issue’s verified weather and geometry. Never pad weather, stitch in later issues, or reset a long rollout from measured future states. Allow PV to use its supported longer horizon independently.

## 8. Bring it into Earthship UI

Add a compact shared solar outlook to the existing Earthship and Energy views. Keep the wall console readable at 1340×800 and 1280×720. Put detailed time series, parameter provenance, coverage gaps and diagnostic comparisons behind a detail view. Use the existing Svelte, ECharts and same-origin presentation path. The browser renders issued results and does not recompute the physics.

| View | Questions it answers |
|---|---|
| Shared sunlight | When will direct sunshine reach and leave the site? Which weather run, terrain estimate, cloud scenario and confidence apply? |
| Earthship | How much potential heat remains today? What is the conditional gain, peak hallway temperature, evening release, morning low and time to discomfort? |
| Energy | What could the array produce? What can the controller deliver? How much is projected to go unused? What is the overnight low, next recharge opportunity and reserve risk? |
| Shades | What happens if we hold, close a group now or wait? Show the chosen windows, forecast change, review time, privacy exclusions, manual-only status and observed versus hypothetical positions. |
| Diagnostics | Where did yesterday’s forecast miss? Break down shared weather error, plane-specific effects, building response, load, storage constraints and unresolved error without assigning unsupported causes. |

Expose a compatible versioned extension or companion projection. Include the parent issue, resource and scenario IDs, source and validity times, model and configuration identities, actual coverage, units, dependencies, quality reasons, uncertainty and `automatic_actuation=false`. Show “unavailable” instead of numerical zero when a value is unknown. Distinguish measured, estimated, projected, simulated and stale. Align curves on the same issue and time axis, with thermal and electrical units clearly labeled. Keep existing preference controls on Controls and preview on Shades. Do not add a competing scheduler.

## 9. Execution order and proof of completion

Use these stages to track the shared forecast and both response models. Run independent comparisons as resources permit. Continue the remaining work even if one candidate loses.

| Stage | Deliverable | Observable exit condition |
|---|---|---|
| 0 • Baseline | Runtime and sensor inventory, data-flow map, comparison policy and replay command | One original issue reproduces, or the exact missing evidence is reported and a valid alternative is used. |
| 1 • Shared sunlight | Common resource, interval conservation tests, surface projection and original compatibility adapters | One reconstruction serves both surfaces. Existing PV outputs replay unchanged under equivalent assumptions. |
| 2 • Dual forecast | Hourly winter comparison, five-minute energy accounting, raw and selected PV, physical unshaded heat | A sunny and a cloudy or constrained case are explainable from the same issue inputs. Gaps and estimates are visible. |
| 3 • Response | PV acceptance and battery challenger, thermal balance and state estimator | Paired scorecards separate weather, conversion, storage, demand and thermal response errors. Unsupported quantities stay conditional. |
| 4 • Decision | Shade registry, conditional simulator, bounded planner and mock policy tests | All four zones, holds, invalidations, unknowns and group exclusions pass. No live command path. |
| 5 • Delivery | Integrated views, bounded shadow run, release and rollback instructions | Tests and browser checks pass, failure isolation works and installed status is reported honestly. |
| 6 • Qualification | Prospective comparison, operating notes, commissioning handoff | Each product has a supported release decision or documented evidence gap with the next eligible evaluation. Physical automation remains a separate future release. |

At each checkpoint update the progress record with revision, tested commands, resource use, evidence location, coverage, result, open questions and next work. Summarize for the household in plain language. Provide a runnable read-only replay command and a sample sanitized report, including comparisons that did not improve accuracy.

Run focused numerical, replay, provenance, integration and model-selection tests in the project’s supported environment. Include malformed and stale data, mismatched releases, clock and epoch changes, incomplete archive support, prolonged clouds, shared-cache invalidation, resource refusal and interrupted publication. Run `npm run test:unit`, `npm run build`, `npm run test:e2e` and `npm run test:geometry` for affected UI work. Report skipped checks explicitly. Use isolated browser fixtures for simulated devices. Verify that ordinary forecasts and user controls still work with the candidate disabled.

Keep previous deployments, model artifacts, configuration and reader/writer pair available. Rehearse rollback by disabling the new projection and restoring the prior coherent release and model selection, then verifying original replay and normal publication. If authorized to deploy, verify a naturally scheduled issue, storage, score maturation, OpenHAB projection and the actual browser separately. If deployment or seasonal evidence is pending, deliver the tested source, replay results and exact remaining handoff without claiming live qualification.

## 10. Starting points in the repositories

Paths are relative to the current `earthship-ui` checkout unless indicated. Reconcile any newer code before implementation.

- **Weather and integration** — `openhab/scripts/household/{weather_originals,weather_view,forecast_compute,common_thermal_weather,thermal_inputs,thermal_model,state_cycle}.py`, `openhab/scripts/astro_geometry.py`, `openhab/scripts/weather_learning/{native_solar_forecast,solar_components,irradiance_learning}.py`. Preserve the legacy horizontal-mean contract for original hallway replay.
- **Physical PV** — `openhab/household-solar-horizon.json`, `openhab/household-pv-system.json`, `openhab/scripts/{household_solar_horizon,household_pv_model,household_pv_components,household_profiled_storage,household_ac_load_model,household_component_energy}.py`, `openhab/scripts/weather_learning/{production_pv,production_pv_runtime}.py` and `openhab/scripts/household/{independent_extended_pv,extended_pv,extended_pv_backbone}.py`.
- **Thermal fit and replay** — `openhab/scripts/{hallway_curves,native_hallway_training,native_thermal_score}.py`, `scripts/{hallway_alignment,hallway_forcing_alignment,hallway_weather_replay,review_forecast_weather,review_station_pv,review_pv_delivery}.py` and `docs/operations/{hallway-curve-comparison,hallway-origin-comparison,forecast-weather-comparison}.md`.
- **Action and policy** — `openhab/scripts/household/{action_history,thermal_action_dataset,thermal_action_evaluation}.py`, `openhab/scripts/household/advice/{anticipatory,shade_state,thermal_evaluation}.py`, `src/lib/shades/{catalog,policyModel,executionOwner}.js`. Read `docs/operations/{thermal-action-evidence-20261220,shade-recommendation-permissions,dd7066-predeployment-audit,dd7066-v2-observation-history,proactive-passive-solar-advice}.md`.
- **Physical references** — [ASHRAE 140 addendum b, Table 7-53](https://www.ashrae.org/File%20Library/Technical%20Resources/Standards%20and%20Guidelines/Standards%20Addenda/140_2007_b.pdf#page=93) for the reference glazing curve, [pvlib clear sky](https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.clearsky.ineichen.html) and [surface irradiance](https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.irradiance.get_total_irradiance.html) for independent calculations. These are references for verification, not mandatory new production dependencies.

**Completion standard.** From a single confirmed WeatherNext issue, HOME can explain the sunlight available, the heat and electricity it could yield, the constraints on useful storage, the uncertainty in tomorrow’s comfort and battery reserve, and what the proposed shade strategy would change. The record must make it possible to revisit those predictions after the weather arrives and learn from the differences.
