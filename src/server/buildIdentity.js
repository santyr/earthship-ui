import { createHash } from 'node:crypto'
import { open } from 'node:fs/promises'
import { join } from 'node:path'
import { RELEASE_MODES } from '../lib/releaseMode.js'
const SCHEMA = 'earthship-ui-build/v2'
export function buildIdentity(releaseMode, html, sharedStateEnabled = false) {
  if (typeof sharedStateEnabled !== 'boolean') throw Error('Invalid build forecast mode')
  if (!RELEASE_MODES.includes(releaseMode)) throw Error('Invalid build release mode')
  return { schema: SCHEMA, releaseMode, sharedStateEnabled, indexSha256: createHash('sha256').update(html).digest('hex') }
}
export function buildIdentityPlugin(releaseMode, sharedStateEnabled = false) {
  return { name: 'earthship-production-build-identity', apply: 'build', enforce: 'post',
    generateBundle(_options, bundle) {
      const html = bundle['index.html']
      if (!html || html.type !== 'asset') throw Error('Built index missing')
      this.emitFile({ type: 'asset', fileName: 'build-identity.json', source: JSON.stringify(buildIdentity(releaseMode, html.source, sharedStateEnabled)) })
    },
  }
}
async function boundedRead(path, maximum) {
  const file = await open(path, 'r')
  try {
    const info = await file.stat()
    if (!info.isFile() || info.size > maximum) throw Error('Invalid build file size')
    const bytes = Buffer.alloc(maximum + 1); let length = 0
    while (length <= maximum) {
      const { bytesRead } = await file.read(bytes, length, bytes.length - length, null)
      if (!bytesRead) break
      length += bytesRead
    }
    if (length > maximum) throw Error('Invalid build file size')
    return bytes.subarray(0, length)
  } finally { await file.close() }
}
export async function verifyBuildIdentity(directory, releaseMode, sharedStateEnabled = false) {
  const identity = JSON.parse((await boundedRead(join(directory, 'build-identity.json'), 4096)).toString('utf8'))
  const expected = buildIdentity(releaseMode, await boundedRead(join(directory, 'index.html'), 1048576), sharedStateEnabled)
  if (identity.schema !== SCHEMA || identity.releaseMode !== expected.releaseMode || identity.sharedStateEnabled !== expected.sharedStateEnabled || identity.indexSha256 !== expected.indexSha256) throw Error('Build identity, release mode or forecast mode mismatch')
  return identity
}
