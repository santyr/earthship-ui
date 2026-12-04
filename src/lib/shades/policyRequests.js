// Allow the backend's sequential, bounded OpenHAB reconciliation to finish,
// while ensuring a lost transport or response body cannot retain confirmation
// or block subsequent polling forever.
export const SHADE_POLICY_REQUEST_TIMEOUT_MS = 30_000;

export function createShadePolicyRequests({ fetchImpl = fetch } = {}) {
  const active = new Set();
  let disposed = false;
  const aborted = message => new DOMException(message, 'AbortError');
  return {
    async request(options = {}) {
      if (disposed) throw aborted('Policy screen unmounted');
      const controller = new AbortController();
      active.add(controller);
      let rejectAbort;
      const cancellation = new Promise((_, reject) => { rejectAbort = reject; });
      const onAbort = () => rejectAbort(controller.signal.reason);
      controller.signal.addEventListener('abort', onAbort, { once: true });
      const timer = setTimeout(() => controller.abort(aborted('Policy request timed out')), SHADE_POLICY_REQUEST_TIMEOUT_MS);
      try {
        const read = (async () => {
          const response = await fetchImpl('/api/shades-policy', { ...options, cache: 'no-store', signal: controller.signal });
          const snapshot = await response.json();
          return { response, snapshot };
        })();
        // Race cancellation through body parsing too. Even a late result from
        // an abort-insensitive transport must never reach the screen.
        return await Promise.race([read, cancellation]);
      } finally {
        clearTimeout(timer);
        controller.signal.removeEventListener('abort', onAbort);
        active.delete(controller);
      }
    },
    dispose() {
      disposed = true;
      for (const controller of active) controller.abort(aborted('Policy screen unmounted'));
    },
  };
}
