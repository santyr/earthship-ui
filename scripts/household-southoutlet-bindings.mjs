// Exact installed-source target review, not a controller or install template.
import {createHash} from 'node:crypto';
import {parse} from 'acorn';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';

const SOURCE = '4c34780e544d80af8eb36d047a949fa30e0198bb50fa57650285052db3c52d9b';
const TYPES = {voltageItem: 'Number:ElectricPotential', socEvidenceItem: 'String', bmsCommsItem: 'String',
  lowSocCutoffItem: 'Number', southPumpItem: 'Switch', eastPumpItem: 'Switch', lastRunItem: 'DateTime',
  statusItem: 'String', skyConditionItem: 'String', sunElevationItem: 'Number:Angle', requestItem: 'String',
  resultItem: 'String', lastCycleStartItem: 'DateTime', lastCycleItem: 'String'};
const STATE_CALLERS = {voltageItem: {direct: [495], numeric: [493,670,816]},
  socEvidenceItem: {direct: [464]}, bmsCommsItem: {direct: [497]}, lowSocCutoffItem: {numeric: [457]},
  southPumpItem: {direct: [164,447,576,624]}, eastPumpItem: {direct: [164,447,576,624]},
  lastRunItem: {direct: [534]}, skyConditionItem: {direct: [526]},
  sunElevationItem: {direct: [517], numeric: [512]}, lastCycleStartItem: {direct: [532]}};
const unsupported = () => {throw new TypeError('Unsupported installed SouthOutlet source or Item contract');};

export function reviewSouthOutletBindings(source, {items = []} = {}) {
  if (typeof source !== 'string' || source.length > 524288
    || createHash('sha256').update(source).digest('hex') !== SOURCE
    || !Array.isArray(items) || items.length > 4096) unsupported();
  const metadata = new Map();
  for (const item of items) {
    if (!item || typeof item.name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,255}$/.test(item.name)
      || typeof item.type !== 'string' || item.type.length > 128 || metadata.has(item.name)) unsupported();
    metadata.set(item.name, item.type);
  }
  const tree = parse(source, {ecmaVersion: 'latest', sourceType: 'script', locations: true});
  const cfg = tree.body.flatMap(x => x.type === 'VariableDeclaration' ? x.declarations : [])
    .find(x => x.id.name === 'CFG').init;
  const fields = new Map(cfg.properties.map(p => [p.key.name, p]));
  const row = key => ({key, item: fields.get(key).value.value, sourceLine: fields.get(key).loc.start.line});
  const targets = Object.keys(TYPES).map(row);
  for (const target of targets) if (metadata.get(target.item) !== TYPES[target.key]) unsupported();
  const stateRows = Object.keys(STATE_CALLERS).map(row);
  const pumpRows = ['southPumpItem','eastPumpItem'].map(row);
  // The exact source pins both beginCycle callers (737/863), each passing
  // selectedPumpItem (743/871). That selector returns only the two CFG names.
  // pumpItems/filter/every/stop loops use the same names. The timer captures
  // const pump (550), then const actuator (571); safeOff's only caller passes
  // that receiver (605). Neither request payloads nor labels select an Item.
  const ordinary = analyzeItemBindings(source, {itemNames: [...metadata.keys()]});
  if (ordinary.operations.some(x => !x.installed)) unsupported();
  const operations = [...ordinary.operations];
  for (const unresolved of ordinary.unresolved) {
    const operation = unresolved.operation.replace(/^dynamic_/, ''), line = unresolved.line;
    let rows, role;
    if (line === 128 && ['lookup','state_read'].includes(operation)) {
      rows = stateRows; role = 'reviewed_state_helper_domain';
    } else if (line === 143 && ['lookup','sendCommand'].includes(operation)) {
      rows = pumpRows; role = 'reviewed_pump_command_helper';
    } else if (line === 438 && operation === 'sendCommand'
      || line === 571 && operation === 'lookup' || line === 581 && operation === 'sendCommand') {
      rows = pumpRows; role = 'reviewed_captured_pump_receiver';
    } else unsupported();
    for (const target of rows) operations.push({operation, line, item: target.item, installed: true,
      resolution: 'exact_reviewed_installed_southoutlet_source', bindings: [{role,
        reviewedSourceSha256: SOURCE, property: target.key, sourceLine: target.sourceLine,
        ...(line === 128 ? {stateCallerLines: STATE_CALLERS[target.key].direct ?? [],
          numericCallerLines: STATE_CALLERS[target.key].numeric ?? [], numericForwardLine: 168}
          : {selectorLine: 153, beginCycleCallerLines: [737,863], capturedPumpLine: 550, receiverLine: 571}),
        ...(operation === 'sendCommand' ? {potentialCommands: line === 143 ? ['ON','OFF'] : ['OFF']} : {})}]});
  }
  const expression = key => source.slice(fields.get(key).value.start, fields.get(key).value.end);
  return {...ordinary, schema: 'earthship-reviewed-installed-southoutlet-bindings/v1', sourceSha256: SOURCE,
    operations, unresolved: [], targets,
    pumpSelection: {targets: pumpRows.map(x => x.item), selectorLine: 153, callerLines: [737,863],
      argumentLines: [743,871], capturedPumpLine: 550, receiverLine: 571},
    preservedSourceBoundaries: {socEvidenceItem: row('socEvidenceItem').item,
      cycleMsExpression: expression('cycleMs'), requiredGapMsExpression: expression('requiredGapMs'),
      socReceiptReaderLine: 463, receiptClockCheckLines: [481,482,483], timerOwnershipCheckLine: 570,
      interlockLines: [554,607]},
    reviewScope: 'potential Item targets in exact installed source, distinct from older staged rewrite',
    targetCodeExecuted: false, commandsSent: false, intrinsicRuntimeQualified: false,
    executionEligibilityQualified: false, physicalActionQualified: false, retirementAuthorized: false};
}
