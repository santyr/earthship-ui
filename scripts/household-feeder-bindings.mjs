// Nonexecuting receiver inventory. A fixture name is not physical isolation.
import {createHash} from 'node:crypto';
import {parse} from 'acorn';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';

const SOURCES = new Map([
  ['88bd9ec4de', {sha: '730053e0f3245cb83461e3fe6e3b05d49c8b508631e8cdb4a889c8be8d915978',
    variant: 'legacy', ledger: 'REQUEST_ITEM', actuatorLine: 376, counterLine: 377, ledgerLine: 274,
    safeOffCallers: [417,422], timerLine: 383, counterCheckKind: 'finite_number',
    sites: new Map([[254,['sendCommand','ACTUATOR_ITEM',['OFF']]], [381,['sendCommand','ACTUATOR_ITEM',['ON']]],
      [385,['sendCommand','ACTUATOR_ITEM',['OFF']]], [389,['postUpdate','COUNTER_ITEM']]]),
    stateReceivers: {requestItem: 'REQUEST_ITEM', counter: 'COUNTER_ITEM'}}],
  ['lightning_goats_owner_v2_fixture', {sha: '4f02d5ad19635c9842c83256cdb024107e38547eb8bd58eb7796960ed3b23053',
    variant: 'fixture_v2', ledger: 'LEDGER_ITEM', actuatorLine: 351, counterLine: 352, ledgerLine: 297,
    safeOffCallers: [346,366], timerLine: 363, counterCheckKind: 'nonnegative_safe_integer_below_max',
    sites: new Map([[195,['postUpdate','LEDGER_ITEM']], [262,['sendCommand','ACTUATOR_ITEM',['OFF']]],
      [361,['sendCommand','ACTUATOR_ITEM',['ON']]], [370,['sendCommand','ACTUATOR_ITEM',['OFF']]]]),
    stateReceivers: {ledgerItem: 'LEDGER_ITEM', counter: 'COUNTER_ITEM'}}],
]);
const unsupported = () => {throw new TypeError('Unsupported feeder UID, source or Item contract');};

export function reviewFeederBindings(source, {uid, items = []} = {}) {
  const spec = SOURCES.get(uid);
  if (!spec || typeof source !== 'string' || source.length > 524288
    || createHash('sha256').update(source).digest('hex') !== spec.sha
    || !Array.isArray(items) || items.length > 4096) unsupported();
  const metadata = new Map();
  for (const item of items) {
    if (!item || typeof item.name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,255}$/.test(item.name)
      || typeof item.type !== 'string' || item.type.length > 128 || metadata.has(item.name)) unsupported();
    metadata.set(item.name, item.type);
  }
  const tree = parse(source, {ecmaVersion: 'latest', sourceType: 'script', locations: true});
  const declarations = tree.body.flatMap(x => x.type === 'VariableDeclaration' ? x.declarations : []);
  const constant = name => declarations.find(x => x.id.name === name).init.value;
  const contracts = new Map([['REQUEST_ITEM','String'],['RESULT_ITEM','String'],
    ['ACTUATOR_ITEM','Switch'],['COUNTER_ITEM','Number'],[spec.ledger,'String']]);
  for (const [name,type] of contracts) if (metadata.get(constant(name)) !== type) unsupported();
  // Each exact source pins the sole actuator/counter/ledger assignments, nullable
  // initialization, all helper callers and closure references. Neither variant
  // reassigns those receivers after lookup. Their UID/hash namespaces, receipt
  // formats and counter checks are deliberately not interchangeable.
  const ordinary = analyzeItemBindings(source, {itemNames: [...metadata.keys()]});
  if (ordinary.operations.some(x => !x.installed)) unsupported();
  const operations = [...ordinary.operations];
  const binding = symbol => ({role: 'reviewed_fixed_feeder_receiver', reviewedSourceSha256: spec.sha,
    uid, variant: spec.variant, symbol,
    assignmentLine: symbol === 'ACTUATOR_ITEM' ? spec.actuatorLine
      : symbol === 'COUNTER_ITEM' ? spec.counterLine : spec.ledgerLine,
    ...(symbol === 'ACTUATOR_ITEM' ? {safeOffCallerLines: spec.safeOffCallers, timerLine: spec.timerLine} : {})});
  for (const unresolved of ordinary.unresolved) {
    const operation = unresolved.operation.replace(/^dynamic_/, ''), site = spec.sites.get(unresolved.line);
    if (!site || site[0] !== operation) unsupported();
    operations.push({operation, line: unresolved.line, item: constant(site[1]), installed: true,
      resolution: 'exact_reviewed_feeder_receiver_source',
      bindings: [{...binding(site[1]), ...(site[2] ? {potentialCommands: site[2]} : {})}]});
  }
  // The ordinary analyzer omits state reads on receivers it cannot yet type.
  // Recover only known Item receivers; historical previous.state records are
  // separate persistence data and are not relabeled as current Item reads.
  function inspect(node) {
    if (node.type === 'MemberExpression' && !node.computed && node.property.name === 'state'
      && node.object.type === 'Identifier') {
      const symbol = spec.stateReceivers[node.object.name], line = node.loc.start.line;
      if (symbol) {
        const item = constant(symbol);
        if (!operations.some(x => x.operation === 'state_read' && x.line === line && x.item === item))
          operations.push({operation: 'state_read', line, item, installed: true,
            resolution: 'exact_reviewed_feeder_receiver_source', bindings: [binding(symbol)]});
      }
    }
    for (const [key,value] of Object.entries(node)) {
      if (['loc','start','end'].includes(key)) continue;
      if (Array.isArray(value)) for (const child of value) {if (child && typeof child.type === 'string') inspect(child);}
      else if (value && typeof value.type === 'string') inspect(value);
    }
  }
  inspect(tree);
  return {...ordinary, schema: 'earthship-reviewed-feeder-receiver-bindings/v1', uid,
    variant: spec.variant, sourceSha256: spec.sha, operations, unresolved: [],
    ledgerVersion: constant('LEDGER_VERSION'),
    receiverBindings: {actuator: constant('ACTUATOR_ITEM'), counter: constant('COUNTER_ITEM'), ledgerItem: constant(spec.ledger)},
    preservedSourceBoundaries: {counterCheckKind: spec.counterCheckKind, timerLine: spec.timerLine,
      safeOffCallerLines: spec.safeOffCallers},
    reviewScope: 'potential receiver target identities in two exact, separate source definitions',
    targetCodeExecuted: false, commandsSent: false, intrinsicRuntimeQualified: false,
    executionEligibilityQualified: false, physicalLinkageQualified: false,
    physicalActionQualified: false, retirementAuthorized: false};
}
