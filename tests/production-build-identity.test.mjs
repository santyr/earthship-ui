import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtemp, writeFile, rm } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { buildIdentity, verifyBuildIdentity, buildIdentityPlugin } from '../src/server/buildIdentity.js'
test('build identity rejects missing, changed HTML and mismatched runtime permissions', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'earthship-identity-')); t.after(() => rm(dir, { recursive: true, force: true }))
  await writeFile(join(dir, 'index.html'), '<main>built</main>')
  await assert.rejects(verifyBuildIdentity(dir, 'maintenance'))
  await writeFile(join(dir, 'build-identity.json'), JSON.stringify(buildIdentity('maintenance', '<main>built</main>')))
  assert.equal((await verifyBuildIdentity(dir, 'maintenance')).releaseMode, 'maintenance')
  await assert.rejects(verifyBuildIdentity(dir, 'full'), /mismatch/)
  await assert.rejects(verifyBuildIdentity(dir, 'maintenance', true), /forecast mode mismatch/)
  await writeFile(join(dir, 'index.html'), '<main>changed</main>')
  await assert.rejects(verifyBuildIdentity(dir, 'maintenance'), /mismatch/)
  assert.throws(() => buildIdentity('unknown', ''), /Invalid/)
})
test('build hook records emitted HTML and fails if no index was emitted', () => {
  const plugin = buildIdentityPlugin('safe-compat'); let emitted
  plugin.generateBundle.call({ emitFile(value) { emitted = value } }, {}, { 'index.html': { type: 'asset', source: 'html' } })
  assert.deepEqual(JSON.parse(emitted.source), buildIdentity('safe-compat', 'html'))
  assert.throws(() => plugin.generateBundle({}, {}), /missing/)
})

test('shared forecast mode is bound and oversized build inputs are refused', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'earthship-shared-identity-')); t.after(() => rm(dir, { recursive: true, force: true }))
  const html = '<main>shared</main>'
  await writeFile(join(dir, 'index.html'), html)
  await writeFile(join(dir, 'build-identity.json'), JSON.stringify(buildIdentity('maintenance', html, true)))
  assert.equal((await verifyBuildIdentity(dir, 'maintenance', true)).sharedStateEnabled, true)
  await assert.rejects(verifyBuildIdentity(dir, 'maintenance', false), /mismatch/)
  await writeFile(join(dir, 'index.html'), Buffer.alloc(1048577))
  await assert.rejects(verifyBuildIdentity(dir, 'maintenance', true), /size/)
  await writeFile(join(dir, 'build-identity.json'), Buffer.alloc(4097))
  await assert.rejects(verifyBuildIdentity(dir, 'maintenance', true), /size/)
})
