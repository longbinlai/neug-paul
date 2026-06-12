import { api } from '../api.js';
import { state } from '../state.js';
import { pillTabs, dualTeamPicker, playerDualPicker, loading, errorBox, cypherBlock, sectionTitle } from '../components/ui.js';
import { t } from '../i18n.js';

let activeTab = 'xray';

function getTabs() {
    return [
        { id: 'xray', label: t('ml.tab.xray') },
        { id: 'predict', label: t('ml.tab.predict') },
        { id: 'betrayal', label: t('ml.tab.betrayal') },
        { id: 'connect', label: t('ml.tab.connect') },
    ];
}

export function initMatchLab(container, tab) {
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
    header.innerHTML = sectionTitle(t('ml.title'), t('ml.subtitle'));
    wrapper.appendChild(header);

    const tabBar = pillTabs(getTabs(), activeTab, (id) => {
        activeTab = id;
        window.location.hash = `matchlab/${id}`;
        render(container);
    });
    wrapper.appendChild(tabBar);

    const inputArea = document.createElement('div');
    inputArea.className = 'mb-6';
    wrapper.appendChild(inputArea);

    const resultArea = document.createElement('div');
    resultArea.id = 'ml-result';
    wrapper.appendChild(resultArea);

    if (activeTab === 'connect') {
        inputArea.appendChild(playerDualPicker((a, b) => runConnect(resultArea, a, b)));
    } else {
        inputArea.appendChild(dualTeamPicker((a, b) => runTab(resultArea, a, b)));
    }
}

async function runTab(resultArea, teamA, teamB) {
    resultArea.innerHTML = '';
    resultArea.appendChild(loading());
    try {
        if (activeTab === 'xray') await renderXray(resultArea, teamA, teamB);
        else if (activeTab === 'predict') await renderPredict(resultArea, teamA, teamB);
        else if (activeTab === 'betrayal') await renderBetrayal(resultArea, teamA, teamB);
    } catch (e) {
        resultArea.innerHTML = '';
        resultArea.appendChild(errorBox(e.message));
    }
}

async function runConnect(resultArea, playerA, playerB) {
    resultArea.innerHTML = '';
    resultArea.appendChild(loading());
    try {
        const d = await api(`/connect?a=${encodeURIComponent(playerA)}&b=${encodeURIComponent(playerB)}`);
        resultArea.innerHTML = '';
        if (d.error) { resultArea.appendChild(errorBox(t('ml.no_connection', playerA, playerB))); return; }
        resultArea.innerHTML = `
            <div class="card p-6 shadow-lg shadow-black/20">
                <div class="flex items-center gap-4 mb-6">
                    <span class="text-lg font-bold text-white">${d.player_a}</span>
                    <div class="flex-1 h-px bg-[#2a2a30]"></div>
                    <span class="text-lg font-bold text-white">${d.player_b}</span>
                    <span class="px-3 py-1 bg-blue-500/15 text-blue-400 rounded-full text-sm font-bold">${d.distance} ${t('ml.hops')}</span>
                </div>
                <div class="space-y-2.5">
                    ${d.links.map((link, i) => `
                        <div class="flex items-center gap-3 pl-4 border-l-2 ${link.via_type === 'club' ? 'border-amber-500' : 'border-blue-500'}">
                            <div class="w-6 h-6 rounded-full ${link.via_type === 'club' ? 'bg-amber-500/15 text-amber-400' : 'bg-blue-500/15 text-blue-400'} flex items-center justify-center text-xs font-bold">${i + 1}</div>
                            <div class="text-sm">
                                <span class="text-white font-medium">${link.from}</span>
                                <span class="text-slate-500 mx-2">&rarr;</span>
                                <span class="text-white font-medium">${link.to}</span>
                                <span class="text-slate-500 ml-2">${t('ml.via')} <span class="${link.via_type === 'club' ? 'text-amber-400' : 'text-blue-400'}">${link.via_name}</span></span>
                            </div>
                        </div>
                    `).join('')}
                </div>
                ${cypherBlock(`MATCH path = (a:Player)-[:PLAYS_FOR|REPRESENTS*1..6]-(b:Player)\nWHERE a.name = "${d.player_a}" AND b.name = "${d.player_b}"\nRETURN path ORDER BY length(path) LIMIT 1`)}
            </div>`;
    } catch (e) { resultArea.innerHTML = ''; resultArea.appendChild(errorBox(e.message)); }
}

async function renderXray(resultArea, teamA, teamB) {
    const d = await api(`/xray?a=${encodeURIComponent(teamA)}&b=${encodeURIComponent(teamB)}`);
    resultArea.innerHTML = `
        <div class="card p-6 shadow-lg shadow-black/20">
            <div class="flex items-center justify-between mb-6">
                <h3 class="text-lg font-bold text-white">${d.team_a} vs ${d.team_b}</h3>
                <span class="px-3 py-1 bg-emerald-500/15 text-emerald-400 rounded-full text-sm font-bold">${t('ml.familiarity')} ${d.familiarity_index}/10</span>
            </div>

            <div class="grid grid-cols-3 gap-3 mb-6">
                <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                    <div class="text-2xl font-black text-blue-400">${d.num_shared_clubs}</div>
                    <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ml.shared_clubs')}</div>
                </div>
                <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                    <div class="text-2xl font-black text-amber-400">${d.teammate_pairs}</div>
                    <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ml.teammate_pairs')}</div>
                </div>
                <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                    <div class="text-2xl font-black text-emerald-400">${d.overlapping_pairs}</div>
                    <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ml.time_overlapped')}</div>
                </div>
            </div>

            ${d.shared_clubs.length > 0 ? `
                <div class="mb-5">
                    <h4 class="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">${t('ml.shared_clubs')}</h4>
                    <div class="flex flex-wrap gap-2">
                        ${d.shared_clubs.map(c => `<span class="px-2.5 py-1 bg-[#0e0e12] border border-[#2a2a30] rounded-lg text-xs text-slate-300">${c}</span>`).join('')}
                    </div>
                </div>
            ` : ''}

            ${d.bridge_player ? `
                <div class="p-4 bg-amber-500/10 border border-amber-500/25 rounded-xl mb-5">
                    <h4 class="text-sm font-semibold text-amber-400 mb-1">${t('ml.key_figure')}: ${d.bridge_player.name}</h4>
                    <p class="text-xs text-slate-300">${d.bridge_player.team} &middot; ${d.bridge_player.via_clubs.join(', ')}</p>
                </div>
            ` : ''}

            ${d.sample_pairs.length > 0 ? `
                <div class="mb-4">
                    <h4 class="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">${t('ml.sample_pairs')}</h4>
                    <div class="space-y-1.5">
                        ${d.sample_pairs.slice(0, 6).map(p => `
                            <div class="text-xs flex items-center gap-2">
                                <span class="text-white">${p.player_a}</span>
                                <span class="text-slate-500">&amp;</span>
                                <span class="text-white">${p.player_b}</span>
                                <span class="text-slate-500">&mdash;</span>
                                <span class="text-amber-400">${p.club}</span>
                            </div>
                        `).join('')}
                    </div>
                </div>
            ` : ''}

            <div class="text-xs text-slate-500 pt-3 border-t border-[#2a2a30]">${t('ml.rank_of', d.rank, d.total_matchups)}</div>
            ${cypherBlock(`MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {name: "${d.team_a}"}),\n      (p2:Player)-[:REPRESENTS]->(t2:Team {name: "${d.team_b}"}),\n      (p1)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2)\nRETURN p1.name, p2.name, c.name`)}
        </div>`;
}

async function renderPredict(resultArea, teamA, teamB) {
    const d = await api(`/predict?a=${encodeURIComponent(teamA)}&b=${encodeURIComponent(teamB)}`);
    const confA = Math.round(d.score_a / (d.score_a + d.score_b) * 100);
    const confB = 100 - confA;

    resultArea.innerHTML = `
        <div class="card p-6 shadow-lg shadow-black/20">
            <div class="text-center mb-6">
                <h3 class="text-lg font-bold text-white mb-3">${d.team_a} vs ${d.team_b}</h3>
                <div class="inline-flex items-center gap-2 px-4 py-2 bg-violet-500/10 border border-violet-500/25 rounded-full paul-reveal">
                    <span class="text-2xl paul-swim">&#128025;</span>
                    <span class="text-violet-300 font-bold">${d.winner} ${t('ml.wins')}</span>
                    <span class="text-slate-500 text-sm">${d.confidence}%</span>
                </div>
            </div>

            <div class="mb-6">
                <div class="flex justify-between text-sm mb-2">
                    <span class="text-slate-300">${d.team_a} <span class="text-blue-400 font-semibold">${confA}%</span></span>
                    <span class="text-slate-300"><span class="text-red-400 font-semibold">${confB}%</span> ${d.team_b}</span>
                </div>
                <div class="h-2.5 bg-[#0e0e12] rounded-full overflow-hidden flex border border-[#2a2a30]">
                    <div class="bg-blue-500 rounded-l-full" style="width:${confA}%"></div>
                    <div class="bg-red-500 rounded-r-full" style="width:${confB}%"></div>
                </div>
            </div>

            ${d.reasons.length > 0 ? `
                <div class="space-y-2 mb-6">
                    ${d.reasons.map(r => `
                        <div class="flex items-start gap-3 p-3 bg-[#0e0e12] rounded-lg border border-[#2a2a30]">
                            <div class="text-sm flex-1">
                                <span class="font-medium text-white">${r.factor}</span>
                                <span class="text-slate-500 mx-1">&rarr;</span>
                                <span class="${r.favors === d.winner ? 'text-emerald-400' : 'text-red-400'} font-medium">${r.favors}</span>
                                <p class="text-xs text-slate-500 mt-0.5">${r.detail}</p>
                            </div>
                        </div>
                    `).join('')}
                </div>
            ` : ''}

            <table class="w-full text-sm">
                <thead><tr class="border-b border-[#2a2a30]">
                    <th class="text-left text-slate-500 py-2 text-xs font-medium">${t('ml.metric')}</th>
                    <th class="text-center text-slate-500 py-2 text-xs font-medium">${d.team_a}</th>
                    <th class="text-center text-slate-500 py-2 text-xs font-medium">${d.team_b}</th>
                </tr></thead>
                <tbody>
                    <tr class="border-b border-[#2a2a30]/50"><td class="py-2 text-slate-300">${t('ml.fifa_ranking')}</td><td class="text-center text-white">#${d.power_a.fifa_ranking}</td><td class="text-center text-white">#${d.power_b.fifa_ranking}</td></tr>
                    <tr class="border-b border-[#2a2a30]/50"><td class="py-2 text-slate-300">${t('ml.graph_power')}</td><td class="text-center text-white">#${d.power_a.graph_rank}</td><td class="text-center text-white">#${d.power_b.graph_rank}</td></tr>
                    <tr class="border-b border-[#2a2a30]/50"><td class="py-2 text-slate-300">${t('ml.club_reach')}</td><td class="text-center text-white">${d.power_a.avg_club_reach}</td><td class="text-center text-white">${d.power_b.avg_club_reach}</td></tr>
                    <tr><td class="py-2 text-slate-300">${t('ml.cohesion')}</td><td class="text-center text-white">${d.cohesion_a}%</td><td class="text-center text-white">${d.cohesion_b}%</td></tr>
                </tbody>
            </table>
            <div class="text-xs text-slate-500 mt-4">${d.elapsed_ms}ms</div>
        </div>`;
}

async function renderBetrayal(resultArea, teamA, teamB) {
    const d = await api(`/betrayal?a=${encodeURIComponent(teamA)}&b=${encodeURIComponent(teamB)}`);
    resultArea.innerHTML = `
        <div class="card p-6 shadow-lg shadow-black/20">
            <div class="flex items-center justify-between mb-6">
                <h3 class="text-lg font-bold text-white">${d.team_a} vs ${d.team_b}</h3>
                <span class="px-3 py-1 bg-red-500/15 text-red-400 rounded-full text-sm font-bold">${t('ml.betrayal_label')} ${d.betrayal_index}/10</span>
            </div>

            ${d.total_betrayals === 0 ? `<p class="text-slate-300">${t('ml.no_history')}</p>` : `
                <div class="grid grid-cols-3 gap-3 mb-6">
                    <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                        <div class="text-2xl font-black text-red-400">${d.unique_pairs}</div>
                        <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ml.rival_pairs')}</div>
                    </div>
                    <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                        <div class="text-2xl font-black text-amber-400">${d.current_teammate_pairs}</div>
                        <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ml.current_teammates')}</div>
                    </div>
                    <div class="text-center p-4 bg-[#0e0e12] rounded-xl border border-[#2a2a30]">
                        <div class="text-2xl font-black text-blue-400">${d.overlapping_pairs}</div>
                        <div class="text-[10px] text-slate-500 mt-1 uppercase tracking-widest">${t('ml.time_overlapped')}</div>
                    </div>
                </div>
                <div class="space-y-2">
                    ${d.betrayals.slice(0, 8).map(b => `
                        <div class="flex items-center gap-3 p-3 bg-[#0e0e12] border border-[#2a2a30] rounded-lg text-sm">
                            <span class="${b.type === 'current_teammates' ? 'text-red-400' : 'text-amber-400'}">${b.type === 'current_teammates' ? '&#9876;' : '&#128481;'}</span>
                            <span class="text-white font-medium">${b.player_a}</span>
                            <span class="text-slate-500">${t('ui.vs')}</span>
                            <span class="text-white font-medium">${b.player_b}</span>
                            <span class="ml-auto text-amber-400 text-xs">${b.club}</span>
                            ${b.years_together && b.years_together !== 'now' && b.years_together > 0 ? `<span class="text-slate-500 text-xs">${b.years_together}y</span>` : ''}
                        </div>
                    `).join('')}
                </div>
            `}
            ${cypherBlock(`MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {name: "${d.team_a}"}),\n      (p2:Player)-[:REPRESENTS]->(t2:Team {name: "${d.team_b}"}),\n      (p1)-[r1:PLAYED_FOR]->(c:Club)<-[r2:PLAYED_FOR]-(p2)\nWHERE r1.start_year <= r2.end_year AND r2.start_year <= r1.end_year\nRETURN p1.name, p2.name, c.name`)}
        </div>`;
}

