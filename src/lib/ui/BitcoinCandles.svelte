<script>
  import HistoryChart from './HistoryChart.svelte';
</script>

<div class="bitcoin-candles" aria-hidden="true">
  <HistoryChart chartId="home-bitcoin" initialHours={24} showPeriods={false} />
</div>

<style>
  .bitcoin-candles {
    width: 100%;
    height: 100%;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }
</style>
