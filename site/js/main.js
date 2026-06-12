import { initHome } from './pages/home.js';
import { initMatchLab } from './pages/matchlab.js';
import { initTeamScanner } from './pages/team-scanner.js';
import { initTournament } from './pages/tournament.js';
import { initChat } from './pages/chat.js';
import { initSettings } from './pages/settings.js';
import { initLogin, isLoggedIn, clearAuthToken, validateToken } from './pages/login.js';
import { t, getLang, setLang, onLangChange } from './i18n.js';

const pages = {
    home: initHome,
    matchlab: initMatchLab,
    'team-scanner': initTeamScanner,
    tournament: initTournament,
    chat: initChat,
    settings: initSettings,
    login: initLogin,
};

// Pages that require admin authentication
const authRequired = ['chat', 'settings'];

let currentDestroy = null;

function route() {
    const hash = window.location.hash.slice(1) || 'home';
    const [page, tab] = hash.split('/');
    const main = document.getElementById('main-content');

    // Check authentication for protected pages
    if (authRequired.includes(page) && !isLoggedIn()) {
        window.location.hash = '#login';
        return;
    }

    if (currentDestroy) { currentDestroy(); currentDestroy = null; }

    const initFn = pages[page];
    if (initFn) {
        main.innerHTML = '';
        main.className = page === 'chat'
            ? 'flex-1 overflow-hidden flex flex-col'
            : 'flex-1 overflow-y-auto';
        const destroy = initFn(main, tab);
        if (typeof destroy === 'function') currentDestroy = destroy;
    } else {
        main.innerHTML = `<p class="text-white/40 p-8">${t('to.not_found')}</p>`;
    }

    document.querySelectorAll('[data-nav]').forEach(el => {
        el.classList.toggle('nav-active', el.dataset.nav === page);
    });

    // Update sidebar visibility based on auth status
    updateSidebarAuth();
}

function updateSidebar() {
    document.querySelectorAll('[data-i18n]').forEach(el => {
        el.textContent = t(el.dataset.i18n);
    });
    const lang = getLang();
    const label = document.getElementById('lang-label');
    const labelAlt = document.getElementById('lang-label-alt');
    if (label && labelAlt) {
        label.textContent = lang === 'en' ? 'EN' : '中文';
        labelAlt.textContent = lang === 'en' ? '中文' : 'EN';
    }
}

function updateSidebarAuth() {
    const loggedIn = isLoggedIn();

    // Show/hide admin-only nav items
    const chatNav = document.querySelector('[data-nav="chat"]');
    const settingsNav = document.querySelector('[data-nav="settings"]');
    const adminSection = document.getElementById('admin-section');

    if (chatNav) chatNav.style.display = loggedIn ? '' : 'none';
    if (settingsNav) settingsNav.style.display = loggedIn ? '' : 'none';

    // Show/hide login/logout in admin section
    if (adminSection) {
        if (loggedIn) {
            adminSection.innerHTML = `
                <button id="logout-btn" class="w-full flex items-center gap-2.5 px-3 py-2 rounded-md cursor-pointer text-slate-400 hover:text-white hover:bg-[#1e1e24] transition-colors text-[13px]">
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="shrink-0"><path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
                    退出登录
                </button>`;
            document.getElementById('logout-btn').onclick = handleLogout;
        } else {
            adminSection.innerHTML = `
                <a href="#login" data-nav="login" class="nav-item flex items-center gap-2.5 px-3 py-2 rounded-md cursor-pointer text-slate-400 hover:text-white hover:bg-[#1e1e24] transition-colors text-[13px]">
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="shrink-0"><path d="M15 3h4a2 2 0 012 2v14a2 2 0 01-2 2h-4"/><polyline points="10 17 15 12 10 7"/><line x1="15" y1="12" x2="3" y2="12"/></svg>
                    管理员登录
                </a>`;
        }
    }
}

async function handleLogout() {
    const token = localStorage.getItem('admin_token');
    if (token) {
        try {
            await fetch('/api/auth/logout', {
                method: 'POST',
                headers: { 'Authorization': `Bearer ${token}` }
            });
        } catch (e) {}
    }
    clearAuthToken();
    window.location.hash = '#home';
    route();
}

function initLangToggle() {
    const btn = document.getElementById('lang-toggle');
    if (btn) {
        btn.onclick = () => setLang(getLang() === 'en' ? 'zh' : 'en');
    }
}

onLangChange(() => {
    updateSidebar();
    route();
});

window.addEventListener('hashchange', route);
updateSidebar();
initLangToggle();

// Validate token on page load before routing
(async () => {
    await validateToken();
    route();
})();
