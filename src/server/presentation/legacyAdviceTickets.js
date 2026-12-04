import { randomUUID } from 'node:crypto'
import { buildAdviceInteraction } from './legacyAdviceRequests.js'
const uuid = value => typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(value)
const fail = (message, status = 409) => Object.assign(Error(message), { status })
export function createLegacyAdviceTickets({ source, commit, now = Date.now, idFactory = randomUUID }) {
  const records = new Map(); let closed = false, preparing = 0, active = 0
  function prune() { for (const [id, record] of records) if (!record.pending && !record.reading && record.until <= now()) records.delete(id) }
  function requireOpen() { if (closed) throw fail('Advice interactions closed',503); prune() }
  function find(id) { requireOpen(); if (!uuid(id) || !records.has(id)) throw fail('Advice interaction expired',404); return records.get(id) }
  const view = record => ({ schema: 'earthship-advice-interaction/v1', ticketId: record.id, phase: record.phase, notice: record.notice,
    leaseMs: Math.min(5000, Math.max(1, record.until - now())), automaticActuation: false, humanRecordOnly: true })
  return {
    async prepare(input) {
      requireOpen()
      if (records.size + preparing >= 64 || preparing >= 8) throw fail('Advice preparation capacity unavailable',503)
      preparing++
      try {
        const id = idFactory(), at = now()
        if (!uuid(id) || records.has(id)) throw fail('Advice identity unavailable',503)
        buildAdviceInteraction(input, await source(), { nowMs: now(), eventId: id })
        if (closed || now() >= at + 30000 || records.has(id)) throw fail('Advice preparation unavailable')
        const record = { id, input: structuredClone(input), admitUntil: at + 30000, until: at + 30000, phase: 'prepared', notice: 'Awaiting explicit submission', pending: null }
        records.set(id,record); return view(record)
      } finally { preparing-- }
    },
    submit(id) {
      const record = find(id)
      if (record.pending) return record.pending
      if (record.phase !== 'prepared') return Promise.resolve(view(record))
      if (active >= 8) throw fail('Advice interaction capacity unavailable',503)
      active++;record.phase='pending';record.notice='Saving human record · outcome not confirmed';record.until=now()+900000
      record.pending=Promise.resolve().then(async()=>{
        let request
        try {
          const input=await source()
          if (closed || now() >= record.admitUntil) throw fail('Advice admission expired')
          request=buildAdviceInteraction(record.input,input,{nowMs:now(),eventId:record.id})
        } catch { record.phase='rejected';record.notice='Advice changed or is unavailable. No record was submitted.';return view(record) }
        record.request=request
        try {
          const result=await commit(request.path,request.value)
          if (result?.status===200) {record.phase='confirmed';record.notice=request.notice}
          else if (result?.status>=400 && result.status<500 || result?.status===507) {record.phase='rejected';record.notice='Human record was not accepted; refresh advice.'}
          else {record.phase='unknown';record.notice='Record outcome unknown. No retry was sent.'}
        } catch {record.phase='unknown';record.notice='Record outcome unknown. No retry was sent.'}
        return view(record)
      }).finally(()=>{active--;record.pending=null})
      return record.pending
    },
    read(id) {
      const record=find(id)
      if(record.phase!=='unknown'||!record.request)return view(record)
      if(!record.reading)record.reading=Promise.resolve().then(async()=>{
        let input;try{input=await source()}catch{if(closed||record.until<=now())throw fail('Advice interaction expired',404);return view(record)}
        if(closed||record.until<=now())throw fail('Advice interaction expired',404)
        const value=record.request.value
        const retained=record.request.path.endsWith('feedback')
          ? input.events?.some(event=>event.origin==='operator'&&Object.keys(value).every(key=>event[key]===value[key]))
          : input.declarations?.some(row=>row.revision===value.event_id&&row.target===value.target&&row.kind===value.kind&&row.value===value.value)
        if(retained){record.phase='confirmed';record.notice=record.request.notice}
        return view(record)
      }).finally(()=>{record.reading=null})
      return record.reading
    },
    close() {closed=true;records.clear()},
    get statistics() {prune();return {retained:records.size,preparing,active,closed}},
  }
}
