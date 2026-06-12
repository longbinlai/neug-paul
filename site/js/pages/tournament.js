import { api } from '../api.js';
import { loading, errorBox, cypherBlock } from '../components/ui.js';
import { t } from '../i18n.js';

export function initTournament(container) {
    container.innerHTML = `
        <div class="bg-mesh-subtle dot-pattern min-h-full">
        <div class="max-w-4xl mx-auto px-6 lg:px-8 py-8">
            <div class="mb-6">
                <h2 class="text-2xl font-bold text-white">${t('to.title')}</h2>
                <p class="text-slate-300 text-sm mt-1">${t('to.subtitle')}</p>
            </div>
            <div class="mb-6 flex flex-wrap items-end gap-6">
                <div>
                    <button id="sim-btn" class="px-7 py-3 bg-blue-600 hover:bg-blue-500 rounded-lg font-bold text-sm text-white transition-all shadow-md shadow-blue-600/20">
                        ${t('to.run')}
                    </button>
                    <span class="text-xs text-slate-500 ml-3">${t('to.time_hint')}</span>
                </div>
                <div class="flex items-center gap-3">
                    <label class="text-xs text-slate-500 font-medium">${t('to.temperature')}</label>
                    <div class="flex flex-col gap-1">
                        <div class="flex items-center gap-2">
                            <span class="text-[10px] text-slate-600 w-14 text-right">${t('to.deterministic')}</span>
                            <input id="sim-temp" type="range" min="0" max="100" value="30"
                                class="w-36 h-1.5 appearance-none bg-[#2a2a30] rounded-full cursor-pointer
                                [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-4 [&::-webkit-slider-thumb]:h-4
                                [&::-webkit-slider-thumb]:bg-blue-500 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:shadow-md
                                [&::-webkit-slider-thumb]:hover:bg-blue-400 [&::-webkit-slider-thumb]:transition-colors">
                            <span class="text-[10px] text-slate-600 w-8">${t('to.chaotic')}</span>
                            <span id="sim-temp-val" class="text-xs text-blue-400 font-mono font-bold w-8">0.3</span>
                        </div>
                        <p class="text-[10px] text-slate-600">${t('to.temp_desc')}</p>
                    </div>
                </div>
            </div>
            <div id="sim-result"></div>
        </div>
        </div>`;

    const tempSlider = document.getElementById('sim-temp');
    const tempVal = document.getElementById('sim-temp-val');
    tempSlider.oninput = () => { tempVal.textContent = (tempSlider.value / 100).toFixed(2); };

    document.getElementById('sim-btn').onclick = runSimulation;
}

async function runSimulation() {
    const resultArea = document.getElementById('sim-result');
    const btn = document.getElementById('sim-btn');
    btn.disabled = true;
    btn.textContent = t('to.running');
    btn.className = 'px-7 py-3 bg-[#141418] border border-[#2a2a30] rounded-lg font-bold text-sm text-slate-500 cursor-wait';

    resultArea.innerHTML = '';
    resultArea.appendChild(loading());

    try {
        const temp = (document.getElementById('sim-temp')?.value || 30) / 100;
        const d = await api(`/simulate?temperature=${temp}`, { noCache: true });
        resultArea.innerHTML = renderSimulation(d);
    } catch (e) {
        resultArea.innerHTML = '';
        resultArea.appendChild(errorBox(e.message));
    } finally {
        btn.disabled = false;
        btn.textContent = t('to.rerun');
        btn.className = 'px-7 py-3 bg-blue-600 hover:bg-blue-500 rounded-lg font-bold text-sm text-white transition-all shadow-md shadow-blue-600/20';
    }
}

function renderSimulation(d) {
    const groups = Object.keys(d.group_results).sort();

    return `
        <div class="space-y-8">
            <!-- Champion -->
            <div class="text-center p-8 bg-amber-500/10 border border-amber-500/30 rounded-2xl paul-reveal">
                <div class="flex items-center justify-center gap-3 mb-3">
                    <span class="text-4xl">&#127942;</span>
                    <span class="text-3xl paul-swim">&#128025;</span>
                </div>
                <h3 class="text-3xl font-black gradient-gold">${d.champion}</h3>
                <p class="text-slate-300 text-sm mt-2">${t('to.champion')}</p>
                ${d.champion_profile ? `
                    <div class="flex justify-center gap-4 mt-4 text-xs text-slate-500">
                        <span class="px-2 py-1 bg-[#0e0e12] rounded border border-[#2a2a30]">FIFA #${d.champion_profile.fifa_ranking}</span>
                        <span class="px-2 py-1 bg-[#0e0e12] rounded border border-[#2a2a30]">Graph #${d.champion_profile.graph_rank}</span>
                        <span class="px-2 py-1 bg-[#0e0e12] rounded border border-[#2a2a30]">${t('ml.cohesion')} ${d.champion_profile.cohesion}%</span>
                    </div>
                ` : ''}
            </div>

            <!-- Groups -->
            <div>
                <h3 class="text-lg font-bold text-white mb-4">${t('to.group_stage')}</h3>
                <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                    ${groups.map(g => {
                        const teams = d.group_results[g];
                        const narrative = d.group_narratives[g];
                        return `
                            <div class="card p-4">
                                <div class="text-[10px] font-bold text-slate-500 mb-2 uppercase tracking-widest">${t('to.group')} ${g}</div>
                                <div class="space-y-1.5">
                                    ${teams.map((tm, i) => `
                                        <div class="flex items-center gap-2 text-sm">
                                            <span class="w-4 text-center text-xs ${i < 2 ? 'text-emerald-400' : i === 2 ? 'text-amber-400' : 'text-red-400'}">${i < 2 ? '&#10003;' : i === 2 ? '?' : '&#10007;'}</span>
                                            <span class="${i < 2 ? 'text-white font-medium' : 'text-slate-500'}">${tm}</span>
                                        </div>
                                    `).join('')}
                                </div>
                                ${narrative ? `<p class="text-[11px] text-slate-500 mt-2 italic">${narrative}</p>` : ''}
                            </div>`;
                    }).join('')}
                </div>
            </div>

            <!-- Knockout -->
            <div>
                <h3 class="text-lg font-bold text-white mb-4">${t('to.knockout')}</h3>
                <div class="space-y-6">
                    ${d.knockout_rounds.map(rnd => `
                        <div>
                            <h4 class="text-xs font-bold text-slate-500 uppercase tracking-widest mb-2">${rnd.name}</h4>
                            <div class="grid grid-cols-1 md:grid-cols-2 gap-2">
                                ${rnd.matches.map(m => {
                                    const isFinal = rnd.name === 'Final';
                                    return `
                                        <div class="flex items-center gap-2 p-3 ${isFinal ? 'bg-amber-500/10 border-amber-500/25' : 'bg-[#141418] border-[#2a2a30]'} border rounded-lg text-sm">
                                            <span class="${m.winner === m.team_a ? 'text-white font-bold' : 'text-slate-500'}">${m.team_a}</span>
                                            <span class="text-slate-500 text-xs">${t('ui.vs')}</span>
                                            <span class="${m.winner === m.team_b ? 'text-white font-bold' : 'text-slate-500'}">${m.team_b}</span>
                                            <span class="ml-auto text-emerald-400 text-xs font-semibold">&rarr; ${m.winner}</span>
                                        </div>`;
                                }).join('')}
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>

            <div class="text-xs text-slate-500">${d.elapsed_ms}ms</div>
            ${cypherBlock(`MATCH (p:Player)-[:REPRESENTS]->(t:Team), (p)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2:Player)-[:REPRESENTS]->(t2:Team)\nWHERE t <> t2\nRETURN t.name, count(DISTINCT t2) AS reach ORDER BY reach DESC`)}
        </div>`;
}
