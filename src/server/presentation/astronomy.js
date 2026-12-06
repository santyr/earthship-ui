import { nativeCurrentSkyContext, nativeDaylightText, nativeSeasonLabel, nativeCurrentMoon, isCurrentAstroItem, siteTimeLabel, ASTRO_EVIDENCE_ITEMS, ASTRO_SITE_TIMEZONE } from '../../lib/weather/astroPresentation.js'
import { outdoorConditionIcon } from '../../lib/ui/homeCardState.js'
import { skyIconColor } from '../../lib/ui/wmo.js'
import { nextHistoryDay } from './outdoorExtrema.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'

export const ASTRONOMY_DISPLAY_ITEMS = ['SkyConditionIcon', 'SunPhaseIcon', 'MoonPhaseicon']
const displayIcon = raw => typeof raw === 'string' && raw && !['NULL', 'UNDEF'].includes(raw) ? raw : null
const monthDay = new Intl.DateTimeFormat('en-US',{ timeZone:ASTRO_SITE_TIMEZONE, month:'short', day:'numeric' })
const currentAstronomyWindowMs = 5 * 60000
const mainUiSunNames = ['Sun_SunPhaseName','Sun_Position_Elevation','Sun_Azimuth']
const mainUiCard = (title,label,icon,color,subtitle=null) => ({title,label,icon,color,subtitle})
function angle(raw,low,high) {
  const matched = /^([+-]?\d+(?:\.\d+)?)(?: °)?$/.exec(raw??'')
  const value = matched ? Number(matched[1]) : NaN
  return value >= low && value <= high ? Math.round(value) : null
}
function moonIllumination(raw) {
  const matched = /^(\d+(?:\.\d+)?)(?: (one|%))?$/.exec(raw??'')
  if (!matched) return null
  const percent = Number(matched[1]) * (matched[2] === '%' ? 1 : 100)
  return percent >= 0 && percent <= 100 ? `${Math.round(percent)}% illuminated` : null
}
function mainUiAstronomy(context, sky, moonIcon, moonLabel) {
  const {states,evidence,sunOnline,moonOnline,now} = context
  const sun = name => sunOnline && isCurrentAstroItem(context,name) && evidence[name].lastKnown + currentAstronomyWindowMs > now ? states[name] : null
  const phase = sun('Sun_SunPhaseName')
  const knownPhase = phase && !['NULL','UNDEF','UNKNOWN'].includes(phase) && /^[A-Z]+(?:_[A-Z]+)*$/.test(phase)
  const sunPhase = knownPhase ? phase.replace(/_/g,' ') : 'Unavailable'
  const elevation = angle(sun('Sun_Position_Elevation'),-90,90), azimuth = angle(sun('Sun_Azimuth'),0,360)
  const sunPosition = elevation === null || azimuth === null ? null : `Elevation ${elevation}° · Azimuth ${azimuth}°`
  const illumination = moonOnline && isCurrentAstroItem(context,'Moon_MoonIllumination') ? moonIllumination(states.Moon_MoonIllumination) : null
  const fullAt = moonOnline && isCurrentAstroItem(context,'Moon_FullMoon') ? parseSourceTimestamp(states.Moon_FullMoon, 8640000000000000) : null
  const full = fullAt !== null && fullAt >= now && fullAt - now < 40 * 86400000 ? `Full ${monthDay.format(fullAt)}` : null
  const daylight = nativeDaylightText(context,{decimalHours:true})
  return [
    mainUiCard('Sun',sunPhase,knownPhase ? displayIcon(states.SunPhaseIcon) : null,phase === 'DAYLIGHT' ? 'yellow' : phase?.includes('NIGHT') ? 'purple' : 'orange',sunPosition),
    mainUiCard('Sunrise',sky.sunrise ? siteTimeLabel(sky.sunrise,'en-US',{shortMeridiem:false}) : 'Unavailable','iconify:mdi:weather-sunset-up','yellow'),
    mainUiCard('Sunset',sky.sunset ? siteTimeLabel(sky.sunset,'en-US',{shortMeridiem:false}) : 'Unavailable','iconify:mdi:weather-sunset-down','orange',daylight === '—' ? null : `Daylight ${daylight}`),
    mainUiCard('Moon',moonLabel === '—' ? 'Unavailable' : moonLabel,moonIcon,'lightblue',[illumination,full].filter(Boolean).join(' · ') || null),
    mainUiCard('Season',nativeSeasonLabel(context),null,'gray'),
  ]
}

// Input evidence must be the original atomically acquired Item state/clock
// pairs, accepted by sourceEvidence. Acquisition time is never a substitute.
export function prepareAstronomy({ states, evidence, sunOnline, moonOnline, connected, metadata = {} }, { nowMs = Date.now() } = {}) {
  if (!states || !evidence || [...ASTRO_EVIDENCE_ITEMS, ...ASTRONOMY_DISPLAY_ITEMS].some(name => states[name] != null && (typeof states[name] !== 'string' || states[name].length > 128))) throw Error('Invalid bounded astronomy input')
  const context = { states, evidence, sunOnline, moonOnline, connected, now: nowMs }
  const sky = nativeCurrentSkyContext(context)
  const icon = outdoorConditionIcon(states.SkyConditionIcon, sky)
  let nextEvaluationAt = nextHistoryDay(nowMs)
  for (const value of [sky.sunrise, sky.sunset]) {
    const at = Date.parse(value)
    if (Number.isFinite(at) && at > nowMs) nextEvaluationAt = Math.min(nextEvaluationAt, at)
  }
  for(const name of mainUiSunNames) {
    const until=evidence[name]?.lastKnown + currentAstronomyWindowMs
    if(Number.isFinite(until)&&until>nowMs) nextEvaluationAt=Math.min(nextEvaluationAt,until)
  }
  const moonIcon = nativeCurrentMoon(context)
  const phaseName = moonIcon === 'mdi:weather-night' ? null : states.Moon_MoonPhaseName
  const moonLabel = !phaseName || phaseName === 'NULL' || phaseName === 'UNDEF' ? '—' : phaseName.replace(/_/g, ' ').toLowerCase().replace(/\b\w/g, c => c.toUpperCase())
  return {
    data: { sunPhaseIcon: connected ? displayIcon(states.SunPhaseIcon) : null, moonPhaseIcon: connected ? displayIcon(states.MoonPhaseicon) : null, skyIcon: icon, skyColor: skyIconColor(icon) ?? 'currentColor', moonIcon,
      moonLabel, daylightTitle: `Estimated direct sunlight above local terrain, at five-minute resolution. Astronomical daylight: ${nativeDaylightText(context)}. Terrain is a map estimate.`,
      daylightLabel: nativeDaylightText(context), seasonLabel: nativeSeasonLabel(context), mainUiAstronomy:mainUiAstronomy(context,sky,moonIcon,moonLabel) },
    provenance: { sunOnline, moonOnline, connected, displayMetadata: metadata,
      sourceClocks: Object.fromEntries(ASTRO_EVIDENCE_ITEMS.map(name => [name, { observedAt: Number.isFinite(evidence[name]?.lastKnown) ? evidence[name].lastKnown : null, available: evidence[name]?.available === true, conflicted: evidence[name]?.conflicted === true }])) },
    nextEvaluationAt,
  }
}
