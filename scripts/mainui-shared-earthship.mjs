import {SHARED_SUMMARY_WRAPPER} from './mainui-shared-solar.mjs';
const INDOOR = 'AmbientWeatherWS2902A_IndoorSensor_Temperature';
const OUTDOOR = 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature';
/** Fixed presentation migration only: no network, acquisition or commands. */
export function buildSharedEarthshipView(original) {
  if (original?.uid !== 'earthship' || Buffer.byteLength(JSON.stringify(original)) > 65536) throw Error('Identified bounded Earthship page required');
  const component = structuredClone(original);
  const block = component.slots?.default?.[0];
  const rows = block?.slots?.default;
  const cols = rows?.[2]?.slots?.default;
  if (block?.component !== 'oh-block' || block.config?.title !== 'Passive Thermal Loop' || !Array.isArray(cols) || cols.length !== 3) throw Error('Expected thermal layout required');
  const cooling = cols[1]?.slots?.default;
  const advisory = cols[2]?.slots?.default;
  if (cols[1]?.component !== 'oh-grid-col' || cols[2]?.component !== 'oh-grid-col' || cooling?.length !== 1 || advisory?.length !== 1 || cooling[0].component !== 'oh-label-card' || advisory[0].component !== 'oh-label-card' || cooling[0].config?.title !== 'Free Cooling' || cooling[0].config?.item !== INDOOR || advisory[0].config?.item !== 'Thermal_Advisory' || advisory[0].config?.title !== 'Thermal Advisory' || cooling[0].slots || advisory[0].slots || cooling[0].config?.action !== 'analyzer' || advisory[0].config?.action !== 'analyzer') throw Error('Expected isolated advice cards required');
  const valid = name => `(items.${name}.state && items.${name}.state !== 'NULL' && items.${name}.state !== 'UNDEF' && /^[+-]?[0-9]+(?:\\.[0-9]+)?(?: °F)?$/.test(items.${name}.state+'') && Number.isFinite(Number((items.${name}.state+'').replace(/[^0-9.-]/g,''))))`;
  const number = name => `Number((items.${name}.state+'').replace(/[^0-9.-]/g,''))`;
  cooling[0].config = {
    action:'analyzer', actionAnalyzerItems:[INDOOR,OUTDOOR],
    item:INDOOR, title:'Indoor / outdoor difference', icon:'iconify:mdi:thermometer', iconColor:'gray',
    label:`=(${valid(INDOOR)} && ${valid(OUTDOOR)}) ? ((${number(INDOOR)} - ${number(OUTDOOR)}).toFixed(1) + ' °F inside minus outside') : 'Unavailable'`,
    footer:'Measured temperature difference · ventilation effects unqualified',
  };
  cols.splice(2,1);
  rows.splice(3,0,{component:'oh-grid-row',config:{},slots:{default:[{component:'oh-grid-col',config:{},slots:{default:[{component:'oh-webframe-card',config:{title:'Shared forecast',src:SHARED_SUMMARY_WRAPPER,height:390,borders:false}}]}}]}});
  if (/Thermal_Advisory|Forecast_Daily_High|Forecast_Tomorrow_High|Forecast_Tomorrow_Low/.test(JSON.stringify(component))) throw Error('Legacy advisory reference remains');
  return {component};
}
