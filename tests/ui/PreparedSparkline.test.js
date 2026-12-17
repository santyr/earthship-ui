// @vitest-environment jsdom
import { cleanup, render, waitFor } from '@testing-library/svelte'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'))
const { chart, loadEcharts } = vi.hoisted(() => ({
  chart: { setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() },
  loadEcharts: vi.fn(),
}))
vi.mock('../../src/lib/charts/loadEcharts.js', () => ({ getEcharts: loadEcharts }))
import PreparedSparkline from '../../src/lib/ui/PreparedSparkline.svelte'

const init = vi.fn(() => chart)
const observe = vi.fn()
const disconnect = vi.fn()
let hidden

beforeEach(() => {
  vi.clearAllMocks()
  loadEcharts.mockReset().mockResolvedValue({ init })
  hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false)
  vi.stubGlobal('ResizeObserver', class {
    observe = observe
    disconnect = disconnect
  })
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function setHidden(value) {
  hidden.mockReturnValue(value)
  document.dispatchEvent(new Event('visibilitychange'))
}

it('updates a prepared held tail without replacing identical history coordinates', async () => {
  const points = [[100, 50], [200, null], [300, 51]]
  const first = { displayId: 'initial', points, tail: [], xAxis: { min: 100, max: 300 }, connectNulls: false }
  const view = render(PreparedSparkline, { presentation: first })
  await waitFor(() => expect(chart.setOption).toHaveBeenCalled())
  expect(chart.setOption.mock.lastCall[0].series[0]).toMatchObject({ id: 'history', data: points, connectNulls: false })
  const tail = [[300, 51], [450, 51]]
  await view.rerender({ presentation: { ...first, displayId: 'held', tail, xAxis: { min: 100, max: 450 } } })
  const [incremental, merge] = chart.setOption.mock.lastCall
  expect(merge).toBeUndefined()
  expect(incremental.xAxis.max).toBe(450)
  expect(incremental.series).toHaveLength(1)
  expect(incremental.series[0]).toMatchObject({ id: 'held-tail', data: tail })
  const extended = [...points, [500, 52]]
  await view.rerender({ presentation: { ...first, displayId: 'refreshed', points: extended } })
  const [replacement, replace] = chart.setOption.mock.lastCall
  expect(replace).toBe(true)
  expect(replacement.series[0]).toMatchObject({ id: 'history', data: extended })
  view.unmount()
  expect(chart.dispose).toHaveBeenCalledOnce()
})

it('releases the chart and observer on hide, then renders the latest prepared points once visible', async () => {
  const view = render(PreparedSparkline, {
    presentation: { displayId: 'first', points: [[1, 10]] },
  })
  await waitFor(() => expect(observe).toHaveBeenCalledOnce())
  setHidden(true)
  expect(chart.dispose).toHaveBeenCalledOnce()
  expect(disconnect).toHaveBeenCalledOnce()

  const points = [[2, 20], [3, 30]]
  await view.rerender({ presentation: { displayId: 'replacement', points } })
  expect(loadEcharts).toHaveBeenCalledOnce()
  expect(chart.setOption).toHaveBeenCalledOnce()

  setHidden(false)
  await waitFor(() => expect(observe).toHaveBeenCalledTimes(2))
  expect(chart.setOption.mock.lastCall[0].series[0]).toMatchObject({ id: 'history', data: points })
  view.unmount()
  expect(disconnect).toHaveBeenCalledTimes(2)
  expect(chart.dispose).toHaveBeenCalledTimes(2)
})

it('blocks hidden initialization and ignores a retired rendering-asset wait after return', async () => {
  let finishFirst
  loadEcharts.mockImplementationOnce(() => new Promise(resolve => { finishFirst = resolve }))
  setHidden(true)
  const view = render(PreparedSparkline, {
    presentation: { displayId: 'held', points: [[1, 10]] },
  })
  expect(loadEcharts).not.toHaveBeenCalled()

  setHidden(false)
  await waitFor(() => expect(loadEcharts).toHaveBeenCalledOnce())
  const signal = loadEcharts.mock.calls[0][0].signal
  setHidden(true)
  expect(signal.aborted).toBe(true)
  setHidden(false)
  await waitFor(() => expect(observe).toHaveBeenCalledOnce())
  finishFirst({ init })
  await Promise.resolve()
  expect(init).toHaveBeenCalledOnce()
  view.unmount()
  expect(disconnect).toHaveBeenCalledOnce()
})
