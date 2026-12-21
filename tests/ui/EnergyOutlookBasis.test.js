// @vitest-environment jsdom
import { render, cleanup } from '@testing-library/svelte'
import { it, expect, afterEach, vi } from 'vitest'
vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'))
import EnergyOutlook from '../../src/lib/ui/EnergyOutlook.svelte'

afterEach(cleanup)
it('renders the server basis and withdraws it with the presentation', async () => {
  const presentation = { status: 'conserve', label: 'Conserve', glyph: '●',
    minimumLabel: 'Minimum 28% · Thu, 5:00 AM MST', basisLabel: 'Absorption. Charge completion unknown.' }
  const { container, rerender } = render(EnergyOutlook, { presentation })
  expect(container.textContent).toContain(presentation.basisLabel)
  expect(container.textContent).toContain(presentation.minimumLabel)
  expect(container.textContent).toContain('Conserve')
  expect(container.querySelector('summary').textContent).toBe('Forecast basis')
  await rerender({ presentation: null })
  expect(container.textContent).toContain('Outlook unavailable')
  expect(container.textContent).not.toContain('Absorption')
  expect(container.textContent).not.toContain('28%')
})
