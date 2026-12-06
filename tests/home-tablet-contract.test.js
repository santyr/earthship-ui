import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';

const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');

const home = read('src/screens/Home.svelte');
const header = read('src/lib/ui/Header.svelte');
const headerAlerts = read('src/lib/ui/HeaderAlerts.svelte');
const compass = read('src/lib/ui/CompassRose.svelte');
const goatFeedingsCard = read('src/lib/ui/GoatFeedingsCard.svelte');
const bitcoinCandles = read('src/lib/ui/BitcoinCandles.svelte');
const seasonCountdown = read('src/lib/ui/SeasonCountdown.svelte');
const sparkline = read('src/lib/ui/Sparkline.svelte');
const statTile = read('src/lib/ui/StatTile.svelte');
const tile = read('src/lib/ui/Tile.svelte');

describe('Home tablet presentation contract', () => {
  it('uses the shared additive ten-day forecast controls', () => {
    expect(home).toContain("import DailyForecast from '../lib/ui/DailyForecast.svelte'");
    expect(home).toContain("presentationScope('forecast-daily')");
    expect(home).not.toContain('Forecast_10Day_JSON');
    expect(home).toContain('<DailyForecast');
    expect(home).toContain('variant="home"');
    expect(home).not.toMatch(/forecastDaily\.slice\(0,\s*7\)/);
  });

  it('uses the header ticker slot for a bounded accessible alert summary', () => {
    expect(header).not.toMatch(/BtcTicker|BTC_USD|Bitcoin/i);
    expect(header).toMatch(/<HeaderAlerts\b[^>]*\/>/);
    expect(headerAlerts).toContain('data-header-alerts');
    expect(headerAlerts).toMatch(/role="status"/);
    expect(headerAlerts).toContain("presentationScope('telemetry-alerts')");
    expect(headerAlerts).toMatch(/white-space:\s*nowrap/);
    expect(headerAlerts).toMatch(/text-overflow:\s*ellipsis/);
  });

  it('shows Bitcoin candles and opens the candle modal', () => {
    expect(home).toContain('btcPriceText');
    expect(home).toContain('btcPctText');
    expect(home).toContain("import BitcoinCandles from '../lib/ui/BitcoinCandles.svelte'");
    expect(home).toContain("presentationScope('bitcoin-card')");
    expect(home).toContain('<BitcoinCandles />');
    expect(bitcoinCandles).toContain('chartId="home-bitcoin"');
    expect(home).toContain("openChart({ chart: 'bitcoin' })");
    expect(home).toMatch(/class="cell bitcoin-cell clickable"/);
  });

  it('places a read-only Goat summary between Power Flow and Greywater', () => {
    expect(home).toContain('class="cell goat-cell"');
    expect(home).toContain("presentationScope('goat-feedings')");
    expect(home).toContain('presentation={$goatFeedings.snapshot?.data ?? null}');
    expect(home).toContain("'topbar topbar topbar topbar goat greywater'");
    expect(goatFeedingsCard).not.toMatch(/sendCommand|getClientOnce|onclick|role="button"/);
  });

  it('keeps the seasonal countdown live across local midnight', () => {
    expect(home).toMatch(/<SeasonCountdown\s*\/>/);
    expect(home).not.toContain('nextSeasonEvent(new Date())');
    expect(seasonCountdown).toContain("presentationScope('astronomy')");
    expect(seasonCountdown).not.toMatch(/setInterval|clearInterval/);
    expect(seasonCountdown).toContain('class="sm-row sm-season"');
  });

  it('renders prepared local-day wind and greywater summaries', () => {
    expect(home).toContain("presentationScopeWithLegacy('home-metrics', 'home-live')");
    expect(home).toContain('liveHome?.greywater');
    expect(home).toContain('history?.gustColor');
    expect(home).not.toMatch(/localDayHistoryRange|SouthOutlet_LastAutoRun|setInterval/);
  });

  it('renders prepared local-day extrema and Indoor sparklines', () => {
    expect(home).toContain("presentationScopeWithLegacy('home-sparklines', 'home-live')");
    expect(home).toContain('<PreparedSparkline presentation={sparklines?.indoorSpark}');
    expect(home).not.toMatch(/(Outdoor|Indoor)Temp_24h_High|fetchHistoryRange|fetchHistorySafe/);
  });

  it('uses shared presentation subscriptions for weather and Bitcoin', () => {
    expect(home).toContain("presentationScope('station-status')");
    expect(home).toContain("presentationScope('bitcoin-card')");
    expect(home).not.toMatch(/createLatestRefreshCoordinator|fetchHistoryRange|BTC_USD_Price/);
  });

  it('renders the prepared battery flow text and glyph', () => {
    expect(home).toContain('livePower?.battery');
    expect(home).toContain('{battFlow.text} {battFlow.glyph}');
    expect(home).not.toContain('batteryPowerFlowPresentation(');
  });

  it('pins the requested distance-readable Home typography', () => {
    expect(home).toMatch(/\.big-temp\s*\{[^}]*color:\s*#fff/is);
    expect(home).toMatch(/\.big-temp\s*\{[^}]*font-size:\s*4rem/is);
    expect(home).toMatch(/\.indoor-temp\s*\{[^}]*font-size:\s*4rem/is);
    expect(home).toMatch(/\.indoor-temp\s*\{[^}]*color:\s*#fff/is);
    expect(home).toMatch(/\.battery-arc\s*\{[^}]*--arc-value-size:\s*1\.45rem;/is);
    expect(home).toMatch(/<StatTile[\s\S]*?label="Rain"[\s\S]*?valueSize="1rem"/);
    expect(home).toMatch(/<StatTile[\s\S]*?label="Rain"[\s\S]*?footerSize="0\.72rem"/);
    // Browser checks verify that rainfall and gallon totals fit at tablet widths.
    expect(home).toMatch(/<StatTile[\s\S]*?label="Rain"[\s\S]*?stackValue/);
    expect(statTile).toContain('--stat-value-size');
    expect(statTile).toContain('--stat-footer-size');
    expect(home).not.toMatch(/\.rain-cell\s+:global/);
    expect(home).toContain('data?.rainDisplay?.homeValue');
    expect(home).toContain('data?.rainDisplay?.homeFooter');
    expect(home).not.toContain('harvestedGallons(');
    expect(home).toContain('value={rainValue}');
    expect(home).toContain('footer={rainFooter}');
    expect(home).toMatch(/\.sm-row\s*\{[^}]*font-size:\s*0\.(?:8[2-9]|9)\d*rem/is);
  });

  it('preserves the installed header minimum and six tablet-first sub-rows with equal primary instruments and right-side pairs', () => {
    expect(home).toContain("'outdoor outdoor battery battery wind baro'");
    expect(home).toContain("'outdoor outdoor battery battery rain sunmoon'");
    expect(home).toContain("'indoor indoor bitcoin bitcoin rain sunmoon'");
    expect(home).toContain("'indoor indoor bitcoin bitcoin solar zones'");
    expect(home.match(/'outdoor outdoor battery battery wind baro'/g)).toHaveLength(2);
    expect(home.match(/'outdoor outdoor battery battery rain sunmoon'/g)).toHaveLength(1);
    expect(home.match(/'indoor indoor bitcoin bitcoin rain sunmoon'/g)).toHaveLength(1);
    expect(home.match(/'indoor indoor bitcoin bitcoin solar zones'/g)).toHaveLength(2);
    expect(home).not.toContain("'solar solar solar zones zones zones'");
    expect(home).toMatch(/\.home-grid\s*\{[^}]*grid-template-rows:\s*minmax\(5\.75rem,\s*0\.38fr\)\s*repeat\(6,\s*minmax\(0,\s*0\.425fr\)\)\s*minmax\(0,\s*0\.72fr\)\s*;/s);
    expect(home).toMatch(/\.indoor-body\s*\{[^}]*display:\s*flex;[^}]*flex-direction:\s*column;/s);
  });

  it('opts every Home card into the Tile-owned centered-body policy', () => {
    const centeredTileLabels = [
      'Power Flow',
      'Greywater',
      'Outdoor',
      'Indoor',
      'Battery',
      'Bitcoin',
      'Wind',
      'Baro',
      'Sun &amp; Moon',
      'Solar',
      'Zones',
      'Forecast',
    ];
    const tileTags = [...home.matchAll(/<Tile\b[^>]*>/g)].map(([tag]) => tag);
    expect(tileTags).toHaveLength(centeredTileLabels.length);
    for (const label of centeredTileLabels) {
      const tag = tileTags.find((candidate) => candidate.includes(`label="${label}"`));
      expect(tag, label).toBeTruthy();
      expect(tag, label).toMatch(/\bcenterBody\b/);
    }
    const rainTag = home.match(/<StatTile[\s\S]*?label="Rain"[\s\S]*?>/)?.[0];
    expect(rainTag).toMatch(/\bcenterContent\b/);
  });

  it('lets the compass consume its measured parent instead of a fixed cap', () => {
    expect(home).not.toMatch(/max-width:\s*4\.6rem/);
    expect(compass).toContain('ResizeObserver');
    expect(compass).toMatch(/Math\.min\(width,\s*height\)/);
    expect(compass).toMatch(/class="compass-square"/);
  });

  it('resizes and clips sparkline paint to its settled card box', () => {
    expect(sparkline).toContain('ResizeObserver');
    expect(sparkline).toMatch(/chart\?\.resize\(\{\s*width,\s*height\s*\}\)/);
    expect(sparkline).toMatch(/overflow:\s*hidden/);
    expect(home).toMatch(/\.outdoor-spark\s*\{[^}]*overflow:\s*hidden/is);
    expect(home).toMatch(/<Tile\s+label="Outdoor"[^>]*\bclip\b/);
    expect(tile).toContain('data-tile-clip');
    expect(tile).toMatch(/\.tile\[data-tile-clip\]\s*\{[^}]*overflow:\s*hidden/is);
    expect(home).not.toMatch(/\.outdoor-cell\s+:global/);
  });
});
