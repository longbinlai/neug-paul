export const state = {
    teams: null,
    selectedTeamA: '',
    selectedTeamB: '',
    cache: new Map(),
};

export const bus = new EventTarget();

export function setState(key, val) {
    state[key] = val;
    bus.dispatchEvent(new CustomEvent('change', { detail: { key } }));
}

export function getCached(url) {
    const entry = state.cache.get(url);
    if (!entry) return null;
    if (Date.now() - entry.ts > 300000) { state.cache.delete(url); return null; }
    return entry.data;
}

export function setCache(url, data) {
    state.cache.set(url, { data, ts: Date.now() });
}
