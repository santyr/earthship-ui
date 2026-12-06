// Essential rendering-asset transport only. Keep one import and one engine;
// cancelled components must not remain attached to an unresolved import promise.
// This owner never receives chart series, reports or other domain data.
// The build supplies the URL of the same compiled rendering chunk. Chromium
// retains failed module loads, so a bounded set of distinct retry URLs is needed
// after a transient download failure. Never derive an import URL from user data.
const renderingModuleUrl = typeof __EARTHSHIP_ECHARTS_MODULE_URL__ === 'undefined' ? null : __EARTHSHIP_ECHARTS_MODULE_URL__;
let renderingAttempt = 0, renderingRetryAt = 0;
function loadRenderingEngine() {
  // The cooldown is shared too: separately mounting chart components cannot
  // exhaust the retry URLs while the network is still unavailable.
  if (renderingAttempt && performance.now() < renderingRetryAt) return Promise.reject(Error('Chart rendering retry deferred'));
  const pending = renderingAttempt && renderingModuleUrl
    ? import(/* @vite-ignore */ `${renderingModuleUrl}?render-retry=${renderingAttempt}`)
    : import('./echarts.js');
  return pending.then(module => module.echarts).catch(error => {
    renderingAttempt = Math.min(renderingAttempt + 1, 8);
    renderingRetryAt = performance.now() + 5000;
    throw error;
  });
}
export function createEchartsLoader({ load = loadRenderingEngine,
  maxWaiters = 64, timeoutMs = 30000, schedule = setTimeout, cancel = clearTimeout } = {}) {
  if (!Number.isInteger(maxWaiters) || maxWaiters < 1 || maxWaiters > 64
    || !Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 30000) throw Error('Invalid chart asset transport bound');
  const waiters = new Set();
  let pending = null, engine = null, timer = null, expired = false, closed = false;
  function clearDeadline() { if (timer !== null) cancel(timer); timer = null; }
  function release(waiter) {
    waiters.delete(waiter); waiter.signal?.removeEventListener('abort', waiter.aborted);
    if (!waiters.size) clearDeadline();
  }
  function settle(error, value) {
    for (const waiter of [...waiters]) { release(waiter); error ? waiter.reject(error) : waiter.resolve(value); }
  }
  function finish(error, value) {
    pending = null; clearDeadline(); expired = false;
    if (closed) return;
    if (!error && typeof value?.init !== 'function') error = Error('Chart rendering library unavailable');
    if (!error) engine = value;
    settle(error, value);
  }
  function start() {
    if (!pending) {
      pending = Promise.resolve().then(load);
      // Only these two process-owned callbacks attach to the shared import.
      // Individual waits can be removed even when the import never settles.
      pending.then(value => finish(null, value), error => finish(error));
    }
    if (timer === null && waiters.size) {
      timer = schedule(() => {
        timer = null; expired = true;
        settle(Error('Chart rendering library timed out'));
      }, timeoutMs);
      timer?.unref?.();
    }
  }
  return {
    get({ signal } = {}) {
      if (closed) return Promise.reject(Error('Chart asset transport closed'));
      if (signal?.aborted) return Promise.reject(new DOMException('Chart rendering wait cancelled', 'AbortError'));
      if (engine) return Promise.resolve(engine);
      if (expired && pending) return Promise.reject(Error('Chart rendering library timed out'));
      if (waiters.size >= maxWaiters) return Promise.reject(Error('Chart rendering capacity unavailable'));
      return new Promise((resolve, reject) => {
        const waiter = { resolve, reject, signal, aborted: null };
        waiter.aborted = () => { release(waiter); reject(new DOMException('Chart rendering wait cancelled', 'AbortError')); };
        waiters.add(waiter); signal?.addEventListener('abort', waiter.aborted, { once: true });
        start();
      });
    },
    close() { if (closed) return; closed = true; clearDeadline(); engine = null; settle(Error('Chart asset transport closed')); },
    get statistics() { return { waiters: waiters.size, pending: pending !== null, ready: engine !== null, timerActive: timer !== null, expired, closed }; },
  };
}

const loader = createEchartsLoader();
export const getEcharts = options => loader.get(options);
