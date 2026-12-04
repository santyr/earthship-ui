import { INLINE_CHART_IDS, isInlineBitcoinChart } from './inlineHistory.js'

export function createInlineHistoryHttp({ owner }) {
  return createRegisteredChartHttp({ owner, path: '/api/charts/v1/inline', chartIds: INLINE_CHART_IDS,
    allowed: (chart, hours) => !isInlineBitcoinChart(chart) || hours === 24 })
}

export function createRegisteredChartHttp({ owner, path, chartIds, allowed = () => true }) {
  if (!/^\/api\/charts\/v1\/[a-z-]+$/.test(path) || !Array.isArray(chartIds) || chartIds.length > 32) throw Error('Invalid registered chart route')
  const responses = new Set()
  let closed = false
  async function middleware(req, res, next) {
    if ((req.url || '').split('?')[0] !== path) return next()
    res.setHeader('Cache-Control', 'no-store')
    if (req.method !== 'GET') { res.statusCode = 405; res.setHeader('Allow', 'GET'); res.end(); return }
    if (closed || responses.size >= 32) { res.statusCode = 503; res.end(); return }
    let query
    try {
      if (req.url.length > 512) throw Error('Request bound')
      query = new URL(req.url, 'http://household.invalid').searchParams
      if ([...query.keys()].length !== 3 || ['chart', 'hours', 'width'].some(key => query.getAll(key).length !== 1)
          || !/^\d{1,3}$/.test(query.get('hours')) || !/^\d{1,4}$/.test(query.get('width'))
          || !chartIds.includes(query.get('chart'))
          || !allowed(query.get('chart'), Number(query.get('hours')))
          || ![4, 24, 168, 720].includes(Number(query.get('hours')))
          || Number(query.get('width')) < 1 || Number(query.get('width')) > 2048) throw Error('Invalid request')
    } catch { res.statusCode = 400; res.end(); return }
    responses.add(res)
    let workDone=false,responseDone=false
    const release=()=>{if(workDone&&responseDone){responses.delete(res);res.off('close',finished);res.off('error',finished);res.off('finish',finished)}}
    const finished=()=>{responseDone=true;release()}
    res.once('close',finished);res.once('error',finished);res.once('finish',finished)
    try {
      const {wire,leaseMs} = await owner.readWithLease({ chart: query.get('chart'), hours: Number(query.get('hours')), width: Number(query.get('width')) })
      if (closed || res.destroyed) return
      if(!Number.isInteger(leaseMs)||leaseMs<1||leaseMs>30000||typeof wire!=='string'||Buffer.byteLength(wire)>524288)throw Error('Invalid chart response lease')
      res.setHeader('X-Earthship-Chart-Lease-Ms',String(leaseMs))
      res.setHeader('Content-Type', 'application/json; charset=utf-8')
      res.end(wire)
    } catch {
      if (!closed && !res.destroyed) { res.statusCode = 503; res.setHeader('Retry-After', '5'); res.end() }
    } finally { workDone=true;release() }
  }
  return { middleware, close() { closed = true; for (const res of responses) res.destroy() },
    get statistics() { return { active: responses.size, closed } } }
}
