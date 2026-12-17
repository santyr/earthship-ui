<script>
  import Skylights from '../lib/ui/Skylights.svelte';
  import RecommendationPreview from '../lib/ui/RecommendationPreview.svelte';
  import ShadeAutomationControls from '../lib/shades/ShadeAutomationControls.svelte';
  import Toggle from '../lib/ui/Toggle.svelte';
  import Tile from '../lib/ui/Tile.svelte';
  import { colors } from '../lib/ui/tokens.js';
</script>

<div class="controls-grid" data-controls-layout>
  <section class="cell" aria-label="Lights">
    <Tile label="Lights" accent={colors.temperature}>
      <Skylights />
    </Tile>
  </section>

  <section class="cell" aria-label="Household loads">
    <Tile label="Household Loads" accent={colors.solar}>
      <div class="control-stack" style="grid-template-rows: repeat(5, minmax(0, 1fr))">
        <Toggle controlId="dishwasher" label="Dishwasher" />
        <Toggle controlId="shureflo" label="Cistern Pump" />
        <Toggle controlId="goatCam" label="Goat Cam" />
        <Toggle controlId="feederOverride" label="Feeder Override" onColor={colors.advisory} />
        <Toggle controlId="feedOnce" label="Feed once" onColor={colors.advisory} />
      </div>
      <RecommendationPreview group="devices" />
      <RecommendationPreview group="feeding" />
    </Tile>
  </section>

  <section class="cell" aria-label="Water and policy">
    <Tile label="Water &amp; Policy" accent={colors.water}>
      <div class="control-stack two">
        <Toggle controlId="circulation" label="Request circulation" onColor={colors.water} />
        <Toggle controlId="override" label="Night Load Override" onColor={colors.advisory} />
      </div>
      <RecommendationPreview group="greywater" />
      <RecommendationPreview group="night-policy" />
    </Tile>
  </section>
  <section class="cell" aria-label="Shade automation">
    <Tile label="Shade Automation" accent={colors.advisory}>
      <div class="control-stack four">
        <ShadeAutomationControls />
      </div>
    </Tile>
  </section>

</div>

<style>
  .controls-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.72rem;
    width: 100%;
    height: 100%;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }

  .cell {
    min-width: 0;
    min-height: 0;
    height: 100%;
    overflow: hidden;
  }

  .cell :global(.tile) {
    height: 100%;
    overflow: hidden;
  }

  .cell :global(.tile-body) {
    display:flex; flex-direction:column; min-height:0;
    overflow: hidden;
  }

  .control-stack {
    display: grid;
    gap: 0.52rem;
    width: 100%;
    flex:1; height:auto;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }

  .control-stack.four {
    grid-template-rows: repeat(4, minmax(0, 1fr));
  }

  .control-stack.two {
    grid-template-rows: repeat(2, minmax(0, 1fr));
  }

  @media (min-width: 1280px) and (max-height: 720px) {
    .controls-grid {
      gap: 0.6rem;
    }

    .control-stack {
      gap: 0.42rem;
    }

    .cell :global(.tile) {
      padding: 0.72rem;
    }
  }
</style>
