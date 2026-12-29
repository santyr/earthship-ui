import { createHash, randomUUID } from 'node:crypto'
import { readFile, writeFile, mkdir, lstat, realpath, readlink, readdir, open, unlink, link } from 'node:fs/promises'
import { dirname, basename, resolve, join, isAbsolute } from 'node:path'
import { fileURLToPath } from 'node:url'
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { verifyProductionRelease } from './production-release.mjs'

const hash = value => createHash('sha256').update(value).digest('hex')
const unitQuote = value => '"' + value.replaceAll('\\', '\\\\').replaceAll('"', '\\"').replaceAll('%', '%%') + '"'
const fail = message => { throw Error(message) }
const execute = promisify(execFile)
const environmentKeys = new Set(['RELEASE_MODE', 'VITE_HOUSEHOLD_SHARED_STATE', 'OPENHAB_PROXY_TARGET', 'OPENHAB_TOKEN',
  'HOUSEHOLD_OBSERVATION_CACHE', 'PATH', 'HOME', 'LANG', 'TZ', 'NODE_OPTIONS', 'PORT', 'HOST', 'XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS'])

function sameExecStartDefinition(before, after) {
  // systemd may reset execution-accounting fields while the original process
  // continues. Preserve path/argv/error policy exactly; unknown renderings and
  // multiple commands still require reconciliation. Actual /proc argv, binary,
  // environment and all unit/configuration bytes are independently checked.
  const parse = value => {
    if (typeof value !== 'string' || value.length > 32768) return null
    const match = value.match(/^\{ path=([^;\r\n]+) ; argv\[\]=([^;\r\n]*) ; ignore_errors=(yes|no) ; start_time=\[[^\]\r\n]*\] ; stop_time=\[[^\]\r\n]*\] ; pid=\d+ ; code=(?:\(null\)|[A-Za-z_]+|\d+) ; status=\d+\/(?:\d+|[A-Z_]+) \}$/)
    return match ? JSON.stringify(match.slice(1)) : null
  }
  const expected = parse(before), actual = parse(after)
  return expected !== null && actual !== null && actual === expected
}

// A proposal only: preserve every existing unit/configuration file and its
// inherited settings. The caller must separately qualify and authorize live
// selection; creating this object grants no installation or restart authority.
export function planUiProductionSelection({ capture, releaseDirectory, manifest, manifestSha256, tag }) {
  if (capture.schema !== 'earthship-ui-deployment-capture/v1' || capture.service !== 'earthship-ui.service'
    || capture.manager.ActiveState !== 'active' || capture.productionChanged !== false) fail('Active selected UI capture required')
  const environment = capture.environment
  if (manifest.schema !== 'earthship-production-release/v1' || manifest.privateConfigurationIncluded !== false
    || manifest.buildIdentity.releaseMode !== environment.RELEASE_MODE
    || manifest.buildIdentity.sharedStateEnabled !== (environment.VITE_HOUSEHOLD_SHARED_STATE === 'true')) fail('Candidate release/forecast mode differs from selected service')
  if (!isAbsolute(releaseDirectory) || /[\n\r\0]/.test(releaseDirectory) || !/^[0-9]{8}$/.test(tag)) fail('Explicit absolute release and dated selection required')
  if (environment.EARTHSHIP_DIST_DIRECTORY) fail('Existing dist override needs explicit reconciliation')
  const node = manifest.files.find(file => file.path === 'bin/node')
  if (!node || node.sha256 !== capture.process.executableSha256) fail('Candidate Node differs from selected executable')
  if (!manifest.files.some(file => file.path === 'scripts/serve-production.mjs')) fail('Production entry point missing')
  const command = capture.process.command
  const argument = name => { const at = command.indexOf(name); return at < 0 ? null : command[at + 1] }
  const host = argument('--host'), port = argument('--port')
  const developmentListener = host === '0.0.0.0' && port === '5190' && !environment.PORT && !environment.HOST
  // Production-to-production upgrades retain the actual server command and
  // listener as their baseline. Arbitrary Node commands or hidden flags do not
  // qualify; package/configuration/process verification remains independent.
  const productionListener = isAbsolute(capture.manager.WorkingDirectory)
    && command.length === 2 && command[0] === join(capture.manager.WorkingDirectory, 'bin/node')
    && command[1] === join(capture.manager.WorkingDirectory, 'scripts/serve-production.mjs')
    && environment.HOST === '0.0.0.0' && environment.PORT === '5190'
    && /(?:^|\s)NODE_ENV=production(?:\s|$)/.test(capture.manager.Environment ?? '')
  if (!developmentListener && !productionListener) fail('Selected listener needs explicit host/port reconciliation')
  const units = capture.files.filter(file => file.role === 'unit')
  if (!units.some(file => file.path === capture.manager.FragmentPath)) fail('Original fragment missing from capture')
  const directory = capture.manager.FragmentPath + '.d'
  const dropIns = units.filter(file => file.path !== capture.manager.FragmentPath)
  // Preserve existing selections for rollback. Count subsequent releases in a
  // fixed-width field so repeated dates and clock changes cannot reorder them.
  const names = dropIns.map(file => basename(file.path))
  const last = names.sort().at(-1) ?? ''
  const owned = /^(z+)-(?:production-presentation|ui-([0-9]{10}))-[0-9]{8}\.conf$/.exec(last)
  let name
  if (owned) {
    const sequence = Number(owned[2] ?? 0) + 1
    if (sequence > 9999999999) fail('UI selection sequence exhausted')
    name = owned[1] + '-ui-' + String(sequence).padStart(10, '0') + '-' + tag + '.conf'
  } else {
    const maximum = Math.max(0, ...names.map(value => value.match(/^z*/)[0].length))
    name = 'z'.repeat(maximum + 1) + `-production-presentation-${tag}.conf`
  }
  if (Buffer.byteLength(name) > 255) fail('UI selection filename exceeds filesystem limit')
  if (dropIns.some(file => basename(file.path) >= name)) fail('Unreviewed later drop-in order')
  const target = join(directory, name)
  if (!dropIns.some(file => dirname(file.path) === directory)) fail('Existing user drop-in directory required')
  // WorkingDirectory is a literal path/specifier directive, not an argv list:
  // surrounding quotes become part of the path. ExecStart requires argv quoting.
  if (releaseDirectory.trimEnd() !== releaseDirectory) fail('Trailing whitespace in release path needs reconciliation')
  const content = '[Service]\nWorkingDirectory=' + releaseDirectory.replaceAll('%', '%%') + '\nExecStart=\nExecStart='
    + unitQuote(join(releaseDirectory, 'bin/node')) + ' ' + unitQuote(join(releaseDirectory, 'scripts/serve-production.mjs'))
    + '\nEnvironment="NODE_ENV=production" "HOST=0.0.0.0" "PORT=5190"\n'
  return { schema: 'earthship-ui-production-selection/v1', service: capture.service,
    priorWorkingDirectory: capture.manager.WorkingDirectory, candidateDirectory: releaseDirectory,
    releaseManifestSha256: manifestSha256, buildIdentity: manifest.buildIdentity,
    baselineFiles: capture.files, baselineManager: Object.fromEntries(Object.entries(capture.manager).filter(([key]) => !['MainPID', 'ControlGroup'].includes(key))),
    baselineEnvironmentSha256: hash(JSON.stringify(Object.fromEntries(Object.entries(environment).sort(([a], [b]) => a.localeCompare(b))))),
    baselineProcess: capture.process,
    inheritedEnvironmentNames: Object.keys(environment).sort(),
    dropIn: { path: target, content, sha256: hash(content), mustPreviouslyBeAbsent: true },
    forward: 'Create only the absent owned drop-in; separately reload/restart the existing user service after all release gates',
    rollback: 'Remove only the exact matching owned drop-in; reload/restart and verify the original selected runtime',
    productionChanged: false, liveActivationQualified: false, actualRollbackExercised: false }
}

export async function verifyUiSelectionBaseline(plan, { managerReader, environmentReader, processReader } = {}) {
  await verifyUiSelectionFiles(plan)
  const manager = await (managerReader ? managerReader() : (async () => {
    const { stdout } = await execute('systemctl', ['--user', 'show', plan.service, '--no-pager',
      '--property=' + [...Object.keys(plan.baselineManager), 'MainPID'].join(',')], { timeout: 10000, maxBuffer: 262144 })
    return Object.fromEntries(stdout.trimEnd().split('\n').filter(line => line.includes('=')).map(line => {
      const at = line.indexOf('='); return [line.slice(0, at), line.slice(at + 1)]
    }))
  })())
  for (const [key, value] of Object.entries(plan.baselineManager)) {
    if (manager[key] !== value && !(key === 'ExecStart' && sameExecStartDefinition(value, manager[key]))) fail('UI manager baseline changed: ' + key)
  }
  const pid = Number(manager.MainPID)
  if (!Number.isSafeInteger(pid) || pid < 1) fail('Selected UI process unavailable')
  const environment = await (environmentReader ? environmentReader(pid) : (async () => {
    const raw = await readFile(`/proc/${pid}/environ`)
    return Object.fromEntries(raw.toString().split('\0').filter(line => line.includes('=')).map(line => {
      const at = line.indexOf('='); return [line.slice(0, at), line.slice(at + 1)]
    }).filter(([key]) => environmentKeys.has(key) || key.startsWith('EARTHSHIP_')))
  })())
  const environmentHash = hash(JSON.stringify(Object.fromEntries(Object.entries(environment).sort(([a], [b]) => a.localeCompare(b)))))
  if (environmentHash !== plan.baselineEnvironmentSha256) fail('Selected UI private environment changed')
  const process = await (processReader ? processReader(pid) : (async () => ({
    command: (await readFile(`/proc/${pid}/cmdline`)).toString().split('\0').filter(Boolean),
    executableSha256: hash(await readFile(`/proc/${pid}/exe`)),
  }))())
  if (JSON.stringify(process.command) !== JSON.stringify(plan.baselineProcess.command)
    || process.executableSha256 !== plan.baselineProcess.executableSha256) fail('Actual selected UI executable/command changed')
  return { selectedWorkingDirectory: manager.WorkingDirectory, pid, configurationFiles: plan.baselineFiles.length,
    managerExecutionMetadataChanged: manager.ExecStart !== plan.baselineManager.ExecStart, productionChanged: false }
}

// These file operations deliberately do not call systemctl. Test their actual
// forward/reverse behavior in a disposable configuration tree. A live runner
// must additionally bind current manager/environment, release and qualification
// evidence before using them; this module's CLI only prepares artifacts.
export async function verifyUiSelectionFiles(plan) {
  if (plan.schema !== 'earthship-ui-production-selection/v1' || hash(plan.dropIn.content) !== plan.dropIn.sha256
    || plan.dropIn.mustPreviouslyBeAbsent !== true) fail('Invalid owned UI selection plan')
  const original = plan.baselineFiles.find(file => file.path.endsWith('/earthship-ui.service'))
  if (!original || dirname(plan.dropIn.path) !== original.path + '.d'
    || plan.baselineFiles.some(file => file.path === plan.dropIn.path)) fail('Selection target differs from owned service directory')
  const directory = dirname(plan.dropIn.path)
  const expected = plan.baselineFiles.filter(file => file.role === 'unit' && dirname(file.path) === directory).map(file => basename(file.path)).sort()
  const actual = (await readdir(directory)).filter(name => name.endsWith('.conf') && name !== basename(plan.dropIn.path)).sort()
  if (JSON.stringify(expected) !== JSON.stringify(actual)) fail('Original UI drop-in set changed')
  for (const file of plan.baselineFiles) {
    const info = await lstat(file.path), target = await realpath(file.path)
    const linked = info.isSymbolicLink() ? await readlink(file.path) : null
    if (target !== file.resolved || linked !== file.symlink || hash(await readFile(file.path)) !== file.sha256) fail('Original UI configuration drift')
  }
}
export async function createUiSelectionFile(plan) {
  await verifyUiSelectionFiles(plan)
  await createOwnedSelectionFile(plan.dropIn)
}
export async function removeUiSelectionFile(plan) {
  await verifyUiSelectionFiles(plan)
  await removeOwnedSelectionFile(plan.dropIn)
}

async function syncDirectory(path) {
  const directory = await open(dirname(path), 'r')
  try { await directory.sync() } finally { await directory.close() }
}
function validateOwnedFile(file) {
  if (!file || typeof file.path !== 'string' || !isAbsolute(file.path) || resolve(file.path) !== file.path
    || typeof file.content !== 'string' || Buffer.byteLength(file.content) > 65536
    || hash(file.content) !== file.sha256) fail('Invalid bounded owned selection file')
}

// The unit filename becomes visible only after its complete bytes are durable.
// A crash before link can leave an ignored .tmp, never a partial .conf. Existing
// destinations are preserved. No service action or activation authority here.
export async function createOwnedSelectionFile(file, { beforeInstall } = {}) {
  validateOwnedFile(file)
  const temporary = join(dirname(file.path), `.earthship-selection-${randomUUID()}.tmp`)
  const handle = await open(temporary, 'wx', 0o600)
  try {
    await handle.writeFile(file.content)
    await handle.chmod(0o644)
    await handle.sync()
    if (beforeInstall) await beforeInstall()
    await link(temporary, file.path)
    await syncDirectory(file.path)
  } finally {
    await handle.close()
    await unlink(temporary)
    await syncDirectory(file.path)
  }
}
export async function removeOwnedSelectionFile(file) {
  validateOwnedFile(file)
  const info = await lstat(file.path)
  if (!info.isFile() || info.isSymbolicLink() || hash(await readFile(file.path)) !== file.sha256) fail('Owned selection file changed; explicit reconciliation required')
  await unlink(file.path)
  await syncDirectory(file.path)
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [capturePath, releaseDirectory, destination, tag] = process.argv.slice(2)
  if (capturePath === '--check-baseline') {
    if (!releaseDirectory || destination) fail('Usage: ui-production-selection.mjs --check-baseline PLAN.private.json (read only)')
    const plan = JSON.parse(await readFile(releaseDirectory))
    await verifyProductionRelease(plan.candidateDirectory)
    if (hash(await readFile(join(plan.candidateDirectory, 'release-manifest.json'))) !== plan.releaseManifestSha256) fail('Candidate manifest drift')
    console.log(JSON.stringify(await verifyUiSelectionBaseline(plan)))
  } else {
  if (!tag) fail('Usage: ui-production-selection.mjs CAPTURE.private.json RELEASE_DIRECTORY NEW_PLAN_DIRECTORY YYYYMMDD (preparation only)')
  const raw = await readFile(capturePath), capture = JSON.parse(raw)
  const summary = JSON.parse(await readFile(join(dirname(capturePath), 'summary.json')))
  if (hash(raw) !== summary.captureSha256) fail('Private baseline capture drift')
  await verifyProductionRelease(releaseDirectory)
  const manifestRaw = await readFile(join(releaseDirectory, 'release-manifest.json')), manifest = JSON.parse(manifestRaw)
  const plan = planUiProductionSelection({ capture, releaseDirectory: await realpath(releaseDirectory), manifest, manifestSha256: hash(manifestRaw), tag })
  await verifyUiSelectionFiles(plan)
  try { await lstat(plan.dropIn.path); fail('Proposed owned drop-in already exists') } catch (error) { if (error.code !== 'ENOENT') throw error }
  await mkdir(destination, { mode: 0o700 })
  await writeFile(join(destination, 'forward.conf'), plan.dropIn.content, { flag: 'wx', mode: 0o444 })
  await writeFile(join(destination, 'plan.private.json'), JSON.stringify({ ...plan, capturePath: resolve(capturePath), captureSha256: hash(raw) }, null, 2) + '\n', { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify({ prepared: true, target: plan.dropIn.path, releaseManifestSha256: plan.releaseManifestSha256,
    preservedFiles: plan.baselineFiles.length, inheritedEnvironmentNames: plan.inheritedEnvironmentNames, productionChanged: false }))
  }
}
