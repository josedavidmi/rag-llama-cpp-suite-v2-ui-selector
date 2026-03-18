const messagesEl = document.getElementById('messages');
const form = document.getElementById('chat-form');
const input = document.getElementById('message-input');
const modeSelect = document.getElementById('mode-select');
const modeDescription = document.getElementById('mode-description');
const clearButton = document.getElementById('clear-chat');
const ws = new WebSocket(`ws://${window.location.host}/init`);
const historyByMode = {
  chat: [],
  rag: [],
  agentia: [],
};
let currentAssistant = null;
let config = null;

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

function addMessage(role, html, mode = getCurrentMode()) {
  const div = document.createElement('div');
  div.className = `message ${role}`;
  div.dataset.mode = mode;
  if (role === 'assistant') {
    const badge = document.createElement('div');
    badge.className = 'mode-badge';
    badge.textContent = mode.toUpperCase();
    div.appendChild(badge);
  }
  const content = document.createElement('div');
  content.className = 'message-content';
  content.innerHTML = html;
  div.appendChild(content);
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return div;
}

function renderHistory() {
  messagesEl.innerHTML = '';
  const mode = getCurrentMode();
  const history = historyByMode[mode] || [];
  history.forEach((msg) => {
    addMessage(msg.role === 'assistant' ? 'assistant' : 'user', escapeHtml(msg.content).replace(/
/g, '<br>'), mode);
  });
}

function getCurrentMode() {
  return modeSelect.value || 'rag';
}

function updateModeDescription() {
  if (!config) return;
  const selected = getCurrentMode();
  const item = config.available_modes.find((m) => m.id === selected);
  modeDescription.textContent = item ? item.description : '';
}

async function loadConfig() {
  const response = await fetch('/config');
  config = await response.json();
  modeSelect.innerHTML = '';
  config.available_modes.forEach((mode) => {
    const option = document.createElement('option');
    option.value = mode.id;
    option.textContent = mode.label;
    modeSelect.appendChild(option);
  });
  const savedMode = localStorage.getItem('app_mode');
  modeSelect.value = savedMode || config.default_mode || 'rag';
  updateModeDescription();
  renderHistory();
}

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  const mode = data.mode || getCurrentMode();
  if (data.action === 'init_system_response') {
    currentAssistant = addMessage('assistant', '', mode);
  } else if (data.action === 'append_system_response' && currentAssistant) {
    const contentEl = currentAssistant.querySelector('.message-content');
    contentEl.innerHTML += data.content.replace(/
/g, '<br>');
    messagesEl.scrollTop = messagesEl.scrollHeight;
  } else if (data.action === 'finish_system_response' && currentAssistant) {
    const contentText = currentAssistant.querySelector('.message-content').innerText;
    historyByMode[mode].push({ role: 'assistant', content: contentText });
    currentAssistant = null;
  }
};

modeSelect.addEventListener('change', () => {
  localStorage.setItem('app_mode', getCurrentMode());
  updateModeDescription();
  renderHistory();
});

clearButton.addEventListener('click', () => {
  historyByMode[getCurrentMode()] = [];
  renderHistory();
});

form.addEventListener('submit', (e) => {
  e.preventDefault();
  const text = input.value.trim();
  const mode = getCurrentMode();
  if (!text || ws.readyState !== WebSocket.OPEN) return;
  historyByMode[mode].push({ role: 'user', content: text });
  addMessage('user', escapeHtml(text), mode);
  ws.send(JSON.stringify({ mode, messages: historyByMode[mode] }));
  input.value = '';
});

loadConfig();
