export const SHARED_WEATHER_WRAPPER='/static/household-shared-weather.html';
/** Replace only the identified forecast block; retain measured weather/controls. */
export function buildSharedWeatherView(original) {
 if(original?.uid!=='page_69e95753c4'||Buffer.byteLength(JSON.stringify(original))>65536)throw Error('Identified bounded Weather page required');
 const component=structuredClone(original),blocks=component.slots?.default,block=blocks?.[3],rows=block?.slots?.default,cols=rows?.[0]?.slots?.default;
 if(block?.component!=='oh-block'||block.config?.title!=='Forecast'||rows?.length!==1||rows[0].component!=='oh-grid-row'||cols?.length!==3)throw Error('Expected isolated forecast block required');
 for(const [i,item] of ['Forecast_Daily_High','Forecast_Tomorrow_High','Forecast_Daily_High'].entries()){
  const cards=cols[i]?.slots?.default,c=cards?.[0];
  if(cols[i].component!=='oh-grid-col'||cards?.length!==1||c.component!=='oh-label-card'||c.config?.item!==item||c.config?.action!=='analyzer'||c.slots)throw Error('Expected forecast-only cards required');
 }
 block.slots.default=[{component:'oh-grid-row',config:{},slots:{default:[{component:'oh-grid-col',config:{},slots:{default:[{component:'oh-webframe-card',config:{title:'Shared weather forecast',src:SHARED_WEATHER_WRAPPER,height:760,borders:false}}]}}]}}];
 if(/Forecast_(?:Temp|Daily_|Tomorrow_)/.test(JSON.stringify(component)))throw Error('Unmigrated legacy forecast reference remains');
 return {component};
}
