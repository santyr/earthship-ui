import { parse } from 'acorn'
import { createHash } from 'node:crypto'
import { createRequire, isBuiltin } from 'node:module'
import { readFile, writeFile, mkdir, readdir, lstat, realpath, chmod } from 'node:fs/promises'
import { resolve, relative, dirname, join, isAbsolute } from 'node:path'
import { pathToFileURL, fileURLToPath } from 'node:url'
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { verifyBuildIdentity } from '../src/server/buildIdentity.js'

const hash = bytes => createHash('sha256').update(bytes).digest('hex')
const execute = promisify(execFile)
const inside = (root, file) => { const part = relative(root, file); return part && !part.startsWith('../') && !isAbsolute(part) }
const FRAMEWORK_BUILD_TOOLS = ['scripts/svelte-event-lifecycle.mjs', 'vite.config.js']
async function verifyFrameworkBuildCustody(build, audit, sourceRoot = null) {
  if (!audit.frameworkLifecycle && !audit.buildToolSha256 && !audit.files?.['framework-lifecycle.json']) return
  const proof = audit.frameworkLifecycle, tools = audit.buildToolSha256
  if (!proof || proof.schema !== 'earthship-framework-event-lifecycle/v1' || proof.package !== 'svelte'
    || typeof proof.version !== 'string' || !/^\d+\.\d+\.\d+$/.test(proof.version) || proof.applied !== true || proof.maximumPendingReleaseTasks !== 1
    || proof.originalInstalledPackageChanged !== false || !/^[a-f0-9]{64}$/.test(proof.originalSourceSha256)
    || !/^[a-f0-9]{64}$/.test(proof.originalPackageMetadataSha256)
    || !tools || JSON.stringify(Object.keys(tools).sort()) !== JSON.stringify(FRAMEWORK_BUILD_TOOLS)
    || Object.values(tools).some(pin => typeof pin !== 'string' || !/^[a-f0-9]{64}$/.test(pin))
    || proof.adapterSha256 !== tools['scripts/svelte-event-lifecycle.mjs']
    || !audit.files?.['framework-lifecycle.json']) throw Error('Complete framework build custody required')
  const raw = await readFile(join(build, 'framework-lifecycle.json'))
  if (raw.length > 4096 || JSON.stringify(JSON.parse(raw)) !== JSON.stringify(proof)) throw Error('Framework manifest differs from audited adaptation')
  if (sourceRoot) {
    for (const [name, expected] of Object.entries(tools)) {
      if (hash(await readFile(join(sourceRoot, name))) !== expected) throw Error('Build tool no longer matches audited build: ' + name)
    }
    const packageRoot = join(sourceRoot, 'node_modules/svelte')
    const metadataRaw = await readFile(join(packageRoot, 'package.json')), metadata = JSON.parse(metadataRaw)
    if (metadata.name !== proof.package || metadata.version !== proof.version || hash(metadataRaw) !== proof.originalPackageMetadataSha256
      || hash(await readFile(join(packageRoot, 'src/internal/client/dom/elements/events.js'))) !== proof.originalSourceSha256) throw Error('Framework source no longer matches audited build')
  }
}
function imports(source) {
  const tree = parse(source, { ecmaVersion: 'latest', sourceType: 'module' }), found = new Map()
  const add = (specifier, kind) => found.set(kind + ':' + specifier, { specifier, kind })
  function visit(node) {
    if (!node || typeof node !== 'object') return
    if (['ImportDeclaration', 'ExportNamedDeclaration', 'ExportAllDeclaration'].includes(node.type) && node.source) add(node.source.value, 'import')
    if (node.type === 'ImportExpression' || (node.type === 'CallExpression' && node.callee?.name === 'require')) {
      const argument = node.type === 'ImportExpression' ? node.source : node.arguments[0]
      if (argument?.type !== 'Literal' || typeof argument.value !== 'string') throw Error('Unbounded runtime import cannot be packaged')
      add(argument.value, node.type === 'ImportExpression' ? 'import' : 'require')
    }
    for (const value of Object.values(node)) {
      if (Array.isArray(value)) value.forEach(visit)
      else if (value && typeof value === 'object') visit(value)
    }
  }
  visit(tree); return [...found.values()]
}

// Package the actual Node import closure rather than shipping the repository or
// linking a mutable node_modules tree. No private configuration is read/copied.
// The audited browser source hashes bind the built assets to this working tree.
export async function prepareProductionRelease({ sourceRoot, buildDirectory, auditPath, destination, nodeExecutable, sourceRevision }) {
  const root = await realpath(sourceRoot), build = await realpath(buildDirectory), dest = resolve(destination)
  const audit = JSON.parse(await readFile(auditPath, 'utf8'))
  if (audit.schema !== 'earthship-browser-build-boundary/v1' || audit.forbidden?.length !== 0
    || !audit.sourceSha256 || Object.keys(audit.sourceSha256).length < 1 || !audit.files || !Array.isArray(audit.chunks) || !audit.chunks.length) throw Error('Qualified browser input hashes required')
  const identity = await verifyBuildIdentity(build, audit.releaseMode, audit.sharedStateEnabled)
  await verifyFrameworkBuildCustody(build, audit, root)
  for (const [name, expected] of Object.entries(audit.sourceSha256)) {
    if (!name.startsWith('src/') || !inside(root, resolve(root, name)) || hash(await readFile(resolve(root, name))) !== expected) throw Error('Browser source no longer matches audited build: ' + name)
  }
  for (const chunk of audit.chunks) {
    if (!inside(build, resolve(build, chunk.file)) || hash(await readFile(resolve(build, chunk.file))) !== chunk.sha256) throw Error('Browser chunk no longer matches audit')
  }
  await mkdir(dest) // Existing releases are never replaced, including failed attempts.
  const files = [], directories = new Set([dest]), copied = new Map(), pending = ['scripts/serve-production.mjs']
  let totalBytes = 0
  async function put(name, bytes, executable = false) {
    const target = resolve(dest, name)
    if (!inside(dest, target)) throw Error('Invalid release path')
    if (copied.has(name)) {
      if (copied.get(name) !== hash(bytes)) throw Error('Conflicting release file')
      return
    }
    if (files.length >= 1024 || totalBytes + bytes.length > 256 * 1024 * 1024) throw Error('Release exceeds file/byte bounds')
    await mkdir(dirname(target), { recursive: true })
    let parent = dirname(target)
    while (inside(dest, parent)) { directories.add(parent); parent = dirname(parent) }
    await writeFile(target, bytes, { flag: 'wx', mode: executable ? 0o555 : 0o444 })
    // The release's declared modes must not depend on the caller's umask.
    await chmod(target, executable ? 0o555 : 0o444)
    const sha256 = hash(bytes); copied.set(name, sha256); totalBytes += bytes.length
    files.push({ path: name, bytes: bytes.length, sha256, executable })
  }
  async function ownedBytes(path) {
    const info = await lstat(path)
    if (!info.isFile() || info.isSymbolicLink() || info.size > 160 * 1024 * 1024) throw Error('Regular bounded release input required')
    return readFile(path)
  }
  const locations = new Map()
  async function resolveImport({ specifier, kind }, from) {
    if (isBuiltin(specifier)) return
    if (specifier.startsWith('.')) {
      const actual = resolve(dirname(from.actual), specifier), name = join(dirname(from.name), specifier)
      if (!inside(root, actual) && !from.externalRoot) throw Error('Runtime import outside source tree')
      if (from.externalRoot && !inside(from.externalRoot, actual)) throw Error('Dependency import escapes package')
      locations.set(name, { actual, name, externalRoot: from.externalRoot }); pending.push(name); return
    }
    // Use Node's resolver with the original parent and actual import condition.
    // require.resolve selects a different export in dual ESM/CommonJS packages.
    // This bounded helper resolves paths only; it does not execute dependencies.
    const actual = kind === 'require' ? createRequire(pathToFileURL(from.actual)).resolve(specifier) : fileURLToPath((await execute(process.execPath,
      ['--experimental-import-meta-resolve', '--input-type=module', '-e',
        'process.stdout.write(import.meta.resolve(process.argv[1], process.argv[2]))', specifier, pathToFileURL(from.actual).href],
      { timeout: 5000, maxBuffer: 4096 })).stdout)
    let packageRoot = dirname(actual), metadata
    for (;;) {
      try { metadata = JSON.parse(await readFile(join(packageRoot, 'package.json'), 'utf8')); break } catch {}
      const parent = dirname(packageRoot)
      if (parent === packageRoot) throw Error('Dependency package metadata missing')
      packageRoot = parent
    }
    const packageName = metadata.name
    if (typeof packageName !== 'string' || !/^(@[a-z0-9_-]+\/)?[a-z0-9_.-]+$/i.test(packageName)) throw Error('Invalid dependency name')
    const prefix = 'node_modules/' + packageName
    await put(prefix + '/package.json', await ownedBytes(join(packageRoot, 'package.json')))
    for (const license of ['LICENSE', 'LICENSE.md', 'LICENSE.txt']) {
      try { await put(prefix + '/' + license, await ownedBytes(join(packageRoot, license))) } catch (error) { if (error.code !== 'ENOENT') throw error }
    }
    const name = join(prefix, relative(packageRoot, actual))
    locations.set(name, { actual, name, externalRoot: packageRoot }); pending.push(name)
  }
  while (pending.length) {
    const name = pending.shift()
    if (copied.has(name)) continue
    const file = locations.get(name) ?? { name, actual: resolve(root, name) }
    const bytes = await ownedBytes(file.actual); await put(name, bytes)
    if (/\.[cm]?js$/.test(name)) for (const specifier of imports(bytes.toString('utf8'))) await resolveImport(specifier, file)
  }
  for (const [name, expected] of Object.entries(audit.files)) {
    if (!inside(build, resolve(build, name))) throw Error('Invalid built asset path')
    const bytes = await ownedBytes(resolve(build, name))
    if (bytes.length !== expected.bytes || hash(bytes) !== expected.sha256) throw Error('Final browser asset no longer matches audit')
    await put('dist/' + name, bytes)
  }
  await put('package.json', Buffer.from(JSON.stringify({ name: 'earthship-production-runtime', private: true, type: 'module' }) + '\n'))
  await put('qualification/browser-build.json', Buffer.from(JSON.stringify(audit, null, 2) + '\n'))
  await put('bin/node', await ownedBytes(await realpath(nodeExecutable)), true)
  // Re-read every source and dependency after the copy; a mixed snapshot fails.
  for (const file of files.filter(file => file.path.startsWith('src/') || file.path.startsWith('scripts/') || file.path.startsWith('node_modules/'))) {
    const original = locations.get(file.path)?.actual ?? resolve(root, file.path)
    if (hash(await readFile(original)) !== file.sha256) throw Error('Runtime source changed while packaging: ' + file.path)
  }
  for (const [name, expected] of Object.entries(audit.sourceSha256)) {
    if (hash(await readFile(resolve(root, name))) !== expected) throw Error('Browser source changed while packaging')
  }
  await verifyFrameworkBuildCustody(build, audit, root)
  const manifest = { schema: 'earthship-production-release/v1', sourceRevision, sourceStatus: 'qualified working tree snapshot; revision alone does not identify dirty source',
    buildIdentity: identity, files: files.sort((a, b) => a.path.localeCompare(b.path)), totalBytes,
    privateConfigurationIncluded: false, deployed: false }
  await writeFile(join(dest, 'release-manifest.json'), JSON.stringify(manifest, null, 2) + '\n', { flag: 'wx', mode: 0o444 })
  for (const directory of [...directories].sort((a, b) => b.length - a.length)) await chmod(directory, 0o555)
  return manifest
}

export async function verifyProductionRelease(directory) {
  const root = await realpath(directory), manifest = JSON.parse(await readFile(join(root, 'release-manifest.json'), 'utf8'))
  if (manifest.schema !== 'earthship-production-release/v1' || !Array.isArray(manifest.files) || !manifest.files.length || manifest.files.length > 1024) throw Error('Invalid release manifest')
  const paths = new Set(); let bytes = 0
  for (const file of manifest.files) {
    const path = resolve(root, file.path)
    if (!inside(root, path) || paths.has(file.path)) throw Error('Invalid release file path')
    paths.add(file.path)
    const info = await lstat(path)
    if (!info.isFile() || info.isSymbolicLink() || info.size !== file.bytes || hash(await readFile(path)) !== file.sha256) throw Error('Release file mismatch: ' + file.path)
    if ((info.mode & 0o777) !== (file.executable ? 0o555 : 0o444)) throw Error('Release file mode mismatch: ' + file.path)
    bytes += info.size
  }
  if (bytes !== manifest.totalBytes || bytes > 256 * 1024 * 1024) throw Error('Release size mismatch')
  async function inventory(directory) {
    if (((await lstat(directory)).mode & 0o777) !== 0o555) throw Error('Release directory is writable')
    for (const entry of await readdir(directory, { withFileTypes: true })) {
      const path = join(directory, entry.name)
      if (entry.isDirectory()) await inventory(path)
      else if (!entry.isFile() || (!paths.has(relative(root, path)) && path !== join(root, 'release-manifest.json'))) throw Error('Unmanifested release file')
    }
  }
  await inventory(root)
  await verifyBuildIdentity(join(root, 'dist'), manifest.buildIdentity.releaseMode, manifest.buildIdentity.sharedStateEnabled)
  await verifyFrameworkBuildCustody(join(root, 'dist'), JSON.parse(await readFile(join(root, 'qualification/browser-build.json'), 'utf8')))
  return { schema: manifest.schema, files: paths.size, totalBytes: bytes, releaseMode: manifest.buildIdentity.releaseMode, sharedStateEnabled: manifest.buildIdentity.sharedStateEnabled }
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  const [action, ...args] = process.argv.slice(2)
  if (action === 'verify' && args.length === 1) console.log(JSON.stringify(await verifyProductionRelease(args[0])))
  else if (action === 'prepare' && args.length === 5) {
    const [buildDirectory, auditPath, destination, nodeExecutable, sourceRevision] = args
    await prepareProductionRelease({ sourceRoot: process.cwd(), buildDirectory, auditPath, destination, nodeExecutable, sourceRevision })
    console.log(JSON.stringify(await verifyProductionRelease(destination)))
  } else throw Error('Usage: production-release.mjs prepare BUILD AUDIT DEST NODE REV | verify DEST')
}
