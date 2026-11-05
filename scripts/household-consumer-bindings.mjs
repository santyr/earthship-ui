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
  const scopes = new WeakMap(), parents = new WeakMap(), functions = [], records = [], localReceivers = [];
  const assignedFunctions = new WeakMap();
  let count = 0, resolutions = 0;
  function resolutionStep() {
    if (++resolutions > 200000) throw new RangeError('Bounded binding resolution required');
  }
  const makeScope = (parent, type, functionScope = false) =>
    ({ parent, type, functionScope, bindings: new Map() });
  const bindUnknown = (scope, pattern) => {
    for (const name of identifiers(pattern)) scope.bindings.set(name, UNKNOWN);
  };
  function scalarExpression(node, depth = 0) {
    if (!node || depth > 32) return false;
    if (node.type === 'Literal') return node.value === null
      || ['string','number','boolean'].includes(typeof node.value);
    if (node.type === 'Identifier') return true;
    if (node.type === 'MemberExpression') return node.object.type === 'Identifier' && member(node) !== null;
    if (node.type === 'BinaryExpression' && ['+','-','*','/','%','**','<<','>>','>>>','|','&','^'].includes(node.operator)) {
      return scalarExpression(node.left, depth + 1) && scalarExpression(node.right, depth + 1);
    }
    if (node.type === 'UnaryExpression' && ['+','-','!','~','typeof','void'].includes(node.operator)) {
      return scalarExpression(node.argument, depth + 1);
    }
    return node.type === 'TemplateLiteral' && node.expressions.every(x => scalarExpression(x, depth + 1));
  }
  function scalarRecord(expression) {
    if (expression?.type !== 'ObjectExpression' || expression.properties.length > 64) return null;
    const fields = new Map();
    for (const property of expression.properties) {
      const key = property.key?.type === 'Identifier' ? property.key.name : literal(property.key);
      if (property.type !== 'Property' || property.computed || property.method || property.kind !== 'init'
        || key === null || key === '__proto__' || key.length > 256 || fields.has(key)
        || !scalarExpression(property.value)) return null;
      fields.set(key, property.value);
    }
    return fields;
  }
  function localFunctionScope(scope) {
    while (scope && !scope.functionScope) scope = scope.parent;
    return scope && FUNCTIONS.has(scope.type) ? scope : null;
  }
  function scopeContains(scope, ancestor) {
    while (scope && scope !== ancestor) scope = scope.parent;
    return scope === ancestor;
  }
  // Build every declaration first, so hoisted vars and parameters cannot be
  // mistaken for an outer const. Scalar mutable bindings stay unknown; local
  // receiver candidates require an independent complete-reference proof.
  function bind(node, parent) {
    if (++count > 200000) throw new RangeError('Bounded syntax tree required');
    let scope = parent;
    if (node.type === 'Program') scope = makeScope(null, node.type, true);
    else if (FUNCTIONS.has(node.type)) {
      let declaration = assignedFunctions.get(node);
      if (node.type === 'FunctionDeclaration') {
        declaration = { kind: 'function', node, declaration: node, name: node.id.name,
          line: node.loc.start.line, callers: [], closed: true };
        parent.bindings.set(node.id.name, declaration); functions.push(declaration);
      }
      scope = makeScope(parent, node.type, true);
      bindUnknown(scope, node.id);
      for (const parameter of node.params) bindUnknown(scope, parameter);
      if (declaration) {
        if (node.id) scope.bindings.set(node.id.name, declaration);
        node.params.forEach((parameter, index) => {
          if (parameter.type === 'Identifier') scope.bindings.set(parameter.name,
            { kind: 'parameter', declaration, index, name: parameter.name,
              line: parameter.loc.start.line, scopeType: scope.type, mutable: false });
        });
      }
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
        const prior = declaration.id.type === 'Identifier' ? target.bindings.get(declaration.id.name) : UNKNOWN;
        if (prior?.kind === 'local_receiver') prior.receiver_closed = false;
        bindUnknown(target, declaration.id);
        if (node.kind === 'const' && declaration.id.type === 'Identifier') {
          let binding = { expression: declaration.init, scope, declaration: node,
            name: declaration.id.name, line: declaration.loc.start.line, scopeType: scope.type };
          const fields = scalarRecord(declaration.init);
          if (fields) {
            Object.assign(binding, { record_fields: fields, record_closed: true }); records.push(binding);
          }
          if (['FunctionExpression','ArrowFunctionExpression'].includes(declaration.init?.type)) {
            binding = {kind: 'function', node: declaration.init, declaration: node,
              name: declaration.id.name, line: declaration.id.loc.start.line,
              assigned: true, callers: [], closed: true};
            assignedFunctions.set(declaration.init, binding); functions.push(binding);
          }
          target.bindings.set(declaration.id.name, binding);
        } else if (['let','var'].includes(node.kind) && declaration.init && declaration.id.type === 'Identifier' && prior === undefined) {
          const functionScope = localFunctionScope(scope);
          let loop = false;
          for (let parentNode = parents.get(node); parentNode && !FUNCTIONS.has(parentNode.type);
            parentNode = parents.get(parentNode)) {
            if (['ForStatement','ForInStatement','ForOfStatement','WhileStatement','DoWhileStatement'].includes(parentNode.type)) loop = true;
          }
          if (functionScope && !loop) {
            const binding = { kind: 'local_receiver', expression: declaration.init, scope,
              declaration: node, declarationKind: node.kind, receiver_function: functionScope,
              receiver_closed: true, name: declaration.id.name, line: declaration.loc.start.line,
              scopeType: scope.type };
            target.bindings.set(declaration.id.name, binding); localReceivers.push(binding);
          }
        }
        const loop = parents.get(node);
        if (node.kind === 'const' && loop?.type === 'ForOfStatement' && !loop.await
          && loop.left === node && node.declarations.length === 1) {
          const pattern = declaration.id;
          const names = pattern.type === 'Identifier' ? [pattern]
            : pattern.type === 'ArrayPattern' && pattern.elements.length === 2
              && pattern.elements.every(x => x?.type === 'Identifier')
              && pattern.elements[0].name !== pattern.elements[1].name ? pattern.elements : [];
          for (const [index, identifier] of names.entries()) target.bindings.set(identifier.name,
            {kind: 'record_iteration', name: identifier.name, line: identifier.loc.start.line,
              scopeType: scope.type, scope, loop, pattern: pattern.type,
              component: pattern.type === 'Identifier' ? 'value' : index === 0 ? 'key' : 'value',
              iteration_closed: true});
        }
      }
    }
    if (node.type === 'ImportDeclaration') {
      for (const specifier of node.specifiers) bindUnknown(scope, specifier.local);
    }
    for (const child of children(node)) { parents.set(child, node); bind(child, scope); }
  }
  bind(tree, null);

  function bindingFor(node, scope = scopes.get(node)) {
    let owner = scope;
    while (owner && !owner.bindings.has(node.name)) owner = owner.parent;
    return owner?.bindings.get(node.name);
  }
  function reference(node) {
    const parent = parents.get(node);
    if (!parent) return false;
    if (parent.type === 'MemberExpression' && parent.property === node && !parent.computed) return false;
    if (parent.type === 'Property' && parent.key === node && !parent.computed && !parent.shorthand) return false;
    if (['FunctionDeclaration','FunctionExpression','ArrowFunctionExpression'].includes(parent.type)
      && (parent.id === node || parent.params.includes(node))) return false;
    return !(parent.type === 'VariableDeclarator' && parent.id === node);
  }
  function written(node) {
    let parent = parents.get(node);
    while (parent && ['ArrayPattern','ObjectPattern','Property','RestElement','AssignmentPattern'].includes(parent.type)) {
      node = parent; parent = parents.get(node);
    }
    return parent && (parent.type === 'AssignmentExpression' && parent.left === node
      || parent.type === 'UpdateExpression' && parent.argument === node
      || ['ForOfStatement','ForInStatement'].includes(parent.type) && parent.left === node);
  }
  let dynamicScope = false, unsafeEnumerators = false;
  function enumeration(node) {
    if (node?.type !== 'CallExpression' || node.optional || node.arguments.length !== 1
      || node.arguments[0]?.type !== 'Identifier' || node.callee.type !== 'MemberExpression'
      || node.callee.optional || node.callee.object.type !== 'Identifier'
      || node.callee.object.name !== 'Object' || bindingFor(node.callee.object) !== undefined
      || !['values','entries'].includes(member(node.callee))) return null;
    return {kind: member(node.callee), record: bindingFor(node.arguments[0])};
  }
  function callers(node) {
    if (node.type === 'ThisExpression' || node.type === 'MemberExpression'
      && (['Object','constructor','__proto__','prototype'].includes(member(node))
        || ['values','entries'].includes(member(node)) && written(node))) unsafeEnumerators = true;
    if (node.type === 'MemberExpression' && ['eval','Function'].includes(member(node))) dynamicScope = true;
    if (node.type === 'FunctionDeclaration') {
      const parent = parents.get(node);
      // Captured OpenHAB scripts are not necessarily strict modules. Annex B
      // block declarations can also assign an enclosing binding at runtime.
      if (parent?.type !== 'Program' && !(parent?.type === 'BlockStatement'
        && FUNCTIONS.has(parents.get(parent)?.type))) dynamicScope = true;
    }
    if (node.type === 'Identifier' && reference(node)) {
      const binding = bindingFor(node), parent = parents.get(node);
      if (binding === undefined && ['globalThis','global','window','self','Reflect','Array','Symbol'].includes(node.name)) unsafeEnumerators = true;
      if (binding === undefined && node.name === 'Object') {
        const call = parents.get(parent);
        if (parent?.type !== 'MemberExpression' || parent.object !== node || !enumeration(call)) unsafeEnumerators = true;
      }
      // Sloppy-mode arguments aliases and dynamically evaluated bindings cannot
      // establish a closed source call graph.
      if (['eval','Function','arguments'].includes(node.name)) dynamicScope = true;
      if (binding?.kind === 'function') {
        // A spread can shift every subsequent positional parameter. Even a
        // literal array is outside this transform's scalar argument contract.
        if (binding.assigned && node.start < binding.node.end) binding.closed = false;
        if (parent.type === 'CallExpression' && parent.callee === node && !parent.optional
          && !parent.arguments.some(argument => argument.type === 'SpreadElement')) binding.callers.push(parent);
        else binding.closed = false;
      }
      if (binding?.kind === 'parameter' && written(node)) binding.mutable = true;
      if (binding?.kind === 'record_iteration' && written(node)) binding.iteration_closed = false;
      if (binding?.kind === 'local_receiver' && (written(node)
        || node.start < binding.expression.end
        || localFunctionScope(scopes.get(node)) !== binding.receiver_function
        || !scopeContains(scopes.get(node), binding.scope))) binding.receiver_closed = false;
      if (binding?.record_fields) {
        let use = parents.get(parent);
        while (use?.type === 'ChainExpression') use = parents.get(use);
        const copy = enumeration(parent);
        if (copy?.record === binding) binding.enumerated = true;
        else if (parent.type !== 'MemberExpression' || parent.object !== node
          || !binding.record_fields.has(member(parent)) || written(parent)
          || use?.type === 'UnaryExpression' && use.operator === 'delete'
          || ['CallExpression','NewExpression'].includes(use?.type) && use.callee === parent
          || use?.type === 'TaggedTemplateExpression' && use.tag === parent) binding.record_closed = false;
      }
    }
    for (const child of children(node)) callers(child);
  }
  callers(tree);
  for (const fn of functions) {
    if (dynamicScope || parents.get(fn.declaration)?.type.startsWith('Export') || fn.callers.length > 64) fn.closed = false;
  }
  for (const binding of localReceivers) {
    if (dynamicScope) binding.receiver_closed = false;
  }
  for (const record of records) {
    if (dynamicScope || record.enumerated && unsafeEnumerators
      || parents.get(record.declaration)?.type.startsWith('Export')) record.record_closed = false;
  }

  const value = text => ({ value: text, bindings: [], contexts: new Map() });
  function combine(left, right) {
    if (!left || !right || left.length * right.length > 64) return null;
    const result = [];
    for (const a of left) for (const b of right) {
      if ([...a.contexts].some(([fn, call]) => b.contexts.has(fn) && b.contexts.get(fn) !== call)) continue;
      if (a.value.length + b.value.length > 256) return null;
      result.push({ value: a.value + b.value, bindings: [...a.bindings, ...b.bindings],
        contexts: new Map([...a.contexts, ...b.contexts]) });
    }
    return result.length ? result : null;
  }

  function parameterTargets(binding, seen, depth, resolver, role) {
    const fn = binding.declaration;
    if (binding.mutable || !fn.closed || !fn.callers.length) return null;
    const results = [];
    for (const call of fn.callers) {
      const next = resolver(call.arguments[binding.index], scopes.get(call),
        new Set([...seen, binding]), depth + 1);
      if (!next) return null; // Never hide an unknown caller behind known ones.
      for (const target of next) {
        if (target.contexts.has(fn) && target.contexts.get(fn) !== call) return null;
        results.push({ ...target, bindings: [{ name: binding.name, line: binding.line,
          scopeType: binding.scopeType, role,
          functionName: fn.name, callLine: call.loc.start.line }, ...target.bindings],
          contexts: new Map([...target.contexts, [fn, call]]) });
      }
      if (results.length > 64) return null;
    }
    return results;
  }

  function iterationTargets(binding, seen, depth) {
    if (dynamicScope || unsafeEnumerators || !binding.iteration_closed) return null;
    const source = enumeration(binding.loop.right), record = source?.record;
    if (!source || source.kind !== (binding.pattern === 'Identifier' ? 'values' : 'entries')
      || !record?.record_closed || !record.record_fields.size || seen.has(record)) return null;
    const results = [];
    for (const [property, expression] of record.record_fields) {
      const targets = resolve(expression, record.scope, new Set([...seen, binding, record]), depth + 1);
      if (!targets?.length) return null; // A mixed/unknown row forbids partial closure.
      for (const target of targets) {
        if (target.contexts.has(binding.loop) && target.contexts.get(binding.loop) !== property) return null;
        results.push({...target, value: binding.component === 'key' ? property : target.value,
          bindings: [{name: binding.name, line: binding.line, scopeType: binding.scopeType,
            role: 'closed_record_iteration', iteration: source.kind, component: binding.component,
            property, recordName: record.name, recordLine: record.line}, ...target.bindings],
          contexts: new Map([...target.contexts, [binding.loop, property]])});
      }
      if (results.length > 64) return null;
    }
    return results;
  }

  function resolve(node, scope, seen = new Set(), depth = 0) {
    resolutionStep();
    if (!node || depth > 32) return null;
    const text = literal(node);
    if (text !== null) return text.length <= 256 ? [value(text)] : null;
    if (node.type === 'Identifier') {
      let owner = scope;
      while (owner && !owner.bindings.has(node.name)) owner = owner.parent;
      const binding = owner?.bindings.get(node.name);
      if (!binding || binding === UNKNOWN || seen.has(binding)) return null;
      if (binding.kind === 'parameter') {
        return parameterTargets(binding, seen, depth, resolve, 'closed_helper_parameter');
      }
      if (binding.kind === 'record_iteration') return iterationTargets(binding, seen, depth);
      if (binding.kind === 'function' || binding.kind === 'local_receiver') return null;
      const next = resolve(binding.expression, binding.scope, new Set([...seen, binding]), depth + 1);
      return next && next.map(target => ({ ...target, bindings: [{ name: binding.name,
        line: binding.line, scopeType: binding.scopeType }, ...target.bindings] }));
    }
    if (node.type === 'MemberExpression' && node.object.type === 'Identifier') {
      const binding = bindingFor(node.object, scope), property = member(node);
      if (!binding?.record_closed || !binding.record_fields.has(property) || seen.has(binding)) return null;
      const next = resolve(binding.record_fields.get(property), binding.scope, new Set([...seen, binding]), depth + 1);
      return next && next.map(target => ({ ...target, bindings: [{ name: binding.name, property,
        line: binding.line, scopeType: binding.scopeType, role: 'closed_record_property' }, ...target.bindings] }));
    }
    if (node.type === 'BinaryExpression' && node.operator === '+') {
      const a = resolve(node.left, scope, seen, depth + 1);
      if (!a) return null;
      const b = resolve(node.right, scope, seen, depth + 1);
      return combine(a,b);
    }
    if (node.type === 'TemplateLiteral') {
      let result = [value('')];
      for (let i = 0; i < node.quasis.length; i++) {
        if (node.quasis[i].value.cooked === null) return null;
        result = combine(result,[value(node.quasis[i].value.cooked)]);
        if (!result) return null;
        if (i < node.expressions.length) {
          const expression = resolve(node.expressions[i], scope, seen, depth + 1);
          if (!expression) return null;
          result = combine(result,expression);
          if (!result) return null;
        }
      }
      return result;
    }
    // Calls, mutable object properties and runtime expressions are not evidence
    // of an immutable target, even when their declaration uses const.
    return null;
  }
  const operations = [], unresolved = [], inactiveOperations = [], relatedConstants = [];
  const moduleReferences = [], hostReferences = [], unresolvedModuleReferences = [], loaderProbes = [];
  // This is a source dependency inventory, not a module resolver. Never invoke
  // a loader, import target code, or infer the host's installed namespace.
  function dependency(kind, node, expression, destination = moduleReferences) {
    const targets = resolve(expression, scopes.get(expression));
    if (!targets?.length || targets.some(target => !target.value)) {
      unresolvedModuleReferences.push({ kind, line: node.loc.start.line, reason: 'unknown_specifier' });
      return;
    }
    for (const target of targets) destination.push({ kind, specifier: target.value,
      line: node.loc.start.line, bindings: target.bindings, loadedRuntimeQualified: false });
  }
  function opaqueDependency(kind, node, reason) {
    unresolvedModuleReferences.push({ kind, line: node.loc.start.line, reason });
  }
  function inspectDependencies(node) {
    if (['ImportDeclaration','ExportNamedDeclaration','ExportAllDeclaration'].includes(node.type)
      && node.source) dependency(node.type === 'ImportDeclaration' ? 'import' : 'export', node, node.source);
    if (node.type === 'ImportExpression') dependency('dynamic_import', node, node.source);
    if (['CallExpression','NewExpression'].includes(node.type)) {
      const name = callee(node.callee);
      if (['eval','Function'].includes(name)) opaqueDependency('evaluation', node, 'dynamic_evaluation');
      if (node.callee.type === 'Identifier' && name === 'require') {
        if (bindingFor(node.callee) !== undefined) opaqueDependency('require', node, 'shadowed_loader');
        else if (node.type !== 'CallExpression' || node.arguments.length !== 1
          || node.arguments[0].type === 'SpreadElement') opaqueDependency('require', node, 'unsupported_loader_call');
        else dependency('require', node, node.arguments[0]);
      }
      if (node.callee.type === 'MemberExpression') {
        const object = node.callee.object;
        if (object.name === 'require' || name === 'require') {
          opaqueDependency('require', node, 'unsupported_loader_namespace');
        }
        if (object.name === 'Java' && name === 'type') {
          if (bindingFor(object) !== undefined) opaqueDependency('java_type', node, 'shadowed_loader');
          else if (node.type !== 'CallExpression' || node.arguments.length !== 1
            || node.arguments[0].type === 'SpreadElement') opaqueDependency('java_type', node, 'unsupported_loader_call');
          else dependency('java_type', node, node.arguments[0], hostReferences);
        }
      }
    }
    if (node.type === 'MemberExpression' && member(node) === 'require') {
      const parent = parents.get(node);
      if (!(['CallExpression','NewExpression'].includes(parent?.type) && parent.callee === node)) {
        opaqueDependency('require', node, 'unsupported_loader_namespace');
      }
    }
    if (node.type === 'Identifier' && reference(node) && bindingFor(node) === undefined) {
      const parent = parents.get(node), grandparent = parents.get(parent);
      if (['require','Java','eval','Function'].includes(node.name)
        && parent?.type === 'UnaryExpression' && parent.operator === 'typeof') {
        loaderProbes.push({ name: node.name, line: node.loc.start.line, loadedRuntimeQualified: false });
        return;
      }
      const directCall = ['CallExpression','NewExpression'].includes(parent?.type) && parent.callee === node;
      const memberCall = parent?.type === 'MemberExpression' && parent.object === node
        && ['CallExpression','NewExpression'].includes(grandparent?.type) && grandparent.callee === parent;
      if (node.name === 'require' && !directCall && !memberCall) opaqueDependency('require', node, 'escaped_loader');
      if (node.name === 'Java' && !(memberCall && member(parent) === 'type')) opaqueDependency('java_type', node, 'escaped_loader');
      if (['eval','Function'].includes(node.name) && !directCall) opaqueDependency('evaluation', node, 'escaped_evaluation');
    }
  }
  function localHelperCall(node) {
    return node?.type === 'CallExpression' && node.callee.type === 'Identifier'
      && bindingFor(node.callee)?.kind === 'function';
  }
  function nativeItemCall(node) {
    return node?.type === 'CallExpression' && callee(node.callee) === 'getItem'
      && (node.callee.type !== 'Identifier' || bindingFor(node.callee) === undefined);
  }
  function lookup(node, scope = scopes.get(node), seen = new Set(), depth = 0) {
    resolutionStep();
    if (!node || depth > 32) return null;
    if (localHelperCall(node)) {
      const fn = bindingFor(node.callee), body = fn.node.body;
      const expression = body.type === 'BlockStatement'
        ? body.body.length === 1 && body.body[0].type === 'ReturnStatement' ? body.body[0].argument : null
        : fn.node.type === 'ArrowFunctionExpression' ? body : null;
      if (!fn.closed || seen.has(fn) || fn.node.async || fn.node.generator
        || fn.node.params.some(p => p.type !== 'Identifier') || !expression || node.optional
        || node.arguments.some(argument => argument.type === 'SpreadElement')) return null;
      const returned = lookup(expression, scopes.get(expression), new Set([...seen, fn]), depth + 1);
      if (!returned) return null;
      // Parameter resolution includes every closed caller. Keep only this
      // syntactic invocation, retaining outer helper contexts independently.
      const targets = returned.filter(target => !target.contexts.has(fn) || target.contexts.get(fn) === node);
      return targets.length ? targets.map(target => ({ ...target,
        bindings: [{ name: fn.name, line: fn.line,
          scopeType: fn.node.type, role: 'closed_helper_item_return',
          functionName: fn.name, callLine: node.loc.start.line }, ...target.bindings],
        contexts: new Map([...target.contexts, [fn, node]]) })) : null;
    }
    if (nativeItemCall(node)) {
      return resolve(node.arguments[0], scopes.get(node));
    }
    // A const can retain an Item receiver without making arbitrary object
    // properties immutable. Only direct getItem results and lexical aliases
    // are followed; unqualified calls, properties and mutable bindings stay unresolved.
    if (node.type !== 'Identifier') return null;
    let owner = scope;
    while (owner && !owner.bindings.has(node.name)) owner = owner.parent;
    const binding = owner?.bindings.get(node.name);
    if (!binding || binding === UNKNOWN || seen.has(binding)) return null;
    if (binding.kind === 'parameter') {
      return parameterTargets(binding, seen, depth, lookup, 'closed_helper_item_parameter');
    }
    if (binding.kind === 'function' || binding.kind === 'local_receiver' && !binding.receiver_closed) return null;
    const target = lookup(binding.expression, binding.scope,
      new Set([...seen, binding]), depth + 1);
    return target && target.map(item => ({ ...item, bindings: [{ name: binding.name,
      line: binding.line, scopeType: binding.scopeType,
      ...(binding.kind === 'local_receiver' ? { role: 'closed_local_item_receiver', declarationKind: binding.declarationKind,
        functionScopeType: binding.receiver_function.type } : { role: 'item_receiver' }) }, ...item.bindings] }));
  }
  function emptyIterationProof(node) {
    if (dynamicScope || unsafeEnumerators) return null;
    // A deferred body can be invoked independently of its enclosing syntax.
    // Never use an outer loop to suppress operations across that boundary.
    let child = node;
    for (let parent = parents.get(child); parent; child = parent, parent = parents.get(parent)) {
      if (FUNCTIONS.has(parent.type) || parent.type.startsWith('Class')) return null;
      if (parent.type !== 'ForOfStatement' || child !== parent.body || parent.await) continue;
      const left = parent.left;
      if (left.type !== 'VariableDeclaration' || left.kind !== 'const' || left.declarations.length !== 1) continue;
      const pattern = left.declarations[0].id;
      const entries = pattern.type === 'ArrayPattern' && pattern.elements.length === 2
        && pattern.elements.every(x => x?.type === 'Identifier')
        && pattern.elements[0].name !== pattern.elements[1].name;
      if (pattern.type !== 'Identifier' && !entries) continue;
      const source = enumeration(parent.right), record = source?.record;
      if (!source || source.kind !== (entries ? 'entries' : 'values') || !record?.record_closed
        || record.record_fields.size !== 0 || record.expression.end > parent.right.start) continue;
      return {reason: 'closed_empty_record_iteration', recordName: record.name,
        recordLine: record.line, loopLine: parent.loc.start.line, iteration: source.kind,
        intrinsicRuntimeQualified: false};
    }
    return null;
  }
  function record(operation, node, target) {
    const inactive = emptyIterationProof(node);
    if (inactive) {
      inactiveOperations.push({operation, line: node.loc.start.line, proof: inactive});
      return;
    }
    if (!target) {
      unresolved.push({ operation: 'dynamic_' + operation, line: node.loc.start.line });
      return;
    }
    for (const item of target) operations.push({ operation, item: item.value, line: node.loc.start.line,
      installed: installed.has(item.value), resolution: item.bindings.some(x => x.role === 'closed_local_item_receiver')
        ? 'closed_local_item_receiver' : item.bindings.some(x => x.role === 'closed_helper_item_parameter')
        ? 'closed_helper_item_parameter' : item.bindings.some(x => x.role === 'closed_helper_item_return')
        ? 'closed_helper_item_return' : item.bindings.some(x => x.role === 'closed_helper_parameter')
        ? 'closed_helper_calls' : item.bindings.some(x => x.role === 'closed_record_iteration')
        ? 'closed_record_iteration' : item.bindings.some(x => x.role === 'closed_record_property')
          ? 'closed_record_property' : item.bindings.length ? 'lexical_const' : 'literal',
      bindings: item.bindings });
  }
  function inspect(node) {
    inspectDependencies(node);
    const text = literal(node);
    if (text !== null && text.length <= 256 && /^(Forecast_|Predicted_|Thermal_|Household_|Shade_|Vent_|Astro_)[A-Za-z0-9_]*$/.test(text)) {
      relatedConstants.push({ item: text, line: node.loc.start.line, installed: installed.has(text) });
    }
    if (node.type === 'CallExpression' && !localHelperCall(node)) {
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
        || node.object.type === 'CallExpression' && (nativeItemCall(node.object) || lookup(node.object)))) {
      record('state_read', node, lookup(node.object));
    }
    for (const child of children(node)) inspect(child);
  }
  inspect(tree);
  return { schema: 'earthship-consumer-binding-evidence/v1', operations, unresolved, inactiveOperations, relatedConstants,
    moduleReferences, hostReferences, unresolvedModuleReferences, loaderProbes,
    targetCodeExecuted: false, executionEligibilityQualified: false };
}
