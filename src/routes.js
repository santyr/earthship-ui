// Tiny hash router — no dependency.
import { writable } from 'svelte/store';

export const ROUTES = ['home', 'energy', 'weather', 'earthship', 'shades', 'controls'];
export const READ_ONLY_SUMMARY_ROUTE = 'shared-summary';
const DEFAULT_ROUTE = 'home';
const EMBED_ROUTES = new Set([READ_ONLY_SUMMARY_ROUTE, 'shared-weather', 'shared-earthship', 'shared-solar-runtime', 'shared-solar-trends', 'shared-overview-battery', 'shared-overview-weather', 'shared-overview-solar', 'shared-overview-bitcoin', 'shared-overview-fountain', 'shared-lights-status']);

// Pure: hash string -> route name. Unknown/empty hash falls back to default.
// Accepts '#/energy', '#energy', or 'energy'.
export function parseHash(hash) {
  const name = String(hash ?? '')
    .trim()
    .replace(/^#\/?/, '');
  if (name === 'household' || name === 'ventilation') return 'earthship';
  return EMBED_ROUTES.has(name) || ROUTES.includes(name) ? name : DEFAULT_ROUTE;
}

const initialHash = typeof location !== 'undefined' ? location.hash : '';
export const currentRoute = writable(parseHash(initialHash));

// Sets location.hash; the hashchange listener below updates the store.
// Falls back to setting the store directly when no browser location exists
// (e.g. under test).
export function navigate(name) {
  const route = parseHash(name);
  if (typeof location !== 'undefined') {
    location.hash = `/${route}`;
  } else {
    currentRoute.set(route);
  }
}

if (typeof window !== 'undefined') {
  window.addEventListener('hashchange', () => {
    currentRoute.set(parseHash(location.hash));
  });
}
