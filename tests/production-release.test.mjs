import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtemp, mkdir, writeFile, readFile, readdir, chmod, rm, lstat } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { createHash } from 'node:crypto'
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { prepareProductionRelease, verifyProductionRelease } from '../scripts/production-release.mjs'
import { buildIdentity } from '../src/server/buildIdentity.js'
const hash = bytes => createHash('sha256').update(bytes).digest('hex')
async function writable(directory) {
  await chmod(directory, 0o700)
  for (const entry of await readdir(directory, { withFileTypes: true })) if (entry.isDirectory()) await writable(join(directory, entry.name))
}
async function fixture(t) {
  const dir = await mkdtemp(join(tmpdir(), 'earthship-release-'))
  t.after(async () => { await writable(dir); await rm(dir, { recursive: true, force: true }) })
  const root = join(dir, 'source'), build = join(dir, 'built'), dest = join(dir, 'release')
  for (const path of ['scripts', 'src', 'node_modules/fixture-runtime']) await mkdir(join(root, path), { recursive: true })
  await mkdir(join(build, 'assets'), { recursive: true })
  await writeFile(join(root, 'package.json'), '{"type":"module"}')
  await writeFile(join(root, 'scripts/serve-production.mjs'), "import {value} from '../src/runtime.js'; console.log(JSON.stringify(value))\n")
  await writeFile(join(root, 'src/runtime.js'), "import value from 'fixture-runtime'; export {value}\n")
  await writeFile(join(root, 'node_modules/fixture-runtime/package.json'), '{"name":"fixture-runtime","type":"module","exports":{"import":"./index.mjs","require":"./index.cjs"}}')
  await writeFile(join(root, 'node_modules/fixture-runtime/index.mjs'), "import value from './index.cjs'; export default value")
  await writeFile(join(root, 'node_modules/fixture-runtime/index.cjs'), "module.exports=require('./value.json')")
  await writeFile(join(root, 'node_modules/fixture-runtime/value.json'), '{"value":3}')
  await writeFile(join(root, '.env'), 'PRIVATE_CONFIGURATION=never-package-this')
  await writeFile(join(root, 'unrelated.txt'), 'never-package-this')
  await writeFile(join(root, 'src/App.svelte'), '<main>Prepared</main>')
  const html = '<script src="/assets/ui.js"></script>', chunk = 'console.log("prepared")'
  await writeFile(join(build, 'index.html'), html)
  await writeFile(join(build, 'assets/ui.js'), chunk)
  await writeFile(join(build, 'build-identity.json'), JSON.stringify(buildIdentity('safe-compat', html, true)))
  const audit = { schema: 'earthship-browser-build-boundary/v1', forbidden: [], releaseMode: 'safe-compat', sharedStateEnabled: true,
    sourceSha256: { 'src/App.svelte': hash('<main>Prepared</main>') }, chunks: [{ file: 'assets/ui.js', sha256: hash(chunk) }], files: {} }
  for (const name of ['index.html', 'build-identity.json', 'assets/ui.js']) {
    const bytes = await readFile(join(build, name)); audit.files[name] = { bytes: bytes.length, sha256: hash(bytes) }
  }
  const auditPath = join(dir, 'audit.json'), nodeExecutable = join(dir, 'node')
  await writeFile(auditPath, JSON.stringify(audit)); await writeFile(nodeExecutable, 'pinned-runtime-fixture')
  return { sourceRoot: root, buildDirectory: build, destination: dest, auditPath, nodeExecutable, sourceRevision: 'fixture-revision' }
}
async function frameworkFixture(t) {
  const options = await fixture(t), audit = JSON.parse(await readFile(options.auditPath, 'utf8'))
  const runtime = 'fixture Svelte event runtime', adapter = 'fixture source-pinned lifecycle adapter', config = 'fixture production build configuration'
  await mkdir(join(options.sourceRoot, 'node_modules/svelte/src/internal/client/dom/elements'), { recursive: true })
  const metadata = '{"name":"svelte","version":"5.56.6"}'
  await writeFile(join(options.sourceRoot, 'node_modules/svelte/package.json'), metadata)
  await writeFile(join(options.sourceRoot, 'node_modules/svelte/src/internal/client/dom/elements/events.js'), runtime)
  await writeFile(join(options.sourceRoot, 'scripts/svelte-event-lifecycle.mjs'), adapter)
  await writeFile(join(options.sourceRoot, 'vite.config.js'), config)
  audit.buildToolSha256 = { 'vite.config.js': hash(config), 'scripts/svelte-event-lifecycle.mjs': hash(adapter) }
  audit.frameworkLifecycle = { schema: 'earthship-framework-event-lifecycle/v1', package: 'svelte', version: '5.56.6', originalPackageMetadataSha256: hash(metadata),
    originalSourceSha256: hash(runtime), adapterSha256: hash(adapter), applied: true,
    maximumPendingReleaseTasks: 1, originalInstalledPackageChanged: false }
  const raw = JSON.stringify(audit.frameworkLifecycle)
  await writeFile(join(options.buildDirectory, 'framework-lifecycle.json'), raw)
  audit.files['framework-lifecycle.json'] = { bytes: Buffer.byteLength(raw), sha256: hash(raw) }
  await writeFile(options.auditPath, JSON.stringify(audit))
  return options
}
test('release includes a closed Node dependency tree and audited assets, without repository/private files or mutable links', async t => {
  const options = await fixture(t), manifest = await prepareProductionRelease(options)
  const result = await verifyProductionRelease(options.destination)
  assert.equal(result.releaseMode, 'safe-compat'); assert.equal(result.sharedStateEnabled, true)
  assert.equal(manifest.privateConfigurationIncluded, false)
  const paths = manifest.files.map(file => file.path)
  for (const path of ['bin/node', 'scripts/serve-production.mjs', 'src/runtime.js', 'node_modules/fixture-runtime/package.json',
    'node_modules/fixture-runtime/index.mjs', 'node_modules/fixture-runtime/index.cjs', 'node_modules/fixture-runtime/value.json', 'dist/assets/ui.js']) assert.ok(paths.includes(path), path)
  const executed = await promisify(execFile)(process.execPath, [join(options.destination, 'scripts/serve-production.mjs')], { cwd: options.destination, timeout: 5000 })
  assert.deepEqual(JSON.parse(executed.stdout), { value: 3 })
  assert.ok(!paths.some(path => /(?:\.env|unrelated|App\.svelte)/.test(path)))
  await assert.rejects(prepareProductionRelease(options), /EEXIST/)
  await chmod(join(options.destination, 'src/runtime.js'), 0o644)
  await writeFile(join(options.destination, 'src/runtime.js'), 'changed runtime')
  await assert.rejects(verifyProductionRelease(options.destination), /Release file mismatch/)
})
test('release refuses stale browser source and altered browser chunks before creating a candidate', async t => {
  const options = await fixture(t)
  await writeFile(join(options.sourceRoot, 'src/App.svelte'), 'different source')
  await assert.rejects(prepareProductionRelease(options), /Browser source no longer matches/)
  await writeFile(join(options.sourceRoot, 'src/App.svelte'), '<main>Prepared</main>')
  await writeFile(join(options.buildDirectory, 'assets/ui.js'), 'different chunk')
  await assert.rejects(prepareProductionRelease(options), /Browser chunk no longer matches/)
})
test('release refuses unbounded dynamic imports and detects additional unmanifested files', async t => {
  const options = await fixture(t)
  await writeFile(join(options.sourceRoot, 'src/runtime.js'), 'export const load = name => import(name)')
  await assert.rejects(prepareProductionRelease(options), /Unbounded runtime import/)
  // Keep the incomplete attempt intact and use a fresh candidate directory.
  options.destination += '-retry'
  await writeFile(join(options.sourceRoot, 'src/runtime.js'), 'export const value = 3')
  await prepareProductionRelease(options)
  await chmod(join(options.destination, 'dist'), 0o755)
  await writeFile(join(options.destination, 'dist/unexpected.json'), '{"unexpected":true}')
  await chmod(join(options.destination, 'dist'), 0o555)
  await assert.rejects(verifyProductionRelease(options.destination), /Unmanifested release file/)
})
test('adapted browser release seals framework provenance without shipping compiler tools or mutable dependencies', async t => {
  const options = await frameworkFixture(t), manifest = await prepareProductionRelease(options)
  await verifyProductionRelease(options.destination)
  const paths = manifest.files.map(file => file.path)
  assert.ok(paths.includes('dist/framework-lifecycle.json'))
  assert.ok(!paths.some(path => path === 'vite.config.js' || path === 'scripts/svelte-event-lifecycle.mjs' || path.startsWith('node_modules/svelte/')))
})
test('release preserves its declared read-only modes under a restrictive caller umask', async t => {
  const options = await frameworkFixture(t), previous = process.umask(0o077)
  try {
    await prepareProductionRelease(options)
    await verifyProductionRelease(options.destination)
    assert.equal((await lstat(join(options.destination, 'bin/node'))).mode & 0o777, 0o555)
    assert.equal((await lstat(join(options.destination, 'dist/framework-lifecycle.json'))).mode & 0o777, 0o444)
  } finally { process.umask(previous) }
})
test('changed build configuration or event adapter refuses before creating a release', async t => {
  for (const name of ['vite.config.js', 'scripts/svelte-event-lifecycle.mjs']) {
    const options = await frameworkFixture(t)
    await writeFile(join(options.sourceRoot, name), 'changed after compilation')
    await assert.rejects(prepareProductionRelease(options), /Build tool no longer matches/)
    await assert.rejects(lstat(options.destination), { code: 'ENOENT' })
  }
})
test('changed installed event source and incomplete or mismatched adaptation custody refuse before creating a release', async t => {
  for (const fault of ['source', 'package', 'missing', 'manifest']) {
    const options = await frameworkFixture(t)
    if (fault === 'source') await writeFile(join(options.sourceRoot, 'node_modules/svelte/src/internal/client/dom/elements/events.js'), 'changed framework')
    if (fault === 'package') await writeFile(join(options.sourceRoot, 'node_modules/svelte/package.json'), '{"name":"svelte","version":"5.56.4"}')
    if (fault === 'missing') {
      const audit = JSON.parse(await readFile(options.auditPath, 'utf8')); delete audit.frameworkLifecycle
      await writeFile(options.auditPath, JSON.stringify(audit))
    }
    if (fault === 'manifest') {
      const path = join(options.buildDirectory, 'framework-lifecycle.json'), value = JSON.parse(await readFile(path, 'utf8'))
      value.applied = false; await writeFile(path, JSON.stringify(value))
    }
    await assert.rejects(prepareProductionRelease(options), /Framework source no longer matches|Complete framework build custody|Framework manifest differs/)
    await assert.rejects(lstat(options.destination), { code: 'ENOENT' })
  }
})
