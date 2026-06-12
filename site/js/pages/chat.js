import { state, setState } from '../state.js';
import { t } from '../i18n.js';

let chatMessages = [];
let apiKeyOverride = null;
let isConfigured = false;

export function initChat(container) {
    container.innerHTML = '';
    container.className = 'flex-1 overflow-hidden flex flex-col';

    container.innerHTML = `
        <div class="flex flex-col h-full max-w-3xl mx-auto w-full">
            <!-- Header -->
            <div class="shrink-0 px-6 py-4 border-b border-[#2a2a30]">
                <div class="flex items-center justify-between">
                    <div>
                        <h2 class="text-base font-bold text-white">${t('chat.title')}</h2>
                        <p class="text-xs text-slate-500 mt-0.5">${t('chat.subtitle')}</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <span id="chat-status" class="text-xs text-slate-500"></span>
                        <button id="chat-settings-btn" class="px-3 py-1.5 text-xs text-slate-300 hover:text-white bg-[#141418] border border-[#2a2a30] hover:border-[#3a3a42] rounded-lg transition-all">${t('chat.settings')}</button>
                        <button id="chat-clear-btn" class="px-3 py-1.5 text-xs text-slate-300 hover:text-white bg-[#141418] border border-[#2a2a30] hover:border-[#3a3a42] rounded-lg transition-all">${t('chat.clear')}</button>
                    </div>
                </div>
            </div>

            <!-- Settings Panel -->
            <div id="chat-settings-panel" class="hidden shrink-0 px-6 py-4 bg-[#141418] border-b border-[#2a2a30]">
                <div class="flex items-end gap-3">
                    <div class="flex-1 max-w-md">
                        <label class="text-[11px] text-slate-500 uppercase tracking-widest font-medium block mb-1.5">${t('chat.api_key_label')}</label>
                        <input id="chat-api-key" type="password" placeholder="sk-..."
                            class="w-full bg-[#0e0e12] border border-[#2a2a30] rounded-lg px-3 py-2 text-sm text-white placeholder-slate-600 focus:border-blue-500 focus:outline-none">
                    </div>
                    <button id="chat-save-key" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 rounded-lg text-sm text-white font-medium transition-all">${t('chat.save')}</button>
                </div>
                <p class="text-[11px] text-slate-500 mt-2">${t('chat.api_key_hint')}</p>
            </div>

            <!-- Messages -->
            <div id="chat-messages" class="flex-1 overflow-y-auto px-6 py-6 space-y-4">
                ${renderWelcome()}
            </div>

            <!-- Input -->
            <div class="shrink-0 px-6 py-4 border-t border-[#2a2a30]">
                <div class="flex gap-3 items-end">
                    <div class="flex-1">
                        <textarea id="chat-input" rows="1" placeholder="${t('chat.placeholder')}"
                            class="w-full bg-[#141418] border border-[#2a2a30] rounded-xl px-4 py-3 text-sm text-white placeholder-slate-600 focus:border-blue-500 focus:outline-none resize-none max-h-32 leading-relaxed"></textarea>
                    </div>
                    <button id="chat-send" class="px-5 py-3 bg-blue-600 hover:bg-blue-500 disabled:bg-[#141418] disabled:text-slate-500 disabled:border disabled:border-[#2a2a30] rounded-xl font-semibold text-sm text-white transition-all">
                        ${t('chat.send')}
                    </button>
                </div>
            </div>
        </div>`;

    bindEvents(container);
    checkConfig();
}

function renderWelcome() {
    return `
        <div id="chat-welcome" class="flex flex-col items-center justify-center h-full text-center py-16">
            <div class="w-14 h-14 rounded-2xl bg-gradient-to-br from-blue-500/20 to-violet-500/20 border border-[#2a2a30] flex items-center justify-center mb-4">
                <span class="text-2xl">&#9917;</span>
            </div>
            <h3 class="text-lg font-bold text-white mb-2">${t('chat.welcome_title')}</h3>
            <p class="text-sm text-slate-300 max-w-md mb-6">${t('chat.welcome_desc')}</p>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 max-w-lg w-full">
                <button class="chat-suggestion px-4 py-3 text-left text-sm text-slate-300 hover:text-white bg-[#141418] hover:bg-[#1a1a20] border border-[#2a2a30] hover:border-[#3a3a42] rounded-xl transition-all">${t('chat.sug1')}</button>
                <button class="chat-suggestion px-4 py-3 text-left text-sm text-slate-300 hover:text-white bg-[#141418] hover:bg-[#1a1a20] border border-[#2a2a30] hover:border-[#3a3a42] rounded-xl transition-all">${t('chat.sug2')}</button>
                <button class="chat-suggestion px-4 py-3 text-left text-sm text-slate-300 hover:text-white bg-[#141418] hover:bg-[#1a1a20] border border-[#2a2a30] hover:border-[#3a3a42] rounded-xl transition-all">${t('chat.sug3')}</button>
                <button class="chat-suggestion px-4 py-3 text-left text-sm text-slate-300 hover:text-white bg-[#141418] hover:bg-[#1a1a20] border border-[#2a2a30] hover:border-[#3a3a42] rounded-xl transition-all">${t('chat.sug4')}</button>
            </div>
        </div>`;
}

function bindEvents(container) {
    const input = container.querySelector('#chat-input');
    const sendBtn = container.querySelector('#chat-send');
    const clearBtn = container.querySelector('#chat-clear-btn');
    const settingsBtn = container.querySelector('#chat-settings-btn');
    const settingsPanel = container.querySelector('#chat-settings-panel');
    const saveKeyBtn = container.querySelector('#chat-save-key');

    sendBtn.onclick = () => sendMessage(container);
    clearBtn.onclick = () => clearChat(container);

    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(container); }
    });
    input.addEventListener('input', () => {
        input.style.height = 'auto';
        input.style.height = Math.min(input.scrollHeight, 128) + 'px';
    });

    settingsBtn.onclick = () => settingsPanel.classList.toggle('hidden');
    saveKeyBtn.onclick = () => {
        const key = container.querySelector('#chat-api-key').value.trim();
        if (key) {
            apiKeyOverride = key;
            isConfigured = true;
            settingsPanel.classList.add('hidden');
            updateStatus(container, t('chat.key_saved'));
            setTimeout(() => updateStatus(container, ''), 2000);
        }
    };

    container.querySelectorAll('.chat-suggestion').forEach(btn => {
        btn.onclick = () => { input.value = btn.textContent; sendMessage(container); };
    });
}

async function checkConfig() {
    try {
        const res = await fetch('/api/chat/config');
        const data = await res.json();
        isConfigured = data.configured || !!apiKeyOverride;
        if (!isConfigured) {
            const panel = document.getElementById('chat-settings-panel');
            if (panel) panel.classList.remove('hidden');
        }
    } catch (e) { /* ignore */ }
}

function updateStatus(container, text) {
    const el = container.querySelector('#chat-status');
    if (el) el.textContent = text;
}

async function sendMessage(container) {
    const input = container.querySelector('#chat-input');
    const text = input.value.trim();
    if (!text) return;

    input.value = '';
    input.style.height = 'auto';

    const welcome = container.querySelector('#chat-welcome');
    if (welcome) welcome.remove();

    appendMessage(container, 'user', text);
    chatMessages.push({ role: 'user', content: text });

    const thinkingEl = appendThinking(container);
    const sendBtn = container.querySelector('#chat-send');
    sendBtn.disabled = true;

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ messages: chatMessages, api_key: apiKeyOverride }),
        });
        const data = await res.json();
        thinkingEl.remove();

        if (data.error === 'no_api_key') {
            appendMessage(container, 'system', data.message);
            container.querySelector('#chat-settings-panel').classList.remove('hidden');
            chatMessages.pop();
            return;
        }

        if (data.tool_calls && data.tool_calls.length > 0) appendToolCalls(container, data.tool_calls);
        if (data.reply) {
            appendMessage(container, 'assistant', data.reply);
            chatMessages.push({ role: 'assistant', content: data.reply });
        } else if (data.detail) {
            appendMessage(container, 'system', `${t('ui.error')}: ${data.detail}`);
            chatMessages.pop();
        }
    } catch (e) {
        thinkingEl.remove();
        appendMessage(container, 'system', `Network error: ${e.message}`);
        chatMessages.pop();
    } finally {
        sendBtn.disabled = false;
        input.focus();
    }
}

function appendMessage(container, role, content) {
    const messagesEl = container.querySelector('#chat-messages');
    const wrapper = document.createElement('div');
    wrapper.className = `flex ${role === 'user' ? 'justify-end' : 'justify-start'}`;

    const bubble = document.createElement('div');
    if (role === 'user') {
        bubble.className = 'max-w-[75%] px-4 py-3 bg-blue-600 rounded-2xl rounded-br-sm text-sm text-white leading-relaxed';
        bubble.textContent = content;
    } else if (role === 'assistant') {
        bubble.className = 'max-w-[85%] px-4 py-3 bg-[#141418] border border-[#2a2a30] rounded-2xl rounded-bl-sm text-sm text-white leading-relaxed';
        bubble.innerHTML = formatMarkdown(content);
    } else {
        bubble.className = 'max-w-[85%] px-4 py-3 bg-amber-500/10 border border-amber-500/25 rounded-2xl text-sm text-amber-300 leading-relaxed';
        bubble.textContent = content;
    }

    wrapper.appendChild(bubble);
    messagesEl.appendChild(wrapper);
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

function appendThinking(container) {
    const messagesEl = container.querySelector('#chat-messages');
    const wrapper = document.createElement('div');
    wrapper.className = 'flex justify-start';
    wrapper.id = 'chat-thinking';
    wrapper.innerHTML = `
        <div class="px-4 py-3 bg-[#141418] border border-[#2a2a30] rounded-2xl rounded-bl-sm">
            <div class="flex items-center gap-2 text-sm text-slate-500">
                <div class="flex gap-1">
                    <span class="w-1.5 h-1.5 bg-blue-400 rounded-full animate-bounce" style="animation-delay:0ms"></span>
                    <span class="w-1.5 h-1.5 bg-blue-400 rounded-full animate-bounce" style="animation-delay:150ms"></span>
                    <span class="w-1.5 h-1.5 bg-blue-400 rounded-full animate-bounce" style="animation-delay:300ms"></span>
                </div>
                <span>${t('chat.thinking')}</span>
            </div>
        </div>`;
    messagesEl.appendChild(wrapper);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return wrapper;
}

function appendToolCalls(container, toolCalls) {
    const messagesEl = container.querySelector('#chat-messages');
    const wrapper = document.createElement('div');
    wrapper.className = 'flex justify-start';
    const inner = document.createElement('div');
    inner.className = 'max-w-[85%] space-y-1.5';

    toolCalls.forEach(tc => {
        const chip = document.createElement('div');
        chip.className = 'flex items-center gap-2 px-3 py-2 bg-emerald-500/10 border border-emerald-500/25 rounded-lg text-xs';
        const argsStr = JSON.stringify(tc.arguments);
        chip.innerHTML = `
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="text-emerald-400 shrink-0"><path d="M14.7 6.3a1 1 0 000 1.4l1.6 1.6a1 1 0 001.4 0l3.77-3.77a6 6 0 01-7.94 7.94l-6.91 6.91a2.12 2.12 0 01-3-3l6.91-6.91a6 6 0 017.94-7.94l-3.76 3.76z"/></svg>
            <span class="text-emerald-400 font-medium">${tc.name}</span>
            <span class="text-slate-500 truncate max-w-[200px]">${argsStr.length > 50 ? argsStr.slice(0, 50) + '...' : argsStr}</span>`;
        inner.appendChild(chip);
    });

    wrapper.appendChild(inner);
    messagesEl.appendChild(wrapper);
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

function clearChat(container) {
    chatMessages = [];
    const messagesEl = container.querySelector('#chat-messages');
    messagesEl.innerHTML = renderWelcome();
    container.querySelectorAll('.chat-suggestion').forEach(btn => {
        btn.onclick = () => {
            const input = container.querySelector('#chat-input');
            input.value = btn.textContent;
            sendMessage(container);
        };
    });
}

function formatMarkdown(text) {
    if (!text) return '';
    return text
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/\*\*(.+?)\*\*/g, '<strong class="text-white font-semibold">$1</strong>')
        .replace(/\*(.+?)\*/g, '<em>$1</em>')
        .replace(/`(.+?)`/g, '<code class="px-1.5 py-0.5 bg-[#1a1a20] border border-[#2a2a30] rounded text-xs font-mono text-emerald-400">$1</code>')
        .replace(/\n\n/g, '</p><p class="mt-2.5">')
        .replace(/\n/g, '<br>')
        .replace(/^/, '<p>').replace(/$/, '</p>');
}
