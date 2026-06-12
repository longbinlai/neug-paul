import { api } from '../api.js';
import { pillTabs, teamSelect, clubPicker, loading, errorBox, cypherBlock, sectionTitle } from '../components/ui.js';
import { state, setState } from '../state.js';
import { t } from '../i18n.js';

let activeTab = 'dna';

function getTabs() {
    return [
        { id: 'dna', label: t('ts.tab.dna') },
        { id: 'darkhorse', label: t('ts.tab.darkhorse') },
        { id: 'injury', label: t('ts.tab.injury') },
        { id: 'empire', label: t('ts.tab.empire') },
        { id: 'civilwar', label: t('ts.tab.civilwar') },
        { id: 'alumni', label: t('ts.tab.alumni') },
    ];
}

export function initTeamScanner(container, tab) {
    if (tab && getTabs().find(t => t.id === tab)) activeTab = tab;
    render(container);
}

function render(container) {
    container.innerHTML = '';
    const bg = document.createElement('div');
    bg.className = 'bg-mesh-subtle dot-pattern min-h-full';
    container.appendChild(bg);
    const wrapper = document.createElement('div');
    wrapper.className = 'max-w-4xl mx-auto px-6 lg:px-8 py-8';
    bg.appendChild(wrapper);

    const header = document.createElement('div');
    header.innerHTML = sectionTitle(t('ts.title'), t('ts.subtitle'));
    wrapper.appendChild(header);

    const tabBar = pillTabs(getTabs(), activeTab, (id) => {
        activeTab = id;
        window.location.hash = `team-scanner/${id}`;
        render(container);
    });
    wrapper.appendChild(tabBar);

    const inputArea = document.createElement('div');
    inputArea.className = 'mb-6';
    wrapper.appendChild(inputArea);

    const resultArea = document.createElement('div');
    resultArea.id = 'ts-result';
    wrapper.appendChild(resultArea);

    if (activeTab === 'dna') renderDnaInput(inputArea, resultArea);
    else if (activeTab === 'darkhorse') loadDarkhorse(resultArea);
    else if (activeTab === 'injury') renderInjuryInput(inputArea, resultArea);
    else if (activeTab === 'empire') loadEmpire(resultArea);
    else if (activeTab === 'civilwar') loadCivilwar(resultArea);
    else if (activeTab === 'alumni') renderAlumniInput(inputArea, resultArea);
}

async function renderDnaInput(inputArea, resultArea) {
    const wrapper = document.createElement('div');
    wrapper.className = 'flex items-end gap-3';
    const selW = await teamSelect('dna-team', t('ts.select_team'), null);
    wrapper.appendChild(selW);
    const btn = document.createElement('button');
    btn.textContent = t('ts.analyze');
    btn.className = 'px-6 py-2.5 bg-blue-600 hover:bg-blue-500 rounded-lg font-semibold text-sm text-white transition-all shadow-md shadow-blue-600/20';
    btn.onclick = () => { const team = document.getElementById('dna-team').value; if (team) loadDna(resultArea, team); };
    wrapper.appendChild(btn);
    inputArea.appendChild(wrapper);
}

async function loadDna(resultArea, team) {
    resultArea.innerHTML = '';
    resultArea.appendChild(loading());
    try {
        const d = await api(`/dna?team=${encodeURIComponent(team)}`);
        resultArea.innerHTML = `
            <div class="card p-6 shadow-lg shadow-black/20">
                <div class="flex items-center justify-between mb-5">
                    <h3 class="text-lg font-bold text-white">${d.team}</h3>
                    <div class="flex gap-2 text-xs text-slate-500">
                        <span class="px-2 py-1 bg-[#0e0e12] border border-[#2a2a30] rounded">FIFA #${d.fifa_ranking}</span>
                        <span class="px-2 py-1 bg-[#0e0e12] border border-[#2a2a30] rounded">${d.confederation}</span>
                        <span class="px-2 py-1 bg-[#0e0e12] border border-[#2a2a30] rounded">Group ${d.group}</span>
                    </div>
                </div>
                <div class="grid grid-cols-3 gap-3 mb-6">
                    <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                        <div class="text-2xl font-black text-emerald-400">${d.total_players}</div>
                        <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ts.players')}</div>
                    </div>
                    <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                        <div class="text-2xl font-black text-blue-400">${d.num_clubs}</div>
                        <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ts.clubs')}</div>
                    </div>
                    <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                        <div class="text-2xl font-black ${d.cohesion_pct > 60 ? 'text-emerald-400' : d.cohesion_pct < 30 ? 'text-red-400' : 'text-amber-400'}">${d.cohesion_pct}%</div>
                        <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ts.cohesion')}</div>
                    </div>
                </div>
                ${d.factions && d.factions.length > 0 ? `
                    <h4 class="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">${t('ts.factions')}</h4>
                    <div class="space-y-3 mb-5">
                        ${d.factions.map(f => {
                            const pct = Math.round(f.count / d.total_players * 100);
                            return `<div>
                                <div class="flex items-center justify-between mb-1">
                                    <span class="text-sm font-medium text-white">${f.club}</span>
                                    <span class="text-xs text-slate-500">${f.count} (${pct}%)</span>
                                </div>
                                <div class="h-2 bg-[#0e0e12] rounded-full overflow-hidden border border-[#2a2a30]">
                                    <div class="h-full bg-gradient-to-r from-blue-500 to-emerald-500 rounded-full" style="width:${pct}%"></div>
                                </div>
                                <div class="text-xs text-slate-500 mt-1">${f.players.slice(0, 5).join(', ')}${f.players.length > 5 ? ` +${f.players.length - 5}` : ''}</div>
                            </div>`;
                        }).join('')}
                    </div>
                ` : ''}
                <div class="text-xs text-slate-500">${t('ts.lone_wolves')}: ${d.num_lone_wolves}</div>
                ${cypherBlock(`MATCH (p:Player)-[:REPRESENTS]->(t:Team {name: "${d.team}"}),\n      (p)-[:PLAYS_FOR]->(c:Club)\nWITH c.name AS club, collect(p.name) AS players\nWHERE size(players) >= 2\nRETURN club, players ORDER BY size(players) DESC`)}
            </div>`;
    } catch (e) { resultArea.innerHTML = ''; resultArea.appendChild(errorBox(e.message)); }
}

async function loadDarkhorse(resultArea) {
    resultArea.appendChild(loading());
    try {
        const d = await api('/darkhorse');
        resultArea.innerHTML = `
            <div class="card p-6 shadow-lg shadow-black/20">
                <h3 class="text-lg font-bold text-white mb-1">${t('ts.dark_horses')}</h3>
                <p class="text-xs text-slate-300 mb-5">${t('ts.dark_horses_desc')}</p>
                <div class="overflow-x-auto">
                    <table class="w-full text-sm">
                        <thead><tr class="border-b border-[#2a2a30]">
                            <th class="text-left py-2 text-slate-500 text-xs font-medium">${t('ts.team')}</th>
                            <th class="text-center py-2 text-slate-500 text-xs font-medium">${t('ts.fifa')}</th>
                            <th class="text-center py-2 text-slate-500 text-xs font-medium">${t('ts.graph')}</th>
                            <th class="text-center py-2 text-slate-500 text-xs font-medium">${t('ts.gap')}</th>
                            <th class="text-left py-2 text-slate-500 text-xs font-medium">${t('ts.reach')}</th>
                        </tr></thead>
                        <tbody>${d.dark_horses.map(h => `
                            <tr class="border-b border-[#2a2a30]/50">
                                <td class="py-2 font-medium text-white">${h.team}</td>
                                <td class="text-center text-slate-300">#${h.fifa_ranking}</td>
                                <td class="text-center text-emerald-400 font-semibold">#${h.graph_rank}</td>
                                <td class="text-center text-emerald-400 font-bold">+${h.gap}</td>
                                <td class="text-slate-300">${h.avg_club_reach.toFixed(1)}</td>
                            </tr>`).join('')}
                        </tbody>
                    </table>
                </div>
                ${d.overrated && d.overrated.length > 0 ? `
                    <h4 class="text-xs font-semibold text-red-400 mt-6 mb-3 uppercase tracking-wider">${t('ts.overrated')}</h4>
                    <div class="space-y-1">
                        ${d.overrated.map(o => `<div class="flex items-center gap-3 text-sm"><span class="text-white w-28">${o.team}</span><span class="text-slate-500">FIFA #${o.fifa_ranking} &rarr; Graph #${o.graph_rank}</span><span class="text-red-400 font-bold">${o.gap}</span></div>`).join('')}
                    </div>
                ` : ''}
                ${cypherBlock(`MATCH (p:Player)-[:REPRESENTS]->(t:Team), (p)-[:PLAYS_FOR]->(c:Club)\nWITH t.name AS team, c.name AS club\nMATCH (p2:Player)-[:PLAYS_FOR]->(c2:Club {name: club}), (p2)-[:REPRESENTS]->(t2:Team)\nRETURN team, count(DISTINCT t2) AS graph_power ORDER BY graph_power DESC`)}
            </div>`;
    } catch (e) { resultArea.innerHTML = ''; resultArea.appendChild(errorBox(e.message)); }
}

function renderInjuryInput(inputArea, resultArea) {
    const wrapper = document.createElement('div');
    wrapper.className = 'flex items-end gap-3';
    wrapper.innerHTML = `
        <div class="flex flex-col gap-1.5 flex-1 max-w-sm relative">
            <label class="text-[11px] text-slate-500 uppercase tracking-widest font-medium">${t('ts.player_label')}</label>
            <input id="injury-player" type="text" placeholder="${t('ui.player_placeholder')}" autocomplete="off"
                class="bg-[#141418] border border-[#2a2a30] rounded-lg px-3 py-2.5 text-sm text-white placeholder-slate-600 focus:border-blue-500 focus:outline-none">
            <div id="injury-player-list" class="absolute top-full left-0 right-0 mt-1 bg-[#1a1a20] border border-[#2a2a30] rounded-lg overflow-hidden z-50 hidden max-h-48 overflow-y-auto shadow-xl"></div>
        </div>
        <button id="injury-go" class="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 rounded-lg font-semibold text-sm text-white transition-all shadow-md shadow-blue-600/20">${t('ts.simulate')}</button>`;
    inputArea.appendChild(wrapper);
    setupPlayerAC(wrapper);
    wrapper.querySelector('#injury-go').onclick = () => { const v = wrapper.querySelector('#injury-player').value.trim(); if (v) loadInjury(resultArea, v); };
}

function setupPlayerAC(root) {
    const input = root.querySelector('#injury-player');
    const dropdown = root.querySelector('#injury-player-list');
    let timeout;
    input.addEventListener('input', () => {
        clearTimeout(timeout);
        const q = input.value.trim();
        if (q.length < 2) { dropdown.classList.add('hidden'); return; }
        timeout = setTimeout(async () => {
            const { searchPlayers } = await import('../api.js');
            const players = await searchPlayers(q);
            if (!players.length) { dropdown.classList.add('hidden'); return; }
            dropdown.innerHTML = players.slice(0, 10).map(p => `<div class="px-3 py-2 hover:bg-blue-600/10 cursor-pointer text-sm text-slate-300 hover:text-white" data-val="${p}">${p}</div>`).join('');
            dropdown.classList.remove('hidden');
            dropdown.querySelectorAll('[data-val]').forEach(el => { el.addEventListener('mousedown', (e) => { e.preventDefault(); input.value = el.dataset.val; dropdown.classList.add('hidden'); }); });
        }, 200);
    });
    input.addEventListener('blur', () => setTimeout(() => dropdown.classList.add('hidden'), 150));
}

async function loadInjury(resultArea, player) {
    resultArea.innerHTML = '';
    resultArea.appendChild(loading());
    try {
        const d = await api(`/injury?player=${encodeURIComponent(player)}`);
        resultArea.innerHTML = `
            <div class="card p-6 shadow-lg shadow-black/20">
                <div class="flex items-center justify-between mb-5">
                    <div>
                        <h3 class="text-lg font-bold text-white">${d.player}</h3>
                        <p class="text-xs text-slate-500 mt-0.5">${d.team} &middot; ${d.current_club}</p>
                    </div>
                    ${d.is_structural_pillar ? `<span class="px-3 py-1 bg-amber-500/15 text-amber-400 rounded-full text-xs font-bold border border-amber-500/25">${t('ts.structural_pillar')}</span>` : ''}
                </div>
                <div class="grid grid-cols-2 gap-3 mb-5">
                    <div class="p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                        <div class="text-xs text-slate-500 mb-2">${t('ts.with_player')}</div>
                        <div class="flex items-center gap-2">
                            <div class="flex-1 h-2 bg-[#1a1a20] rounded-full overflow-hidden"><div class="h-full bg-emerald-500 rounded-full" style="width:${d.cohesion_with}%"></div></div>
                            <span class="text-sm font-bold text-emerald-400">${d.cohesion_with}%</span>
                        </div>
                    </div>
                    <div class="p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                        <div class="text-xs text-slate-500 mb-2">${t('ts.without_player')}</div>
                        <div class="flex items-center gap-2">
                            <div class="flex-1 h-2 bg-[#1a1a20] rounded-full overflow-hidden"><div class="h-full bg-red-500 rounded-full" style="width:${d.cohesion_without}%"></div></div>
                            <span class="text-sm font-bold text-red-400">${d.cohesion_without}%</span>
                        </div>
                    </div>
                </div>
                <div class="p-4 ${d.cohesion_drop > 5 ? 'bg-red-500/10 border-red-500/25' : 'bg-[#0e0e12] border-[#2a2a30]'} border rounded-xl mb-5">
                    <span class="text-sm text-slate-300">${t('ts.drop')}: </span>
                    <span class="font-bold ${d.cohesion_drop > 5 ? 'text-red-400' : d.cohesion_drop > 0 ? 'text-amber-400' : 'text-emerald-400'}">${d.cohesion_drop}%</span>
                    <span class="text-slate-500 text-sm ml-2">${d.cohesion_drop > 5 ? t('ts.significant') : d.cohesion_drop > 0 ? t('ts.manageable') : t('ts.holds')}</span>
                </div>
                <div class="text-sm text-slate-300 space-y-1">
                    <p>${t('ts.connected')}: ${d.total_connected_teammates}/${d.total_teammates}</p>
                    <p>${t('ts.club_mates')}: ${d.current_club_teammates} ${t('ts.current')}, ${d.historical_club_teammates} ${t('ts.historical')}</p>
                </div>
                ${d.historical_clubs && d.historical_clubs.length > 0 ? `
                    <div class="mt-4 pt-4 border-t border-[#2a2a30]">
                        <h4 class="text-xs text-slate-500 uppercase tracking-wider mb-2">${t('ts.career')}</h4>
                        <div class="flex flex-wrap gap-1.5">${d.historical_clubs.slice(0, 8).map(c => `<span class="px-2.5 py-1 bg-[#0e0e12] border border-[#2a2a30] rounded text-xs text-slate-300">${c.club} (${c.start||'?'}-${c.end||'now'})</span>`).join('')}</div>
                    </div>
                ` : ''}
            </div>`;
    } catch (e) { resultArea.innerHTML = ''; resultArea.appendChild(errorBox(e.message)); }
}

async function loadEmpire(resultArea) {
    resultArea.appendChild(loading());
    try {
        const d = await api('/empire');
        resultArea.innerHTML = `
            <div class="card p-6 shadow-lg shadow-black/20">
                <h3 class="text-lg font-bold text-white mb-1">${t('ts.empires')}</h3>
                <p class="text-xs text-slate-300 mb-5">${t('ts.empires_desc')}</p>
                <div class="space-y-2.5">
                    ${d.rankings.slice(0, 15).map((c, i) => `
                        <div class="flex items-center gap-3">
                            <span class="w-6 text-right text-xs ${i === 0 ? 'text-amber-400 font-bold' : 'text-slate-500'}">${i === 0 ? '&#128081;' : i + 1}</span>
                            <span class="w-40 text-sm font-medium text-white truncate">${c.club}</span>
                            <div class="flex-1 h-2 bg-[#0e0e12] rounded-full overflow-hidden border border-[#2a2a30]">
                                <div class="h-full bg-gradient-to-r from-blue-500 to-emerald-500 rounded-full" style="width:${Math.round(c.num_teams / d.rankings[0].num_teams * 100)}%"></div>
                            </div>
                            <span class="text-xs text-slate-300 w-20 text-right">${c.num_teams} ${t('ts.nations')}</span>
                            <span class="text-xs text-slate-500 w-14 text-right">${c.num_players}p</span>
                        </div>
                    `).join('')}
                </div>
                ${d.surprises && d.surprises.length > 0 ? `
                    <h4 class="text-xs text-amber-400 font-semibold mt-6 mb-3 uppercase tracking-wider">${t('ts.surprises')}</h4>
                    <div class="flex flex-wrap gap-2">${d.surprises.map(c => `<span class="px-2.5 py-1 bg-amber-500/10 border border-amber-500/25 rounded-lg text-xs text-amber-300">${c.club}: ${c.num_teams}n ${c.num_players}p</span>`).join('')}</div>
                ` : ''}
                ${cypherBlock(`MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team)\nRETURN c.name, count(DISTINCT t) AS nations, count(DISTINCT p) AS players\nORDER BY nations DESC, players DESC LIMIT 15`)}
            </div>`;
    } catch (e) { resultArea.innerHTML = ''; resultArea.appendChild(errorBox(e.message)); }
}

async function loadCivilwar(resultArea) {
    resultArea.appendChild(loading());
    try {
        const d = await api('/civilwar');
        resultArea.innerHTML = `
            <div class="card p-6 shadow-lg shadow-black/20">
                <h3 class="text-lg font-bold text-white mb-1">${t('ts.civilwar_title')}</h3>
                <p class="text-xs text-slate-300 mb-5">${t('ts.civilwar_desc')}</p>
                <div class="space-y-3">
                    ${d.clubs.slice(0, 10).map((c, i) => `
                        <div class="p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                            <div class="flex items-center justify-between mb-1.5">
                                <span class="font-bold text-white text-sm">${i === 0 ? '&#128081; ' : ''}${c.club}</span>
                                <div class="flex gap-2 text-xs text-slate-500">
                                    <span>${c.num_nations}n</span><span>${c.num_players}p</span>
                                    <span class="text-red-400 font-medium">${c.num_wars} ${t('ts.matchups')}</span>
                                </div>
                            </div>
                            ${c.group_stage_wars > 0 ? `<span class="text-[10px] px-2 py-0.5 bg-red-500/15 text-red-400 rounded font-medium">${c.group_stage_wars} ${t('ts.group_stage')}</span>` : ''}
                            ${c.top_wars && c.top_wars.length > 0 ? `<div class="mt-2 space-y-0.5">${c.top_wars.slice(0, 2).map(w => `<div class="text-xs text-slate-500">${w.player_a} (${w.team_a}) vs ${w.player_b} (${w.team_b})${w.group_stage ? ' <span class="text-red-400">[G]</span>' : ''}</div>`).join('')}</div>` : ''}
                        </div>
                    `).join('')}
                </div>
            </div>`;
    } catch (e) { resultArea.innerHTML = ''; resultArea.appendChild(errorBox(e.message)); }
}

function renderAlumniInput(inputArea, resultArea) {
    inputArea.appendChild(clubPicker(t('ts.tab.alumni'), (club) => loadAlumni(resultArea, club)));
}

async function loadAlumni(resultArea, club) {
    resultArea.innerHTML = '';
    resultArea.appendChild(loading());
    try {
        const d = await api(`/alumni?club=${encodeURIComponent(club)}`);
        resultArea.innerHTML = `
            <div class="card p-6 shadow-lg shadow-black/20">
                <div class="flex items-center justify-between mb-5">
                    <h3 class="text-lg font-bold text-white">${d.club}</h3>
                    <div class="flex gap-2 text-xs text-slate-500">
                        <span class="px-2 py-1 bg-[#0e0e12] border border-[#2a2a30] rounded">${d.total_wc_alumni} ${t('ts.alumni_label')}</span>
                        <span class="px-2 py-1 bg-[#0e0e12] border border-[#2a2a30] rounded">${d.num_nations} ${t('ts.nations')}</span>
                        ${d.current_wc_players > 0 ? `<span class="px-2 py-1 bg-emerald-500/15 text-emerald-400 rounded border border-emerald-500/25">${d.current_wc_players} ${t('ts.current')}</span>` : ''}
                    </div>
                </div>
                <div class="space-y-3">
                    ${d.teams.map(tm => `
                        <div class="p-3 bg-[#0e0e12] rounded-lg border border-[#2a2a30]">
                            <div class="flex items-center gap-2 mb-2">
                                <span class="font-semibold text-sm text-white">${tm.team}</span>
                                <span class="text-xs text-slate-500">(${tm.num_players})</span>
                            </div>
                            <div class="flex flex-wrap gap-1.5">
                                ${tm.players.slice(0, 8).map(p => `<span class="px-2 py-0.5 ${p.type === 'current' ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/25' : 'bg-[#1a1a20] text-slate-300 border-[#2a2a30]'} border rounded text-xs">${p.player}</span>`).join('')}
                                ${tm.players.length > 8 ? `<span class="text-xs text-slate-500 self-center">+${tm.players.length - 8}</span>` : ''}
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>`;
    } catch (e) { resultArea.innerHTML = ''; resultArea.appendChild(errorBox(e.message)); }
}
