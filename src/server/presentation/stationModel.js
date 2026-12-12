// Current station products have a separate identity from historical aliases.
const REPORT = 'WeatherStation_Quality_JSON';
const PRESSURE = 'WeatherStation_PressureAbsoluteV2';
const finite = value => typeof value === 'number' && Number.isFinite(value);
const clock = value => typeof value === 'string' && /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? Date.parse(value) : NaN;
const A = 'AmbientWeatherWS2902A_';
const FIELD_SPECS = [
  [A+'WeatherDataWs2902a_Temperature','outdoor',-40,149],
  [A+'WeatherDataWs2902a_RelativeHumidity','outdoor',0,100],
  ...[['WindSpeed',112],['WindGust',112],['WindDirectionDegrees',360],['RainFallTotal',100000],['SolarRadiation',1200],['UVIndex',15],['OutdoorBatteryStatus',1]]
    .map(([name,max])=>[A+name,'outdoor',0,max]),
  ['WeatherStation_LightLuxV2','outdoor',0,200000],['WeatherStation_SolarProxyV2','outdoor',0,1600],
  [PRESSURE,'indoor',300*.02953,1100*.02953],
  [A+'IndoorSensor_Temperature','indoor',-40,140],[A+'IndoorSensor_RelativeHumidity','indoor',0,100],
  ...[[193,'north_wall'],[223,'bedroom']].flatMap(([sid,role])=>[
    [A+`WH31E_${sid}_Temperature`,role,-40,140],[A+`WH31E_${sid}_RelativeHumidity`,role,0,100],
    [A+`WH31E_${sid}_BatteryStatus`,role,0,1]]),
];
const DERIVED = ['DewPointTemperature','HeatIndex','WindChill','ApparentTemperature','WindDirectionCardinal','UVDanger',
  'MaxDailyOutdoorTemp','MinDailyOutdoorTemp','MaxDailyOutdoorHumidity','MinDailyOutdoorHumidity','MaxDailyWindGust',
  'PressureTrend','WeatherDataWs2902a_PressureRelative','WeatherDataWs2902A_PressureRelative',
  'RainFallHourlyRate','RainFallDay','RainFallWeek','RainFallMonth','RainFallEvent','WindDirection'];


function unavailable(mode = 'v2') {
  return { mode, status:'unavailable', current:Object.fromEntries([...FIELD_SPECS.map(([name])=>name),...DERIVED.map(name=>A+name)].map(name=>[name,null])),
    readings:{},outages:{outdoor:[],indoor:[]},
    outdoor:{status:'unavailable',lastReceivedAt:null,reason:'report_unavailable'},
    indoor:{status:'unavailable',lastReceivedAt:null},
    pressure:{value:null,trend:null,label:'Station pressure',trendLabel:'3h trend unavailable'},
    rain:{day:null,week:null,month:null,event:null,hour:null,rate:null,partialDay:null,partialWeek:null,partialMonth:null,recordedDay:null,recordedWeek:null,recordedMonth:null} };
}

export function stationPresentation(states, { nowMs = Date.now() } = {}) {
  if (!Object.prototype.hasOwnProperty.call(states ?? {}, REPORT)) return unavailable('legacy');
  const result = unavailable();
  const raw = states[REPORT];
  if (typeof raw !== 'string' || raw.length > 32768 || !finite(nowMs)) return result;
  let report;
  try { report = JSON.parse(raw); } catch { return result; }
  if (report?.schema !== 'earthship-station-ingestion/v2') return result;
  const generated = clock(report.generatedAt);
  if (!Number.isFinite(generated) || generated > nowMs+5000) return result;
  // Expired packets can prove only a last reception time, never a current value.
  // Keep that original clock even when the report's own heartbeat has expired.
  const receptions={outdoor:[],indoor:[]};
  for(const [name,role,min,max] of FIELD_SPECS){
    const f=report.fields?.[name],received=clock(f?.receivedAt),deadline=clock(f?.validUntil);
    if(f?.role===role && ['fresh','stale'].includes(f.status) && finite(f.value) && f.value>=min && f.value<=max
        && received<=generated+5000 && received<=nowMs && deadline>received && deadline-received<=120000){
      result.readings[name]={value:f.value,receivedAt:received,expiresAt:Math.min(deadline,generated+90000),fresh:false};
      if(Object.hasOwn(receptions,role))receptions[role].push(received);
    }
  }
  for(const [role,times] of Object.entries(receptions)){
    if(times.length)result[role].lastReceivedAt=new Date(Math.max(...times)).toISOString();
  }
  const health=report.health;
  const ownedHealth=health?.schema==='earthship-station-health/v1'&&health.authority==='station_ingestion'
    &&health.streamEpoch===report.streamEpoch&&health.generatedAt===report.generatedAt;
  if(ownedHealth){
    for(const role of ['outdoor','indoor']){
      const last=clock(health.sensors?.[role]?.lastReceivedAt);
      if(Number.isFinite(last)&&last<=generated&&last<=nowMs)result[role].lastReceivedAt=new Date(last).toISOString();
    }
    if(health.historyStatus==='durable'||health.historyStatus==='memory_only'){
      for(const role of ['outdoor','indoor','north_wall']){
        const source=health.sensors?.[role],gaps=source?.outages;
        if(!Array.isArray(gaps)||gaps.length>12)continue;
        const ranges=[];let prior=-Infinity;
        for(const g of gaps){
          const from=clock(g?.from),through=clock(g?.through),detected=clock(g?.detectedAt);
          if(!(prior<=from&&from<=through&&through<=generated&&from<=detected&&detected<=generated))break;
          ranges.push({from,through});prior=through;
        }
        const open=clock(source?.unavailableSince);
        if(Number.isFinite(open)&&prior<=open&&open<=generated)ranges.push({from:open,through:null});
        result.outages[role]=ranges;
      }
    }
  }
  if(nowMs-generated >= 90000){result.outdoor.reason='report_expired';return result;}
  for (const [name,role,min,max] of FIELD_SPECS) {
    const f=report.fields?.[name],received=clock(f?.receivedAt),deadline=clock(f?.validUntil);
    const value=name.endsWith('BatteryStatus') ? f?.value===1 ? 'OK' : f?.value===0 ? 'Low' : null : f?.value;
    if (f?.status==='fresh' && f.role===role && finite(f.value) && f.value>=min && f.value<=max
        && value===report.flat?.[name] && received<=nowMs+5000 && deadline>nowMs
        && deadline>received && deadline-received<=120000){
      result.current[name]=value;
      if(result.readings[name])result.readings[name].fresh=true;
    }
  }
  const available = name => result.current[A+name] !== null;
  for (const [name,required] of [['DewPointTemperature',['WeatherDataWs2902a_Temperature','WeatherDataWs2902a_RelativeHumidity']],
    ['HeatIndex',['WeatherDataWs2902a_Temperature','WeatherDataWs2902a_RelativeHumidity']],
    ['WindChill',['WeatherDataWs2902a_Temperature','WindSpeed']],
    ['ApparentTemperature',['WeatherDataWs2902a_Temperature','WeatherDataWs2902a_RelativeHumidity','WindSpeed']]]) {
    const value=report.flat?.[A+name];
    if (required.every(available) && finite(value)) result.current[A+name]=value;
  }
  for (const [name,required,values] of [['WindDirectionCardinal','WindDirectionDegrees',['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW']],
    ['UVDanger','UVIndex',['low','moderate','high','very high','extreme']]]) {
    if (available(required) && values.includes(report.flat?.[A+name])) result.current[A+name]=report.flat[A+name];
  }
  result.current[A+'WindDirection']=result.current[A+'WindDirectionDegrees'];
  for (const [source,high,low] of [['WeatherDataWs2902a_Temperature','MaxDailyOutdoorTemp','MinDailyOutdoorTemp'],
    ['WeatherDataWs2902a_RelativeHumidity','MaxDailyOutdoorHumidity','MinDailyOutdoorHumidity'],['WindGust','MaxDailyWindGust',null]]) {
    const e=report.dailyExtrema?.[A+source];
    if (!available(source) || e?.complete!==true || !(clock(e.periodValidUntil)>nowMs)) continue;
    if (finite(e.high) && e.high===report.flat?.[A+high]) result.current[A+high]=e.high;
    if (low && finite(e.low) && e.low===report.flat?.[A+low]) result.current[A+low]=e.low;
  }
  const field = report.fields?.[PRESSURE];
  const received = clock(field?.receivedAt), deadline = clock(field?.validUntil);
  if (field?.status === 'fresh' && field.role === 'indoor' && finite(field.value)
      && field.value >= 300*.02953 && field.value <= 1100*.02953
      && field.value === report.flat?.[PRESSURE] && received <= nowMs+5000
      && deadline > nowMs && deadline > received && deadline-received <= 120000) {
    result.pressure.value = field.value;
    const p = report.pressure;
    const bounds = p?.changeBoundsInHg;
    if (p?.identity === 'station_absolute' && p.method === 'three_hour_boundary_bracket_change_0.01inHg/v1'
        && finite(p.supportSeconds) && p.supportSeconds >= 10800 && p.supportSeconds <= 10920
        && Array.isArray(bounds) && bounds.length === 2 && bounds.every(finite) && bounds[0] <= bounds[1]) {
      const trend = bounds[0] > .01+1e-9 ? 'rising' : bounds[1] < -.01-1e-9 ? 'falling'
        : bounds[0] >= -.01-1e-9 && bounds[1] <= .01+1e-9 ? 'steady' : null;
      if (trend && trend === report.flat?.WeatherStation_PressureTrendV2) {
        result.pressure.trend = trend;
        result.pressure.trendLabel = `3h ${trend}`;
      }
    }
  }
  const rain = report.rain;
  if (rain?.schema === 'earthship-station-rain-products/v2' && rain.status === 'fresh' && available('RainFallTotal')) {
    for (const [target,key,unit,duration] of [['day','day','in'],['week','week','in'],['month','month','in'],
      ['event','event','in'],['hour','rolling_hour','in',3600000],['rate','rate_10min','in/h',600000]]) {
      const p = rain.products?.[key], start=clock(p?.start), end=clock(p?.end);
      if (p?.unit !== unit || !Number.isFinite(start) || !Number.isFinite(end)
          || (['day','week','month'].includes(target) && !(clock(p.periodValidUntil)>nowMs))
          || end < start || end > nowMs+5000 || nowMs-end >= 120000 || (duration && end-start !== duration)) continue;
      if (['day','week','month'].includes(target) && rain.recordedMethod === 'sum_accepted_continuous_receipt_increments/v1'
          && finite(p.recorded_in) && p.recorded_in>=0 && p.recorded_in<=100000) {
        result.rain['recorded'+target[0].toUpperCase()+target.slice(1)] = p.recorded_in;
      }
      if (['day','week','month'].includes(target) && finite(p.partial_lower_bound)
          && p.partial_lower_bound >= 0 && p.partial_lower_bound <= 100000) {
        result.rain['partial'+target[0].toUpperCase()+target.slice(1)] = p.partial_lower_bound;
      }
      if (finite(p.value) && finite(p.lower) && finite(p.upper) && p.lower >= 0
          && p.lower <= p.value && p.value <= p.upper && p.upper <= 100000) result.rain[target] = p.value;
    }
  }
  const fresh=FIELD_SPECS.filter(([name,role])=>role==='outdoor'&&result.current[name]!==null).length;
  const indoorFresh=FIELD_SPECS.filter(([name,role])=>role==='indoor'&&result.current[name]!==null).length;
  const declared=ownedHealth?health.sensors?.outdoor?.status:report.sensors?.outdoor?.status;
  result.outdoor.status=declared==='fresh'&&fresh?'fresh':declared==='partial'||declared==='degraded'&&fresh?'partial':'unavailable';
  result.outdoor.reason=result.outdoor.status==='fresh'?null:fresh?'partial':receptions.outdoor.length?'expired':'readings_unavailable';
  const indoorDeclared=ownedHealth?health.sensors?.indoor?.status:report.sensors?.indoor?.status;
  result.indoor.status=indoorFresh ? (indoorDeclared==='fresh'?'fresh':'partial') : 'unavailable';
  result.status = Object.values(result.current).some(value=>value!==null) || Object.values(result.rain).some(finite) ? 'partial' : 'unavailable';
  return result;
}

/** Recorded display totals never confer complete scientific interval coverage. */
export function rainPeriodText(rain, period) {
  const value=rain?.[period];
  if (finite(value) && value>=0) return `${value.toFixed(2)}″`;
  const recorded=rain?.['recorded'+period[0].toUpperCase()+period.slice(1)];
  if (finite(recorded) && recorded>=0) return recorded.toFixed(2)+'″';
  const partial=rain?.['partial'+period[0].toUpperCase()+period.slice(1)];
  return finite(partial) && partial>=0 ? `≥${partial.toFixed(2)}″ · partial` : '—';
}
