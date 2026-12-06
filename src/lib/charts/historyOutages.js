export const BRIEF_CHART_INTERRUPTION_MS = 120000

export function visibleHistoryOutages(gaps) {
  return gaps.filter(gap => gap.through === null || gap.through - gap.from > BRIEF_CHART_INTERRUPTION_MS)
}

export function insideHistoryOutage(gaps, time) {
  return gaps.some(gap => time > gap.from && time < (gap.through ?? Infinity))
}

export function crossesHistoryOutage(gaps, previous, current) {
  return gaps.some(gap => previous < (gap.through ?? Infinity) && current > gap.from)
}
