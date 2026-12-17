// Bounded transport only. The envelope is a prepared chart, never persistence
// rows. Its server lease governs withdrawal, not domain/source interpretation.
export class ChartResponseError extends Error {}

export async function fetchPreparedChart({ chart, hours, width, kind = 'inline', signal, fetchImpl = fetch, monotonic = () => performance.now() }) {
  if (!['inline', 'modal', 'solar'].includes(kind)) throw new ChartResponseError('Invalid chart transport')
  const started=monotonic()
  const response = await fetchImpl(`/api/charts/v1/${kind}?${new URLSearchParams({ chart, hours, width })}`, { signal, cache: 'no-store' })
  if (!response.ok || !response.body) {
    if (response.body) void response.body.cancel().catch(() => {})
    throw Error('History unavailable')
  }
  const leaseMs=Number(response.headers.get('X-Earthship-Chart-Lease-Ms'))
  if (!Number.isInteger(leaseMs) || leaseMs < 1 || leaseMs > 30000) {
    void response.body.cancel().catch(() => {})
    throw new ChartResponseError('Invalid chart lease')
  }
  const reader = response.body.getReader(), chunks = []
  const byteLimit = kind === 'solar' ? 32768 : 524288
  let bytes = 0
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      bytes += value.byteLength
      if (bytes > byteLimit) throw new ChartResponseError('Chart response exceeds bound')
      chunks.push(value)
    }
  } catch (error) {
    void reader.cancel().catch(() => {})
    throw error
  } finally {
    reader.releaseLock()
  }
  const body = new Uint8Array(bytes)
  let offset = 0
  for (const chunk of chunks) { body.set(chunk, offset); offset += chunk.byteLength }
  let result
  try { result = JSON.parse(new TextDecoder().decode(body)) }
  catch (cause) { throw new ChartResponseError('Invalid chart JSON', { cause }) }
  const states = kind === 'modal' ? ['ready', 'empty', 'partial-error', 'error'] : ['ready', 'empty']
  if (result?.schema !== `earthship-${kind}-history/v1` || result.chart !== chart || result.hours !== hours || result.width !== width
      || !/^[a-f0-9]{64}$/.test(result.displayId) || !states.includes(result.data?.state) ) throw new ChartResponseError('Invalid chart response')
  const remaining=leaseMs-Math.max(0,monotonic()-started)
  if(remaining<=0)throw new ChartResponseError('Chart lease expired in transit')
  return {...result,leaseMs:remaining}
}
