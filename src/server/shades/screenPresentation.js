import { prepareManualTargets } from './manualTargets.js'
import { percentageInput, percentageAdjustments } from '../presentation/inputConstraints.js'
import { emptyShadeInstallation, hasInstallationMapping, validateShadeInstallation, manualShadeTargets } from '../../lib/shades/installation.js'
import { SHADE_GROUPS, SHADE_VIEWS, SHADE_COUNT, shadePresentation, shadeGroupPresentation, shadePreviewEnabled } from '../../lib/shades/catalog.js'
import { nextShadeObservationEvaluation } from '../../lib/shades/observation.js'
import { officeHallwayTemperature } from '../../lib/thermal/officeHallwayTemperature.js'
const tints = ['#63889a', '#78876d', '#807591', '#947e68', '#6b8590']
const mixedPosition = (slots, positions) => slots.length && slots.every(slot => positions[slot.number - 1] === positions[slots[0].number - 1]) ? positions[slots[0].number - 1] : null
// One instance belongs to the existing shade server: a witnessed mapping cannot
// later become simulation merely because acquisition/validation fails.
export function createShadeScreenPresentation({ initialInstallation = null } = {}) {
  let lastInstallation = validateShadeInstallation(initialInstallation) ?? emptyShadeInstallation(), mappedSeen = hasInstallationMapping(initialInstallation)
  return ({ installationRaw, states = {}, providers = {}, connected = false, previewPositions = null, previewConnected = false }, { nowMs = Date.now() } = {}) => {
    if (!Number.isSafeInteger(nowMs) || nowMs < 0) throw Error('Invalid shade presentation clock')
    if (hasInstallationMapping(installationRaw)) mappedSeen = true
    const installation = validateShadeInstallation(installationRaw)
    if (installation) lastInstallation = installation
    const slots = lastInstallation.slots, available = Boolean(installation)
    const preview = !mappedSeen && shadePreviewEnabled(slots)
    const positions = previewPositions === null ? Array(SHADE_COUNT).fill(50) : previewPositions
    if (!Array.isArray(positions) || positions.length !== SHADE_COUNT || positions.some(value => !Number.isInteger(value) || value < 0 || value > 100)) throw Error('Invalid shade preview projection')
    const connection = connected ? 'live' : 'offline'
    const observations = new Map(slots.map(slot => [slot.number, shadePresentation(slot, states, connection, nowMs, providers)]))
    const group = members => {
      const display = shadeGroupPresentation(members, states, connection, nowMs, providers)
      const open = preview ? mixedPosition(members, positions) : display.openPercent
      return { state: preview ? open === null ? 'mixed' : 'preview' : display.state,
        label: preview ? 'Local preview' : display.label, openPercent: open,
        positionLabel: open === null ? '—' : `${open}%`, closedPercent: open === null ? 0 : 100 - open,
        caption: preview ? open === null ? 'mixed' : 'preview' : display.state === 'mixed' ? 'mixed' : open === null ? 'unknown' : 'reported open',
        ariaValueText: preview && open === null ? 'Mixed preview positions; adjust to set group' : `${open ?? 0}% open${preview ? ' in local preview' : ''}` }
    }
    let next = nowMs + 15000
    for (const slot of slots) {
      const deadline = nextShadeObservationEvaluation(slot, states, nowMs)
      if (deadline !== null) next = Math.min(next, deadline)
    }
    const bedroom = connected ? officeHallwayTemperature(states.Weather_Temperature_Evidence_JSON, nowMs) : null
    // The existing temperature validator determines availability; only its
    // original validUntil is used to schedule withdrawal of a qualified value.
    if (bedroom !== null) {
      const expiry = Date.parse(JSON.parse(states.Weather_Temperature_Evidence_JSON).records.bedroom.validUntil)
      next = Math.min(next, expiry)
    }
    const targets = available ? manualShadeTargets(installation) : []
    const data = { schema: 'earthship-shades-screen-presentation/v1', previewMode: preview,
      percentageInput: percentageInput(), percentageAdjustments: percentageAdjustments(),
      installationAvailable: available, contextId: lastInstallation.contextId,
      countsLabel: `${SHADE_COUNT} planned · ${slots.filter(slot => slot.positionItem && slot.availabilityItem && slot.stateItem).length} mapped · ${[...observations.values()].filter(value => value.state === 'reported').length} reporting`,
      releaseLabel: preview ? `${previewConnected ? 'Shared' : 'Local'} preview only · no shade commands` : targets.length ? 'Manual requests available · automatic actuation disabled' : 'Observation only · manual control not released',
      views: SHADE_VIEWS.map(view => ({ id: view.id, label: view.label, rooms: [...view.rooms] })),
      all: group(slots),
      groups: SHADE_GROUPS.map(room => {
        const members = slots.filter(slot => slot.room === room.id)
        return { id: room.id, label: room.label, countLabel: `${members.length} shades`, groupLabel: `All ${members.length}`, columns: members.length + 1,
          members: members.map(slot => slot.number), display: group(members),
          temperatureLabel: room.temperatureRole === 'bedroom_sensor' ? `Mushrooms temperature ${bedroom === null ? 'unavailable' : `${bedroom.toFixed(1)} °F`}`
            : room.temperatureRole === 'unavailable' ? 'Zone temperature pending' : 'Hallway temperature reference' }
      }),
      slots: slots.map(slot => {
        const display = observations.get(slot.number), open = preview ? positions[slot.number - 1] : display.openPercent
        const known = display.state === 'last_known' ? 100 - display.lastKnownPosition : undefined
        return { number: slot.number, numberLabel: String(slot.number).padStart(2, '0'), label: slot.label, room: slot.room,
          tint: tints[(slot.number - 1) % tints.length], state: preview ? 'preview' : display.state,
          ariaLabel: `${slot.label}: ${preview ? 'Local preview' : display.label}`, title: preview ? 'Synthetic preview; no motor evidence' : display.label,
          statusLabel: preview ? 'PREVIEW' : display.state === 'reported' ? 'REPORT' : 'PENDING',
          positionLabel: open === undefined ? known === undefined ? '—' : `${known}%` : `${open}%`,
          caption: preview ? 'preview' : known !== undefined ? 'last known' : display.state === 'unmapped' ? 'unmapped' : open === undefined ? 'unknown' : 'reported open',
          openPercent: open ?? null, closedPercent: open === undefined ? 0 : 100 - open,
          requestedLabel: !preview && display.requestedTarget !== null && display.requestedTarget !== undefined
            ? `Requested ${typeof display.requestedTarget === 'number' ? `${100 - display.requestedTarget}%` : display.requestedTarget}` : null,
          ariaValueText: open === undefined ? 'Current position unavailable' : `${open}% open${preview ? ' in local preview' : ''}` }
      }),
      previewTargets: [{ id: 'all', label: `All ${SHADE_COUNT} shades`, slots },
        ...SHADE_GROUPS.map(room => ({ id: room.id, label: `${room.label} (all ${room.last - room.first + 1})`, slots: slots.filter(slot => slot.room === room.id) })),
        ...slots.map(slot => ({ id: `shade-${slot.number}`, label: slot.label, slots: [slot] }))].map(target => ({ id: target.id, label: target.label,
          members: target.slots.map(slot => slot.number), openPercent: preview ? mixedPosition(target.slots, positions) : null })),
      manualTargets: prepareManualTargets(lastInstallation, targets),
    }
    if (Buffer.byteLength(JSON.stringify(data)) > 32768) throw Error('Shade presentation exceeds bound')
    return { data, nextEvaluationAt: next, validUntil: new Date(next).toISOString(), provenance: {
      installationContextId: lastInstallation.contextId, installationAvailable: available, mappingObserved: mappedSeen, automaticActuation: false,
      observations: slots.map(slot => { const value = observations.get(slot.number); return { slot: slot.number,
        observedAtMs: value.observedAtMs ?? null, observationId: value.observationId ?? null, adapterSession: value.adapterSession ?? null, sourceGeneration: value.sourceGeneration ?? null } }),
    } }
  }
}
