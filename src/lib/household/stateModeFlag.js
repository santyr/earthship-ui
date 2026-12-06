// Build-time selection only; importing this flag starts no transport or domain work.
export const SHARED_STATE_ENABLED=import.meta.env.VITE_HOUSEHOLD_SHARED_STATE==='true';
