import { getCached, setCache } from './state.js';

const BASE = '/api';
let currentController = null;

function getAuthHeaders() {
    const token = localStorage.getItem('admin_token');
    return token ? { 'Authorization': `Bearer ${token}` } : {};
}

export async function api(path, opts = {}) {
    const url = `${BASE}${path}`;
    const cached = getCached(url);
    if (cached && !opts.noCache) return cached;

    if (opts.abort && currentController) currentController.abort();
    currentController = new AbortController();

    const res = await fetch(url, {
        signal: currentController.signal,
        headers: getAuthHeaders()
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        if (res.status === 401) {
            localStorage.removeItem('admin_token');
            window.location.hash = '#login';
        }
        throw new Error(err.detail || err.error || `HTTP ${res.status}`);
    }
    const data = await res.json();
    setCache(url, data);
    return data;
}

export async function apiPost(path, body) {
    const token = localStorage.getItem('admin_token');
    const headers = { 'Content-Type': 'application/json', ...getAuthHeaders() };

    const res = await fetch(`${BASE}${path}`, {
        method: 'POST',
        headers,
        body: JSON.stringify(body)
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        if (res.status === 401) {
            localStorage.removeItem('admin_token');
            window.location.hash = '#login';
        }
        throw new Error(err.detail || err.error || `HTTP ${res.status}`);
    }
    return res.json();
}

export async function fetchTeams() {
    const d = await api('/teams');
    return d.teams;
}

export async function searchPlayers(q) {
    if (!q || q.length < 2) return [];
    const d = await api(`/players?q=${encodeURIComponent(q)}`, { noCache: true });
    return d.players;
}

export async function searchClubs(q) {
    if (!q || q.length < 2) return [];
    const d = await api(`/clubs?q=${encodeURIComponent(q)}`, { noCache: true });
    return d.clubs;
}

export async function fetchToday(date) {
    const q = date ? `?date=${date}` : '';
    return api(`/today${q}`, { noCache: true });
}

export async function fetchStandings() {
    return api('/standings', { noCache: true });
}
