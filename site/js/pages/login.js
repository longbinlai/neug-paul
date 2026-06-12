import { t } from '../i18n.js';
import { api } from '../api.js';

let authToken = localStorage.getItem('admin_token');

export function initLogin(el) {
    // Save the page the user was trying to access before being redirected to login
    const currentHash = window.location.hash.slice(1) || '';
    if (currentHash && currentHash !== 'login') {
        sessionStorage.setItem('login_return_to', currentHash);
    }

    el.innerHTML = `
        <div class="min-h-screen flex items-center justify-center p-4">
            <div class="card p-8 max-w-md w-full">
                <div class="text-center mb-8">
                    <div class="w-16 h-16 bg-gradient-to-br from-blue-500 to-indigo-600 rounded-full flex items-center justify-center mx-auto mb-4">
                        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2">
                            <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                            <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                        </svg>
                    </div>
                    <h1 class="text-2xl font-bold text-white">管理员登录</h1>
                    <p class="text-slate-400 text-sm mt-2">请输入管理员账号和密码</p>
                </div>

                <form id="login-form" class="space-y-4">
                    <div>
                        <label class="block text-sm text-slate-400 mb-2">用户名</label>
                        <input type="text" id="username" required
                            class="w-full px-4 py-3 bg-[#0a0a0e] border border-[#2a2a30] rounded-lg text-white placeholder-slate-600 focus:outline-none focus:border-blue-500"
                            placeholder="admin">
                    </div>

                    <div>
                        <label class="block text-sm text-slate-400 mb-2">密码</label>
                        <input type="password" id="password" required
                            class="w-full px-4 py-3 bg-[#0a0a0e] border border-[#2a2a30] rounded-lg text-white placeholder-slate-600 focus:outline-none focus:border-blue-500"
                            placeholder="••••••••">
                    </div>

                    <div id="error-msg" class="hidden p-3 rounded-lg text-sm bg-red-500/20 text-red-400"></div>

                    <button type="submit" id="login-btn"
                        class="w-full py-3 bg-gradient-to-r from-blue-500 to-indigo-600 hover:from-blue-600 hover:to-indigo-700 text-white font-medium rounded-lg transition-all">
                        登录
                    </button>
                </form>

                <div class="mt-6 text-center">
                    <a href="#home" class="text-sm text-slate-500 hover:text-slate-400">返回首页</a>
                </div>
            </div>
        </div>
    `;

    document.getElementById('login-form').onsubmit = handleLogin;
}

async function handleLogin(e) {
    e.preventDefault();

    const username = document.getElementById('username').value.trim();
    const password = document.getElementById('password').value;
    const errorEl = document.getElementById('error-msg');
    const btn = document.getElementById('login-btn');

    errorEl.classList.add('hidden');
    btn.disabled = true;
    btn.textContent = '登录中...';

    try {
        const res = await fetch('/api/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });

        const data = await res.json();

        if (data.success) {
            authToken = data.token;
            localStorage.setItem('admin_token', authToken);

            // Redirect to the page the user originally wanted, or home
            const returnTo = sessionStorage.getItem('login_return_to') || 'home';
            sessionStorage.removeItem('login_return_to');
            window.location.hash = '#' + returnTo;
            window.location.reload();
        } else {
            errorEl.textContent = data.error || '登录失败';
            errorEl.classList.remove('hidden');
        }
    } catch (err) {
        errorEl.textContent = '网络错误，请重试';
        errorEl.classList.remove('hidden');
    } finally {
        btn.disabled = false;
        btn.textContent = '登录';
    }
}

/**
 * Validate the stored token against the server.
 * Call this on page load to verify token validity.
 * Clears the token if the server says it's invalid.
 */
export async function validateToken() {
    if (!authToken) {
        return false;
    }

    try {
        const res = await fetch('/api/auth/status', {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        const data = await res.json();
        if (!data.authenticated) {
            clearAuthToken();
            return false;
        }
        return true;
    } catch {
        // Network error — keep the token, let API calls handle 401
        return !!authToken;
    }
}

export function isLoggedIn() {
    return !!authToken;
}

export function getAuthToken() {
    return authToken;
}

export function clearAuthToken() {
    authToken = null;
    localStorage.removeItem('admin_token');
}
