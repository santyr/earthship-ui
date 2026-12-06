import { sharedSummary } from '../../lib/household/sharedSummary.js'
import { sharedWeatherSummary } from '../../lib/household/sharedWeatherSummary.js'
import { forecastCondition, forecastWind, forecastPrecipitation } from '../../lib/weather/presentation.js'
const number = (value,suffix) => value == null ? 'Unavailable' : `${value.toFixed(1)}${suffix}`
const hourTime=new Intl.DateTimeFormat('en-US',{timeZone:'America/Denver',hour:'numeric',minute:'2-digit',timeZoneName:'short'})
export const maxEmbeddedWeatherBytes = 65536

export function prepareEmbeddedWeather(weather){
 if(weather.days.length>10||weather.days.reduce((total,day)=>total+day.hours.length,0)>240)throw Error('Shared weather window exceeds bound')
 const data={stateId:weather.stateId,bundleId:weather.bundleId,weatherId:weather.weatherId,issueLabel:`Issued ${weather.issuedAt} · Valid until ${weather.validUntil}`,
  days:weather.days.map(day=>{
   const rain=forecastPrecipitation(day.summary)
   return {date:day.date,label:day.label,condition:forecastCondition({...day.summary,hours:day.hours,isDay:true}),temperatureLabel:`${number(day.summary.highF,'°F')} / ${number(day.summary.lowF,'°F')}`,
    temperatureScopeLabel:`${day.summary.temperatureScope==='remaining'?'Remaining-day':'Forecast day'} high / low`,wind:forecastWind(day.hours),
    rainLabel:rain.visible?`${rain.unavailable?rain.text:`Precipitation: ${rain.text}`}${day.summary.precipitationScope==='remaining'?' (remaining)':''}`:null,
    hours:day.hours.map(hour=>{const rain=forecastPrecipitation(hour,{hourly:true});return {label:`${hourTime.format(hour.atMs)}: ${number(hour.tempF,'°F')}${rain.visible?` · ${rain.unavailable?rain.text:`rain ${rain.text}`}`:''} · wind ${number(hour.windMph,' mph')}`}})}
  })}
 if(Buffer.byteLength(JSON.stringify({weather:data}))>maxEmbeddedWeatherBytes)throw Error('Shared weather response exceeds bound')
 return data
}

export function prepareSharedEmbeddings(state,{nowMs=Date.now()}={}){
 const summary=sharedSummary(state,nowMs)
 const data={summary:{stateId:summary.stateId,bundleId:summary.bundleId,available:summary.available,suggestions:summary.suggestions,
  potentialLabel:number(summary.potentialPvKwh,' kWh'),capturedLabel:number(summary.capturedPvKwh,' kWh'),minimumSocLabel:number(summary.minimumSocPct,'%'),
  hallwayLabel:`${number(summary.hallwayLowF,'°F')} / ${number(summary.hallwayHighF,'°F')}`,issueLabel:`Issued ${summary.issuedAt} · Valid until ${summary.validUntil}`},
  weather:prepareEmbeddedWeather(sharedWeatherSummary(state,nowMs))}
 if(Buffer.byteLength(JSON.stringify(data))>maxEmbeddedWeatherBytes)throw Error('Shared embedding response exceeds bound')
 let deadline=Math.min(nowMs+30000,(Math.floor(nowMs/3600000)+1)*3600000)
 for(const source of [state?.forecast,...(state?.forecast?.products??[]),state?.forecast?.weather,...(state?.forecast?.weather?.products??[]),state?.advisories]){
  for(const field of ['available_at','valid_until','evaluated_at']){const at=Date.parse(source?.[field]);if(at>nowMs)deadline=Math.min(deadline,at)}
 }
 return {data,nextEvaluationAt:deadline,validUntil:new Date(deadline).toISOString(),provenance:{stateId:state?.state_id??null,bundleId:state?.forecast?.bundle_id??null,
  origin:state?.forecast?.origin??null,validUntil:state?.forecast?.valid_until??null,automaticActuation:false,conditional:true}}
}
