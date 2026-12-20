/* v1.20.0 Dev Notes (NEXT build only). Hidden unless dev mode is unlocked with the dev key (?dev=<key> once; the key is checked by the
   worker, never stored in public files). 🎙 records with the browser Web Speech API (Edge: webkitSpeechRecognition), typed notes as fallback.
   Notes are tagged with the game context, saved in localStorage at once, and sent to /api/devnotes (KV) with "Send notes" or automatically.
   window.DEVNOTES exposes the helpers for tests. */
(() => {
  const LS_KEY = 'adventuresInc.devKey', LS_NOTES = 'adventuresInc.devNotes', LS_SESS = 'adventuresInc.devSession';
  const AUTO_SEND_EVERY = 3;
  const $ = s => document.querySelector(s);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (_) { return d; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  const chicago = (d = new Date()) => {
    const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: 'America/Chicago', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZoneName: 'short' }).formatToParts(d).map(x => [x.type, x.value]));
    return `${p.year}-${p.month}-${p.day} ${p.hour === '24' ? '00' : p.hour}:${p.minute}:${p.second} ${p.timeZoneName}`;
  };

  let devKey = null, unlocked = false, recording = false, wantRecording = false, rec = null, interim = '', unsentSinceAuto = 0, sending = false;
  let lastCard = null;
  const session = (() => { let s = null; try { s = sessionStorage.getItem(LS_SESS); } catch (_) {} if (!s) { s = 'S' + uid(); try { sessionStorage.setItem(LS_SESS, s); } catch (_) {} } return s; })();

  const AI = () => window.__AI || {};
  const G = () => { try { return AI().G || null; } catch (_) { return null; } };
  const cardName = id => { try { const c = AI().CARD && AI().CARD[id]; return c ? c.name : id; } catch (_) { return id; } };

  // ---------- tagging ----------
  function snapshot() {
    const g = G(); if (!g) return null;
    const u = x => ({ name: x.name, life: x.life, max: x.maxLife, at: [x.c, x.r], ...(x.life <= 0 ? { down: true } : {}) });
    return { heroes: (g.heroes || []).map(h => ({ ...u(h), class: h.style || h.type })), npcs: (g.monsters || []).map(u), comps: (g.comps || []).map(u) };
  }
  function tags() {
    const g = G(), C = window.CONFIG || {};
    const t = { time: chicago(), iso: new Date().toISOString(), version: C.version || '', screen: g ? (g.phase || 'table') : 'menu' };
    if (!g) return t;
    const cur = g.phase === 'battle' && g.turn >= 0 && g.order ? [...(g.heroes || []), ...(g.monsters || []), ...(g.comps || [])].find(x => x.id === g.order[g.turn]) : null;
    const heroes = g.heroes || [];
    const active = (cur && cur.side === 'pc' && !cur.comp) ? cur : (heroes.find(h => h.control !== 'npc') || heroes[0] || null);
    t.map = g.map ? `${g.map.name || ''} (${g.map.id || ''})`.trim() : '';
    t.round = g.round; t.phase = g.phase;
    t.turn = cur ? `${cur.name}${cur.side === 'npc' ? ' (NPC)' : ''}` : '';
    t.hero = active ? active.name : ''; t.heroClass = active ? (active.style || active.type || '') : '';
    t.dm = g.dmMode || '';
    t.lastCard = lastCard ? { ...lastCard } : null;
    t.log = (g.log || []).slice(0, 5).map(l => `R${l.round}: ${l.msg}`);
    t.state = snapshot();
    return t;
  }

  // last card selected / played: remember clicks on tray cards, hand cards, zoom actions
  document.addEventListener('click', e => {
    const el = e.target.closest && e.target.closest('[data-sel],[data-hand],[data-tcard],[data-card],[data-play],[data-zoom-play]');
    if (!el || el.closest('#devBar')) return;
    let id = null;
    if (el.dataset.sel) id = el.dataset.sel.split('|')[1];
    else if (el.dataset.hand) id = el.dataset.hand.split('|')[1];
    else if (el.dataset.tcard) id = el.dataset.tcard;
    else if (el.dataset.card) id = String(el.dataset.card).split('|').pop();
    if (!id || id === 'basic') { if (id === 'basic') lastCard = { id: 'basic', name: 'Basic Attack', how: 'selected', time: chicago() }; return; }
    const how = el.dataset.sel ? 'selected' : 'clicked';
    lastCard = { id, name: cardName(id), how, time: chicago() };
  }, true);

  // ---------- notes ----------
  const notes = () => lsGet(LS_NOTES, []);
  function addNote(text, source) {
    text = String(text || '').trim(); if (!text) return null;
    const n = { id: 'N' + uid(), text, source: source === 'voice' ? 'voice' : 'typed', created: new Date().toISOString(), session, tags: tags(), sent: false };
    const all = notes(); all.push(n); lsSet(LS_NOTES, all);
    unsentSinceAuto++;
    render();
    if (unsentSinceAuto >= AUTO_SEND_EVERY) sendNotes(true);
    return n;
  }
  function sessionLog() {
    const g = G();
    return { id: session, version: (window.CONFIG || {}).version || '', exported: chicago(), map: g && g.map ? g.map.name : '', round: g ? g.round : null,
      log: g ? (g.log || []).slice().reverse().map(l => ({ round: l.round, msg: l.msg })) : [], notes: notes().filter(n => n.session === session), state: snapshot() };
  }
  async function api(path, opts = {}) {
    const r = await fetch(path, { ...opts, headers: { 'content-type': 'application/json', 'X-Dev-Key': devKey || '', ...(opts.headers || {}) } });
    let j = null; try { j = await r.json(); } catch (_) {}
    return { status: r.status, body: j };
  }
  async function sendNotes(auto = false, withSession = true) {
    if (sending || !devKey) return null;
    const all = notes(), pend = all.filter(n => !n.sent);
    if (!pend.length && !withSession) return { saved: 0 };
    sending = true; status(auto ? 'Auto-sending…' : 'Sending…');
    try {
      const r = await api('/api/devnotes', { method: 'POST', body: JSON.stringify({ notes: pend, session: withSession ? sessionLog() : undefined }) });
      if (r.status === 200 && r.body && r.body.ok) {
        const ids = new Set(r.body.ids || []); const now = notes(); now.forEach(n => { if (ids.has(n.id)) n.sent = true; }); lsSet(LS_NOTES, now);
        unsentSinceAuto = 0; status(`Sent ${r.body.saved} note${r.body.saved === 1 ? '' : 's'} ✓`);
      } else status(r.status === 401 ? 'Send failed: dev key rejected' : `Send failed (${r.status})`);
      sending = false; render(); return r.body;
    } catch (e) { sending = false; status('Send failed: offline? Notes are kept locally.'); return null; }
  }
  function download(name, obj) {
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 1)], { type: 'application/json' })); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }

  // ---------- speech ----------
  const SR = () => window.__DevSpeechMock || window.SpeechRecognition || window.webkitSpeechRecognition;
  function setIndicator() {
    const b = $('#devBar'); if (!b) return;
    b.classList.toggle('rec', recording);
    const btn = $('#devMic'); if (btn) { btn.classList.toggle('on', wantRecording); btn.textContent = wantRecording ? '⏹ Stop notes' : '🎙 Dev Notes'; }
    const ind = $('#devRec'); if (ind) ind.textContent = recording ? '● RECORDING' : (wantRecording ? '● restarting…' : 'not recording');
  }
  function startSpeech() {
    const Ctor = SR();
    if (!Ctor) { status('Speech recognition is not available in this browser. Type the note instead.'); wantRecording = false; setIndicator(); return; }
    rec = new Ctor(); rec.continuous = true; rec.interimResults = true; rec.lang = 'en-US';
    rec.onstart = () => { recording = true; setIndicator(); };
    rec.onresult = ev => {
      let fin = '';
      interim = '';
      for (let i = ev.resultIndex; i < ev.results.length; i++) { const r = ev.results[i]; if (r.isFinal) fin += r[0].transcript; else interim += r[0].transcript; }
      if (fin.trim()) addNote(fin, 'voice');
      const s = $('#devStrip'); if (s) s.textContent = interim || '';
    };
    rec.onerror = ev => {
      if (ev && (ev.error === 'not-allowed' || ev.error === 'service-not-allowed')) { wantRecording = false; status('Microphone blocked. Allow the mic, or type the note.'); }
      else if (ev && ev.error === 'audio-capture') { wantRecording = false; status('No microphone found. Type the note instead.'); }
    };
    rec.onend = () => {
      recording = false;
      if (interim.trim()) { addNote(interim, 'voice'); interim = ''; const s = $('#devStrip'); if (s) s.textContent = ''; }
      setIndicator();
      if (wantRecording) setTimeout(() => { if (wantRecording && !recording) startSpeech(); }, 250);   // browsers stop after silence: restart while toggled on
    };
    try { rec.start(); } catch (_) {}
  }
  function toggleMic() {
    if (wantRecording) { wantRecording = false; try { rec && rec.stop(); } catch (_) {} recording = false; setIndicator(); }
    else { wantRecording = true; setIndicator(); startSpeech(); }
  }

  // ---------- UI ----------
  // The top bar wraps onto two lines on narrow windows, so fit the table to the space left under it (dev mode only).
  const LS_POS = 'adventuresInc.devBarPos';
  function clampPos(bar, x, y) {
    const r = bar.getBoundingClientRect();
    const maxX = Math.max(4, window.innerWidth - r.width - 4);
    const maxY = Math.max(4, window.innerHeight - r.height - 4);
    return { x: Math.max(4, Math.min(maxX, Math.round(x))), y: Math.max(4, Math.min(maxY, Math.round(y))) };
  }
  function applyBarPos(bar, pos) {
    if (!pos || typeof pos.x !== 'number' || typeof pos.y !== 'number') {
      bar.style.left = ''; bar.style.top = ''; bar.style.right = '12px'; bar.style.bottom = '8px';
      return;
    }
    const c = clampPos(bar, pos.x, pos.y);
    bar.style.left = c.x + 'px'; bar.style.top = c.y + 'px'; bar.style.right = 'auto'; bar.style.bottom = 'auto';
  }
  function status(t) { const s = $('#devStatus'); if (s) s.textContent = t; }
  function render() {
    const c = $('#devCount'); if (!c) return;
    const all = notes(), un = all.filter(n => !n.sent).length;
    c.textContent = `${all.length} note${all.length === 1 ? '' : 's'}${un ? ` · ${un} unsent` : ''}`;
  }
  function buildBar() {
    if ($('#devBar')) return;
    const bar = document.createElement('div'); bar.id = 'devBar';
    bar.innerHTML = `<span id="devDrag" class="devdrag" title="Drag to move Dev Notes bar">⠿</span>
      <button id="devMic" title="Start / stop voice Dev Notes">🎙 Dev Notes</button><span id="devRec" class="devrec">not recording</span>
      <span id="devStrip" class="devstrip" title="Live transcript"></span>
      <input id="devType" maxlength="1000" placeholder="Type a dev note…"><button id="devAdd" title="Save the typed note">Add</button>
      <button id="devSend" title="Send unsent notes (and this session's log) to the server">Send notes</button>
      <button id="devExport" title="Download this session's log (full game log + notes)">Session log</button>
      <span id="devCount" class="devcount"></span><span id="devStatus" class="devstatus"></span>
      <button id="devReset" class="devreset" title="Snap Dev Notes bar back to default corner">↺</button>
      <button id="devLock" class="devlock" title="Turn dev mode off on this browser">✕</button>`;
    document.body.appendChild(bar);
    document.documentElement.classList.add('dev-on');
    applyBarPos(bar, lsGet(LS_POS, null));
    window.addEventListener('resize', () => { const p = lsGet(LS_POS, null); if (p) applyBarPos(bar, p); });
    const handle = $('#devDrag');
    let drag = null;
    handle.addEventListener('pointerdown', e => {
      e.preventDefault();
      const r = bar.getBoundingClientRect();
      drag = { dx: e.clientX - r.left, dy: e.clientY - r.top, id: e.pointerId };
      bar.classList.add('dragging');
      try { handle.setPointerCapture(e.pointerId); } catch (_) {}
    });
    handle.addEventListener('pointermove', e => {
      if (!drag) return;
      const c = clampPos(bar, e.clientX - drag.dx, e.clientY - drag.dy);
      bar.style.left = c.x + 'px'; bar.style.top = c.y + 'px'; bar.style.right = 'auto'; bar.style.bottom = 'auto';
    });
    const endDrag = () => {
      if (!drag) return;
      bar.classList.remove('dragging');
      const r = bar.getBoundingClientRect();
      lsSet(LS_POS, { x: Math.round(r.left), y: Math.round(r.top) });
      drag = null;
    };
    handle.addEventListener('pointerup', endDrag);
    handle.addEventListener('pointercancel', endDrag);
    $('#devReset').onclick = () => { try { localStorage.removeItem(LS_POS); } catch (_) {} applyBarPos(bar, null); status('Position reset'); };
    $('#devMic').onclick = toggleMic;
    const add = () => { const i = $('#devType'); if (addNote(i.value, 'typed')) { i.value = ''; status('Note saved locally'); } };
    $('#devAdd').onclick = add;
    $('#devType').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); add(); } e.stopPropagation(); };
    $('#devSend').onclick = () => sendNotes(false, true);
    $('#devExport').onclick = () => download(`session-${session}.json`, sessionLog());
    $('#devLock').onclick = () => { try { localStorage.removeItem(LS_KEY); } catch (_) {} location.reload(); };
    render(); setIndicator();
    // retry unsent notes when back online / periodically
    setInterval(() => { if (notes().some(n => !n.sent) && navigator.onLine) sendNotes(true, false); }, 120000);
  }

  async function checkKey(k) {
    try { const r = await fetch('/api/devnotes/check', { headers: { 'X-Dev-Key': k } }); return r.status === 200; } catch (_) { return null; }
  }
  async function init() {
    const url = new URL(location.href); const q = url.searchParams.get('dev');
    if (q) { url.searchParams.delete('dev'); history.replaceState(null, '', url.pathname + (url.search || '') + url.hash); }
    const stored = lsGet(LS_KEY, null);
    const k = q || stored;
    if (!k) return;
    const ok = await checkKey(k);
    if (ok === true || (ok === null && stored && !q)) { devKey = k; unlocked = true; lsSet(LS_KEY, k); buildBar(); }
    else if (ok === false && stored) { try { localStorage.removeItem(LS_KEY); } catch (_) {} }
  }
  window.DEVNOTES = { tags, addNote, notes, sendNotes, sessionLog, chicago, toggleMic, get unlocked() { return unlocked; }, get recording() { return recording; }, get session() { return session; }, _setLastCard: c => { lastCard = c; } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
