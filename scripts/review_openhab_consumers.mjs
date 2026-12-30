/** Offline reference inventory. Analyze configuration as data. Never import or
 * execute a rule. Return installed Item names, static operations and opaque
 * counts only. A configured reference says nothing about actual delivery. */
import { parse } from 'acorn'
import { createHash } from 'node:crypto'

const digest = value => createHash('sha256').update(value).digest('hex')
const identifier = /^[A-Za-z0-9_.:-]{1,180}$/
const name = value => identifier.test(value ?? '') ? value : 'unresolved'
const literal = node => node?.type === 'Literal' && typeof node.value === 'string' ? node.value : null
const method = node => node?.type === 'MemberExpression' ? node.computed
  ? literal(node.property) : node.property.name : node?.type === 'Identifier' ? node.name : null
const targets = new Set(['getItem', 'getItemState', 'postUpdate', 'sendCommand', 'sendCommandIfDifferent',
  'postUpdateIfDifferent', 'getItemsByTag', 'getMembers', 'getItemsByGroup', 'persist', 'historicState'])

function inspect(source, names) {
  const out = { sha256: digest(source), parsed: false, literalCalls: [], unresolved: [], references: new Set() }
  if (Buffer.byteLength(source) > 512 * 1024) throw Error('Rule too large')
  // Names in comments, arbitrary strings and keys are possible leads.
  // Classify them separately from literal arguments in the syntax tree.
  for (const token of source.match(/[a-zA-Z_][a-zA-Z_0-9]*/g) ?? []) if (names.has(token)) out.references.add(token)
  out.references = [...out.references].sort()
  let tree
  try { tree = parse(source, { ecmaVersion:'latest', sourceType:'module', locations:true, allowReturnOutsideFunction:true }) }
  catch { return out }
  out.parsed = true
  const stack = [tree]
  let nodes = 0
  while (stack.length) {
    const node = stack.pop()
    if (!node || typeof node !== 'object' || !node.type) continue
    if (++nodes > 150000) throw Error('Rule syntax budget exceeded')
    if (node.type === 'CallExpression') {
      const op = method(node.callee)
      if (targets.has(op)) {
        const owner = node.callee.object
        const receiver = owner?.type === 'CallExpression' && method(owner.callee) === 'getItem'
          ? literal(owner.arguments[0]) : null
        const direct = node.callee.type === 'Identifier' || ['items','events','ir'].includes(owner?.name)
        const target = receiver ?? (op === 'getItem' || direct ? literal(node.arguments[0]) : null)
        const row = { op, line: node.loc.start.line }
        if (names.has(target)) out.literalCalls.push({ ...row, item:target })
        else out.unresolved.push(row)
      }
    }
    for (const child of Object.values(node)) {
      if (Array.isArray(child)) {
        for (const element of child) if (element?.type) stack.push(element)
      } else if (child?.type) stack.push(child)
    }
  }
  return out
}

export function inventory({ names, rules, files = [], pages = [], widgets = [], sitemaps = [], documents = [] }) {
  if (![names,rules,files,pages,widgets,sitemaps,documents].every(Array.isArray) || names.length > 4096 ||
      rules.length > 512 || files.length > 128 || pages.length + widgets.length + sitemaps.length + documents.length > 512 ||
      !names.every(n => typeof n === 'string' && identifier.test(n)) || names.length !== new Set(names).size) {
    throw Error('Bounded openHAB inventory required')
  }
  const installed = new Set(names), entries = []
  function entry(type, uid, description, code = []) {
    const raw = JSON.stringify(description)
    if (Buffer.byteLength(raw) > 2 * 1024 * 1024) throw Error("Oversize configuration")
    const refs = (raw.match(/[A-Za-z_][A-Za-z0-9_]*/g) ?? []).filter(n => installed.has(n))
    const sources = code.map(text => inspect(text, installed))
    const row = {type, uid:name(uid), sha256:digest(raw), items:[...new Set(refs)].sort(), sources}
    if (['page', 'widget'].includes(type)) {
      row.documents = documents.filter(d => raw.includes('/static/' + d.name)).map(d => name(d.name))
    }
    entries.push(row)
  }
  for (const r of rules) {
    const modules = ['triggers','conditions','actions'].flatMap(k => r[k] ?? [])
    if (modules.length > 256) throw Error('Too many rule modules')
    const scripts = modules.flatMap(m => typeof m.configuration?.script === 'string' ? [m.configuration.script] : [])
    entry('rule', r.uid, r, scripts)
    entries.at(-1).declared = modules.flatMap(m => {
      const item = m.configuration?.itemName
      return installed.has(item) ? [{ item, op:name(m.type) }] : []
    })
    entries.at(-1).scriptWithoutSource = modules.some(m =>
      /script/i.test(m.type) && typeof m.configuration?.script !== 'string')
  }
  for (const file of files) entry('file', file.name, file.source, [file.source])
  for (const d of documents) {
    entry('document', d.name, d.source)
    const route = /target\.hash\s*=\s*['"](\/[a-z0-9-]{1,80})['"]/.exec(d.source)
    if (route) entries.at(-1).routeCandidate = route[1]
  }
  for (const page of pages) entry('page',page.uid,page)
  for (const widget of widgets) entry('widget',widget.uid,widget)
  for (const sitemap of sitemaps) entry('sitemap',sitemap.name,sitemap.source)
  return { schema:'earthship-configured-consumers/v1', count:names.length, entries,
    execution_verified:false, rendered:false, control_authority:false }
}
