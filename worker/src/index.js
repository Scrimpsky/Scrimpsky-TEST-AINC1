// Adventures Inc: online tables (multiplayer plan M2, DM's browser = rules authority).
// The Worker serves the static site and routes /ws/<CODE> to that table's Durable Object, which relays messages,
// keeps the waiting room (who joined, their staged heroes) and the latest game state for reconnects.
import { DurableObject } from 'cloudflare:workers';

const LETTERS = 'BCDFGHJKLMNPRSTVWXZ';   // no vowels: codes never spell words; 19^5 = 2.5M codes
const newCode = () => Array.from(crypto.getRandomValues(new Uint8Array(5)), b => LETTERS[b % LETTERS.length]).join('');
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });


// ---- v1.20.0 Dev Notes (NEXT only): playtester voice/typed notes, stored in KV (DEVNOTES). Every call needs the dev key (secret DEV_NOTES_KEY). ----
const dnJson = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
async function dnKeyOK(req, env, url) {
  if (!env.DEV_NOTES_KEY) return false;
  const got = req.headers.get('X-Dev-Key') || url.searchParams.get('key') || '';
  const a = new TextEncoder().encode(got), b = new TextEncoder().encode(env.DEV_NOTES_KEY);
  if (a.length !== b.length) return false;
  let diff = 0; for (let i = 0; i < a.length; i++) diff |= a[i] ^ b[i];
  return diff === 0;
}
const dnStr = (v, n) => (v == null ? '' : String(v)).slice(0, n);
function dnCleanNote(n) {
  if (!n || typeof n !== 'object') return null;
  const text = dnStr(n.text, 4000).trim(); if (!text) return null;
  const id = dnStr(n.id, 64).replace(/[^A-Za-z0-9_-]/g, ''); if (!id) return null;
  let tags = {};
  try { const t = JSON.stringify(n.tags || {}); if (t.length <= 12000) tags = JSON.parse(t); } catch (_) {}
  return { id, text, source: n.source === 'voice' ? 'voice' : 'typed', created: dnStr(n.created, 40), session: dnStr(n.session, 64).replace(/[^A-Za-z0-9_-]/g, ''), tags, received: new Date().toISOString() };
}
async function dnList(env, prefix) {
  const out = []; let cursor;
  do {
    const r = await env.DEVNOTES.list({ prefix, cursor, limit: 1000 });
    for (const k of r.keys) { const v = await env.DEVNOTES.get(k.name, 'json'); if (v) out.push(v); }
    cursor = r.list_complete ? null : r.cursor;
  } while (cursor);
  return out;
}
async function devNotes(req, env, url) {
  if (!env.DEVNOTES) return dnJson({ error: 'Dev notes storage is not configured.' }, 503);
  if (!(await dnKeyOK(req, env, url))) return dnJson({ error: 'Dev key required.' }, 401);
  const p = url.pathname;
  if (p === '/api/devnotes/check') return dnJson({ ok: true });
  if (p === '/api/devnotes' && req.method === 'POST') {
    let body; try { body = await req.json(); } catch (_) { return dnJson({ error: 'Bad JSON.' }, 400); }
    const notes = (Array.isArray(body.notes) ? body.notes : []).slice(0, 200).map(dnCleanNote).filter(Boolean);
    let saved = 0;
    for (const n of notes) { await env.DEVNOTES.put('note:' + n.id, JSON.stringify(n)); saved++; }
    let session = false;
    if (body.session && typeof body.session === 'object') {
      const sid = dnStr(body.session.id, 64).replace(/[^A-Za-z0-9_-]/g, '');
      const txt = JSON.stringify(body.session);
      if (sid && txt.length <= 2_000_000) { await env.DEVNOTES.put('session:' + sid, JSON.stringify({ ...body.session, id: sid, received: new Date().toISOString() })); session = true; }
    }
    return dnJson({ ok: true, saved, ids: notes.map(n => n.id), session });
  }
  if (p === '/api/devnotes' && req.method === 'GET') {
    const notes = await dnList(env, 'note:');
    notes.sort((a, b) => String(a.created || a.received).localeCompare(String(b.created || b.received)));
    let sessions = [];
    if (url.searchParams.get('sessions') === '1') {
      const r = await env.DEVNOTES.list({ prefix: 'session:', limit: 1000 });
      sessions = r.keys.map(k => k.name.slice(8));
    }
    return dnJson({ ok: true, count: notes.length, notes, sessions });
  }
  const m = p.match(/^\/api\/devnotes\/session\/([A-Za-z0-9_-]{1,64})$/);
  if (m && req.method === 'GET') {
    const v = await env.DEVNOTES.get('session:' + m[1], 'json');
    return v ? dnJson({ ok: true, session: v }) : dnJson({ error: 'No such session.' }, 404);
  }
  return dnJson({ error: 'Not found.' }, 404);
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (url.pathname === '/api/ping') return json({ ok: true, rooms: true });
    if (url.pathname === '/api/devnotes' || url.pathname.startsWith('/api/devnotes/')) return devNotes(req, env, url);
    if (url.pathname === '/api/room' && req.method === 'POST') return json({ code: newCode() });
    const m = url.pathname.match(/^\/ws\/([A-Z]{5})$/);
    if (m) {
      if (req.headers.get('Upgrade') !== 'websocket') return json({ error: 'WebSocket only' }, 426);
      return env.ROOMS.get(env.ROOMS.idFromName(m[1])).fetch(req);
    }
    return env.ASSETS.fetch(req);
  },
};

const IDLE_MS = 24 * 3600 * 1000;   // a room is wiped after 24 hours with no messages
const MAX_MEMBERS = 12, MAX_MSG = 512 * 1024;
const clean = s => String(s || '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, 24);

export class Room extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.ready = ctx.blockConcurrencyWhile(async () => {
      this.meta = (await ctx.storage.get('meta')) || { host: null, members: {}, staged: {}, phase: 'lobby', versions: null };
      this.snaps = (await ctx.storage.get('snaps')) || {};      // nick -> that player's view of the game
      this.full = (await ctx.storage.get('full')) || null;      // the DM's full state (only ever sent back to the DM)
      this.prompts = (await ctx.storage.get('prompts')) || {};  // nick -> open question
    });
  }
  async fetch(req) {
    await this.ready;
    const pair = new WebSocketPair();
    this.ctx.acceptWebSocket(pair[1]);
    return new Response(null, { status: 101, webSocket: pair[0] });
  }
  save(keys) { const o = {}; for (const k of keys) o[k] = this[k]; return this.ctx.storage.put(o); }
  socketsOf(token, except) { return this.ctx.getWebSockets().filter(ws => ws !== except && (ws.deserializeAttachment() || {}).token === token); }
  tokenOfNick(nick) { return Object.keys(this.meta.members).find(t => this.meta.members[t].nick === nick); }
  online(token, except) { return this.socketsOf(token, except).length > 0; }
  send(ws, o) { try { ws.send(JSON.stringify(o)); } catch (_) {} }
  toToken(token, o) { this.socketsOf(token).forEach(ws => this.send(ws, o)); }
  toNick(nick, o) { const t = this.tokenOfNick(nick); if (t) this.toToken(t, o); }
  toHost(o) { if (this.meta.host) this.toToken(this.meta.host, o); }
  roster(except) {
    const M = this.meta;
    return { t: 'roster', phase: M.phase, host: M.host ? M.members[M.host]?.nick : null,
      members: Object.entries(M.members).map(([t, m]) => ({ nick: m.nick, role: t === M.host ? 'dm' : 'player', online: this.online(t, except) })),
      staged: Object.entries(M.staged).map(([t, chars]) => ({ nick: M.members[t]?.nick, chars })).filter(x => x.nick && x.chars.length) };
  }
  broadcastRoster(except) { const r = this.roster(except); this.ctx.getWebSockets().forEach(ws => { if (ws !== except && (ws.deserializeAttachment() || {}).token) this.send(ws, r); }); }
  async webSocketMessage(ws, raw) {
    await this.ready;
    if (typeof raw !== 'string' || raw.length > MAX_MSG) return this.send(ws, { t: 'error', msg: 'Message too large.' });
    let m; try { m = JSON.parse(raw); } catch (_) { return; }
    await this.ctx.storage.setAlarm(Date.now() + IDLE_MS);
    const me = ws.deserializeAttachment() || {}, M = this.meta;
    if (m.t === 'ping') return this.send(ws, { t: 'pong' });
    if (m.t === 'hello') {
      const nick0 = clean(m.nick); if (!nick0) return this.send(ws, { t: 'error', msg: 'Pick a nickname first.' });
      if (M.versions && m.versions && JSON.stringify(M.versions) !== JSON.stringify(m.versions)) return this.send(ws, { t: 'error', code: 'version', msg: 'This table runs a different version of the game. Please reload the page.' });
      let token = m.token && M.members[m.token] ? m.token : null;
      if (m.create) {
        if (M.host && M.host !== token) return this.send(ws, { t: 'error', code: 'taken', msg: 'That table code is in use.' });
        if (!token) { token = crypto.randomUUID(); M.members[token] = { nick: nick0, joined: Date.now() }; }
        M.host = token; M.versions = m.versions || null;
      } else if (!M.host) return this.send(ws, { t: 'error', code: 'nohost', msg: 'No table with that code (or it has closed).' });
      if (!token) {
        if (Object.keys(M.members).length >= MAX_MEMBERS) return this.send(ws, { t: 'error', msg: 'This table is full.' });
        let nick = nick0, n = 2; const taken = () => Object.values(M.members).some(x => x.nick.toLowerCase() === nick.toLowerCase());
        while (taken()) nick = `${nick0} ${n++}`;
        token = crypto.randomUUID(); M.members[token] = { nick, joined: Date.now() };
      }
      ws.serializeAttachment({ token });
      const nick = M.members[token].nick, isHost = token === M.host;
      await this.save(['meta']);
      this.send(ws, { t: 'welcome', nick, token, role: isHost ? 'dm' : 'player' });
      if (isHost && this.full) this.send(ws, { t: 'resume', full: this.full });
      if (!isHost) { const s = this.snaps[nick] || this.snaps['*']; if (s && M.phase === 'table') this.send(ws, { t: 'state', snap: s }); if (this.prompts[nick]) this.send(ws, this.prompts[nick]); if (M.setup) this.send(ws, { t: 'setup', setup: M.setup }); }
      this.broadcastRoster();
      this.toHost({ t: 'presence', nick, online: true });
      return;
    }
    if (!me.token || !M.members[me.token]) return this.send(ws, { t: 'error', msg: 'Say hello first.' });
    const nick = M.members[me.token].nick, isHost = me.token === M.host;
    switch (m.t) {
      case 'stage': M.staged[me.token] = (Array.isArray(m.chars) ? m.chars : []).slice(0, 8); await this.save(['meta']); this.broadcastRoster(); break;
      case 'act': if (!isHost) this.toHost({ t: 'act', from: nick, name: String(m.name), args: m.args || [], label: String(m.label || '').slice(0, 120), id: m.id }); break;
      case 'answer': if (!isHost) { delete this.prompts[nick]; await this.save(['prompts']); this.toHost({ t: 'answer', from: nick, pid: m.pid, i: m.i, v: m.v }); } break;
      case 'setreq': if (!isHost) this.toHost({ t: 'setreq', from: nick, setup: m.setup }); break;
      // ---- from the DM's device only ----
      case 'fx': if (isHost) for (const [t] of Object.entries(M.members)) if (t !== M.host) this.toToken(t, { t: 'fx', fx: m.fx }); break;
      case 'setup': if (isHost) { M.setup = m.setup || null; await this.save(['meta']); for (const [t] of Object.entries(M.members)) if (t !== M.host) this.toToken(t, { t: 'setup', setup: M.setup }); } break;
      case 'state': if (isHost) {
        M.phase = m.phase === 'table' ? 'table' : 'lobby';
        this.snaps = m.per || {}; if (m.pub) this.snaps['*'] = m.pub; this.full = m.full || null;
        await this.save(['meta', 'snaps', 'full']);
        for (const [t, mm] of Object.entries(M.members)) if (t !== M.host) this.toToken(t, { t: 'state', snap: this.snaps[mm.nick] || this.snaps['*'] || null, phase: M.phase });
        if (m.phaseChanged) this.broadcastRoster();
      } break;
      case 'prompt': if (isHost) { const q = { t: 'prompt', pid: m.pid, title: m.title, body: m.body, buttons: m.buttons, pick: m.pick || undefined }; this.prompts[m.to] = q; await this.save(['prompts']); this.toNick(m.to, q); } break;
      case 'unprompt': if (isHost) { delete this.prompts[m.to]; await this.save(['prompts']); this.toNick(m.to, { t: 'unprompt', pid: m.pid }); } break;
      case 'toast': if (isHost) this.toNick(m.to, { t: 'toast', msg: String(m.msg || '').slice(0, 300) }); break;
      case 'kick': if (isHost) { const t = this.tokenOfNick(m.nick); if (t && t !== M.host) { this.socketsOf(t).forEach(w => { this.send(w, { t: 'error', code: 'kicked', msg: 'The DM removed you from the table.' }); w.close(4001, 'kicked'); }); delete M.members[t]; delete M.staged[t]; await this.save(['meta']); this.broadcastRoster(); } } break;
      case 'close': if (isHost) { this.ctx.getWebSockets().forEach(w => { this.send(w, { t: 'error', code: 'closed', msg: 'The DM closed this table.' }); w.close(4000, 'closed'); }); await this.ctx.storage.deleteAll(); this.meta = { host: null, members: {}, staged: {}, phase: 'lobby', versions: null }; this.snaps = {}; this.full = null; this.prompts = {}; } break;
    }
  }
  async webSocketClose(ws) {
    await this.ready;
    const me = ws.deserializeAttachment() || {}; const mm = this.meta.members[me.token];
    if (!mm) return;
    // other sockets of the same player (another tab) keep them online
    if (!this.online(me.token, ws)) { this.socketsOf(this.meta.host, ws).forEach(w => this.send(w, { t: 'presence', nick: mm.nick, online: false })); this.broadcastRoster(ws); }
  }
  async webSocketError(ws) { return this.webSocketClose(ws); }
  async alarm() { await this.ctx.storage.deleteAll(); }
}
