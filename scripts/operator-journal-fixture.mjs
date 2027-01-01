// Use the existing advice middleware and its own fixed example in a private
// writable scratch directory. The HTTP request is a stream. No network listener.
import assert from 'node:assert/strict'
import { resolve, join } from 'node:path'
import { tmpdir } from 'node:os'
import { pathToFileURL } from 'node:url'
import { readFile, writeFile, realpath, stat } from 'node:fs/promises'
import { Readable } from 'node:stream'
import { EventEmitter } from 'node:events'
const [checkout, directory, phase] = process.argv.slice(2)
assert.ok(directory.startsWith(await realpath(tmpdir()) + '/') && await realpath(directory) === directory)
assert.equal((await stat(directory)).mode & 0o777, 0o700)
assert.ok(['initial','correction'].includes(phase))
// Preserve the original producer's numerical representation and report digest.
// JSON.stringify would change a retained 0.0 to 0.
const original = await readFile(join(checkout,'tests/fixtures/household-advice-v1.json'))
const fixture = JSON.parse(original)
const { householdAdvicePlugin } = await import(pathToFileURL(resolve(checkout,'src/lib/household/adviceServer.js')))
const source = join(directory, 'advice.json')
const events = join(directory, 'advice-feedback.json')
const at = Date.parse(fixture.evaluated_at)
let delta = 0
if (phase === 'initial') await writeFile(source, original, {mode:0o600, flag:'wx'})
let handler, posts = 0
const app = householdAdvicePlugin({directory, now: () => at + delta})
app.configureServer({middlewares: {use (fn) {handler = fn}}})
async function submit(seconds, event_id, kind, expected = 200, corrects = null, patch = {}) {
  delta = 1000*seconds
  const body = {event_id, kind, corrects, report_id: fixture.report_id,
    recommendation_id: fixture.recommendations[0].recommendation_id,
    snooze_until: kind === 'snooze' ? new Date(at+60000).toISOString() : null, ...patch}
  const req = Object.assign(Readable.from([Buffer.from(JSON.stringify(body))]), {
    method:'POST', url:'/api/household-advice-feedback',
    headers:{host:'localhost',origin:'http://localhost','content-type':'application/json'}
  })
  const res = Object.assign(new EventEmitter(), {
    writeHead(status) {this.result = status; this.headersSent = true},
    setHeader() {},
    end(data) { this.data = JSON.parse(data); this.writableEnded = true }
  })
  await handler(req,res,() => assert.fail('Unexpected route'))
  assert.equal(res.result,expected,kind + ' in ' + phase)
  if (expected === 200) assert.equal(res.data.status, 'retained')
  posts++
}
try {
  if (phase === 'initial') {
    await submit(0,'report-taken','report_action_taken')
    await submit(1,'report-taken','report_action_taken')
    await submit(2,'report-taken','dismiss',409)
    await submit(3,'hold-it','snooze')
    await submit(4,'acknowledge-1','acknowledge')
    await submit(5,'dismiss-1','dismiss')
    await submit(6,'other','dismiss',409,null,{report_id:'f'.repeat(64)})
  } else {
    assert.ok(at + 180000 > Date.parse(fixture.valid_until))
    await submit(180,'not-present','undo',400,'missing')
    await submit(181,'remove-report','undo',200,'report-taken')
    await submit(182,'remove-report','undo',200,'report-taken')
    await submit(183,'extra','undo',400,'remove-report')
  }
  const {events: rows} = JSON.parse(await readFile(events))
  assert.equal(rows.length,phase === 'initial' ? 4 : 5)
  assert.ok(rows.every(r => r.report_id === fixture.report_id && r.episode_id === fixture.recommendations[0].episode_id &&
    r.recommendation_id === fixture.recommendations[0].recommendation_id && r.origin === 'operator'))
  console.log(JSON.stringify({phase,posts,rows:rows.length,version:process.version,epoch:fixture.evaluated_at}))
} finally { app.closeBundle() }
