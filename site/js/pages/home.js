import { api, apiPost, fetchToday, fetchStandings } from '../api.js';
import { loading, errorBox } from '../components/ui.js';
import { t } from '../i18n.js';
import { isLoggedIn } from './login.js';

let currentDate = null;

export function initHome(container, dateParam) {
    currentDate = dateParam || null;

    container.innerHTML = `
        <div class="bg-mesh-subtle dot-pattern min-h-full">
            <div class="max-w-5xl mx-auto px-6 lg:px-8 py-6">
                <div id="home-header" class="mb-6"></div>
                <div id="home-today" class="mb-8"></div>
                <div id="home-standings" class="mb-8"></div>
                <div id="home-yesterday" class="mb-8"></div>
                <div id="home-tomorrow" class="mb-8"></div>
                <div id="home-tools" class="mb-8"></div>
                <footer class="py-4 text-center text-xs text-slate-600">
                    World Cup 2026 Graph &middot; <a href="https://github.com/alibaba/neug" class="text-blue-400 hover:text-blue-300">NeuG</a>
                </footer>
            </div>
        </div>`;

    loadContent();
}

async function loadContent() {
    const todayEl = document.getElementById('home-today');
    todayEl.innerHTML = '';
    todayEl.appendChild(loading());

    try {
        const [todayData, standingsData, statsData] = await Promise.all([
            fetchToday(currentDate),
            fetchStandings(),
            api('/stats'),
        ]);

        renderHeader(todayData, statsData);
        renderToday(todayData);
        renderStandings(standingsData, todayData);
        renderYesterday(todayData);
        renderTomorrow(todayData);
        renderTools();
    } catch (e) {
        todayEl.innerHTML = '';
        todayEl.appendChild(errorBox(e.message));
        renderTools();
    }
}

function navigateTo(dateStr) {
    currentDate = dateStr;
    window.location.hash = `home/${dateStr}`;
}

function renderHeader(todayData, stats) {
    const el = document.getElementById('home-header');
    if (!el) return;

    const stage = todayData.stage;
    const stageName = stageLabel(stage);

    // Parse dates without timezone issues
    const [fy, fm, fd] = '2026-06-11'.split('-').map(Number);
    const [vy, vm, vd] = todayData.date.split('-').map(Number);
    const firstMatchDate = new Date(fy, fm - 1, fd);
    const viewDate = new Date(vy, vm - 1, vd);
    const daysToGo = Math.ceil((firstMatchDate - viewDate) / 86400000);

    let badge = '';
    if (daysToGo > 0) {
        badge = `<span class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-500/10 border border-amber-500/25 text-xs text-amber-400">
            <span class="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse"></span>
            ${t('sched.days_to_go', daysToGo)}
        </span>`;
    } else if (daysToGo === 0) {
        badge = `<span class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-400">
            <span class="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
            ${t('sched.kickoff_today')}
        </span>`;
    } else {
        badge = `<span class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/25 text-xs text-blue-400">
            <span class="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse"></span>
            ${stageName}
        </span>`;
    }

    const prev = shiftDate(todayData.date, -1);
    const next = shiftDate(todayData.date, 1);

    el.innerHTML = `
        <div class="flex items-center justify-between flex-wrap gap-3">
            <div>
                <h1 class="text-2xl md:text-3xl font-black text-white leading-tight">
                    <span class="gradient-text">${t('home.title1')}</span>
                    <span class="text-slate-400 font-normal text-lg ml-2">${t('home.title2')}</span>
                </h1>
                <div class="mt-2 flex items-center flex-wrap gap-2">
                    ${badge}
                </div>
            </div>
            <div class="flex items-center gap-3">
                <button id="refresh-btn" class="px-3 py-2 text-xs font-medium text-blue-400 bg-blue-500/10 border border-blue-500/25 rounded-lg hover:bg-blue-500/20 transition-colors flex items-center gap-1.5">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" class="shrink-0"><path d="M21 12a9 9 0 11-6.219-8.56"/><polyline points="21 3 21 9 15 9"/></svg>
                    <span id="refresh-text">${t('sched.refresh')}</span>
                </button>
                <div class="flex items-center gap-1 bg-[#141418] border border-[#2a2a30] rounded-lg overflow-hidden">
                    <button id="nav-prev" class="px-3 py-2 text-slate-400 hover:text-white hover:bg-[#1a1a20] transition-colors text-sm">&larr;</button>
                    <span class="px-3 py-2 text-sm text-white font-medium border-x border-[#2a2a30]">${formatDate(todayData.date)}</span>
                    <button id="nav-next" class="px-3 py-2 text-slate-400 hover:text-white hover:bg-[#1a1a20] transition-colors text-sm">&rarr;</button>
                </div>
                <div class="flex gap-2 text-center">
                    ${statPill(stats.wc_players || 1245, t('home.stat.players'), 'text-blue-400')}
                    ${statPill(48, t('home.stat.teams'), 'text-emerald-400')}
                </div>
            </div>
        </div>`;

    document.getElementById('nav-prev').onclick = () => navigateTo(prev);
    document.getElementById('nav-next').onclick = () => navigateTo(next);
    document.getElementById('refresh-btn').onclick = () => refreshResults();
    
    // Render prediction stats
    renderPredictionStats(todayData);
}

function renderPredictionStats(data) {
    const el = document.getElementById('home-header');
    if (!el || !data.paul_record) return;
    
    const paulRec = data.paul_record;
    const total = paulRec.total || 0;
    const correct = paulRec.correct || 0;
    const accuracy = total > 0 ? Math.round((correct / total) * 100) : 0;
    
    // Only show if there are finished matches
    if (total === 0) return;
    
    const statsCard = document.createElement('div');
    statsCard.className = 'mt-4 card p-4 bg-gradient-to-r from-violet-500/10 to-blue-500/10 border-violet-500/20';
    statsCard.innerHTML = `
        <div class="flex items-center justify-between flex-wrap gap-4">
            <div class="flex items-center gap-3">
                <span class="text-3xl">&#128025;</span>
                <div>
                    <div class="text-sm font-bold text-white">NeuG-保罗 预测战绩</div>
                    <div class="text-xs text-slate-400">基于 NeuG 图算法的 AI 预测</div>
                </div>
            </div>
            <div class="flex gap-6">
                <div class="text-center">
                    <div class="text-2xl font-black text-slate-400">${total}</div>
                    <div class="text-[10px] text-slate-500 uppercase">预测场数</div>
                </div>
                <div class="text-center">
                    <div class="text-2xl font-black text-emerald-400">${correct}</div>
                    <div class="text-[10px] text-slate-500 uppercase">预测正确</div>
                </div>
                <div class="text-center">
                    <div class="text-2xl font-black text-blue-400">${accuracy}%</div>
                    <div class="text-[10px] text-slate-500 uppercase">正确率</div>
                </div>
            </div>
        </div>
    `;
    el.appendChild(statsCard);
}

function statPill(value, label, color) {
    const display = typeof value === 'number' && value >= 10000 ? Math.round(value/1000) + 'K' : value;
    return `<div class="px-3 py-1.5 bg-[#141418] border border-[#2a2a30] rounded-lg">
        <div class="text-lg font-black ${color}">${display}</div>
        <div class="text-[9px] text-slate-600 uppercase tracking-widest">${label}</div>
    </div>`;
}

function renderToday(data) {
    const el = document.getElementById('home-today');
    if (!el) return;

    if (data.matches.length === 0) {
        let nextInfo = '';
        if (data.next_match_date) {
            nextInfo = `<p class="text-sm text-slate-400 mt-2">${t('sched.next_match')}: <a href="#home/${data.next_match_date}" class="text-blue-400 hover:text-blue-300 font-medium">${formatDate(data.next_match_date)} &rarr;</a></p>`;
        }
        el.innerHTML = `
            <div class="card p-8 text-center">
                <div class="text-3xl mb-3">&#9917;</div>
                <h3 class="text-lg font-bold text-slate-400">${t('sched.no_matches')}</h3>
                ${nextInfo}
            </div>`;
        return;
    }

    el.innerHTML = `
        <div>
            <h2 class="text-lg font-bold text-white mb-3 flex items-center gap-2">
                ${t('sched.today')}
                <span class="text-xs text-slate-500 font-normal">${formatDate(data.date)}</span>
                <span class="text-xs text-slate-600 font-normal">&middot; ${data.matches.length} matches</span>
            </h2>
            <div class="space-y-4">
                ${data.matches.map(m => renderMatchCard(m)).join('')}
            </div>
        </div>`;
}

function renderMatchCard(m) {
    const preview = m.preview;
    const isFinished = m.status === 'finished';

    let scoreOrTime = '';
    if (isFinished) {
        scoreOrTime = `<div class="text-center min-w-[80px]">
            <div class="text-2xl font-black text-white">${m.score_a} - ${m.score_b}</div>
            <span class="text-[10px] text-slate-500 uppercase">${t('sched.finished')}</span>
        </div>`;
    } else if (m.status === 'live') {
        scoreOrTime = `<div class="text-center min-w-[80px]">
            <div class="text-2xl font-black text-emerald-400">${m.score_a ?? 0} - ${m.score_b ?? 0}</div>
            <span class="text-[10px] text-emerald-400 uppercase font-bold animate-pulse">${t('sched.live')}</span>
        </div>`;
    } else {
        scoreOrTime = `<div class="text-center min-w-[80px]">
            <div class="text-lg font-bold text-slate-400">${m.time}</div>
            <span class="text-[10px] text-slate-600 uppercase">${m.group ? t('to.group') + ' ' + m.group : stageLabel(m.stage)}</span>
        </div>`;
    }

    let previewHtml = '';
    if (preview) {
        const isDrawPrediction = preview.winner === "draw";
        const confA = isDrawPrediction ? 50 : Math.round((preview.confidence && preview.winner === m.team_a) ? preview.confidence : (100 - (preview.confidence || 50)));
        const confB = 100 - confA;

        // Build prediction reasoning section
        let reasoningHtml = '';
        if (preview.reasons && preview.reasons.length > 0) {
            reasoningHtml = `
                <details class="mt-3 group">
                    <summary class="text-[10px] text-blue-400 cursor-pointer hover:text-blue-300 flex items-center gap-1 select-none">
                        <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="transition-transform group-open:rotate-90"><polyline points="9 18 15 12 9 6"/></svg>
                        ${t('sched.prediction_reasoning')}
                    </summary>
                    <div class="mt-2 space-y-1.5 pl-4 border-l border-[#2a2a30]">
                        ${preview.reasons.map(r => `
                            <div class="text-[10px]">
                                <span class="text-slate-500">${r.factor}:</span>
                                <span class="text-slate-400 ml-1">${r.detail}</span>
                            </div>
                        `).join('')}
                    </div>
                </details>`;
        }

        const predictLabel = isDrawPrediction ? '预测平局' : t('ml.tab.predict');
        previewHtml = `
            <div class="mt-4 pt-3 border-t border-[#2a2a30]">
                <div class="flex justify-between text-[11px] mb-1.5">
                    <span class="${isFinished ? 'text-slate-500' : 'text-blue-400'} font-medium">${m.team_a} ${confA}%</span>
                    <span class="text-[10px] ${isDrawPrediction ? 'text-amber-400' : 'text-slate-600'}">${predictLabel}</span>
                    <span class="${isFinished ? 'text-slate-500' : 'text-red-400'} font-medium">${confB}% ${m.team_b}</span>
                </div>
                <div class="h-1.5 bg-[#0e0e12] rounded-full overflow-hidden flex ${isFinished ? 'opacity-50' : ''}">
                    <div class="bg-blue-500 rounded-l-full" style="width:${confA}%"></div>
                    <div class="bg-red-500 rounded-r-full" style="width:${confB}%"></div>
                </div>
                <div class="flex flex-wrap gap-2 mt-3">
                    ${preview.shared_clubs != null ? `<span class="px-2 py-0.5 bg-[#0e0e12] border border-[#2a2a30] rounded text-[10px] text-slate-400">${t('sched.shared_clubs', preview.shared_clubs)}</span>` : ''}
                    ${preview.familiarity_index != null ? `<span class="px-2 py-0.5 bg-[#0e0e12] border border-[#2a2a30] rounded text-[10px] text-emerald-400">${t('sched.familiarity', preview.familiarity_index)}</span>` : ''}
                    ${preview.betrayal_index != null && preview.betrayal_index > 0 ? `<span class="px-2 py-0.5 bg-[#0e0e12] border border-[#2a2a30] rounded text-[10px] text-red-400">${t('sched.betrayal', preview.betrayal_index)}</span>` : ''}
                </div>
                ${reasoningHtml}
            </div>`;
    }

    let paulHtml = '';
    if (m.paul_pick) {
        const confidence = preview?.confidence || 50;
        const isDraw = m.paul_pick === "draw";
        const paulText = isDraw ? "选择平局" : `选择 ${m.paul_pick} 胜，信心度：${confidence}%`;
        
        if (isFinished) {
            const actualWinner = m.score_a > m.score_b ? m.team_a : (m.score_b > m.score_a ? m.team_b : "draw");
            const paulRight = m.paul_pick === actualWinner;
            paulHtml = `
                <div class="mt-3 flex items-center gap-2 p-2 ${paulRight ? 'bg-emerald-500/10 border-emerald-500/20' : 'bg-red-500/10 border-red-500/20'} border rounded-lg">
                    <span class="text-lg">&#128025;</span>
                    <span class="text-xs ${paulRight ? 'text-emerald-300' : 'text-red-300'}">${paulText} ${paulRight ? '&#10003;' : '&#10007;'}</span>
                </div>`;
        } else {
            paulHtml = `
                <div class="mt-3 flex items-center gap-2 p-2 bg-violet-500/10 border border-violet-500/20 rounded-lg">
                    <span class="text-lg paul-swim">&#128025;</span>
                    <span class="text-xs text-violet-300">${paulText}</span>
                </div>`;
        }
    }

    // AI analysis section (admin only)
    let analysisHtml = '';
    if (m.team_a && m.team_b) {
        const hasCached = m.analysis_report;
        const admin = isLoggedIn();

        if (hasCached) {
            // Show cached report to everyone
            analysisHtml = `
                <div class="mt-3">
                    <details class="group" open>
                        <summary class="text-xs text-blue-400 cursor-pointer hover:text-blue-300 flex items-center gap-1.5 select-none font-medium">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="transition-transform group-open:rotate-90"><polyline points="9 18 15 12 9 6"/></svg>
                            AI 分析报告
                            <span class="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">已缓存</span>
                        </summary>
                        <div class="mt-3 p-4 bg-[#0e0e12] border border-[#2a2a30] rounded-lg">
                            <div class="prose prose-sm prose-invert max-w-none text-xs text-slate-300 leading-relaxed whitespace-pre-wrap">${m.analysis_report}</div>
                        </div>
                    </details>
                </div>`;
        } else if (admin) {
            // Show generate button to admin only
            analysisHtml = `
                <div class="mt-3">
                    <details class="group">
                        <summary class="text-xs text-blue-400 cursor-pointer hover:text-blue-300 flex items-center gap-1.5 select-none font-medium">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="transition-transform group-open:rotate-90"><polyline points="9 18 15 12 9 6"/></svg>
                            生成 AI 分析
                        </summary>
                        <div id="analysis-${m.id}" class="mt-3 p-4 bg-[#0e0e12] border border-[#2a2a30] rounded-lg">
                            <div class="text-center py-4">
                                <button onclick="generateAnalysis('${m.team_a}', '${m.team_b}', '${m.id}')" class="px-4 py-2 text-xs font-medium text-white bg-gradient-to-r from-blue-500 to-indigo-600 rounded-lg hover:from-blue-600 hover:to-indigo-700 transition-all">
                                    基于 NeuG 图谱 + AI 生成分析报告
                                </button>
                                <p class="text-[10px] text-slate-600 mt-2">首次生成需要 10-20 秒，结果会缓存</p>
                            </div>
                        </div>
                    </details>
                </div>`;
        }
        // Non-admin users see nothing if no cached report
    }

    let resultBadge = '';
    if (isFinished && preview) {
        const predictedWinner = preview.winner;
        const actualWinner = m.score_a > m.score_b ? m.team_a : (m.score_b > m.score_a ? m.team_b : null);
        if (actualWinner) {
            const hit = predictedWinner === actualWinner;
            resultBadge = `<span class="px-2 py-0.5 rounded text-[10px] font-bold ${hit ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'}">${hit ? t('sched.predict_hit') : t('sched.predict_miss')}</span>`;
        }
    }

    return `
        <div class="card p-5 shadow-lg shadow-black/20 anim-fade-up">
            <div class="flex items-center gap-4">
                <div class="flex-1 text-right">
                    <span class="text-base font-bold text-white">${m.team_a || '?'}</span>
                    ${preview ? `<div class="text-[10px] text-slate-500 mt-0.5">FIFA #${preview.power_a_fifa || '?'} · 凝聚力 ${preview.coherence_a ?? '?'}%</div>` : ''}
                </div>
                ${scoreOrTime}
                <div class="flex-1 text-left">
                    <span class="text-base font-bold text-white">${m.team_b || '?'}</span>
                    ${preview ? `<div class="text-[10px] text-slate-500 mt-0.5">FIFA #${preview.power_b_fifa || '?'} · 凝聚力 ${preview.coherence_b ?? '?'}%</div>` : ''}
                </div>
            </div>
            ${resultBadge ? `<div class="text-center mt-2">${resultBadge}</div>` : ''}
            ${previewHtml}
            ${paulHtml}
            ${analysisHtml}
            <div class="mt-3 flex justify-end">
                <a href="https://github.com/alibaba/neug" target="_blank" class="text-[10px] text-slate-600 hover:text-slate-400 flex items-center gap-1">
                    <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z"/></svg>
                    Powered by NeuG
                </a>
            </div>
        </div>`;
}

function renderStandings(standingsData, todayData) {
    const el = document.getElementById('home-standings');
    if (!el) return;

    const standings = standingsData.standings;
    if (!standings || Object.keys(standings).length === 0) {
        el.innerHTML = '';
        return;
    }

    const todayGroups = new Set(
        [...todayData.matches, ...(todayData.yesterday || [])].filter(m => m.group).map(m => m.group)
    );
    const allGroups = Object.keys(standings).sort();
    const groupsWithGames = allGroups.filter(g => standings[g].some(tm => tm.played > 0));
    const groupsToShow = todayGroups.size > 0 ? [...todayGroups].sort() :
        (groupsWithGames.length > 0 ? groupsWithGames.slice(0, 4) : allGroups.slice(0, 4));

    el.innerHTML = `
        <div>
            <h2 class="text-lg font-bold text-white mb-3">${t('sched.standings')}</h2>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                ${groupsToShow.map(g => renderGroupTable(g, standings[g])).join('')}
            </div>
        </div>`;
}

function renderGroupTable(group, teams) {
    if (!teams) return '';
    return `
        <div class="card p-4">
            <div class="text-[10px] font-bold text-slate-500 mb-2 uppercase tracking-widest">${t('to.group')} ${group}</div>
            <table class="w-full text-xs">
                <thead>
                    <tr class="text-slate-600">
                        <th class="text-left py-1 font-medium"></th>
                        <th class="w-6 text-center font-medium">${t('sched.played')}</th>
                        <th class="w-6 text-center font-medium">${t('sched.w')}</th>
                        <th class="w-6 text-center font-medium">${t('sched.d')}</th>
                        <th class="w-6 text-center font-medium">${t('sched.l')}</th>
                        <th class="w-8 text-center font-medium">${t('sched.gd')}</th>
                        <th class="w-8 text-center font-medium">${t('sched.pts')}</th>
                    </tr>
                </thead>
                <tbody>
                    ${teams.map((tm, i) => `
                        <tr class="border-t border-[#2a2a30]/50">
                            <td class="py-1.5">
                                <span class="inline-block w-4 text-center text-[10px] ${i < 2 ? 'text-emerald-400' : 'text-slate-600'}">${i + 1}</span>
                                <span class="${i < 2 ? 'text-white font-medium' : 'text-slate-400'}">${tm.team}</span>
                            </td>
                            <td class="text-center text-slate-500">${tm.played}</td>
                            <td class="text-center text-slate-400">${tm.won}</td>
                            <td class="text-center text-slate-400">${tm.drawn}</td>
                            <td class="text-center text-slate-400">${tm.lost}</td>
                            <td class="text-center ${(tm.gf - tm.ga) > 0 ? 'text-emerald-400' : (tm.gf - tm.ga) < 0 ? 'text-red-400' : 'text-slate-500'}">${tm.gf - tm.ga > 0 ? '+' : ''}${tm.gf - tm.ga}</td>
                            <td class="text-center text-white font-bold">${tm.pts}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        </div>`;
}

function renderYesterday(data) {
    const el = document.getElementById('home-yesterday');
    if (!el) return;

    if (!data.yesterday || data.yesterday.length === 0) {
        el.innerHTML = '';
        return;
    }

    el.innerHTML = `
        <div>
            <h2 class="text-lg font-bold text-white mb-3 flex items-center gap-2">
                ${t('sched.yesterday')}
                <span class="text-xs text-slate-500 font-normal">${formatDate(shiftDate(data.date, -1))}</span>
            </h2>
            <div class="space-y-3">
                ${data.yesterday.map(m => renderMiniMatch(m)).join('')}
            </div>
        </div>`;
}

function renderTomorrow(data) {
    const el = document.getElementById('home-tomorrow');
    if (!el) return;

    if (!data.tomorrow || data.tomorrow.length === 0) {
        el.innerHTML = '';
        return;
    }

    el.innerHTML = `
        <div>
            <h2 class="text-lg font-bold text-white mb-3 flex items-center gap-2">
                ${t('sched.tomorrow')}
                <span class="text-xs text-slate-500 font-normal">${formatDate(shiftDate(data.date, 1))}</span>
            </h2>
            <div class="space-y-3">
                ${data.tomorrow.map(m => renderMiniMatch(m)).join('')}
            </div>
        </div>`;
}

function renderMiniMatch(m) {
    const isFinished = m.status === 'finished';
    const preview = m.preview;

    let resultInfo = '';
    if (isFinished && preview) {
        const predicted = preview.winner;
        const actual = m.score_a > m.score_b ? m.team_a : (m.score_b > m.score_a ? m.team_b : null);
        if (actual) {
            const hit = predicted === actual;
            resultInfo = `<span class="px-1.5 py-0.5 rounded text-[9px] font-bold ${hit ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'}">${hit ? '&#10003;' : '!'}</span>`;
        }
    }

    let paulMini = '';
    if (m.paul_pick && isFinished) {
        const actual = m.score_a > m.score_b ? m.team_a : (m.score_b > m.score_a ? m.team_b : null);
        if (actual) {
            const ok = m.paul_pick === actual;
            paulMini = `<span class="text-[10px] ${ok ? 'text-emerald-400' : 'text-red-400'}">&#128025;${ok ? '&#10003;' : '&#10007;'}</span>`;
        }
    }

    let previewMini = '';
    if (!isFinished && preview) {
        previewMini = `<span class="text-[10px] text-blue-400">${preview.winner} ${preview.confidence}%</span>`;
    }

    return `
        <div class="flex items-center gap-3 p-3 bg-[#141418] border border-[#2a2a30] rounded-lg text-sm">
            <span class="${isFinished && m.score_a > m.score_b ? 'text-white font-bold' : 'text-slate-400'}">${m.team_a || '?'}</span>
            ${isFinished
                ? `<span class="text-white font-bold text-xs">${m.score_a} - ${m.score_b}</span>`
                : `<span class="text-slate-600 text-xs">${m.time}</span>`
            }
            <span class="${isFinished && m.score_b > m.score_a ? 'text-white font-bold' : 'text-slate-400'}">${m.team_b || '?'}</span>
            <span class="ml-auto flex items-center gap-2">
                ${resultInfo}${paulMini}${previewMini}
                ${m.group ? `<span class="text-[10px] text-slate-600">${t('to.group')} ${m.group}</span>` : ''}
            </span>
        </div>`;
}

function renderTools() {
    const el = document.getElementById('home-tools');
    if (!el) return;

    el.innerHTML = `
        <div>
            <h2 class="text-lg font-bold text-white mb-3">${t('sched.explore_tools')}</h2>
            <div class="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
                <a href="#matchlab" class="glow-card p-4 cursor-pointer group block">
                    <div class="w-8 h-8 rounded-lg bg-blue-500/15 border border-blue-500/25 flex items-center justify-center mb-2 group-hover:bg-blue-500/25 transition-colors">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="text-blue-400"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>
                    </div>
                    <h3 class="font-semibold text-white text-sm mb-0.5 group-hover:text-blue-400 transition-colors">${t('home.card.matchlab')}</h3>
                    <p class="text-[11px] text-slate-500 leading-relaxed">${t('home.card.matchlab_desc')}</p>
                </a>
                <a href="#team-scanner" class="glow-card p-4 cursor-pointer group block">
                    <div class="w-8 h-8 rounded-lg bg-emerald-500/15 border border-emerald-500/25 flex items-center justify-center mb-2 group-hover:bg-emerald-500/25 transition-colors">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="text-emerald-400"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.35-4.35"/></svg>
                    </div>
                    <h3 class="font-semibold text-white text-sm mb-0.5 group-hover:text-emerald-400 transition-colors">${t('home.card.scanner')}</h3>
                    <p class="text-[11px] text-slate-500 leading-relaxed">${t('home.card.scanner_desc')}</p>
                </a>
                <a href="#tournament" class="glow-card p-4 cursor-pointer group block">
                    <div class="w-8 h-8 rounded-lg bg-amber-500/15 border border-amber-500/25 flex items-center justify-center mb-2 group-hover:bg-amber-500/25 transition-colors">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="text-amber-400"><circle cx="12" cy="8" r="6"/><path d="M15.477 12.89L17 22l-5-3-5 3 1.523-9.11"/></svg>
                    </div>
                    <h3 class="font-semibold text-white text-sm mb-0.5 group-hover:text-amber-400 transition-colors">${t('home.card.tournament')}</h3>
                    <p class="text-[11px] text-slate-500 leading-relaxed">${t('home.card.tournament_desc')}</p>
                </a>
                <a href="#chat" class="glow-card p-4 cursor-pointer group block relative">
                    <span class="absolute top-2 right-2 text-[9px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-400 font-semibold">NEW</span>
                    <div class="w-8 h-8 rounded-lg bg-violet-500/15 border border-violet-500/25 flex items-center justify-center mb-2 group-hover:bg-violet-500/25 transition-colors">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="text-violet-400"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/></svg>
                    </div>
                    <h3 class="font-semibold text-white text-sm mb-0.5 group-hover:text-violet-400 transition-colors">${t('home.card.chat')}</h3>
                    <p class="text-[11px] text-slate-500 leading-relaxed">${t('home.card.chat_desc')}</p>
                </a>
            </div>
        </div>`;
}

function stageLabel(stage) {
    const map = {
        group: 'sched.group_stage',
        r32: 'sched.r32',
        r16: 'sched.r16',
        quarter: 'sched.quarter',
        semi: 'sched.semi',
        final: 'sched.final',
        third: 'sched.third',
    };
    return t(map[stage] || 'sched.group_stage');
}

function formatDate(dateStr) {
    const [year, month, day] = dateStr.split('-').map(Number);
    const d = new Date(year, month - 1, day);
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', weekday: 'short' });
}

function shiftDate(dateStr, days) {
    const [year, month, day] = dateStr.split('-').map(Number);
    const d = new Date(year, month - 1, day);
    d.setDate(d.getDate() + days);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${dd}`;
}

async function refreshResults() {
    const btn = document.getElementById('refresh-btn');
    const textEl = document.getElementById('refresh-text');
    if (!btn || !textEl) return;

    btn.disabled = true;
    textEl.textContent = t('sched.refreshing');

    try {
        await loadContent();
    } catch (e) {
        console.error('Refresh failed:', e);
    } finally {
        btn.disabled = false;
        textEl.textContent = t('sched.refresh');
    }
}

window.generateAnalysis = async function(teamA, teamB, matchId) {
    if (!isLoggedIn()) {
        window.location.hash = '#login';
        return;
    }

    const container = document.getElementById(`analysis-${matchId}`);
    if (!container) return;

    container.innerHTML = `
        <div class="text-center py-6">
            <div class="animate-spin w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full mx-auto mb-3"></div>
            <p class="text-xs text-slate-400">NeuG 图分析 + AI 生成中...</p>
            <p class="text-[10px] text-slate-600 mt-1">收集图谱数据 → 调用大模型 → 生成报告</p>
        </div>`;

    try {
        const res = await fetch(`/api/analysis?a=${encodeURIComponent(teamA)}&b=${encodeURIComponent(teamB)}`, {
            headers: { 'Authorization': `Bearer ${localStorage.getItem('admin_token')}` }
        });
        const data = await res.json();

        if (res.status === 401) {
            localStorage.removeItem('admin_token');
            window.location.hash = '#login';
            return;
        }

        if (data.report && data.report.length > 100) {
            container.innerHTML = `
                <div class="flex items-center gap-2 mb-3">
                    <span class="text-[9px] px-1.5 py-0.5 rounded ${data.cached ? 'bg-emerald-500/20 text-emerald-400' : 'bg-blue-500/20 text-blue-400'}">${data.cached ? '已缓存' : '新生成'}</span>
                </div>
                <div class="prose prose-sm prose-invert max-w-none text-xs text-slate-300 leading-relaxed whitespace-pre-wrap">${data.report}</div>`;
            setTimeout(() => refreshResults(), 500);
        } else {
            container.innerHTML = `<p class="text-xs text-red-400">生成失败: ${data.report || '请检查 API Key 配置'}</p>`;
        }
    } catch (e) {
        container.innerHTML = `<p class="text-xs text-red-400">请求失败: ${e.message}</p>`;
    }
};
