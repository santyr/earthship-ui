// Core failures withdraw the forecast. Optional report failures withdraw only
// those supplements, whose own reader already enforces bounds and receipts.
export function createForecastInputsReader({ coreReader, supplementReader, readThermalPerformance, readMultidayCutoff }) {
  let pending = null, closed = false
  return {
    onChange: notify => coreReader.onChange?.(notify),
    read() {
      if (closed) return Promise.reject(Error('Forecast input reader closed'))
      if (pending) return pending
      pending = Promise.resolve().then(async () => {
        try {
          const [core, supplements, thermal] = await Promise.allSettled([
            Promise.resolve().then(() => coreReader.read()),
            Promise.resolve().then(() => supplementReader.read()),
            ...(readThermalPerformance ? [Promise.resolve().then(readThermalPerformance)] : []),
          ])
          if (closed || core.status !== 'fulfilled') throw Error('Core forecast unavailable')
          const cutoff = readMultidayCutoff ? await Promise.resolve().then(() => readMultidayCutoff(core.value)).catch(() => null) : null
          if (closed) throw Error('Forecast input reader closed')
          return { core: core.value, supplements: supplements.status === 'fulfilled' ? supplements.value : {},
            ...(readMultidayCutoff ? { cutoff } : {}),
            ...(thermal ? { thermalPerformance: thermal.status === 'fulfilled' ? thermal.value : null } : {}) }
        } finally { pending = null }
      })
      return pending
    },
    close() { closed = true; coreReader.close(); supplementReader.close() },
  }
}
