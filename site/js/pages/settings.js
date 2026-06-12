import { t } from '../i18n.js';

function authHeaders() {
    const token = localStorage.getItem('admin_token');
    return token ? { 'Authorization': `Bearer ${token}` } : {};
}

export function initSettings(el) {
    el.innerHTML = `
        <div class="max-w-2xl mx-auto p-6">
            <h1 class="text-2xl font-bold text-white mb-6">设置</h1>
            
            <div class="card p-6 mb-6">
                <h2 class="text-lg font-semibold text-white mb-4">AI 模型配置</h2>
                
                <div class="space-y-4">
                    <div>
                        <label class="block text-sm text-slate-400 mb-2">API Key</label>
                        <input type="password" id="api-key" placeholder="sk-..." 
                            class="w-full px-4 py-2 bg-[#0a0a0e] border border-[#2a2a30] rounded-lg text-white placeholder-slate-600 focus:outline-none focus:border-blue-500">
                        <p class="text-xs text-slate-600 mt-1">DashScope API Key，用于 AI 分析和聊天</p>
                    </div>
                    
                    <div>
                        <label class="block text-sm text-slate-400 mb-2">Base URL</label>
                        <input type="text" id="base-url" placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1"
                            class="w-full px-4 py-2 bg-[#0a0a0e] border border-[#2a2a30] rounded-lg text-white placeholder-slate-600 focus:outline-none focus:border-blue-500">
                        <p class="text-xs text-slate-600 mt-1">API 基础地址，默认使用阿里云百炼</p>
                    </div>
                    
                    <div>
                        <label class="block text-sm text-slate-400 mb-2">模型</label>
                        <input type="text" id="model" placeholder="qwen-plus"
                            class="w-full px-4 py-2 bg-[#0a0a0e] border border-[#2a2a30] rounded-lg text-white placeholder-slate-600 focus:outline-none focus:border-blue-500">
                        <p class="text-xs text-slate-600 mt-1">默认使用 qwen-plus</p>
                    </div>
                    
                    <div class="flex gap-3 pt-2">
                        <button id="save-btn" class="px-6 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors">
                            保存配置
                        </button>
                        <button id="test-btn" class="px-6 py-2 bg-[#1a1a20] hover:bg-[#2a2a30] text-white border border-[#2a2a30] rounded-lg transition-colors">
                            测试连接
                        </button>
                    </div>
                    
                    <div id="status-msg" class="hidden mt-4 p-3 rounded-lg text-sm"></div>
                </div>
            </div>
            
            <div class="card p-6">
                <h2 class="text-lg font-semibold text-white mb-4">配置状态</h2>
                <div id="config-status" class="text-sm text-slate-400">
                    加载中...
                </div>
            </div>
        </div>
    `;
    
    // Load current config
    loadConfig();
    
    // Event listeners
    document.getElementById('save-btn').onclick = saveConfig;
    document.getElementById('test-btn').onclick = testConnection;
}

async function loadConfig() {
    try {
        const res = await fetch('/api/config', { headers: authHeaders() });
        const data = await res.json();
        
        // Update status display
        const statusEl = document.getElementById('config-status');
        statusEl.innerHTML = `
            <div class="space-y-2">
                <div class="flex items-center gap-2">
                    <span class="text-slate-500">API Key:</span>
                    <span class="${data.configured ? 'text-emerald-400' : 'text-red-400'}">
                        ${data.configured ? '✓ 已配置' : '✗ 未配置'}
                    </span>
                </div>
                <div class="flex items-center gap-2">
                    <span class="text-slate-500">Base URL:</span>
                    <span class="text-white">${data.base_url || '(默认)'}</span>
                </div>
                <div class="flex items-center gap-2">
                    <span class="text-slate-500">模型:</span>
                    <span class="text-white">${data.model || '(默认)'}</span>
                </div>
            </div>
        `;
        
        // Fill in current values
        if (data.base_url) {
            document.getElementById('base-url').value = data.base_url;
        }
        if (data.model) {
            document.getElementById('model').value = data.model;
        }
    } catch (e) {
        console.error('Failed to load config:', e);
    }
}

async function saveConfig() {
    const apiKey = document.getElementById('api-key').value.trim();
    const baseUrl = document.getElementById('base-url').value.trim();
    const model = document.getElementById('model').value.trim();
    
    const statusEl = document.getElementById('status-msg');
    statusEl.className = 'mt-4 p-3 rounded-lg text-sm bg-blue-500/20 text-blue-400';
    statusEl.textContent = '保存中...';
    statusEl.classList.remove('hidden');
    
    try {
        const res = await fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', ...authHeaders() },
            body: JSON.stringify({
                api_key: apiKey || undefined,
                base_url: baseUrl || undefined,
                model: model || undefined
            })
        });
        
        const data = await res.json();
        
        if (data.success) {
            statusEl.className = 'mt-4 p-3 rounded-lg text-sm bg-emerald-500/20 text-emerald-400';
            statusEl.textContent = '✓ 配置已保存';
            loadConfig();
        } else {
            throw new Error(data.error || '保存失败');
        }
    } catch (e) {
        statusEl.className = 'mt-4 p-3 rounded-lg text-sm bg-red-500/20 text-red-400';
        statusEl.textContent = `✗ ${e.message}`;
    }
}

async function testConnection() {
    const statusEl = document.getElementById('status-msg');
    statusEl.className = 'mt-4 p-3 rounded-lg text-sm bg-blue-500/20 text-blue-400';
    statusEl.textContent = '测试连接中...';
    statusEl.classList.remove('hidden');
    
    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', ...authHeaders() },
            body: JSON.stringify({
                messages: [{ role: 'user', content: '你好，请简短回复' }]
            })
        });
        
        const data = await res.json();
        
        if (data.reply) {
            statusEl.className = 'mt-4 p-3 rounded-lg text-sm bg-emerald-500/20 text-emerald-400';
            statusEl.textContent = `✓ 连接成功: ${data.reply.substring(0, 50)}...`;
        } else if (data.error === 'no_api_key') {
            statusEl.className = 'mt-4 p-3 rounded-lg text-sm bg-red-500/20 text-red-400';
            statusEl.textContent = '✗ 请先配置 API Key';
        } else {
            throw new Error(data.message || '连接失败');
        }
    } catch (e) {
        statusEl.className = 'mt-4 p-3 rounded-lg text-sm bg-red-500/20 text-red-400';
        statusEl.textContent = `✗ ${e.message}`;
    }
}
