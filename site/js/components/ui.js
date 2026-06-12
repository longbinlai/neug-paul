import { state, setState } from '../state.js';
import { fetchTeams, searchPlayers, searchClubs } from '../api.js';
import { t } from '../i18n.js';

export function pillTabs(tabs, activeId, onSwitch) {
    const container = document.createElement('div');
    container.className = 'flex gap-1 p-1 bg-[#141418] border border-[#2a2a30] rounded-xl mb-6 flex-wrap';
    tabs.forEach(tab => {
        const btn = document.createElement('button');
        btn.textContent = tab.label;
        btn.className = `px-4 py-2 rounded-lg text-sm font-medium transition-all ${
            tab.id === activeId
                ? 'bg-blue-600 text-white shadow-md shadow-blue-600/20'
                : 'text-slate-400 hover:text-white hover:bg-[#1e1e24]'
        }`;
        btn.onclick = () => onSwitch(tab.id);
        container.appendChild(btn);
    });
    return container;
}

export async function teamSelect(id, label, onChange) {
    const wrapper = document.createElement('div');
    wrapper.className = 'flex flex-col gap-1.5 flex-1';
    wrapper.innerHTML = `
        <label class="text-[11px] text-slate-500 uppercase tracking-widest font-medium">${label}</label>
        <select id="${id}" class="bg-[#141418] border border-[#2a2a30] rounded-lg px-3 py-2.5 text-sm text-slate-200 focus:border-blue-500 focus:outline-none appearance-none cursor-pointer hover:border-[#3a3a42] transition-colors">
            <option value="">${t('ui.select_team')}</option>
        </select>`;
    const sel = wrapper.querySelector('select');

    let teams = state.teams;
    if (!teams) { teams = await fetchTeams(); setState('teams', teams); }

    const confGroups = {};
    teams.forEach(t => { if (!confGroups[t.confederation]) confGroups[t.confederation] = []; confGroups[t.confederation].push(t); });
    Object.keys(confGroups).sort().forEach(conf => {
        const optgroup = document.createElement('optgroup');
        optgroup.label = conf;
        confGroups[conf].forEach(t => {
            const opt = document.createElement('option');
            opt.value = t.name;
            opt.textContent = `${t.name} (#${t.fifa_ranking})`;
            optgroup.appendChild(opt);
        });
        sel.appendChild(optgroup);
    });
    if (onChange) sel.addEventListener('change', () => onChange(sel.value));
    return wrapper;
}

export function dualTeamPicker(onSubmit) {
    const container = document.createElement('div');
    container.className = 'flex items-end gap-3 flex-wrap';
    container.innerHTML = `
        <div class="flex items-end gap-3 flex-1 min-w-[300px]">
            <div id="dtp-a" class="flex-1"></div>
            <span class="text-slate-600 text-lg font-bold pb-2">${t('ui.vs')}</span>
            <div id="dtp-b" class="flex-1"></div>
        </div>
        <button id="dtp-go" class="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 rounded-lg font-semibold text-sm text-white transition-all shadow-md shadow-blue-600/20 whitespace-nowrap">${t('ui.analyze')}</button>`;

    (async () => {
        const selA = await teamSelect('team-a', t('ui.team_a'), v => setState('selectedTeamA', v));
        const selB = await teamSelect('team-b', t('ui.team_b'), v => setState('selectedTeamB', v));
        container.querySelector('#dtp-a').appendChild(selA);
        container.querySelector('#dtp-b').appendChild(selB);
        if (state.selectedTeamA) selA.querySelector('select').value = state.selectedTeamA;
        if (state.selectedTeamB) selB.querySelector('select').value = state.selectedTeamB;
        container.querySelector('#dtp-go').onclick = () => {
            const a = container.querySelector('#team-a').value;
            const b = container.querySelector('#team-b').value;
            if (a && b && a !== b) { setState('selectedTeamA',a); setState('selectedTeamB',b); onSubmit(a,b); }
        };
    })();
    return container;
}

export function playerDualPicker(onSubmit) {
    const container = document.createElement('div');
    container.className = 'flex items-end gap-3 flex-wrap';
    container.innerHTML = `
        <div class="flex items-end gap-3 flex-1 min-w-[300px]">
            <div class="flex flex-col gap-1.5 flex-1 relative">
                <label class="text-[11px] text-slate-500 uppercase tracking-widest font-medium">${t('ui.player_a')}</label>
                <input id="pdp-a" type="text" placeholder="${t('ui.player_placeholder')}" autocomplete="off"
                    class="bg-[#141418] border border-[#2a2a30] rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:border-blue-500 focus:outline-none">
                <div id="pdp-a-list" class="absolute top-full left-0 right-0 mt-1 bg-[#18181c] border border-[#2a2a30] rounded-lg overflow-hidden z-50 hidden max-h-48 overflow-y-auto shadow-xl shadow-black/50"></div>
            </div>
            <span class="text-slate-600 text-lg font-bold pb-2">&rarr;</span>
            <div class="flex flex-col gap-1.5 flex-1 relative">
                <label class="text-[11px] text-slate-500 uppercase tracking-widest font-medium">${t('ui.player_b')}</label>
                <input id="pdp-b" type="text" placeholder="${t('ui.player_placeholder')}" autocomplete="off"
                    class="bg-[#141418] border border-[#2a2a30] rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:border-blue-500 focus:outline-none">
                <div id="pdp-b-list" class="absolute top-full left-0 right-0 mt-1 bg-[#18181c] border border-[#2a2a30] rounded-lg overflow-hidden z-50 hidden max-h-48 overflow-y-auto shadow-xl shadow-black/50"></div>
            </div>
        </div>
        <button id="pdp-go" class="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 rounded-lg font-semibold text-sm text-white transition-all shadow-md shadow-blue-600/20 whitespace-nowrap">${t('ui.find_path')}</button>`;

    setupAutocomplete(container, 'pdp-a', 'pdp-a-list', 'player');
    setupAutocomplete(container, 'pdp-b', 'pdp-b-list', 'player');
    container.querySelector('#pdp-go').onclick = () => {
        const a = container.querySelector('#pdp-a').value.trim();
        const b = container.querySelector('#pdp-b').value.trim();
        if (a && b) onSubmit(a, b);
    };
    return container;
}

export function clubPicker(label, onSubmit) {
    const container = document.createElement('div');
    container.className = 'flex items-end gap-3';
    container.innerHTML = `
        <div class="flex flex-col gap-1.5 flex-1 max-w-sm relative">
            <label class="text-[11px] text-slate-500 uppercase tracking-widest font-medium">${label}</label>
            <input id="club-input" type="text" placeholder="${t('ui.club_placeholder')}" autocomplete="off"
                class="bg-[#141418] border border-[#2a2a30] rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:border-blue-500 focus:outline-none">
            <div id="club-input-list" class="absolute top-full left-0 right-0 mt-1 bg-[#18181c] border border-[#2a2a30] rounded-lg overflow-hidden z-50 hidden max-h-48 overflow-y-auto shadow-xl shadow-black/50"></div>
        </div>
        <button id="club-go" class="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 rounded-lg font-semibold text-sm text-white transition-all shadow-md shadow-blue-600/20">${t('ui.search')}</button>`;

    setupAutocomplete(container, 'club-input', 'club-input-list', 'club');
    container.querySelector('#club-go').onclick = () => { const v = container.querySelector('#club-input').value.trim(); if (v) onSubmit(v); };
    return container;
}

function setupAutocomplete(root, inputId, listId, type) {
    const input = root.querySelector(`#${inputId}`);
    const dropdown = root.querySelector(`#${listId}`);
    let timeout;
    input.addEventListener('input', () => {
        clearTimeout(timeout);
        const q = input.value.trim();
        if (q.length < 2) { dropdown.classList.add('hidden'); return; }
        timeout = setTimeout(async () => {
            const items = type === 'player' ? await searchPlayers(q) : (await searchClubs(q));
            if (!items.length) { dropdown.classList.add('hidden'); return; }
            dropdown.innerHTML = items.slice(0, 10).map(item => {
                const label = type === 'club' ? `${item.name} (${item.num_teams} teams)` : item;
                const val = type === 'club' ? item.name : item;
                return `<div class="px-3 py-2 hover:bg-blue-600/10 cursor-pointer text-sm text-slate-300 hover:text-white transition-colors" data-val="${val}">${label}</div>`;
            }).join('');
            dropdown.classList.remove('hidden');
            dropdown.querySelectorAll('[data-val]').forEach(el => {
                el.addEventListener('mousedown', (e) => { e.preventDefault(); input.value = el.dataset.val; dropdown.classList.add('hidden'); });
            });
        }, 200);
    });
    input.addEventListener('blur', () => setTimeout(() => dropdown.classList.add('hidden'), 150));
}

export function loading() {
    const el = document.createElement('div');
    el.className = 'flex items-center justify-center py-16';
    el.innerHTML = `<div class="flex items-center gap-3"><div class="animate-spin w-5 h-5 border-2 border-blue-500 border-t-transparent rounded-full"></div><span class="text-sm text-slate-500">${t('ui.querying')}</span></div>`;
    return el;
}

export function errorBox(msg) {
    const el = document.createElement('div');
    el.className = 'p-4 bg-red-500/10 border border-red-500/30 rounded-xl';
    const title = document.createElement('p');
    title.className = 'font-semibold text-red-400 text-sm';
    title.textContent = t('ui.error');
    const body = document.createElement('p');
    body.className = 'text-sm text-red-300/80 mt-0.5';
    body.textContent = msg;
    el.appendChild(title);
    el.appendChild(body);
    return el;
}

export function statCard(value, label) {
    return `<div class="text-center"><div class="text-3xl font-black text-blue-400">${value}</div><div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${label}</div></div>`;
}

export function cypherBlock(query) {
    const highlighted = query
        .replace(/\b(MATCH|WHERE|RETURN|ORDER BY|LIMIT|DISTINCT|WITH|AS|AND|OR|DESC|ASC|count|size|collect|CASE|WHEN|THEN|END)\b/g, '<span class="text-blue-400">$1</span>')
        .replace(/"([^"]+)"/g, '<span class="text-emerald-400">"$1"</span>')
        .replace(/'([^']+)'/g, '<span class="text-emerald-400">\'$1\'</span>');
    return `<details class="mt-4 group"><summary class="text-xs text-slate-600 cursor-pointer hover:text-slate-400 flex items-center gap-2 transition-colors"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="group-open:rotate-90 transition-transform"><path d="M9 18l6-6-6-6"/></svg>${t('ui.cypher')}</summary><pre class="mt-2 p-4 bg-[#0e0e12] border border-[#1e1e24] rounded-xl text-xs text-slate-400 overflow-x-auto leading-relaxed font-mono">${highlighted}</pre></details>`;
}

export function sectionTitle(title, subtitle) {
    return `<div class="mb-6"><h2 class="text-2xl font-bold text-white">${title}</h2>${subtitle ? `<p class="text-slate-400 text-sm mt-1">${subtitle}</p>` : ''}</div>`;
}
