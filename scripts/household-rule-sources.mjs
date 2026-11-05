// Compare reported registration metadata with captured source; never execute it.
import { parse } from 'acorn';
import { createHash } from 'node:crypto';

const digest = source => createHash('sha256').update(source).digest('hex');
const functions = new Set(['FunctionDeclaration', 'FunctionExpression', 'ArrowFunctionExpression']);
const boundedText = source => typeof source === 'string' && Buffer.byteLength(source) <= 524288;

export function associateRuleSources(rules, files) {
  if (!Array.isArray(rules) || rules.length > 4096 || !Array.isArray(files) || files.length > 128)
    throw new TypeError('Bounded rule and file inventories required');
  const paths = new Set(), uids = new Set();
  let fileBytes = 0, ruleBytes = 0;
  for (const file of files) {
    if (!file || typeof file.path !== 'string' || !file.path || file.path.length > 4096
      || paths.has(file.path) || !boundedText(file.source)) throw new TypeError('Invalid file inventory');
    paths.add(file.path);
    fileBytes += Buffer.byteLength(file.source);
  }
  for (const rule of rules) {
    if (!rule || typeof rule.uid !== 'string' || !rule.uid || rule.uid.length > 1024 || uids.has(rule.uid))
      throw new TypeError('Invalid rule identity');
    uids.add(rule.uid);
    const source = rule.configuration?.source;
    if (typeof source === 'string') {
      if (!boundedText(source)) throw new TypeError('Rule source exceeds bound');
      ruleBytes += Buffer.byteLength(source);
    }
  }
  if (fileBytes > 4194304 || ruleBytes > 8388608) throw new RangeError('Source inventory exceeds bound');
  const spans = new Map(), parsedFiles = [];
  let nodeCount = 0;
  for (const file of files) {
    const record = { path: file.path, sha256: digest(file.source), bytes: Buffer.byteLength(file.source) };
    let tree;
    try {
      tree = parse(file.source, { ecmaVersion: 'latest', sourceType: 'module', locations: true });
    } catch (error) {
      parsedFiles.push({ ...record, parsed: false, error: error.name });
      continue;
    }
    parsedFiles.push({ ...record, parsed: true });
    const pending = [tree];
    while (pending.length) {
      const node = pending.pop();
      if (++nodeCount > 200000) throw new RangeError('AST inventory exceeds bound');
      if (functions.has(node.type)) {
        const source = file.source.slice(node.start, node.end), key = digest(source);
        const matches = spans.get(key) ?? [];
        matches.push({ source, path: file.path, file_sha256: record.sha256, type: node.type,
          start_utf16: node.start, end_utf16: node.end, line: node.loc.start.line });
        spans.set(key, matches);
      }
      for (const value of Object.values(node)) {
        if (Array.isArray(value)) {
          for (const child of value) if (child && typeof child.type === 'string') pending.push(child);
        } else if (value && typeof value.type === 'string') pending.push(value);
      }
    }
  }
  let matchCount = 0;
  const associations = rules.map(rule => {
    const source = rule.configuration?.source;
    const supported = rule.configuration?.type === 'application/javascript' && typeof source === 'string';
    let callback = null, registeredSpan = null;
    if (supported) {
      try {
        const tree = parse(source, { ecmaVersion: 'latest', sourceType: 'module' });
        const statement = tree.body.length === 1 ? tree.body[0] : null;
        const node = statement?.type === 'ExpressionStatement' ? statement.expression : statement;
        if (functions.has(node?.type)) {
          callback = source.slice(node.start, node.end);
          registeredSpan = { start_utf16: node.start, end_utf16: node.end, sha256: digest(callback) };
        }
      } catch { /* Unparseable metadata conveys no callback association. */ }
    }
    const matches = callback !== null ? (spans.get(digest(callback)) ?? []).filter(span => span.source === callback)
      .map(({ source: ignored, ...span }) => span).sort((a, b) => a.path.localeCompare(b.path)
        || a.start_utf16 - b.start_utf16) : [];
    matchCount += matches.length;
    if (matchCount > 4096) throw new RangeError('Association output exceeds bound');
    return { uid: rule.uid, source_sha256: supported ? digest(source) : null, registered_span: registeredSpan,
      classification: !supported ? 'source_unavailable_or_unsupported' : callback === null
        ? 'no_single_registered_function' : matches.length === 0
        ? 'no_exact_function_span' : matches.length === 1 ? 'one_exact_function_span' : 'ambiguous_exact_function_spans',
      matches };
  });
  return { schema: 'earthship-registered-rule-source-association/v1', files: parsedFiles, associations,
    source_inventory_complete: parsedFiles.every(file => file.parsed),
    registered_callback_execution_proven: false, source_module_closures_proven: false,
    retirement_eligible: false };
}
