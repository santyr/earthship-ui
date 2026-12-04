// @vitest-environment jsdom
import { render, waitFor } from '@testing-library/svelte'
import { expect, it, vi } from 'vitest'

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'))
const chart = vi.hoisted(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }))
vi.mock('../../src/lib/charts/loadEcharts.js', () => ({ getEcharts: async () => ({ init: () => chart }) }))
import PreparedSparkline from '../../src/lib/ui/PreparedSparkline.svelte'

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
