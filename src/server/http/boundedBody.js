// Bounded HTTP body lifetime; callers retain their own exact JSON validation.
export function readBoundedBody(req, res, { maxBytes = 2048, timeoutMs = 5000 } = {}) {
  return new Promise((resolve, reject) => {
    const chunks = []; let bytes = 0, done = false
    const finish = (error, value) => {
      if (done) return
      done = true; clearTimeout(timer)
      req.off('data', data); req.off('end', end); req.off('error', fail); req.off('aborted', fail); res.off('close', fail)
      if (error) { req.pause(); reject(error) } else resolve(value)
    }
    const fail = () => finish(Object.assign(Error('Body unavailable'), { status: 400 }))
    const data = chunk => { bytes += chunk.length; if (bytes > maxBytes) finish(Object.assign(Error('Body exceeds bound'), { status: 413 })); else chunks.push(chunk) }
    const end = () => finish(null, Buffer.concat(chunks).toString('utf8'))
    const timer = setTimeout(() => finish(Object.assign(Error('Body deadline exceeded'), { status: 408 })), timeoutMs); timer.unref?.()
    req.on('data', data); req.once('end', end); req.once('error', fail); req.once('aborted', fail); res.once('close', fail)
    if (req.aborted || res.destroyed) fail()
  })
}
