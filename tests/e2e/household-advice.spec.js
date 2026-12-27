import { test, expect } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { createHash } from 'node:crypto'
import { createTelemetryAlertPresentation } from '../../src/server/presentation/telemetryAlerts.js'
import { prepareEnergyLive } from '../../src/server/presentation/energyLive.js'
import { prepareHouseholdAdvice } from '../../src/server/presentation/householdAdvice.js'
import { installPreparedStream, publishPreparedScope } from './prepared-stream-fixture.js'

const dist = process.env.EARTHSHIP_SHARED_DIST
test.skip(!dist, 'Use playwright.advice.config.js with EARTHSHIP_SHARED_DIST set to a shared-state build')
const origin = 'https://fixture.invalid'
const issued = '2026-12-13T06:30:15Z'
const now = Date.parse(issued)
const deadline = '2026-12-13T06:45:15Z'
function sample() {
  const refs = { bundle_id: 'a'.repeat(64), input_snapshot_id: 'b'.repeat(64),
    valid_until: deadline, scenario_id: 'baseline' }
  return {
    published_at: issued, forecast: { ...refs },
    advisories: {
      ...refs, schema: 'earthship-household-advisory/v1', advisory_id: 'c'.repeat(64),
      policy_id: 'd'.repeat(64), automatic_actuation: false, evaluated_at: issued,
      reasons: ['pending_energy_policy', 'retained_baseline_comfort_comparison', 'thermal_action_effects_unqualified'],
      suggestions: [{ text: 'Indoor temperature may fall.', domains: ['thermal'] }],
      outlook: { status: 'unavailable', reason: 'reserve_policy_unset', minimum_soc_pct: 84.61,
        minimum_at: '2026-12-13T14:30:15Z', valid_until: deadline, first_cutoff_at: null,
        improvement_started_at: null, improvement_issues: [], last_valid_status: null, last_valid_issue_id: null },
    },
  }
}

function readings(soc, at) {
  const observedAt = at - 1000
  return {
    BMS_SOC: String(soc), BMS_Comms_Status: 'OK', BMS_DevicePresent: '1',
    BMS_SOC_Evidence_JSON: JSON.stringify({
      version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
      recordedAt: at, status: 'valid', reason: 'ok', observedAt, scaleObservedAt: observedAt,
      validUntil: observedAt + 120000, soc,
    }),
  }
}

function measured(soc, at) {
  return { energy: prepareEnergyLive(readings(soc, at), at).data }
}

function scopes(state, at = now) {
  const { views, energyOutlook } = prepareHouseholdAdvice(state, at)
  return {
    'household-advice-header': { text: views.all.text },
    'household-advice': { sharedAdvice: views },
    'energy-outlook': { energyOutlook },
    'thermal-model': { card: { state: 'stale' } },
  }
}

async function publish(page, state, at) {
  for (const [name, data] of Object.entries(scopes(state, at))) await publishPreparedScope(page, name, data)
}

async function contain(locator) {
  expect(await locator.evaluate(node => {
    const r = node.getBoundingClientRect()
    return r.left >= 0 && r.top >= 0 && r.width > 0 && r.height > 0 &&
      r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1 && node.scrollWidth <= node.clientWidth + 1
  })).toBe(true)
}

for (const [width,height] of [[1340,800],[1280,720]]) {
  test('shared household advice and outlook ' + width, async ({ page }, testInfo) => {
    const meta = JSON.parse(readFileSync(resolve(dist, 'build-identity.json')))
    expect(meta.sharedStateEnabled).toBe(true)
    expect(createHash('sha256').update(readFileSync(resolve(dist,'index.html'))).digest('hex')).toBe(meta.indexSha256)
    const errors = [], blocked = [], reads = new Set()
    page.on('pageerror', error => errors.push(error.message))
    await page.setViewportSize({width,height})
    await page.context().route('**/*', async route => {
      const r = route.request()
      const u = new URL(r.url())
      if (u.origin !== origin || r.method() !== 'GET') {
        blocked.push([r.method(), u.pathname])
        return route.abort()
      }
      if (u.pathname === '/' || /^\/(assets\/[\w.-]+\.(js|css)|favicon\.svg|icons\.svg)$/.test(u.pathname)) {
        return route.fulfill({ path: resolve(dist,u.pathname === '/' ? 'index.html' : u.pathname.slice(1)) })
      }
      reads.add(u.pathname)
      return route.fulfill({ status:503, json:{status:'unavailable'} })
    })
    const state = sample()
    await installPreparedStream(page, { ...scopes(state), 'energy-live': measured(89, now) })
    await page.goto(origin + '/#/home')
    const header = page.locator('button.household-advice.header')
    const details = page.locator('.household-advice-details:popover-open')
    const active = () => page.evaluate(() => window.fixturePresentationScopes())
    for (const [route, selector] of [['home','.home-grid'],['earthship','.earthship-page'],['shades','.shades-page'],['energy','.energy-grid']]) {
      await page.evaluate(route => { location.hash = '#/' + route },route)
      await expect(page.locator(selector)).toBeVisible()
      await expect(header).toHaveText('Indoor temperature may fall.')
      await header.click()
      await expect(details).toContainText('Baseline forecast · advice only')
      await expect(details).toContainText('have not been verified')
      await contain(details)
      const selected = await active()
      expect(selected.filter(name => name === 'household-advice')).toHaveLength(1)
      expect(new Set(selected).size).toBe(selected.length)
      await details.getByText('Close details').click()
      await expect(details).toHaveCount(0)
      if (route !== 'earthship') await expect.poll(active).not.toContain('household-advice')
    }
    await expect.poll(active).toContain('energy-outlook')
    await expect.poll(active).not.toContain('thermal-model')
    await expect.poll(active).toContain('energy-forecast')
    await expect.poll(active).not.toContain('forecast-daily')
    const outlook = page.locator('.energy-outlook')
    const actual = page.locator('.hero-soc')
    await expect(actual).toHaveText('SoC 89%')
    await expect(outlook).toContainText('no approved reserve target')
    await expect(outlook).toContainText('Minimum 84.6%')
    for (const [status,label] of Object.entries({
      on_track:'On track',plan_ahead:'Plan ahead',conserve:'Conserve',cutoff_risk:'Cutoff risk',actual_critical:'Critical measured battery reserve'
    })) {
      if (status === 'actual_critical') await publishPreparedScope(page,'energy-live',measured(12,now))
      const cutoff = status === 'cutoff_risk'
      Object.assign(state.advisories.outlook, { status, reason:'test_status',
        minimum_soc_pct: cutoff ? 10 : 84.61,
        first_cutoff_at: cutoff ? state.advisories.outlook.minimum_at : null })

      await publish(page,state)
      await expect(outlook.locator('strong')).toContainText(label)
      await expect(outlook).toHaveAttribute('data-status',status)
      await expect(actual).toHaveText(status === 'actual_critical' ? 'SoC 12%' : 'SoC 89%')
      if (cutoff) await expect(outlook).toContainText('First at or below 10%')
      await contain(outlook)
    }
    const longText = 'Protect essential loads. '.repeat(19).trim()
    state.advisories.suggestions = [{ text:longText, domains:['energy'] }]
    await publish(page,state)
    const alerts = createTelemetryAlertPresentation()
    const alarm = (soc, at) => alerts({ states: readings(soc, at), acquisition: { bms: at } }, { nowMs: at }).data
    await publishPreparedScope(page, 'telemetry-alerts', alarm(12, now))
    const winner = page.locator('[data-header-alert-winner] .winner-text')
    await expect(winner).toContainText('12%')
    await contain(winner)
    await header.click()
    await expect(details).toContainText('Protect essential loads.')
    await contain(details)
    await contain(winner)
    for (const cue of [actual, outlook.locator('strong'), winner]) {
      expect(await cue.evaluate(node => {
        const box = node.getBoundingClientRect()
        const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2)
        return node === top || node.contains(top)
      })).toBe(true)
    }
    await page.screenshot({path:testInfo.outputPath('critical.png')})
    await publishPreparedScope(page,'energy-live',measured(11,Date.parse(deadline)))
    await publishPreparedScope(page, 'telemetry-alerts', alarm(11, Date.parse(deadline)))
    await publish(page,state,Date.parse(deadline))
    await expect(winner).toContainText('11%')
    await expect(actual).toHaveText('SoC 11%')
    await expect(header).toHaveText('Awaiting fresh evidence')
    await expect(details).not.toContainText('Protect essential loads.')
    await expect(outlook).toContainText('Outlook unavailable')
    await expect(outlook).not.toContainText('Minimum')
    await page.keyboard.press('Escape')
    await expect.poll(active).not.toContain('household-advice')
    const renewed = sample()
    const recoveredAt = Date.parse(deadline) + 1000
    const freshUntil = new Date(recoveredAt + 15 * 60000).toISOString()
    renewed.published_at = renewed.advisories.evaluated_at = new Date(recoveredAt).toISOString()
    renewed.advisories.advisory_id = 'e'.repeat(64)
    renewed.forecast.bundle_id = renewed.advisories.bundle_id = 'f'.repeat(64)
    renewed.advisories.valid_until = renewed.forecast.valid_until = renewed.advisories.outlook.valid_until = freshUntil
    await publishPreparedScope(page,'energy-live',measured(89,recoveredAt))
    await publishPreparedScope(page, 'telemetry-alerts', alarm(89, recoveredAt))
    await publish(page,renewed,recoveredAt)
    await expect(header).toHaveText('Indoor temperature may fall.')
    await page.screenshot({path:testInfo.outputPath('recovered.png')})
    expect(blocked).toEqual([])
    expect([...reads].filter(path => /household-state|\/rest\/|household-advice|forecast/.test(path))).toEqual([])
    expect(errors).toEqual([])
  })
}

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

test('Home can show unknown charge and a windy mixed forecast without loading an icon pack', async ({ page }) => {
  const errors = [], packs = [], unexpected = []
  page.on('pageerror', error => errors.push(error.message))
  await page.context().route('**/*', async route => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.origin !== origin || request.method() !== 'GET') {
      unexpected.push([request.method(), url.pathname])
      return route.abort()
    }
    if (/^\/assets\/icons-[\w-]+\.js$/.test(url.pathname)) packs.push(url.pathname)
    if (url.pathname === '/' || /^\/(assets\/[\w.-]+\.(js|css)|favicon\.svg|icons\.svg)$/.test(url.pathname)) {
      return route.fulfill({ path: resolve(dist, url.pathname === '/' ? 'index.html' : url.pathname.slice(1)) })
    }
    return route.fulfill({ status: 503, json: { status: 'unavailable' } })
  })
  const condition = { icon: 'mdi:weather-partly-rainy', label: 'Mixed sky and precipitation',
    basis: 'daylight-mixed', wind: { icon: 'mdi:weather-windy', level: 'windy', title: 'Windy' } }
  await installPreparedStream(page, { 'forecast-daily': { days: [
    { date: '2026-12-13', label: 'Sun', condition, temperatureLabel: '45° / 26°',
      rain: { amount: '0.06 in' }, ariaLabel: 'Sunday, mixed sky, windy' },
  ] } })
  await page.goto(origin + '/#/home')
  await expect(page.locator('.batt-icon svg')).toBeVisible()
  await expect(page.locator('.forecast-day .condition-icon > svg')).toBeVisible()
  await expect(page.locator('.forecast-day .wind-badge svg')).toBeVisible()
  await expect(page.getByTestId('day-rain-amount')).toHaveText('0.06 in')
  expect(errors).toEqual([])
  expect(unexpected).toEqual([])
  expect(packs).toEqual([])
})
