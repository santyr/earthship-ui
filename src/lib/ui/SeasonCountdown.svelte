<script>
  import { presentationScope } from '../presentation/state.js';
  const astronomy = presentationScope('astronomy');
  const label = $derived($astronomy.snapshot?.data?.seasonLabel ?? 'Season unavailable');
</script>

<div class="sm-row sm-season" role="status" aria-live="polite" title={label}>{label}</div>

<style>
  .sm-row {
    display: block;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    color: #8b93a1;
    font-size: 0.86rem;
    line-height: 1.15;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
</style>
