import { createShadePolicyPresentation } from '../../server/shades/policyPresentation.js';
import { createDemandPresentationSource } from '../../server/presentation/demandSource.js';
import { randomUUID } from 'node:crypto';
import { setTimeout as sleep } from 'node:timers/promises';
import { evaluateShadePolicy, SHADE_POLICY_ITEMS, SHADE_POLICY_REVISION_ITEM, SHADE_POLICY_SESSION_ITEM } from './policyModel.js';

const validSwitch = (value) => value === 'ON' || value === 'OFF';
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const error = (code, status = 503) => Object.assign(new Error(code), { code, status });

// The browser never selects an Item/path and never receives upstream credentials.
// This policy-only owner cannot issue a Rollershutter, load, override or STOP command.
export function createShadePolicyOwner({ upstream, authorization, fetchImpl = fetch,
  now = Date.now, sessionIdFactory = randomUUID, operationTimeoutMs = 30000, requestTimeoutMs = 5000 } = {}) {
  if (!Number.isInteger(operationTimeoutMs) || operationTimeoutMs < 1 || operationTimeoutMs > 30000
    || !Number.isInteger(requestTimeoutMs) || requestTimeoutMs < 1 || requestTimeoutMs > 5000) throw error('invalid_deadline', 400);
  let sessionId = sessionIdFactory();
  let generation = 0;
  let previousKey = '';
  let wasConnected = false;
  let latest;
  let confirmedAt = {};
  let serial = Promise.resolve();
  let operations = 0, sharedRead = null, currentOperation = null, closed = false;
  const operationControllers = new Set();
  const serialize = (operation) => {
    if (closed || operations >= 8) return Promise.reject(error('policy_busy', 503));
    operations++;
    const controller = new AbortController(); operationControllers.add(controller);
    // The deadline includes queue time, so delayed requests cannot become new
    // policy changes long after their caller's transport has expired.
    const timer = setTimeout(() => controller.abort(), operationTimeoutMs); timer.unref?.();
    const result = serial.then(async () => {
      if (closed || controller.signal.aborted) throw error('policy_unavailable');
      currentOperation = controller;
      return operation();
    }).finally(() => {
      controller.abort(); clearTimeout(timer); operationControllers.delete(controller);
      if (currentOperation === controller) currentOperation = null;
      operations--;
    });
    serial = result.catch(() => {});
    return result;
  };
  async function request(path, options = {}, allowMissing = false) {
    const parent = currentOperation?.signal;
    if (closed || !parent || parent.aborted) throw error('source_unavailable');
    const controller = new AbortController(), abort = () => { controller.abort(); void reader?.cancel().catch(() => {}); };
    parent.addEventListener('abort', abort, { once: true });
    const timer = setTimeout(abort, requestTimeoutMs); timer.unref?.();
    let reader, response;
    try {
      response = await fetchImpl(`${String(upstream).replace(/\/$/, '')}${path}`, {
        ...options, headers: { Authorization: authorization, Accept: 'application/json', ...options.headers },
        signal: controller.signal, redirect: 'error', cache: 'no-store',
      });
      if (controller.signal.aborted || closed) throw error('source_unavailable');
      if (!response.ok) {
        if (allowMissing && response.status === 404) return null;
        throw error('source_unavailable');
      }
      if (options.method === 'POST') return null;
      const limit = path.startsWith('/rest/persistence/') ? 262144 : 16384;
      if (!response.body || Number(response.headers.get('content-length')) > limit) throw error('source_unavailable');
      reader = response.body.getReader();
      const chunks = []; let bytes = 0;
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        bytes += value.byteLength; if (bytes > limit) throw error('source_unavailable');
        chunks.push(value);
      }
      if (closed || controller.signal.aborted) throw error('source_unavailable');
      return JSON.parse(Buffer.concat(chunks, bytes).toString('utf8'));
    } finally {
      controller.abort(); clearTimeout(timer); parent.removeEventListener('abort', abort);
      void (reader ? reader.cancel() : response?.body?.cancel())?.catch(() => {});
      reader?.releaseLock();
    }
  }
  const item = (name) => request(`/rest/items/${name}`, {}, true);
  async function persisted(name, proofTime, windowMs = 1) {
    if (!Number.isFinite(proofTime) || proofTime < 0) return null;
    // OpenHAB history is ASCENDING and defaults to only the past day. Use the
    // owner's actual persisted timestamp, including for stable older choices.
    // Disable synthetic chart boundaries/current Item state: neither is proof.
    // Some REST persistence providers round query bounds to whole seconds.
    // Expand acquisition only; exact original proof timestamps still decide.
    const begin = Math.max(0, Math.floor((proofTime - 1) / 1000) * 1000);
    const end = Math.ceil((proofTime + windowMs) / 1000) * 1000;
    const proofEnd = proofTime + windowMs;
    const query = new URLSearchParams({ serviceId: 'jdbc', page: '0', pagelength: '1000',
      starttime: new Date(begin).toISOString(), endtime: new Date(end).toISOString(),
      boundary: 'false', itemState: 'false' });
    const result = await request(`/rest/persistence/items/${name}?${query}`, {}, true);
    if (!Array.isArray(result?.data) || result.data.length >= 1000) return null;
    return result.data.filter((row) => Number.isFinite(row.time) && row.time >= proofTime
      && row.time <= proofEnd && typeof row.state === 'string')
      .reduce((latest, row) => !latest || row.time >= latest.time ? row : latest, null);
  }
  function present(input) {
    if (closed) throw error('policy_unavailable');
    if (!input.connected) confirmedAt = {};
    if (!input.connected && wasConnected) sessionId = sessionIdFactory();
    wasConnected = input.connected;
    const key = JSON.stringify(input);
    if (key !== previousKey) { generation += 1; previousKey = key; }
    latest = evaluateShadePolicy({ ...input, sessionId, generation,
      // Commissioning and release require a future verified execution owner.
      // Environment flags or a saved ON switch cannot open these gates.
      commissioned: false, globalReleased: false });
    return structuredClone(latest);
  }
  async function reconcile() {
    const unavailable = { connected: false, sourceGeneration: null, preferences: {}, confirmed: {}, override: null, overrideAuthoritative: false };
    if (!authorization || !upstream) return present(unavailable);
    try {
      const [first, firstSession] = await Promise.all([item(SHADE_POLICY_REVISION_ITEM), item(SHADE_POLICY_SESSION_ITEM)]);
      const receipt = JSON.parse(first?.state ?? 'null');
      if (first?.type !== 'String' || receipt?.schemaVersion !== 1 || receipt.durable !== true
          || !uuid.test(receipt.generation ?? '') || !uuid.test(receipt.ownerSession ?? '')
          || firstSession?.state !== receipt.ownerSession || !Number.isFinite(receipt.at)
          || receipt.at > now() + 60_000) return present(unavailable);
      const [receiptHistory, preferenceReads, preferenceHistory, override] = await Promise.all([
        persisted(SHADE_POLICY_REVISION_ITEM, receipt.at, 60_000),
        Promise.all(Object.values(SHADE_POLICY_ITEMS).map(item)),
        Promise.all(Object.entries(SHADE_POLICY_ITEMS).map(([zone, name]) => persisted(name, receipt.persistedAt?.[zone]))),
        item('OverrideSwitch'),
      ]);
      // This final read must follow ALL source reads, never run alongside them.
      const [last, lastSession] = await Promise.all([item(SHADE_POLICY_REVISION_ITEM), item(SHADE_POLICY_SESSION_ITEM)]);
      // A receipt seen only in the registry is not a durable policy commit.
      if (first.state !== last?.state || firstSession.state !== lastSession?.state
          || receiptHistory?.state !== first.state
          || receiptHistory.time < receipt.at) return present(unavailable);
      const preferences = {}, confirmed = {};
      confirmedAt = {};
      Object.keys(SHADE_POLICY_ITEMS).forEach((zone, index) => {
        const current = preferenceReads[index], history = preferenceHistory[index];
        preferences[zone] = validSwitch(current?.state) ? current.state : null;
        confirmed[zone] = current?.type === 'Switch' && preferences[zone] !== null
          && receipt.preferences?.[zone] === current.state && history?.state === current.state
          && Number.isFinite(receipt.persistedAt?.[zone]) && history.time === receipt.persistedAt[zone];
        if (confirmed[zone]) confirmedAt[zone] = history.time;
      });
      const overrideAuthoritative = override?.type === 'Switch' && validSwitch(override?.state)
        && receipt.override === override.state;
      return present({ connected: true, sourceGeneration: receipt.generation, preferences, confirmed,
        override: overrideAuthoritative ? override.state : null, overrideAuthoritative });
    } catch { return present(unavailable); }
  }
  return {
    close: () => { closed = true; for (const controller of operationControllers) controller.abort(); latest = undefined; confirmedAt = {}; previousKey = ''; },
    read: () => {
      if (!sharedRead) sharedRead = serialize(reconcile).finally(() => { sharedRead = null; });
      return sharedRead;
    },
    update: (change) => serialize(async () => {
      if (!authorization || !upstream) throw error('authentication_unavailable');
      if (!change || Array.isArray(change) || Object.keys(change).sort().join(',') !== 'enabled,expectedGeneration,expectedSessionId,zone'
          || !Object.hasOwn(SHADE_POLICY_ITEMS, change.zone) || typeof change.enabled !== 'boolean'
          || !Number.isSafeInteger(change.expectedGeneration) || typeof change.expectedSessionId !== 'string') throw error('invalid_change', 400);
      const before = await reconcile();
      if (before.sessionId !== change.expectedSessionId || before.generation !== change.expectedGeneration) throw error('policy_conflict', 409);
      if (!before.connected || !before.zones[change.zone].authoritative) throw error('policy_unavailable');
      const value = change.enabled ? 'ON' : 'OFF';
      if (before.zones[change.zone].saved === value) return before;
      const started = now();
      await request(`/rest/items/${SHADE_POLICY_ITEMS[change.zone]}`, {
        method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: value,
      });
      for (let attempt = 0; attempt < 30; attempt += 1) {
        if (closed || currentOperation.signal.aborted) throw error('save_unconfirmed');
        const result = await reconcile();
        if (result.connected && result.sourceGeneration !== before.sourceGeneration
            && result.zones[change.zone].authoritative && result.zones[change.zone].saved === value) {
          if (confirmedAt[change.zone] >= started) return result;
        }
        if (attempt < 29) await sleep(100, undefined, { signal: currentOperation.signal });
      }
      throw error('save_unconfirmed');
    }),
  };
}

function readPolicyBody(req, signal) {
  return new Promise((resolve, reject) => {
    let chunks = [], bytes = 0, done = false;
    const finish = (failure, value) => {
      if (done) return; done = true; clearTimeout(timer);
      req.off('data', data); req.off('end', end); req.off('error', fail); req.off('aborted', fail);
      signal.removeEventListener('abort', fail); chunks = [];
      if (failure) { req.pause?.(); reject(failure); } else resolve(value);
    };
    const fail = () => finish(error('request_aborted', 400));
    const data = chunk => {
      const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
      bytes += buffer.length;
      if (bytes > 1024) finish(error('body_too_large', 413)); else chunks.push(buffer);
    };
    const end = () => { try { finish(null, JSON.parse(Buffer.concat(chunks).toString('utf8'))); } catch { finish(error('invalid_json', 400)); } };
    const timer = setTimeout(fail, 5000); timer.unref?.();
    req.on('data', data); req.once('end', end); req.once('error', fail); req.once('aborted', fail);
    signal.addEventListener('abort', fail, { once: true }); if (signal.aborted) fail();
  });
}

export function shadePolicyPlugin(options = {}) {
  const owner = options.owner ?? createShadePolicyOwner(options);
  const presentation = createShadePolicyPresentation({ owner, now: options.now ?? Date.now });
  const scope = 'shade-policy';
  const source = createDemandPresentationSource({
    scope, read: presentation.read, now: options.now, pollMs: 3000, maxBytes: 32768,
  });
  const active = new Set(); let closed = false;
  const close = () => {
    if (closed) return; closed = true; source.close(); presentation.close(); owner.close?.();
    for (const entry of active) { entry.controller.abort(); entry.res.destroy?.(); }
  };
  return {
    closeBundle: close,
    name: 'shade-recommendation-policy-only',
    presentationSources: new Map([[scope, source]]),
    configureServer(server) {
      server.httpServer?.once('close', close);
      server.middlewares.use('/api/shades-policy', async (req, res) => {
        if (closed || active.size >= 16) {
          res.writeHead(503, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
          res.end('{"error":"policy_capacity_unavailable"}'); return;
        }
        const controller = new AbortController(), entry = { controller, res }; active.add(entry);
        const disconnected = () => controller.abort(); res.once?.('close', disconnected);
        const timer = setTimeout(() => { controller.abort(); res.destroy?.(); }, 65000); timer.unref?.();
        try { await handle(req, res, controller.signal); }
        finally { clearTimeout(timer); res.off?.('close', disconnected); active.delete(entry); }
      });
      async function handle(req, res, signal) {
        const send = (status, data) => {
          if (closed || signal.aborted || res.destroyed || res.writableEnded) return;
          if (Buffer.byteLength(JSON.stringify(data)) > 32768) { status = 503; data = { error: 'policy_response_unavailable' }; }
          res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
          res.end(JSON.stringify(data));
        };
        const url = new URL(req.url || '/', 'http://localhost');
        if (!['/', '/presentation', '/interaction'].includes(url.pathname) || url.search) { send(400, { error: 'invalid_path' }); return; }
        if (req.method === 'GET' && url.pathname !== '/interaction') {
          try { send(200, url.pathname === '/presentation' ? await presentation.read() : await owner.read()); } catch { send(503, { error: 'policy_unavailable' }); }
          return;
        }
        if (req.method !== 'POST' || url.pathname === '/presentation') { send(405, { error: 'method_not_allowed' }); return; }
        let sameOrigin = false;
        try {
          const origin = new URL(req.headers.origin);
          sameOrigin = origin.host === req.headers.host && ['http:', 'https:'].includes(origin.protocol);
        } catch { /* missing/malformed Origin is not an authenticated policy request */ }
        if (!sameOrigin || req.headers['content-type']?.split(';')[0] !== 'application/json') {
          send(403, { error: 'request_forbidden' }); return;
        }
        try {
          const body = await readPolicyBody(req, signal);
          if (closed || signal.aborted) return;
          try {
            const observed = url.pathname === '/interaction' ? await presentation.interact(body) : await owner.update(body);
            send(200, observed);
          } finally {
            if (url.pathname !== '/interaction') presentation.invalidate();
            source.refresh();
          }
        } catch (failure) {
          if (closed || signal.aborted) return;
          if (url.pathname === '/interaction') { send(failure.status ?? 503, { error: failure.code ?? 'save_unconfirmed' }); return; }
          let snapshot;
          try { snapshot = await owner.read(); } catch { /* unavailable remains unconfirmed */ }
          send(failure.status ?? 503, { error: failure.code ?? 'save_unconfirmed', snapshot });
        }
      }
    },
  };
}
