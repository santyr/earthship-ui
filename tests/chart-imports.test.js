import { readFile } from 'node:fs/promises';
import { describe, expect, it } from 'vitest';

const COMPONENTS = [
  'src/lib/ui/PreparedSparkline.svelte',
  'src/lib/ui/HistoryChart.svelte',
  'src/lib/ui/Sparkline.svelte',
  'src/lib/ui/HourlyStrip.svelte',
];

describe('modular ECharts bundle', () => {
  it('has one tree-shakeable adapter and no full-package component imports', async () => {
    const adapter = await readFile('src/lib/charts/echarts.js', 'utf8');
    expect(adapter).toMatch(/echarts\/core/);
    expect(adapter).toMatch(/LineChart/);
    expect(adapter).toMatch(/BarChart/);
    expect(adapter).toMatch(/CandlestickChart/);
    expect(adapter).toMatch(/MarkPointComponent/);

    const modal = await readFile('src/lib/ui/ChartModal.svelte', 'utf8');
    expect(modal).toContain("import HistoryChart from './HistoryChart.svelte'");
    expect(modal).not.toMatch(/from ['"][^'"]*echarts/i);

    for (const path of COMPONENTS) {
      const source = await readFile(path, 'utf8');
      expect(source).not.toMatch(/from ['"]echarts['"]/);
      expect(source).toMatch(/charts\/loadEcharts\.js/);
    }
  });
});
