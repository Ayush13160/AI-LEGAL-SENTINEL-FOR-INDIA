const API_BASE = '';

// ─── STATE ───
let currentLang = 'en';
let chatHistory = [];
let lastAnalysis = null;
let lastContractText = '';

// ─── NAV SCROLL ───
function scrollTo(id) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
}

// ─── TABS ───
function switchTab(name, el) {
  document.querySelectorAll('.results-tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('tab-' + name).classList.add('active');
}

// ─── FILE UPLOAD ───
async function handleFileUpload(file) {
  const zone = document.getElementById('uploadZone');
  zone.innerHTML = '<div style="font-size:2rem;">⏳</div><h3 style="color:var(--gold);">Uploading & Extracting...</h3><p>Reading document text</p>';

  const formData = new FormData();
  formData.append('file', file);

  try {
    const resp = await fetch(`${API_BASE}/api/upload`, { method: 'POST', body: formData });
    if (!resp.ok) {
      const err = await resp.json();
      throw new Error(err.detail || 'Upload failed');
    }
    const data = await resp.json();
    lastContractText = data.full_text;

    zone.innerHTML = `<div style="font-size:2rem;">📄</div><h3 style="color:#5DC98A;">${data.filename}</h3><p style="color:var(--ash);">${data.file_type} • ${data.char_count.toLocaleString()} characters extracted</p><p style="margin-top:8px;font-size:0.78rem;color:var(--ash);">Click "Analyze Contract" below to run AI analysis</p>`;
  } catch (e) {
    zone.innerHTML = `<div style="font-size:2rem;">❌</div><h3 style="color:#FF6B6B;">Upload Failed</h3><p style="color:var(--ash);">${e.message}</p>`;
  }
}

function setupUploadZone() {
  const zone = document.getElementById('uploadZone');
  const fileInput = document.createElement('input');
  fileInput.type = 'file';
  fileInput.accept = '.pdf,.docx,.txt';
  fileInput.style.display = 'none';
  fileInput.id = 'fileInput';
  document.body.appendChild(fileInput);

  zone.onclick = () => fileInput.click();
  fileInput.onchange = (e) => {
    if (e.target.files[0]) handleFileUpload(e.target.files[0]);
  };

  zone.ondragover = (e) => { e.preventDefault(); zone.style.borderColor = 'var(--gold)'; };
  zone.ondragleave = () => { zone.style.borderColor = ''; };
  zone.ondrop = (e) => {
    e.preventDefault();
    zone.style.borderColor = '';
    if (e.dataTransfer.files[0]) handleFileUpload(e.dataTransfer.files[0]);
  };
}

// ─── CONTRACT ANALYSIS ───
async function runAnalysis() {
  if (!lastContractText) {
    alert('Please upload a contract first.');
    return;
  }

  const analyzeBtn = document.getElementById('analyzeBtn');
  analyzeBtn.disabled = true;
  analyzeBtn.innerHTML = '⏳ Analyzing with AI...';

  const outputLang = document.getElementById('outputLang').value;
  const opts = document.querySelectorAll('#analysisOptions input[type=checkbox]');

  try {
    const resp = await fetch(`${API_BASE}/api/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        contract_text: lastContractText,
        detect_clauses: opts[0]?.checked ?? true,
        generate_risk_score: opts[1]?.checked ?? true,
        generate_summary: opts[2]?.checked ?? true,
        apply_rules: opts[3]?.checked ?? false,
        output_language: outputLang,
      }),
    });

    if (!resp.ok) {
      const err = await resp.json();
      throw new Error(err.detail || 'Analysis failed');
    }

    lastAnalysis = await resp.json();
    renderAnalysisResults(lastAnalysis);
    switchTab('risk', document.querySelector('.results-tab'));

  } catch (e) {
    alert('Analysis failed: ' + e.message);
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.innerHTML = '⚡ Analyze Contract';
  }
}

function renderAnalysisResults(r) {
  // ── Risk Score Tab ──
  const riskNum = document.getElementById('riskNumber');
  riskNum.textContent = r.risk_score;
  const colors = { LOW: '#5DC98A', MEDIUM: '#FFB266', HIGH: '#FF6B6B' };
  riskNum.style.background = `linear-gradient(135deg, ${colors[r.risk_level] || '#FFB266'}, ${colors[r.risk_level] || '#FFB266'}88)`;
  riskNum.style.webkitBackgroundClip = 'text';
  riskNum.style.webkitTextFillColor = 'transparent';

  document.getElementById('riskSublabel').textContent = `${r.risk_level} Risk — ${r.recommendation === 'SIGN' ? 'Safe to Sign' : r.recommendation === 'NEGOTIATE' ? 'Recommend Negotiation' : 'Do Not Sign'}`;

  const mf = document.getElementById('meterFill');
  mf.style.width = r.risk_score + '%';

  // Verdict box
  const vb = document.getElementById('verdictBox');
  const isDanger = r.risk_level === 'HIGH';
  vb.className = 'verdict-box ' + (isDanger ? 'danger' : 'safe');
  document.getElementById('verdictTitle').innerHTML = isDanger ? '⚠ Do Not Sign As-Is' : '✅ Generally Safe';
  document.getElementById('verdictTitle').style.color = isDanger ? '#FF6B6B' : '#5DC98A';
  document.getElementById('verdictText').textContent = r.recommendation_detail;

  document.getElementById('highCount').textContent = r.high_risk_count;
  document.getElementById('medCount').textContent = r.medium_risk_count;
  document.getElementById('lowCount').textContent = r.low_risk_count;
  document.getElementById('totalCount').textContent = r.total_clauses;

  // Risk breakdown bars
  const barsEl = document.getElementById('riskBars');
  if (r.risk_breakdown && r.risk_breakdown.length > 0) {
    barsEl.innerHTML = r.risk_breakdown.map(rb => `
      <div class="risk-bar-row">
        <span class="risk-bar-label" style="font-size:0.7rem;color:var(--ash);">${rb.category}</span>
        <div class="risk-bar-track"><div class="risk-bar-fill" style="width:${rb.score}%;background:${rb.color || '#D97820'};"></div></div>
      </div>`).join('');
  }

  // ── Clauses Tab ──
  const cl = document.getElementById('clausesList');
  if (r.clauses && r.clauses.length > 0) {
    cl.innerHTML = r.clauses.map(c => {
      const sevClass = c.severity === 'HIGH' ? 'sev-high' : c.severity === 'MEDIUM' ? 'sev-medium' : 'sev-low';
      return `<div class="clause-item">
        <div class="clause-item-header">
          <span class="clause-type">${c.clause_type}</span>
          <span class="clause-severity ${sevClass}">${c.severity}</span>
        </div>
        <p class="clause-text">"${c.text}"</p>
        <p style="font-size:0.78rem;color:var(--ash-light);margin-top:6px;line-height:1.5;">💡 ${c.explanation}</p>
        <button class="speak-btn" onclick="speakText('${c.explanation.replace(/'/g, "\\'")}')">🔊 Hear Explanation</button>
      </div>`;
    }).join('');
  } else {
    cl.innerHTML = '<p style="color:var(--ash);text-align:center;padding:2rem;">No clauses detected. Upload and analyze a contract first.</p>';
  }

  // ── Summary Tab ──
  const st = document.getElementById('summaryContent');
  st.innerHTML = `
    <p style="margin-bottom:0.75rem;"><strong style="color:var(--paper);">Type:</strong> ${r.contract_type}</p>
    <p style="margin-bottom:0.75rem;"><strong style="color:var(--paper);">Duration:</strong> ${r.duration}</p>
    <p style="margin-bottom:0.75rem;"><strong style="color:var(--paper);">Scope:</strong> ${r.scope}</p>
    <p style="margin-bottom:0.75rem;"><strong style="color:var(--paper);">Key Issues:</strong> ${r.key_issues}</p>
    <p style="margin-bottom:0.75rem;"><strong style="color:var(--paper);">Summary:</strong> ${r.summary}</p>
    <p><strong style="color:var(--paper);">Recommendation:</strong> <span style="color:${colors[r.risk_level]};font-weight:600;">${r.recommendation}</span> — ${r.recommendation_detail}</p>`;
}

// ─── CHAT ───
async function sendChat() {
  const input = document.getElementById('chatInput');
  const text = input.value.trim();
  if (!text) return;
  input.value = '';

  addMessage('user', text, false);
  chatHistory.push({ role: 'user', content: text });

  // Show typing indicator
  const container = document.getElementById('chatMessages');
  const indicator = document.createElement('div');
  indicator.className = 'typing-indicator';
  indicator.id = 'typingIndicator';
  indicator.innerHTML = '<div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div>';
  container.appendChild(indicator);
  container.scrollTop = container.scrollHeight;

  try {
    const resp = await fetch(`${API_BASE}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: text,
        history: chatHistory.slice(-10),
        language: currentLang,
      }),
    });

    document.getElementById('typingIndicator')?.remove();

    if (!resp.ok) {
      const err = await resp.json();
      throw new Error(err.detail || 'Chat failed');
    }

    const data = await resp.json();
    addMessage('bot', data.reply, false);
    chatHistory.push({ role: 'assistant', content: data.reply });

  } catch (e) {
    document.getElementById('typingIndicator')?.remove();
    addMessage('bot', '❌ Sorry, I encountered an error: ' + e.message, false);
  }
}

function addMessage(role, text, animate) {
  const container = document.getElementById('chatMessages');
  const msgDiv = document.createElement('div');
  msgDiv.className = `msg ${role}`;

  const bubble = document.createElement('div');
  bubble.className = 'msg-bubble';
  bubble.textContent = text;

  if (role === 'bot') {
    const speakBtn = document.createElement('button');
    speakBtn.className = 'speak-btn';
    speakBtn.innerHTML = '🔊 Hear Answer';
    speakBtn.style.marginTop = '6px';
    speakBtn.onclick = () => speakText(text);
    bubble.appendChild(document.createElement('br'));
    bubble.appendChild(speakBtn);
  }

  const time = document.createElement('span');
  time.className = 'msg-time';
  time.textContent = 'Just now';
  msgDiv.appendChild(bubble);
  msgDiv.appendChild(time);
  container.appendChild(msgDiv);
  container.scrollTop = container.scrollHeight;
}

function askQuestion(q) {
  document.getElementById('chatInput').value = q;
  sendChat();
}

// ─── TRANSLATION ───
async function translateSummary(lang) {
  if (!lastAnalysis) return;
  const el = document.getElementById('summaryContent');
  const originalText = `Type: ${lastAnalysis.contract_type}. Duration: ${lastAnalysis.duration}. Scope: ${lastAnalysis.scope}. Key Issues: ${lastAnalysis.key_issues}. Summary: ${lastAnalysis.summary}. Recommendation: ${lastAnalysis.recommendation} — ${lastAnalysis.recommendation_detail}`;

  if (lang === 'en') {
    renderAnalysisResults(lastAnalysis);
    return;
  }

  el.innerHTML = '<p style="text-align:center;color:var(--gold);">⏳ Translating...</p>';

  try {
    const resp = await fetch(`${API_BASE}/api/translate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: originalText, target_language: lang, source_language: 'en' }),
    });
    if (!resp.ok) throw new Error('Translation failed');
    const data = await resp.json();
    el.innerHTML = `<p style="line-height:1.8;">${data.translated_text}</p>`;
  } catch (e) {
    el.innerHTML = `<p style="color:#FF6B6B;">Translation failed: ${e.message}</p>`;
  }
}

// ─── RULE ENGINE ───
async function loadPreset(type) {
  try {
    const resp = await fetch(`${API_BASE}/api/rules/presets/${type}`);
    if (!resp.ok) throw new Error('Preset not found');
    const preset = await resp.json();

    const list = document.getElementById('rulesList');
    preset.rules.forEach(r => {
      const row = document.createElement('div');
      row.className = 'rule-row';
      row.innerHTML = `
        <div class="rule-condition">IF <span class="keyword">${r.field}</span> <span class="operator">${r.operator}</span> <span class="value">${r.value}</span></div>
        <span class="rule-action ${r.action === 'FLAG' ? 'act-flag' : r.action === 'WARN' ? 'act-warn' : 'act-pass'}">${r.action}</span>
        <button class="rule-toggle" title="Toggle rule"></button>`;
      list.appendChild(row);
    });

    alert(`✅ ${preset.name} loaded — ${preset.rules.length} rules added.`);
  } catch (e) {
    alert('Failed to load preset: ' + e.message);
  }
}

function addRule() {
  const list = document.getElementById('rulesList');
  const row = document.createElement('div');
  row.className = 'rule-row';
  row.innerHTML = `
    <div class="rule-condition">IF <span class="keyword">penalty_clause</span> <span class="operator">==</span> <span class="value">true</span></div>
    <span class="rule-action act-warn">WARN</span>
    <button class="rule-toggle" title="Toggle rule"></button>`;
  list.appendChild(row);
}

// ─── TEXT TO SPEECH ───
function speakText(text, lang) {
  if (!window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = lang || (currentLang === 'en' ? 'en-IN' : currentLang + '-IN');
  utterance.rate = 0.92;
  window.speechSynthesis.speak(utterance);
}

function speakSummary() {
  const text = document.getElementById('summaryContent')?.innerText || '';
  speakText(text);
}

// ─── TTS WAVE ───
let ttsPlaying = false;
let ttsInterval = null;

function initTTSWave() {
  const ttsWave = document.getElementById('ttsWave');
  if (!ttsWave) return;
  for (let i = 0; i < 40; i++) {
    const bar = document.createElement('div');
    bar.className = 'wave-bar';
    const h = Math.floor(Math.random() * 24) + 4;
    bar.style.setProperty('--h', h + 'px');
    bar.style.animationDelay = (Math.random() * 1.2) + 's';
    bar.style.height = '4px';
    if (i > 10 && i < 28) bar.classList.add('active');
    ttsWave.appendChild(bar);
  }
}

function toggleTTS() {
  const btn = document.getElementById('ttsPlayBtn');
  const text = document.getElementById('ttsPreviewText').innerText;
  if (!ttsPlaying) {
    ttsPlaying = true; btn.textContent = '⏸';
    speakText(text);
    animateWave(true);
  } else {
    ttsPlaying = false; btn.textContent = '▶';
    window.speechSynthesis?.cancel();
    animateWave(false);
  }
}

function animateWave(playing) {
  clearInterval(ttsInterval);
  const bars = document.getElementById('ttsWave')?.querySelectorAll('.wave-bar') || [];
  if (playing) {
    ttsInterval = setInterval(() => { bars.forEach(b => { b.style.height = Math.floor(Math.random() * 24) + 4 + 'px'; }); }, 120);
  } else {
    bars.forEach(b => b.style.height = '4px');
  }
}

// ─── VOICE INPUT ───
let recognizing = false, recognition;

function toggleVoice() {
  const btn = document.getElementById('voiceBtn');
  if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
    alert('Voice input not supported. Please use Chrome.');
    return;
  }
  if (!recognition) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    recognition = new SR();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.onresult = (e) => {
      document.getElementById('chatInput').value = Array.from(e.results).map(r => r[0].transcript).join('');
    };
    recognition.onend = () => { recognizing = false; btn.classList.remove('recording'); btn.textContent = '🎙️'; };
  }
  if (!recognizing) {
    recognition.lang = currentLang === 'hi' ? 'hi-IN' : currentLang === 'ta' ? 'ta-IN' : 'en-IN';
    recognition.start(); recognizing = true; btn.classList.add('recording'); btn.textContent = '🔴';
  } else {
    recognition.stop();
  }
}

// ─── LANGUAGE SELECTION ───
function openLangModal() { document.getElementById('langModal').classList.add('open'); }
function closeLangModal() { document.getElementById('langModal').classList.remove('open'); }

function setLang(lang, el) {
  currentLang = lang;
  document.querySelectorAll('.lang-modal-item').forEach(i => i.classList.remove('selected'));
  el.classList.add('selected');
  const names = { en: 'EN', hi: 'HI', ta: 'TA', te: 'TE', mr: 'MR', bn: 'BN', gu: 'GU', kn: 'KN' };
  document.getElementById('navLangName').textContent = names[lang] || lang.toUpperCase();
}

function selectLangCard(el, lang) {
  document.querySelectorAll('.lang-card').forEach(c => c.classList.remove('active'));
  el.classList.add('active');
  currentLang = lang;
}

// ─── SCROLL REVEAL ───
const observer = new IntersectionObserver((entries) => {
  entries.forEach(e => { if (e.isIntersecting) e.target.classList.add('visible'); });
}, { threshold: 0.1 });

// ─── INIT ───
document.addEventListener('DOMContentLoaded', () => {
  setupUploadZone();
  initTTSWave();
  document.querySelectorAll('.reveal').forEach(el => observer.observe(el));
  document.getElementById('langModal')?.addEventListener('click', function(e) {
    if (e.target === this) closeLangModal();
  });

  // Bind analyze button
  document.getElementById('analyzeBtn')?.addEventListener('click', runAnalysis);

  // Bind chat
  document.getElementById('chatInput')?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendChat(); }
  });
});
