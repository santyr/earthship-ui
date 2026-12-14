import base from './playwright.config.js'
import { defineConfig } from '@playwright/test'

// Run only against an already built shared-state release. No development server.
export default defineConfig({
  testDir: 'tests/e2e', testMatch: 'transport-deadline.spec.js',
  workers: 1, timeout: 17000, expect: { timeout: 2000 },
  use: { ...base.use, ...base.projects.find(project => project.name === 'sensors').use },
})
