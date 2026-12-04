import { realpath, lstat, open } from 'node:fs/promises'
import { resolve, join, extname } from 'node:path'
import { constants } from 'node:fs'
import { pipeline } from 'node:stream/promises'

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.ico': 'image/x-icon', '.woff2': 'font/woff2' }
const MAX_ASSET_BYTES = 32 * 1024 * 1024

// The application uses hash routes. Unknown paths are not index.html aliases:
// missing API endpoints and requests for source modules must remain failures.
export async function createStaticAssets(directory) {
  const root = await realpath(resolve(directory))
  if (!(await lstat(root)).isDirectory()) throw Error('Build directory required')
  const index = await lstat(join(root, 'index.html'))
  if (!index.isFile() || index.isSymbolicLink()) throw Error('Built index.html required')
  return async function staticAssets(req, res, next) {
    if (!['GET', 'HEAD'].includes(req.method)) return next()
    let pathname
    try { pathname = decodeURIComponent((req.url || '/').split('?')[0]) } catch { res.statusCode = 400; res.end(); return }
    const segments = (pathname === '/' ? '/index.html' : pathname).split('/').slice(1)
    if (!pathname.startsWith('/') || segments.some(part => !part || part.startsWith('.') || /[\\\0]/.test(part))) return next()
    if (!TYPES[extname(segments.at(-1))]) return next()
    let file
    try {
      let candidate = root
      for (const [index, segment] of segments.entries()) {
        candidate = join(candidate, segment)
        const info = await lstat(candidate)
        if (info.isSymbolicLink() || (index < segments.length - 1 && !info.isDirectory())) return next()
      }
      file = await open(candidate, constants.O_RDONLY | constants.O_NOFOLLOW)
      const info = await file.stat()
      if (!info.isFile() || info.size > MAX_ASSET_BYTES) { await file.close(); return next() }
      res.setHeader('Content-Type', TYPES[extname(candidate)])
      res.setHeader('Content-Length', info.size)
      // Deployment replaces immutable release selection. Revalidate index and
      // public config; no stale cached HTML may retain an old release silently.
      res.setHeader('Cache-Control', 'no-cache')
      res.setHeader('X-Content-Type-Options', 'nosniff')
      if (req.method === 'HEAD') { await file.close(); res.end(); return }
      await pipeline(file.createReadStream(), res)
    } catch (error) {
      await file?.close().catch(() => {})
      if (res.headersSent) { res.destroy(); return }
      if (['ENOENT', 'ENOTDIR', 'ELOOP'].includes(error.code)) return next()
      return next(error)
    }
  }
}
