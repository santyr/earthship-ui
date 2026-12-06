import { SHADE_COUNT, SHADE_GROUPS, SHADE_SLOTS, shadePreviewEnabled } from './catalog.js';
import { hasInstallationMapping } from './installation.js';

export function createShadePreviewState({ installation = () => null } = {}) {
  const positions = Array(SHADE_COUNT).fill(50), listeners = new Set();
  let revision = 0, mapped = false;
  const enabled = () => { try { if (hasInstallationMapping(installation())) mapped = true; } catch { return false; } return !mapped && shadePreviewEnabled(SHADE_SLOTS); };
  const targets = new Map([
    ['all', SHADE_SLOTS.map(slot => slot.number)],
    ...SHADE_GROUPS.map(group => [group.id, SHADE_SLOTS.filter(slot => slot.room === group.id).map(slot => slot.number)]),
    ...SHADE_SLOTS.map(slot => [`shade-${slot.number}`, [slot.number]]),
  ]);
  const state = {
    enabled,
    read: () => ({ revision, positions: [...positions] }),
    update(slots, openPercent) {
      if (!enabled() || !Array.isArray(slots) || slots.length < 1 || slots.length > SHADE_COUNT || new Set(slots).size !== slots.length
        || slots.some(slot => !Number.isInteger(slot) || slot < 1 || slot > SHADE_COUNT)
        || !Number.isInteger(openPercent) || openPercent < 0 || openPercent > 100) throw Error('Invalid shade preview change');
      for (const slot of slots) positions[slot - 1] = openPercent; revision++;
      for (const listener of listeners) listener();
      return { revision, positions: [...positions] };
    },
    interact(targetId, openPercent) {
      const members = targets.get(targetId);
      if (!members) throw Error('Invalid shade preview target');
      const result = state.update(members, openPercent);
      return { schema: 'earthship-shade-preview-ack/v1', revision: result.revision };
    },
    subscribe(listener) { if (listeners.size >= 8) throw Error('Preview subscriber limit'); listeners.add(listener); return () => listeners.delete(listener); },
  };
  return state;
}

// Ephemeral UI rehearsal state. This endpoint has no openHAB or radio imports.
// Motor reports remain the sole authority once shade Items are commissioned.
export function shadePreviewPlugin({ state = createShadePreviewState() } = {}) {
  const listeners = new Set();
  const snapshot = () => state.read();
  const heartbeats = new Map(), requests = new Set();
  let stopped = false;
  function release(response) {
    const stream = heartbeats.get(response);
    if (!stream) return;
    clearInterval(stream.timer); heartbeats.delete(response); listeners.delete(response);
    response.off('close', stream.closed); response.off('error', stream.failed);
  }
  function disconnect(response) { release(response); response.destroy(); }
  function send(response, event) {
    if (response.destroyed || response.writableEnded || response.writableLength + Buffer.byteLength(event) > 262144) {
      disconnect(response); return false;
    }
    try { response.write(event); } catch { disconnect(response); return false; }
    // A synchronous close during a write must not create an orphan heartbeat.
    if (!listeners.has(response) || response.destroyed || response.writableEnded) { release(response); return false; }
    return true;
  }
  const close = () => { if (stopped) return; stopped = true; for (const pending of requests) pending(); requests.clear(); for (const response of [...listeners]) disconnect(response); };
  const publish = () => {
    const event = `data: ${JSON.stringify(snapshot())}\n\n`;
    for (const response of listeners) send(response, event);
  };
  return {
    name: 'shade-preview-only-sync', closeBundle: close,
    configureServer(server) {
      server.httpServer?.once('close', close);
      server.middlewares.use('/api/shades-preview', (request, response) => {
        const path = new URL(request.url || '/', 'http://localhost').pathname;
        if (stopped || !state.enabled()) {
          response.writeHead(409).end('Shade preview disabled after Item mapping');
          return;
        }
        if (request.method === 'GET' && path === '/events') {
          if (listeners.size >= 32) { response.writeHead(503).end(); return; }
          response.writeHead(200, {
            'Content-Type': 'text/event-stream; charset=utf-8',
            'Cache-Control': 'no-store',
            'X-Accel-Buffering': 'no',
          });
          const stream = { timer: null, closed: () => release(response), failed: () => disconnect(response) };
          heartbeats.set(response, stream);
          listeners.add(response);
          response.once('close', stream.closed); response.once('error', stream.failed);
          if (send(response, `data: ${JSON.stringify(snapshot())}\n\n`)) {
            stream.timer = setInterval(() => send(response, ': keepalive\n\n'), 15_000);
            stream.timer.unref?.();
          }
          return;
        }
        if (request.method !== 'POST' || path !== '/') {
          response.writeHead(405).end();
          return;
        }
        const origin = request.headers.origin;
        const host = request.headers.host;
        let sameOrigin = false;
        try {
          const parsed = new URL(origin);
          sameOrigin = parsed.host === host && ['http:', 'https:'].includes(parsed.protocol);
        } catch { /* missing or malformed Origin */ }
        if (!sameOrigin
            || request.headers['content-type']?.split(';')[0] !== 'application/json') {
          response.writeHead(403).end();
          return;
        }
        if (requests.size >= 8) { response.writeHead(503).end(); return; }
        if (Number(request.headers['content-length']) > 2048) { response.writeHead(413, { Connection: 'close' }).end(); return; }
        const chunks = []; let bytes = 0, done = false;
        const finish = (status, result) => {
          if (done) return;
          done = true; clearTimeout(timer); requests.delete(shutdown);
          request.off('data', data); request.off('end', end); request.off('aborted', aborted); request.off('error', aborted); response.off('close', aborted);
          if (status !== 200) request.pause();
          if (!response.destroyed && !response.writableEnded) {
            response.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', ...(status !== 200 ? { Connection: 'close' } : {}) });
            response.end(JSON.stringify(result ?? { error: 'preview_unavailable' }));
          }
        };
        const shutdown = () => { finish(503); response.destroy(); };
        const aborted = () => finish(400);
        const data = chunk => { bytes += chunk.length; if (bytes > 2048) finish(413); else chunks.push(chunk); };
        const end = () => {
          if (done || stopped) return;
          let change;
          try { change = JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch { finish(400); return; }
          const keys = change && !Array.isArray(change) ? Object.keys(change).sort().join(',') : '';
          if (!['openPercent,slots', 'openPercent,targetId'].includes(keys)
            || !Number.isInteger(change.openPercent) || change.openPercent < 0 || change.openPercent > 100
            || (keys === 'openPercent,targetId' && (typeof change.targetId !== 'string' || change.targetId.length > 48))
            || (keys === 'openPercent,slots' && (!Array.isArray(change.slots) || change.slots.length < 1 || change.slots.length > SHADE_COUNT
              || new Set(change.slots).size !== change.slots.length || change.slots.some(slot => !Number.isInteger(slot) || slot < 1 || slot > SHADE_COUNT)))) { finish(400); return; }
          let result;
          try { result = keys === 'openPercent,targetId' ? state.interact(change.targetId, change.openPercent) : state.update(change.slots, change.openPercent); }
          catch { finish(409); return; }
          publish(); finish(200, result);
        };
        const timer = setTimeout(() => finish(408), 5000); timer.unref?.();
        requests.add(shutdown);
        request.on('data', data); request.once('end', end); request.once('aborted', aborted); request.once('error', aborted); response.once('close', aborted);
      });
    },
  };
}
