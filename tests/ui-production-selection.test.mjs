import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtemp, mkdir, writeFile, readFile, rm, symlink, realpath, lstat, readlink } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { createHash } from 'node:crypto'
import { planUiProductionSelection, verifyUiSelectionFiles, verifyUiSelectionBaseline, createUiSelectionFile, removeUiSelectionFile } from '../scripts/ui-production-selection.mjs'
const hash = value => createHash('sha256').update(value).digest('hex')

async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), 'earthship-ui-selection-'))
  t.after(() => rm(root, { recursive: true, force: true }))
  const fragment = join(root, 'earthship-ui.service'), directory = fragment + '.d'
  await mkdir(directory)
  await writeFile(join(root, 'base.service'), '[Service]\nExecStart=/original/node /original/vite\n')
  await symlink(join(root, 'base.service'), fragment)
  await writeFile(join(directory, 'zz-release.conf'), '[Service]\nEnvironment=RELEASE_MODE=safe-compat\n')
  await writeFile(join(root, 'private.env'), 'OPENHAB_TOKEN=private-test-token-never-in-drop-in\n', { mode: 0o600 })
  const paths = [fragment, join(directory, 'zz-release.conf'), join(root, 'private.env')]
  const files = []
  for (const path of paths) {
    const info = await lstat(path)
    files.push({ path, resolved: await realpath(path), symlink: info.isSymbolicLink() ? await readlink(path) : null,
      sha256: hash(await readFile(path)), role: path.endsWith('.env') ? 'environment' : 'unit' })
  }
  const capture = { schema: 'earthship-ui-deployment-capture/v1', service: 'earthship-ui.service', productionChanged: false,
    manager: { ActiveState: 'active', MainPID: '123', FragmentPath: fragment, WorkingDirectory: '/original/ui',
      EnvironmentFiles: join(root, 'private.env'), MemoryMax: '671088640', TasksMax: '128', KillSignal: '2' },
    environment: { RELEASE_MODE: 'safe-compat', VITE_HOUSEHOLD_SHARED_STATE: 'true', OPENHAB_TOKEN: 'private-test-token-never-in-drop-in',
      EARTHSHIP_SHADE_OWNER_PROFILE: '/private/shades.json', EARTHSHIP_UI_GEOMETRY_OWNER: 'native_preparer', XDG_RUNTIME_DIR: '/run/user/fixture', DBUS_SESSION_BUS_ADDRESS: 'unix:path=/run/user/fixture/bus' },
    process: { executableSha256: 'a'.repeat(64), command: ['/node', '/vite', '--host', '0.0.0.0', '--port', '5190', '--strictPort'] }, files }
  const manifest = { schema: 'earthship-production-release/v1', privateConfigurationIncluded: false,
    buildIdentity: { releaseMode: 'safe-compat', sharedStateEnabled: true },
    files: [{ path: 'bin/node', sha256: 'a'.repeat(64) }, { path: 'scripts/serve-production.mjs', sha256: 'b'.repeat(64) }] }
  const options = { capture, manifest, releaseDirectory: join(root, 'immutable 100% release'), manifestSha256: 'c'.repeat(64), tag: '20261107' }
  return { root, options, files, plan: planUiProductionSelection(options) }
}

test('selection proposal preserves private/inherited settings and overrides only runtime/listener in the final owned drop-in', async t => {
  const { options, plan, files } = await fixture(t)
  assert.ok(plan.dropIn.path.endsWith('/zzz-production-presentation-20261107.conf'))
  assert.ok(plan.dropIn.content.includes('100%% release'))
  assert.ok(plan.dropIn.content.split('\n').find(line => line.startsWith('WorkingDirectory=')).startsWith('WorkingDirectory=/'))
  assert.ok(plan.dropIn.content.includes('ExecStart=\nExecStart="'))
  assert.ok(plan.dropIn.content.includes('"PORT=5190"'))
  assert.ok(!plan.dropIn.content.includes('private-test-token'))
  assert.ok(!/MemoryMax|TasksMax|EnvironmentFile|SHADE|GEOMETRY|VITE_HOUSEHOLD/.test(plan.dropIn.content))
  assert.deepEqual(plan.baselineFiles, files)
  assert.equal(plan.baselineManager.MemoryMax, options.capture.manager.MemoryMax)
  assert.equal(plan.productionChanged, false); assert.equal(plan.liveActivationQualified, false)
  await verifyUiSelectionFiles(plan)
})
test('actual forward/reverse file transaction leaves every original byte and service symlink intact', async t => {
  const { plan, files } = await fixture(t)
  await createUiSelectionFile(plan)
  assert.equal(await readFile(plan.dropIn.path, 'utf8'), plan.dropIn.content)
  await assert.rejects(createUiSelectionFile(plan), error => error.code === 'EEXIST')
  await removeUiSelectionFile(plan)
  await assert.rejects(lstat(plan.dropIn.path), error => error.code === 'ENOENT')
  for (const file of files) assert.equal(hash(await readFile(file.path)), file.sha256)
  assert.equal(await readlink(files[0].path), files[0].symlink)
})
test('an exact production runtime can prepare an additive upgrade and reverse without changing its originals', async t => {
  const { options, files } = await fixture(t)
  options.capture.process.command = ['/original/ui/bin/node', '/original/ui/scripts/serve-production.mjs']
  Object.assign(options.capture.environment, { HOST: '0.0.0.0', PORT: '5190' })
  options.capture.manager.Environment = 'RELEASE_MODE=safe-compat NODE_ENV=production HOST=0.0.0.0 PORT=5190'
  const plan = planUiProductionSelection(options)
  assert.equal(plan.priorWorkingDirectory, '/original/ui')
  assert.deepEqual(plan.baselineFiles, files)
  await createUiSelectionFile(plan); await removeUiSelectionFile(plan)
  for (const file of files) assert.equal(hash(await readFile(file.path)), file.sha256)
})
test('production upgrades refuse altered commands, extra flags and ambiguous listener/mode selections', async t => {
  const { options } = await fixture(t)
  options.capture.process.command = ['/original/ui/bin/node', '/original/ui/scripts/serve-production.mjs']
  Object.assign(options.capture.environment, { HOST: '0.0.0.0', PORT: '5190' })
  options.capture.manager.Environment = 'NODE_ENV=production HOST=0.0.0.0 PORT=5190'
  for (const mutate of [
    value => { value.capture.process.command[0] = '/other/node' },
    value => { value.capture.process.command[1] = '/other/server.js' },
    value => { value.capture.process.command.push('--inspect') },
    value => { value.capture.environment.HOST = '127.0.0.1' },
    value => { value.capture.environment.PORT = '5191' },
    value => { value.capture.manager.Environment = 'NODE_ENV=development' },
    value => { value.capture.manager.Environment = 'OTHER_NODE_ENV=production' },
  ]) {
    const input = structuredClone(options); mutate(input)
    assert.throws(() => planUiProductionSelection(input), /listener needs/)
  }
})
test('rollback preserves a concurrently edited owned file and refuses changed originals', async t => {
  const { plan, files } = await fixture(t)
  await createUiSelectionFile(plan)
  await writeFile(plan.dropIn.path, plan.dropIn.content + '# operator edit\n')
  await assert.rejects(removeUiSelectionFile(plan), /Owned selection file changed/)
  assert.ok((await readFile(plan.dropIn.path, 'utf8')).includes('operator edit'))
  await writeFile(plan.dropIn.path, plan.dropIn.content)
  const original = await readFile(files[1].path)
  await writeFile(files[1].path, '# unrelated repair\n')
  await assert.rejects(removeUiSelectionFile(plan), /Original UI configuration drift/)
  await writeFile(files[1].path, original)
  await removeUiSelectionFile(plan)
})
test('forward refuses changed originals and preserves an already existing target', async t => {
  const { plan, files } = await fixture(t)
  const bytes = await readFile(files[1].path)
  await writeFile(files[1].path, 'changed before selection')
  await assert.rejects(createUiSelectionFile(plan), /Original UI configuration drift/)
  await writeFile(files[1].path, bytes)
  await writeFile(plan.dropIn.path, 'pre-existing operator content')
  await assert.rejects(createUiSelectionFile(plan), error => error.code === 'EEXIST')
  assert.equal(await readFile(plan.dropIn.path, 'utf8'), 'pre-existing operator content')
})
test('release/shared-mode mismatch, changed Node and hidden dist overrides cannot produce a selection plan', async t => {
  const { options } = await fixture(t)
  const changed = () => structuredClone(options)
  let input = changed(); input.manifest.buildIdentity.releaseMode = 'full'
  assert.throws(() => planUiProductionSelection(input), /mode differs/)
  input = changed(); input.manifest.buildIdentity.sharedStateEnabled = false
  assert.throws(() => planUiProductionSelection(input), /mode differs/)
  input = changed(); input.manifest.files[0].sha256 = 'd'.repeat(64)
  assert.throws(() => planUiProductionSelection(input), /Node differs/)
  input = changed(); input.capture.environment.EARTHSHIP_DIST_DIRECTORY = '/other-assets'
  assert.throws(() => planUiProductionSelection(input), /dist override/)
})
test('listener changes, selection target escape and altered source links require reconciliation', async t => {
  const { options, plan, files, root } = await fixture(t)
  let input = structuredClone(options); input.capture.process.command[5] = '5191'
  assert.throws(() => planUiProductionSelection(input), /listener needs/)
  input = structuredClone(options); input.capture.environment.PORT = '5191'
  assert.throws(() => planUiProductionSelection(input), /listener needs/)
  const escaped = structuredClone(plan); escaped.dropIn.path = join(root, 'unrelated.conf')
  await assert.rejects(createUiSelectionFile(escaped), /target differs/)
  await writeFile(join(root, 'other.service'), await readFile(files[0].path))
  await rm(files[0].path); await symlink(join(root, 'other.service'), files[0].path)
  await assert.rejects(createUiSelectionFile(plan), /Original UI configuration drift/)
})
test('manager, actual process and private environment drift refuse without exposing private values', async t => {
  const { plan, options } = await fixture(t)
  const readers = { managerReader: async () => ({ ...plan.baselineManager, MainPID: '456' }),
    environmentReader: async () => structuredClone(options.capture.environment), processReader: async () => structuredClone(options.capture.process) }
  assert.equal((await verifyUiSelectionBaseline(plan, readers)).pid, 456)
  await assert.rejects(verifyUiSelectionBaseline(plan, { ...readers, managerReader: async () => ({ ...plan.baselineManager, MainPID: '456', WorkingDirectory: '/changed' }) }), /manager baseline changed: WorkingDirectory/)
  const modifiedEnvironment = { ...options.capture.environment, OPENHAB_TOKEN: 'operator-replaced-secret' }
  await assert.rejects(verifyUiSelectionBaseline(plan, { ...readers, environmentReader: async () => modifiedEnvironment }), error => error.message === 'Selected UI private environment changed' && !error.message.includes('secret'))
  const missingBus = { ...options.capture.environment }; delete missingBus.DBUS_SESSION_BUS_ADDRESS
  await assert.rejects(verifyUiSelectionBaseline(plan, { ...readers, environmentReader: async () => missingBus }), /Selected UI private environment changed/)
  await assert.rejects(verifyUiSelectionBaseline(plan, { ...readers, processReader: async () => ({ ...options.capture.process, command: ['/different/runtime'] }) }), /Actual selected UI executable/)
})
test('a newly added operator drop-in is preserved and requires reconciliation before forward or rollback', async t => {
  const { plan } = await fixture(t)
  const other = join(plan.dropIn.path, '..', 'zzzz-operator.conf')
  await writeFile(other, '# independent operator repair\n')
  await assert.rejects(createUiSelectionFile(plan), /Original UI drop-in set changed/)
  assert.equal(await readFile(other, 'utf8'), '# independent operator repair\n')
  await rm(other); await createUiSelectionFile(plan)
  await writeFile(other, '# independent operator repair\n')
  await assert.rejects(removeUiSelectionFile(plan), /Original UI drop-in set changed/)
  assert.equal(await readFile(plan.dropIn.path, 'utf8'), plan.dropIn.content)
})

const execStart = ({ path = '/node', argv = '/node /vite --host 0.0.0.0 --port 5190 --strictPort', ignore = 'no', start = 'Sat 2026-11-07 10:33:29 MST', pid = '123' } = {}) =>
  `{ path=${path} ; argv[]=${argv} ; ignore_errors=${ignore} ; start_time=[${start}] ; stop_time=[n/a] ; pid=${pid} ; code=(null) ; status=0/0 }`

test('systemd execution-accounting reset preserves the command definition and actual-process checks', async t => {
  const { plan, options } = await fixture(t)
  plan.baselineManager.ExecStart = execStart()
  const readers = { managerReader: async () => ({ ...plan.baselineManager, MainPID: '456', ExecStart: execStart({ start:'n/a', pid:'0' }) }),
    environmentReader: async () => structuredClone(options.capture.environment),
    processReader: async () => structuredClone(options.capture.process) }
  const result = await verifyUiSelectionBaseline(plan, readers)
  assert.equal(result.pid, 456)
  assert.equal(result.managerExecutionMetadataChanged, true)
  await assert.rejects(verifyUiSelectionBaseline(plan, { ...readers,
    processReader: async () => ({ ...options.capture.process, command:['/changed/runtime'] }) }), /Actual selected UI executable/)
})

test('ExecStart reconciliation refuses command, error-policy and unrecognized-format changes', async t => {
  const { plan, options } = await fixture(t)
  plan.baselineManager.ExecStart = execStart()
  const changes = [execStart({path:'/other-node'}), execStart({argv:'/node /other-vite'}),
    execStart({ignore:'yes'}), execStart({argv:'/node /vite ; ignore_errors=no'}),
    execStart()+' '+execStart(), execStart().replace(' ; pid=123', ' ; unknown=123'),
    execStart().replace('start_time=[', 'start_time='), execStart().replace('status=0/0', 'status=unknown')]
  for (const changed of changes) {
    await assert.rejects(verifyUiSelectionBaseline(plan, {
      managerReader: async () => ({ ...plan.baselineManager, MainPID:'456', ExecStart:changed }),
      environmentReader: async () => structuredClone(options.capture.environment),
      processReader: async () => structuredClone(options.capture.process),
    }), /manager baseline changed: ExecStart/)
  }
})

test('long release chains retain lexical order without consuming another filename byte per rollout', async t => {
  const { options } = await fixture(t)
  const prefix = 'z'.repeat(217)
  const directory = options.capture.manager.FragmentPath + '.d'
  let previous = join(directory, prefix + '-production-presentation-20261229.conf')
  await writeFile(previous, 'prior selection')
  const prior = { path: previous, resolved: previous, symlink: null, role: 'unit', sha256: hash('prior selection') }
  options.capture.files.push(prior)
  for (let i = 1; i <= 128; i++) {
    // Repeated dates and a clock correction must not reorder the selections.
    options.tag = i === 128 ? '20261228' : '20261229'
    const plan = planUiProductionSelection(options)
    const path = plan.dropIn.path
    assert.equal(path, join(directory, prefix + '-ui-' + String(i).padStart(10, '0') + '-' + options.tag + '.conf'))
    assert.ok(path > previous)
    if (i === 1) {
      await createUiSelectionFile(plan)
      await removeUiSelectionFile(plan)
      assert.equal(await readFile(previous, 'utf8'), 'prior selection')
    }
    options.capture.files.push({ ...prior, path, resolved: path })
    previous = path
  }
})

test('selection stops before proposing an overlong filename for an unrelated drop-in', async t => {
  const { options } = await fixture(t)
  const path = options.capture.manager.FragmentPath + '.d/' + 'z'.repeat(249) + '.conf'
  options.capture.files.push({ role: 'unit', path })
  assert.throws(() => planUiProductionSelection(options), /filename/)
})
