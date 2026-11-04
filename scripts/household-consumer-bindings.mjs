// Offline source evidence only: this module never executes target JavaScript.
import { parse } from 'acorn';

const UNKNOWN = Symbol('unresolved binding');
const FUNCTIONS = new Set(['FunctionDeclaration', 'FunctionExpression', 'ArrowFunctionExpression']);
const BLOCKS = new Set(['BlockStatement', 'ForStatement', 'ForInStatement', 'ForOfStatement',
  'CatchClause', 'SwitchStatement', 'ClassDeclaration', 'ClassExpression', 'StaticBlock']);
const literal = node => node?.type === 'Literal' && typeof node.value === 'string' ? node.value : null;
const member = node => node?.type === 'MemberExpression'
  ? (node.computed ? literal(node.property) : node.property?.name) : null;
const callee = node => node?.type === 'Identifier' ? node.name : member(node);

function children(node) {
  return Object.entries(node).flatMap(([key, value]) => {
    if (['loc', 'start', 'end'].includes(key)) return [];
    if (Array.isArray(value)) return value.filter(x => x && typeof x.type === 'string');
    return value && typeof value.type === 'string' ? [value] : [];
  });
}

function identifiers(pattern) {
  if (!pattern) return [];
  if (pattern.type === 'Identifier') return [pattern.name];
  if (pattern.type === 'RestElement') return identifiers(pattern.argument);
  if (pattern.type === 'AssignmentPattern') return identifiers(pattern.left);
  if (pattern.type === 'ArrayPattern') return pattern.elements.flatMap(identifiers);
  if (pattern.type === 'ObjectPattern') return pattern.properties.flatMap(property =>
    identifiers(property.type === 'RestElement' ? property.argument : property.value));
  return [];
}

export function analyzeItemBindings(source, { itemNames = [] } = {}) {
  if (typeof source !== 'string' || source.length > 524288 || !Array.isArray(itemNames)
    || itemNames.length > 4096 || itemNames.some(x => typeof x !== 'string' || !x || x.length > 256)) {
    throw new TypeError('Bounded source and explicit Item identity list required');
  }
  const installed = new Set(itemNames);
  const tree = parse(source, { ecmaVersion: 'latest', sourceType: 'module', locations: true,
    allowReturnOutsideFunction: true });
  const scopes = new WeakMap();
  let count = 0;
  const makeScope = (parent, type, functionScope = false) =>
    ({ parent, type, functionScope, bindings: new Map() });
  const bindUnknown = (scope, pattern) => {
    for (const name of identifiers(pattern)) scope.bindings.set(name, UNKNOWN);
  };
  // Build every declaration first, so hoisted vars and parameters cannot be
  // mistaken for an outer const. Mutable bindings deliberately stay unknown.
  function bind(node, parent) {
    if (++count > 200000) throw new RangeError('Bounded syntax tree required');
    let scope = parent;
    if (node.type === 'Program') scope = makeScope(null, node.type, true);
    else if (FUNCTIONS.has(node.type)) {
      if (node.type === 'FunctionDeclaration') bindUnknown(parent, node.id);
      scope = makeScope(parent, node.type, true);
      bindUnknown(scope, node.id);
      for (const parameter of node.params) bindUnknown(scope, parameter);
    } else if (BLOCKS.has(node.type)) {
      if (node.type === 'ClassDeclaration') bindUnknown(parent, node.id);
      scope = makeScope(parent, node.type, node.type === 'StaticBlock');
      if (node.type.startsWith('Class')) bindUnknown(scope, node.id);
      if (node.type === 'CatchClause') bindUnknown(scope, node.param);
    }
    scopes.set(node, scope);
    if (node.type === 'VariableDeclaration') {
      let target = scope;
      if (node.kind === 'var') while (!target.functionScope) target = target.parent;
      for (const declaration of node.declarations) {
        bindUnknown(target, declaration.id);
        if (node.kind === 'const' && declaration.id.type === 'Identifier') {
          target.bindings.set(declaration.id.name, { expression: declaration.init, scope,
            name: declaration.id.name, line: declaration.loc.start.line, scopeType: scope.type });
        }
      }
    }
    if (node.type === 'ImportDeclaration') {
      for (const specifier of node.specifiers) bindUnknown(scope, specifier.local);
    }
    for (const child of children(node)) bind(child, scope);
  }
  bind(tree, null);

  function resolve(node, scope, seen = new Set(), depth = 0) {
    if (!node || depth > 32) return null;
    const text = literal(node);
    if (text !== null) return text.length <= 256 ? { value: text, bindings: [] } : null;
    if (node.type === 'Identifier') {
      let owner = scope;
      while (owner && !owner.bindings.has(node.name)) owner = owner.parent;
      const binding = owner?.bindings.get(node.name);
      if (!binding || binding === UNKNOWN || seen.has(binding)) return null;
      const next = resolve(binding.expression, binding.scope, new Set([...seen, binding]), depth + 1);
      return next && { value: next.value, bindings: [{ name: binding.name,
        line: binding.line, scopeType: binding.scopeType }, ...next.bindings] };
    }
    if (node.type === 'BinaryExpression' && node.operator === '+') {
      const a = resolve(node.left, scope, seen, depth + 1);
      if (!a) return null;
      const b = resolve(node.right, scope, seen, depth + 1);
      return b && a.value.length + b.value.length <= 256
        ? { value: a.value + b.value, bindings: [...a.bindings, ...b.bindings] } : null;
    }
    if (node.type === 'TemplateLiteral') {
      let value = '', bindings = [];
      for (let i = 0; i < node.quasis.length; i++) {
        if (node.quasis[i].value.cooked === null) return null;
        if (value.length + node.quasis[i].value.cooked.length > 256) return null;
        value += node.quasis[i].value.cooked;
        if (i < node.expressions.length) {
          const expression = resolve(node.expressions[i], scope, seen, depth + 1);
          if (!expression) return null;
          if (value.length + expression.value.length > 256) return null;
          value += expression.value; bindings.push(...expression.bindings);
        }
      }
      return { value, bindings };
    }
    // Calls, mutable object properties and runtime expressions are not evidence
    // of an immutable target, even when their declaration uses const.
    return null;
  }
  const operations = [], unresolved = [], relatedConstants = [];
  function lookup(node, scope = scopes.get(node), seen = new Set(), depth = 0) {
    if (!node || depth > 32) return null;
    if (node.type === 'CallExpression' && callee(node.callee) === 'getItem') {
      return resolve(node.arguments[0], scopes.get(node));
    }
    // A const can retain an Item receiver without making arbitrary object
    // properties immutable. Only direct getItem results and lexical aliases
    // are followed; calls, properties and mutable bindings stay unresolved.
    if (node.type !== 'Identifier') return null;
    let owner = scope;
    while (owner && !owner.bindings.has(node.name)) owner = owner.parent;
    const binding = owner?.bindings.get(node.name);
    if (!binding || binding === UNKNOWN || seen.has(binding)) return null;
    const target = lookup(binding.expression, binding.scope,
      new Set([...seen, binding]), depth + 1);
    return target && { value: target.value, bindings: [{ name: binding.name,
      line: binding.line, scopeType: binding.scopeType, role: 'item_receiver' }, ...target.bindings] };
  }
  function record(operation, node, target) {
    if (!target) {
      unresolved.push({ operation: 'dynamic_' + operation, line: node.loc.start.line });
      return;
    }
    operations.push({ operation, item: target.value, line: node.loc.start.line,
      installed: installed.has(target.value), resolution: target.bindings.length ? 'lexical_const' : 'literal',
      bindings: target.bindings });
  }
  function inspect(node) {
    const text = literal(node);
    if (text !== null && text.length <= 256 && /^(Forecast_|Predicted_|Thermal_|Household_|Shade_|Vent_|Astro_)[A-Za-z0-9_]*$/.test(text)) {
      relatedConstants.push({ item: text, line: node.loc.start.line, installed: installed.has(text) });
    }
    if (node.type === 'CallExpression') {
      const method = callee(node.callee);
      if (method === 'getItem') record('lookup', node, lookup(node));
      else if (['postUpdate', 'sendCommand'].includes(method)) {
        const namespace = node.callee.object?.name;
        const target = lookup(node.callee.object) ??
          ((node.callee.type === 'Identifier' || ['events', 'items'].includes(namespace))
            ? resolve(node.arguments[0], scopes.get(node)) : null);
        record(method, node, target);
      }
    }
    if (node.type === 'MemberExpression' && ['state', 'rawState', 'numericState', 'quantityState'].includes(member(node))
      && (node.object.type === 'Identifier' && lookup(node.object)
        || node.object.type === 'CallExpression' && callee(node.object.callee) === 'getItem')) {
      record('state_read', node, lookup(node.object));
    }
    for (const child of children(node)) inspect(child);
  }
  inspect(tree);
  return { schema: 'earthship-consumer-binding-evidence/v1', operations, unresolved, relatedConstants,
    targetCodeExecuted: false, executionEligibilityQualified: false };
}
