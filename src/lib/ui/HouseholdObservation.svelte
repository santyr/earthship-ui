<script>
  import Tile from './Tile.svelte';
  import { presentationScope } from '../presentation/state.js';
  const presentation = presentationScope('household-inspection');
  const data = $derived($presentation.snapshot?.data);
  const view = $derived(data?.view);
  const chronology = $derived(data?.chronology);
  const battery = $derived(data?.battery);
  const capturedPv = $derived(data?.capturedPv);
  const separateAdvice = $derived(view?.separateAdvice);
</script>

<div class="household" aria-label="Household model inspection">
  <Tile label="Household intelligence">
    <h1>{view?.effectiveMode === 'shadow' ? 'Shadow' : 'Unavailable'}</h1>
    <p>Read-only planning evidence · automatic actuation disabled</p>
    {#if view}
      <dl class="summary">
        <div><dt>Snapshot age</dt><dd>{view.snapshotAgeSeconds} seconds</dd></div>
        <div><dt>Original snapshot</dt><dd>{view.snapshot_as_of}</dd></div>
        <div><dt>Original decision</dt><dd>{view.decision_at}</dd></div>
        <div><dt>Original expiry</dt><dd>{view.valid_until}</dd></div>
        <div><dt>Plan status</dt><dd>{view.plan_status}</dd></div>
        <div><dt>Candidate generation</dt><dd>{view.candidate_generation.status} · {view.candidate_generation.reason}</dd></div>
      </dl>
      {#if view.expired}<p class="notice">Original plan expired</p>{/if}
      <p>Confidence: {view.confidence} · <span>Effects unqualified</span></p>
      {#if view.policyComparison}
        <h2>Observed greywater policy</h2>
        {@const policy = view.policyComparison}
        {#if policy.expired}<p class="notice">Owner policy observation is stale</p>{/if}
        {#if policy.owner_reason}<p>At original issue: {policy.owner_reason} · {policy.owner_scheduling}.</p>{/if}
        {#if policy.status === 'observed_block'}<p>Observed block: {policy.gate}.</p>
        {:else}<p>Policy gate comparison unavailable · {policy.reason}.</p>{/if}
        {#each policy.comparisons as comparison (comparison.intent_id)}
          <p>Greywater proposal: {comparison.status}.</p>
        {/each}
        {#if !policy.comparisons.length}<p>No greywater proposal to compare at this issue.</p>{/if}
        {#if policy.evaluated_at}<p>Owner evaluated {policy.evaluated_at} · expires {policy.valid_until}.</p>{/if}
        <p>Action eligibility and performance benefits remain unknown.</p>
      {:else}
        <p>Current OpenHAB policy comparison: unavailable · {view.policy_comparison.reason}</p>
      {/if}
      {#if separateAdvice}
        <h2>Human advice is separate</h2>
        <p>No command proposals are generated in this observation. Human advice is published separately.</p>
        <p>No intent families are assessed here; no action release is authorized.</p>
      {:else}
        <h2>Suggested action</h2>
        <p>No action selected</p>
        <p>Expected effects are model estimates; unknown values remain unknown.</p>
      {/if}
    {:else}
      <p>Verified observation unavailable</p>
      <p>Suggested action, model identities, effects and policy comparison are unavailable.</p>
    {/if}
  </Tile>
  <Tile label="Chronological shadow evidence">
    {#if chronology}
      {#if chronology.expired}<p class="notice">Chronological summary is stale</p>{/if}
      <p>{chronology.counts.raw_decisions} original decisions</p>
      <p>{chronology.counts.origin_days} Denver origin days · {chronology.counts.non_overlapping_windows} non-overlapping forecast windows</p>
      <p>Last seven days, collected prospectively after original-plan replay. Reverification adds no decision. Windows use each original forecast horizon.</p>
      <p>Planner available at issue: {chronology.counts.planner_available} / {chronology.counts.raw_decisions}. Decisions with unavailable source evidence: {chronology.counts.decisions_with_unavailable_sources}.</p>
      <div class="source-table"><table>
        <thead><tr><th>Intent family</th><th>Decisions</th><th>Days</th><th>Windows</th><th>Proposals</th><th>Hard blocked</th><th>Unknown blocked</th><th>Shadow selected</th></tr></thead>
        <tbody></tbody>
      </table></div>
      <p>Exact original greywater gate comparisons: {chronology.policy_comparisons.matching_block} matching blocks, {chronology.policy_comparisons.different_gate_result} different results, {chronology.policy_comparisons.unknown} unknown.</p>
      <p>Statistical independence and action benefits remain unqualified. Counts grant no release or actuator permission.</p>
      <p>Missing evidence: {chronology.missing_evidence}.</p>
      <details><summary>{chronology.version_groups.length} software/model version groups</summary>
        <p>Mixed versions remain separate; totals describe collection volume.</p>
        {#each chronology.version_groups as group (group.version_id)}
          <p>{group.counts.raw_decisions} decisions · {group.counts.origin_days} days · {group.counts.non_overlapping_windows} windows · {group.versions.planner_version}</p>
          <dl class="identities"><dt>Version group</dt><dd>{group.version_id}</dd>
            <dt>Software runtime</dt><dd>{group.versions.runtime_sha256}</dd><dt>Registry</dt><dd>{group.versions.registry_sha256}</dd><dt>Configuration</dt><dd>{group.versions.config_sha256}</dd>
            {#each group.versions.models as model}<dt>{model.domain} model / runtime</dt><dd>{model.artifact_sha256 ?? 'unavailable'} / {model.runtime_sha256 ?? 'unavailable'}</dd>{/each}
          </dl>
        {/each}
      </details>
      {#if chronology.last_decision_at}<p>Latest original decision: {chronology.last_decision_at}.</p>{/if}
      <p>Report updated {chronology.generated_at}.</p>
    {:else}<p>Chronological summary unavailable</p>{/if}
  </Tile>
  <Tile label="Battery forecast accuracy">
    {#if battery}
      {#if battery.expired}<p class="notice">Battery accuracy report is stale</p>{/if}
      <p>Mean absolute error in battery SoC percentage points; lower is better.</p>
      <div class="source-table">
        <table><thead><tr><th>Horizon</th><th>Constant power</th><th>Hold SoC</th><th>Samples</th><th>Origin days</th></tr></thead>
          <tbody>{#each battery.rows as row}
            <tr><td>{row.hours}h</td><td>{row.constantLabel}</td><td>{row.holdLabel}</td><td>{row.samplesLabel}</td><td>{row.days}</td></tr>
          {/each}</tbody>
        </table>
      </div>
      <p>Assumes current battery power continues; capacity is configured. One original forecast per hour over the last seven days.</p>
      <p>Last measured endpoint: {battery.last_target_at ? battery.last_target_at : 'Collecting'}.</p>
      {#if battery.next_mature_at}<p>Next pending assessment: {battery.next_mature_at}.</p>{/if}
      <p>Report updated {battery.generated_at}. These comparisons do not establish action benefits.</p>
    {:else}<p>Battery accuracy report unavailable</p>{/if}
  </Tile>
  <Tile label="Captured-PV forecast accuracy">
    {#if capturedPv}
      {#if capturedPv.expired}<p class="notice">Captured-PV accuracy report is stale</p>{/if}
      <p>Controller DC output after charging acceptance. Errors in kWh for the hour ending at each lead; lower is better.</p>
      <div class="source-table">
        <table><thead><tr><th>Lead</th><th>Scenario</th><th>Model MAE</th><th>Persistence MAE</th><th>RMSE skill</th><th>Pairs / mature</th><th>Origin days</th></tr></thead>
          <tbody>{#each capturedPv.rows as row}
            <tr><td>{row.hours}h</td><td>{row.label}</td><td>{row.maeLabel}</td><td>{row.persistenceLabel}</td><td>{row.skillLabel}</td><td>{row.pairsLabel}</td><td>{row.days}</td></tr>
          {/each}</tbody>
        </table>
      </div>
      <p>Only hours with at least 99% qualified coverage are scored. Each model and its current-PV persistence reference use the same observed intervals and paired samples.</p>
      <p>Positive RMSE skill beats persistence; negative skill is worse. Skill is unavailable when the reference error is zero.</p>
      <p>First qualified original per UTC hour over seven days; {capturedPv.unique_origin_days} independent origin days. Dense readings are not independent experiments.</p>
      <p>Last measured hour ends: {capturedPv.last_target_at ? capturedPv.last_target_at : 'Collecting'}.</p>
      {#if capturedPv.next_mature_at}<p>Next pending assessment: {capturedPv.next_mature_at}.</p>{/if}
      <p>Report updated {capturedPv.generated_at}. Potential array yield remains unscored. These provisional comparisons do not establish calibration or action benefits.</p>
    {:else}<p>Captured-PV accuracy report unavailable</p>{/if}
  </Tile>
  {#if view}
    <Tile label="Models and original identities">
      {#each view.model_identities as model (model.domain)}
        <h2>{model.domain} model</h2>
        <p>Confidence: {model.confidence} · {model.qualification}</p>
        <dl class="identities">
          <dt>Artifact</dt><dd>{model.artifact_sha256 ?? 'unavailable'}</dd>
          <dt>Runtime</dt><dd>{model.runtime_sha256 ?? 'unavailable'}</dd>
          <dt>Projection</dt><dd>{model.projection_sha256}</dd>
        </dl>
      {/each}
      <dl class="identities"><dt>Snapshot</dt><dd>{view.snapshot_id}</dd><dt>Receipt</dt><dd>{view.receipt_sha256}</dd></dl>
      <p>Verified {view.verified_at} · original source and intent expiry retained</p>
    </Tile>
    <Tile label="Shadow proposals and hard constraints">
      <p>No automated proposals to display. No qualified action effects available.</p>
    </Tile>
    <Tile label="Evidence quality and source blockers">
      <p>Original issue quality and current expiry are shown separately.</p>
      <div class="source-table">
        <table><thead><tr><th>Source</th><th>At issue</th><th>Now</th><th>Reason</th></tr></thead>
          <tbody>{#each view.source_quality as source (`${source.domain}:${source.role}`)}
            <tr><td>{source.domain} · {source.role}</td><td>{source.quality_at_issue}</td><td>{source.current_quality}</td><td>{source.reason}</td></tr>
          {/each}</tbody>
        </table>
      </div>
    </Tile>
  {/if}
</div>

<style>
  .household { min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr); gap: 0.7rem; align-content: start; }
  h1 { margin: 0.3rem 0; font-size: 1.4rem; }
  h2 { font-size: 1rem; margin: 0.8rem 0 0.35rem; }
  p, dl, table { font-size: 0.85rem; line-height: 1.45; }
  p { margin: 0.45rem 0; }
  .notice { color: #fbbf24; }
  .summary { display: flex; flex-wrap: wrap; gap: 0.6rem 1.5rem; }
  dt, th { color: #8b93a1; text-align: left; }
  dd { margin: 0; }
  .identities dd { font-family: monospace; overflow-wrap: anywhere; margin-bottom: 0.35rem; }
  .source-table { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; }
  td, th { padding: 0.35rem 0.5rem; vertical-align: top; border-bottom: 1px solid #1c2230; }
  @media (min-width: 1050px) { .household { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
