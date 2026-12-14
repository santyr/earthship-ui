import { test, expect } from '@playwright/test'
import { resolve } from 'node:path'
import { installPreparedStream } from './prepared-stream-fixture.js'

const dist = process.env.EARTHSHIP_SHARED_DIST
test.skip(!dist, 'Requires built shared-state assets')
const origin = 'https://fixture.invalid'
const now = Date.parse('2026-12-13T06:30:15Z')

test('Controls route replacement cannot extend a stalled header connection', async ({ page }) => {
  const blocked = [], errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.context().route('**/*', async route => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.origin !== origin || request.method() !== 'GET') {
      blocked.push([request.method(), url.pathname])
      return route.abort()
    }
    if (url.pathname === '/' || /^\/(assets\/[\w.-]+\.(js|css)|favicon\.svg|icons\.svg)$/.test(url.pathname)) {
      return route.fulfill({ path: resolve(dist, url.pathname === '/' ? 'index.html' : url.pathname.slice(1)) })
    }
    return route.fulfill({ status: 503, json: { status: 'unavailable' } })
  })
  const label = 'openHAB connection: measured'
  const connection = { label, text: 'measured', color: '#368746' }
  await page.clock.install({ time: new Date(now) })
  await installPreparedStream(page, { 'connection-status': connection })
  await page.goto(origin + '/#/home')
  const badge = page.locator('.header .badge[role=img]')
  await expect(badge).toHaveAttribute('aria-label', label)
  await page.clock.fastForward(40000)
  await page.evaluate(() => {
    window.fixtureHoldReplay = true
    location.hash = '#/controls'
  })
  await expect.poll(() => page.evaluate(() => window.fixturePresentationScopes().includes('controls'))).toBe(true)
  await expect(badge).toHaveAttribute('aria-label', label)
  await page.clock.fastForward(5200)
  await expect(badge).toHaveAttribute('aria-label', 'openHAB connection: unavailable')
  expect(await page.evaluate(() => window.fixtureResumeReplay())).toBe(1)
  await expect(badge).toHaveAttribute('aria-label', label)
  expect(blocked).toEqual([])
  expect(errors).toEqual([])
})
