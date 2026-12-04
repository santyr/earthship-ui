// @vitest-environment jsdom
import { fireEvent, render, waitFor } from '@testing-library/svelte'
import { expect, it, vi } from 'vitest'

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'))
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
