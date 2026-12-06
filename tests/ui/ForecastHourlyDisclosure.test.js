// @vitest-environment jsdom
import { fireEvent, render, waitFor } from '@testing-library/svelte'
import { expect, it, vi } from 'vitest'

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'))
const source = vi.hoisted(() => ({ subscribe: vi.fn(), unsubscribe: vi.fn(), emit: null }))
vi.mock('../../src/lib/presentation/state.js', () => ({
  presentationScope: name => ({ subscribe: listener => {
    source.subscribe(name)
    source.emit = listener
    listener({ connection: 'connecting', snapshot: null })
    return source.unsubscribe
  } }),
}))
import ForecastHourlyDisclosure from '../../src/lib/ui/ForecastHourlyDisclosure.svelte'

it('mounts only the current hourly rows while the disclosure is open', async () => {
  const view = render(ForecastHourlyDisclosure, { hours: [{ label: '9:00 AM · 42°F' }] })
  const details = view.container.querySelector('details')
  expect(view.queryByText('9:00 AM · 42°F')).toBeNull()
  details.open = true
  await fireEvent(details, new Event('toggle'))
  await waitFor(() => expect(view.getByText('9:00 AM · 42°F')).toBeTruthy())
  await view.rerender({ hours: [{ label: '9:00 AM · 44°F' }] })
  expect(view.queryByText('9:00 AM · 42°F')).toBeNull()
  expect(view.getByText('9:00 AM · 44°F')).toBeTruthy()
  details.open = false
  await fireEvent(details, new Event('toggle'))
  await waitFor(() => expect(view.queryByText('9:00 AM · 44°F')).toBeNull())
  expect(view.getByText('Hourly forecast')).toBeTruthy()
  view.unmount()
})

it('subscribes only for an open day and never mixes a different forecast bundle into that day', async () => {
  const date = '2026-12-04'
  const view = render(ForecastHourlyDisclosure, { hourlyScope: 'shared-weather-hour-0', date, bundleId: 'first' })
  const details = view.container.querySelector('details')
  expect(source.subscribe).not.toHaveBeenCalled()
  details.open = true
  await fireEvent(details, new Event('toggle'))
  await waitFor(() => expect(source.subscribe).toHaveBeenCalledWith('shared-weather-hour-0'))
  expect(view.getByText('Waiting for hourly forecast…')).toBeTruthy()
  const report = bundleId => ({ connection: 'connected', snapshot: { data: {
    date, bundleId, hours: [{ label: '9:00 AM · 42°F' }],
  } } })
  source.emit(report('previous'))
  await waitFor(() => expect(view.getByText('Hourly forecast unavailable.')).toBeTruthy())
  expect(view.queryByText('9:00 AM · 42°F')).toBeNull()
  source.emit(report('first'))
  await waitFor(() => expect(view.getByText('9:00 AM · 42°F')).toBeTruthy())
  await view.rerender({ hourlyScope: 'shared-weather-hour-0', date, bundleId: 'later' })
  expect(view.queryByText('9:00 AM · 42°F')).toBeNull()
  details.open = false
  await fireEvent(details, new Event('toggle'))
  await waitFor(() => expect(source.unsubscribe).toHaveBeenCalledOnce())
  expect(view.queryByRole('status')).toBeNull()
  view.unmount()
})
