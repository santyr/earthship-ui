// Explicitly reviewed application modules allowed in a browser presentation build.
// Adding a domain helper requires moving its calculation server-side, not widening
// a directory wildcard. Chart geometry and input/transport state remain client work.
const modules = {
 rendering: [
  'src/main.js', 'src/App.svelte', 'src/OperationalApp.svelte', 'src/app.css', 'src/routes.js',
  'src/screens/Controls.svelte', 'src/screens/Earthship.svelte', 'src/screens/Energy.svelte',
  'src/screens/Home.svelte', 'src/screens/Shades.svelte', 'src/screens/SharedOverviewBitcoin.svelte', 'src/screens/SharedOverviewSolar.svelte', 'src/screens/SharedOverviewWeather.svelte', 'src/screens/SharedSolarRuntime.svelte', 'src/screens/SharedSolarTrends.svelte', 'src/screens/SharedSummary.svelte', 'src/screens/SharedWeather.svelte', 'src/screens/Weather.svelte',
  'src/screens/SharedLightsStatus.svelte', 'src/screens/SharedOverviewFountain.svelte',
  'src/lib/charts/echarts.js', 'src/lib/charts/loadEcharts.js', 'src/lib/charts/preparedHistory.js', 'src/lib/charts/preparedWeatherDetail.js',
  ...['Arc','AtmosphericContext','BitcoinCandles','ChartModal','Clock','CompassRose','ControlButton','DailyForecast',
   'DecisionRecommendations','EnergyAnalyticsDetail','EnergyForecast','EnergyOutlook','ForecastComparison','ForecastConditionIcon','ForecastHourlyDisclosure',
   'ForecastShadowDetails','GoatFeedingsCard','Header','HeaderAlerts','HistoryChart','HourlyStrip','HouseholdAdvice','HouseholdObservation',
   'LegacyDecisionRecommendations','LegacyRecommendationPreview','OhIcon','PreparedSparkline','ProductionForecastDetails','ProfiledEnergy',
   'PvPotentialAccuracy','RecommendationPreview','SeasonCountdown','ShadeObservations','SharedForecastPanel','Shell','StatTile','StationStatus',
   'Skylights','SolarDetail','SolarOutlook','ThermalLoop','ThermalModelCard','ThermalModelPlot','Tile','Toggle','WeatherDetailModal','WeatherSensitivity'].map(name=>`src/lib/ui/${name}.svelte`),
  'src/lib/ui/tokens.js', 'src/lib/ui/icons/bi-common.json', 'src/lib/ui/icons/mdi-common.json',
  'src/lib/shades/ShadeAutomationControls.svelte', 'src/lib/shades/ShadeManualControls.svelte',
 ],
 interaction: ['src/lib/actions/holdAction.js','src/lib/ui/chartStore.js','src/lib/ui/closeModal.js','src/lib/ui/observeElementSize.js','src/lib/weather/detailStore.js'],
 transport: ['src/lib/skylights/transport.js','src/lib/controls/interactionState.js','src/lib/controls/interactionTransport.js',
  'src/lib/household/legacyAdviceTransport.js','src/lib/household/stateModeFlag.js','src/lib/presentation/state.js','src/lib/presentation/transport.js',
  'src/lib/presentation/chartTransport.js','src/lib/shades/manualTransport.js','src/lib/shades/policyTransport.js','src/lib/shades/previewTransport.js'],
};
export const BROWSER_MODULE_ROLES = Object.freeze(Object.fromEntries(Object.entries(modules).flatMap(([role,paths])=>paths.map(path=>[path,role]))));
export function inspectBrowserModules(ids, root, {sharedStateEnabled=false}={}) {
 const local=new Map(), forbidden=[];
 const base=root.replaceAll('\\','/').replace(/\/$/,'')+'/';
 for(const id of ids){
  const normalized=id.replaceAll('\\','/').split('?')[0];
  const path=normalized.startsWith(base)?normalized.slice(base.length):normalized;
  // Vite's build HTML entry contributes only asset references.
  if(path==='index.html')continue;
  if(path.startsWith('src/')){
   const role=BROWSER_MODULE_ROLES[path];local.set(path,{path,role:role??'unclassified'});
   if(!role || (sharedStateEnabled && (path==='src/lib/ui/LegacyDecisionRecommendations.svelte' ||
       path==='src/lib/household/legacyAdviceTransport.js')))forbidden.push(path);
  }
  if(/(?:^|\/)node_modules\/(?:suncalc|vite\/dist\/client)(?:\/|$)/.test(normalized)||normalized.includes('/@vite/client'))forbidden.push(id);
 }
 return {local:[...local.values()].sort((a,b)=>a.path.localeCompare(b.path)),forbidden:[...new Set(forbidden)].sort()};
}
