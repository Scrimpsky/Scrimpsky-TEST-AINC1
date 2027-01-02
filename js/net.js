/* Adventures Inc — online tables (multiplayer M2). Loaded BEFORE app.js; inactive unless the site is served by the room
   server (the Cloudflare Worker, or `wrangler dev` locally) and the DM hosts a table or a player opens a join link.
   The DM's browser runs the game (rules authority). Players' devices show their hero's view and send their actions. */
(() => {
'use strict';
const MP = window.MP = { remote: false, active: false, role: null, serverOK: false };
const A = () => window.__AI, M = () => window.__AI.mp;
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const qs = new URLSearchParams(location.search);
const CODE_RE = /^[A-Z]{5}$/;
let ws = null, code = null, me = null, roster = null, retry = 0, sentPhase = 'lobby', lastStaged = '', pid = 0, renderTimer = 0, closed = false;
let autoPick, showPick, playFx, holdState, setupKey, sendSetup, applySetup, lockPanel, hostAllowBox, wireAllow, allowSetup = true, lastSetup = null;   // M3 (defined at the end)
const asks = {};          // DM: open questions sent to players  pid -> {res, buttons, nick, title, body}
let dismissedTurn = null; // DM: "Wait" on the offline banner for this turn
const KEYT = c => `adventuresInc.mp.${c}`;
const versions = () => ({ data: window.CONFIG.version, assets: window.CONFIG.assetVersion });
const G = () => M().getG();

// ---------- server check (only the room server answers /api/ping; GitHub Pages / python http.server do not) ----------
const ping = fetch('api/ping', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(j => { MP.serverOK = !!(j && j.rooms); if (MP.serverOK && document.body.classList.contains('lobby') && !MP.active) addHostButton(); return MP.serverOK; }).catch(() => false);

// ---------- connection ----------
function connect(c, nick, create) {
  code = c; closed = false;
  const saved = JSON.parse(localStorage.getItem(KEYT(c)) || 'null');
  const url = new URL(`ws/${c}`, location.href); url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  ws = new WebSocket(url);
  ws.onopen = () => { retry = 0; sendRaw({ t: 'hello', nick: (saved && saved.nick) || nick, token: saved && saved.token, create: !!create, versions: versions() }); };
  ws.onmessage = e => { let m; try { m = JSON.parse(e.data); } catch (_) { return; } onMsg(m); };
  ws.onclose = () => { ws = null; bar(); if (closed) return; const d = Math.min(10000, 1000 * 2 ** retry++); setTimeout(() => { if (!closed && code) connect(code, nick, create && !me); }, d); };
}
const sendRaw = o => { if (ws && ws.readyState === 1) { ws.send(JSON.stringify(o)); return true; } return false; };
MP.debug = () => ({ code, me, roster, phase: sentPhase, asks: Object.keys(asks), remote: MP.remote, role: MP.role, online: !!(ws && ws.readyState === 1), snapMp: lastSnapMp });

function onMsg(m) {
  switch (m.t) {
    case 'welcome':
      me = { nick: m.nick, token: m.token, role: m.role }; MP.active = true; MP.role = m.role; MP.remote = m.role === 'player';
      localStorage.setItem(KEYT(code), JSON.stringify({ nick: m.nick, token: m.token }));
      document.body.classList.toggle('mp-player', MP.remote); document.body.classList.add('mp');
      if(host())for(const [id,nick] of JSON.parse(sessionStorage.getItem(KEYT(code)+'.controls')||'[]'))controllers.set(id,nick);
      lastSetup = setupKey(); const S = A().store; if (!S.players.includes(m.nick)) S.players.push(m.nick); S.current = m.nick; M().save();
      lastSetup = setupKey();
      if (MP.role === 'dm') { sentPhase = 'lobby'; sendSetup(); if (!G()) M().showLobby(); else publish(true); }
      else if (!G()) M().showLobby();
      bar(); break;
    case 'resume':   // the DM's tab reloaded: carry on from the saved state
      if (MP.role === 'dm' && !G() && m.full) { try { const g = M().restoreGame(m.full); g.busy = false; g.aiTurn = null; M().renderTable(); kickAI(); } catch (e) { M().toast('Could not resume the saved game: ' + e.message); } }
      break;
    case 'roster': roster = m; syncAssignments(); MP.drawTavern?.(); drawRoom(); bar(); lobbyBudget(); if (MP.role === 'dm') { checkOffline(); if (document.body.classList.contains('lobby')) syncJoinBtn(); } break;
    case 'presence': if (MP.role === 'dm') { if (m.online) handBack(m.nick); checkOffline(); } break;
    case 'state': if (MP.remote) applyState(m.snap); break;
    case 'act': if(host()){if(m.name==='lobbyReady')updateReady(m);else if(m.name==='controllerReply')answerOffer(m);else runAct(m);} break;
    case 'answer': if (MP.role === 'dm') { if(asks[m.pid]?.nick!==m.from)break; if(M().paused()){const q=asks[m.pid];if(q)q.pendingAnswer=m;break;} const q = asks[m.pid]; if (q && q.pick) { delete asks[m.pid]; waitChip(); q.res(checkPick(q, m.v)); break; } if (q) { delete asks[m.pid]; waitChip(); q.res(q.buttons[m.i] ? q.buttons[m.i].value : q.buttons[0].value); } } break;
    case 'prompt': if (MP.remote) { if (m.pick) showPick(m); else showPrompt(m); } break;
    case 'unprompt': $(`.modal-back[data-pid="${m.pid}"]`)?.remove(); { const P = M().PICK; ['react', 'area'].forEach(k => { if (P[k] && P[k].pid === m.pid) { P[k] = null; M().renderTable(); } }); } break;
    case 'fx': if (MP.remote) playFx(m.fx); break;
    case 'setup': if (MP.remote) applySetup(m.setup); break;
    case 'setreq': if (MP.role === 'dm') { if (allowSetup) { applySetup(m.setup, true); M().toast(`${m.from} changed the table setup.`); } else sendRaw({ t: 'toast', to: m.from, msg: 'The host has locked the map and encounter.' }); } break;
    case 'toast': M().toast(m.msg); break;
    case 'error':
      if (m.code === 'taken' && MP.role !== 'player' && !me) { localStorage.removeItem(KEYT(code)); closed = true; ws && ws.close(); hostTable(); return; }
      M().toast(m.msg);
      if (['version', 'nohost', 'closed', 'kicked'].includes(m.code)) { closed = true; MP.active = false; MP.remote = false; document.body.classList.remove('mp', 'mp-player'); joinScreen(m.msg); }
      break;
  }
}

// ---------- start-up: a join link opens the nickname screen ----------
MP.boot = () => {
  const c = (qs.get('room') || '').toUpperCase();
  if (!CODE_RE.test(c)) return false;
  const saved = JSON.parse(localStorage.getItem(KEYT(c)) || 'null');
  if (saved && saved.token) { connect(c, saved.nick, qs.get('host') === '1'); return true; }   // reconnect straight away
  code = c; joinScreen(); return true;
};
function joinScreen(err) {
  document.body.className = 'start';
  const app = document.getElementById('app'), S = A()?.store;
  app.innerHTML = `<div class="start-wrap"><div class="start-card parchment">
    <h1>Adventures Inc</h1><div class="tag">Online table <b class="mpcode">${esc(code || '')}</b></div>
    ${err ? `<p class="err">${esc(err)}</p>` : ''}
    <label>Your nickname</label>
    <div class="row"><input id="mpNick" maxlength="24" placeholder="e.g. Radley" value="${esc(S?.current || '')}"></div>
    <button id="mpJoin" class="primary big">Join the table</button>
    <p class="muted small">No account or password: your nickname and your heroes are saved in this browser only.</p></div></div>`;
  const go = () => { const n = $('#mpNick').value.trim(); if (!n) { $('#mpNick').classList.add('err'); return; } $('#mpJoin').disabled = true; connect(code, n, false); };
  $('#mpJoin').onclick = go; $('#mpNick').onkeydown = e => { if (e.key === 'Enter') go(); };
}

// ---------- DM: host a table ----------
async function hostTable() {
  try {
    const r = await fetch('api/room', { method: 'POST' }); const { code: c } = await r.json();
    history.replaceState(null, '', `?room=${c}&host=1`); connect(c, A().store.current || 'DM', true);
  } catch (e) { M().toast('Could not reach the room server: ' + e.message); }
}
function addHostButton() {
  const p = $('.dmpanel'); if (!p || $('#mpHost')) return;
  const b = document.createElement('button'); b.id = 'mpHost'; b.className = 'primary'; b.textContent = '🌐 Host an online table';
  b.title = 'Friends join from their own devices with a short code. Your browser runs the game.'; b.onclick = hostTable;
  p.querySelector('h2').after(b);
}
const joinLink = () => `${location.origin}${location.pathname}?room=${code}`;

// ---------- the waiting room (everyone sees everyone who joined, and their staged heroes) ----------
MP.afterLobby = () => { bodyCls();
  if (!MP.active) { if (MP.serverOK) addHostButton(); return; }
  if (MP.role === 'dm' && sentPhase === 'table' && !G()) {ready.clear();reviews.clear();publish(true);}   // the DM left the table: everyone back to the waiting room
  const panel = document.createElement('section'); panel.className = 'panel parchment mproom'; panel.id = 'mpRoom';
  { const dm = $('.dmpanel'); if (dm) dm.prepend(panel); }
  drawRoom(); stageMine(); if(host()&&roster)syncAssignments(); if (MP.role === 'dm') syncJoinBtn(); lockPanel(); lobbyBudget();
};
function stageMine() {
  const S = A().store;
  const chars = S.seats.map(id => S.characters.find(c => c.id === id)).filter(c => c && M().isPlayable(c.style)).map(({notes,...hero})=>hero);
  const key = JSON.stringify(chars); if (key === lastStaged) return; lastStaged = key;
  sendRaw({ t: 'stage', chars });
}
function drawRoom() {
  const el = $('#mpRoom'); if (!el) return;
  const R = roster || { members: [], staged: [] }, CARD = M().CARD;
  const mine = nick => nick === me?.nick;
  const seats=host()?rosterSummary():MP.seatInfo||[];
  const players=R.members.filter(m=>m.role!=='dm'&&seats.some(c=>c.nick===m.nick));
  const count=players.filter(m=>m.online&&ready.has(m.nick)).length;
  const status=m=>{
    if(!m.online)return 'Offline';
    if(m.role==='dm')return 'DM';
    if(!players.includes(m))return 'Spectator';
    return ready.has(m.nick)?'Ready':'Not ready';
  };
  function heroes(nick){
    return seats.filter(c=>c.nick===nick).map(c=>`<div class="mph" data-hero="${esc(c.name)}">
      <img src="${esc(CARD[c.classCard]?.portrait||CARD[c.classCard]?.img||'')}" alt="">
      <span><b>${esc(c.name)}</b><br><small>Lv. ${esc(c.level)} · ${esc(c.style)}</small></span></div>`).join('');
  }
  el.innerHTML = `<h2>Online table <span class="mpcode">${esc(code)}</span></h2>
    <div class="mplink"><input readonly id="mpLink" value="${esc(joinLink())}"><button class="small" id="mpCopy">Copy link</button></div>
    <p class="small">${host()?'Assign seats before starting. Start Adventure locks the controllers.':'Join with your own hero or accept an invitation from the DM.'}</p>
    <div id="readyCount" role="status">${players.length?count+' / '+players.length+(players.length===1?' player ready':' players ready'):'No player check-ins needed'}</div>
    <div class="mpmembers" id="mpMembers">${R.members.map(m=>`<div class="mpm ${m.online?'on':'off'} ${m.role}" data-nick="${esc(m.nick)}">
      <div class="mpm-head"><span class="dot"></span><b>${esc(m.nick)}${mine(m.nick)?' (you)':''}</b>
      <span class="seat-state" data-state="${status(m)}">${status(m)}</span></div>
      <div class="mpm-heroes">${heroes(m.nick)}</div></div>`).join('')}</div>
    ${seats.some(c=>!c.nick)?`<div class="mpm npc"><b>NPCs</b><div class="mpm-heroes">${heroes(null)}</div></div>`:''}`;
  if(host()){
    el.querySelector('.mplink').insertAdjacentHTML('afterend',hostAllowBox());wireAllow(el);
    $('#readyCount',el).insertAdjacentHTML('afterend','<button id="manageParty">Assign Heroes</button>');
    $('#manageParty',el).onclick=MP.manage;
  }else if(players.some(m=>mine(m.nick)&&m.online)){
    const on=ready.has(me.nick);
    $('#readyCount',el).insertAdjacentHTML('afterend',`<button id="toggleReady" aria-pressed="${on}" class="${on?'':'primary'}">${on?'Mark Not Ready':'Ready'}</button>`);
    $('#toggleReady',el).onclick=()=>{
      if(!G()&&!sendRaw({t:'act',name:'lobbyReady',args:[MP.readyToken,!on]}))M().toast('Reconnect before marking ready.');
    };
  }
  $('#mpCopy', el).onclick = () => { const i = $('#mpLink', el); i.select(); navigator.clipboard?.writeText(i.value).catch(() => {}); M().toast('Join link copied.'); };
}
function localStaged() { const S = A().store; return S.seats.map(id => S.characters.find(c => c.id === id)).filter(Boolean); }
function remoteChars() {
  if (!MP.active || !roster) return [];
  return roster.staged.filter(s => s.nick !== me.nick).flatMap(s => s.chars.map(c => ({ ...c, id: `r_${s.nick}_${c.id}`, owner: s.nick, remoteOf: s.nick })));
}
MP.extraChars = () => remoteChars();
MP.tavernNick = () => me?.nick;
MP.chairs = [];
MP.placeChairs = seats => {
  if (MP.role !== 'dm') return;
  MP.chairs = seats;
  sendSetup();
};
// Lobby assignments are keyed by seat, never by player. A nickname can hold several seats.
// The host validates each player's ready signal against their current set of heroes.
const ready=new Set(),reviews=new Map();
function refreshReviews(){
  const party=roomParty();
  for(const m of roster?.members||[]){
    const heroes=party.filter(c=>controller(c)===m.nick);
    if(m.role==='dm'||!m.online||!heroes.length){
      reviews.delete(m.nick);ready.delete(m.nick);continue;
    }
    const key=JSON.stringify(heroes.map(c=>[c.id,c.name,c.style,c.level,c.equipment,c.abilities,c.spells,c.powerups]));
    if(reviews.get(m.nick)?.key!==key){
      ready.delete(m.nick);
      reviews.set(m.nick,{key,token:crypto.randomUUID()});
    }
  }
}
function updateReady(m){
  const review=reviews.get(m.from);
  if(G()||!review||review.token!==m.args?.[0]||typeof m.args[1]!=='boolean')return;
  if(m.args[1])ready.add(m.from);else ready.delete(m.from);
  sendSetup();drawRoom();
}
const controllers=new Map();
let offer=null;
const host=()=>MP.active && MP.role==='dm';
const roomParty=()=>[...localStaged(),...remoteChars()];
MP.controllerName=c=>controller(c)||'NPC';
const defaultController=c=>c.control==='npc'?null:(c.remoteOf||me.nick);
const controller=c=>controllers.has(c.id)?controllers.get(c.id):defaultController(c);
MP.reserved=id=>host()&&(!!controllers.get(id)||offer?.id===id);
MP.forAdventure=c=>{
  if(!host())return c;
  const nick=controller(c);
  return {...c,owner:nick||me.nick,control:nick?'user':'npc'};
};
MP.pendingOffer=()=>host()&&!!offer;
function rosterSummary(){
  return roomParty().map(c=>({id:c.id,name:c.name,style:c.style,level:c.level,classCard:c.classCard,nick:controller(c)}));
}
function syncAssignments(){
  if(!host()||G())return;
  const ids=new Set(roomParty().map(c=>c.id));
  for(const id of controllers.keys())if(!ids.has(id))controllers.delete(id);
  if(offer){
    const c=roomParty().find(h=>h.id===offer.id);
    if(!c||c.name!==offer.name||c.classCard!==offer.card||
      JSON.stringify([c.equipment,c.abilities,c.spells,c.powerups])!==JSON.stringify(offer.groups))offer=null;
  }
  refreshReviews();
  drawRoom();
  sessionStorage.setItem(KEYT(code)+'.controls',JSON.stringify([...controllers]));
  sendSetup();
  if($('#controllers'))drawControllers();
}
function chooseController(c,nick){
  if(!host()||G())return;
  controllers.set(c.id,nick);
  syncAssignments();
  M().showLobby();
}
function offerHero(c,nick){
  if(!host()||G())return;
  if(!nick||nick===me.nick)return chooseController(c,nick);
  if(!roster.members.some(m=>m.online&&m.nick===nick))return;
  offer={id:c.id,to:nick,nonce:crypto.randomUUID(),name:c.name,style:c.style,card:c.classCard,
    stats:M().heroStats(c),groups:[c.equipment,c.abilities,c.spells,c.powerups]};
  sendSetup();drawControllers();
}
function answerOffer(m){
  if(!host()||G())return;
  if(!offer||m.from!==offer.to||m.args?.[0]!==offer.nonce)return;
  const old=offer;
  offer=null;
  const c=roomParty().find(c=>c.id===old.id);
  if(c&&m.args[1]===true)chooseController(c,old.to);
  else {sendSetup();drawControllers();}
  M().toast(old.to+(m.args[1]===true?' accepted ':' declined ')+old.name+'.');
}
function receiveOffer(o){
  const previous=$('#heroOffer');
  if(previous && previous.dataset.nonce===o?.nonce)return;
  previous?.remove();
  if(G()||!o||o.to!==me.nick)return;
  const dlg=document.createElement('dialog');
  dlg.id='heroOffer';dlg.dataset.nonce=o.nonce;dlg.className='party-picker quick-play';
  const statNames={life:'Life',speed:'Speed',tough:'Toughness',atk:'Attack',res:'Resilience',skill:'Skill'};
  const names=['Equipment','Abilities','Spells','Power-Ups'];
  dlg.innerHTML=`<h2>Play ${esc(o.name)}?</h2><p>The DM is offering you this ${esc(o.style)} for this adventure. Your catalog stays unchanged.</p>
    <details open><summary>View character</summary>
    <img class="offer-card" alt="${esc(o.style)}" src="${esc(M().CARD[o.card]?.img)}">
    <p>${Object.entries(o.stats).map(([k,v])=>esc(statNames[k]||k)+' '+esc(v)).join(' · ')}</p>
    <dl>${o.groups.map((ids,i)=>ids?.length?`<dt>${names[i]}</dt><dd>${M().groupedNames(ids,id=>esc(M().CARD[id]?.name||id))}</dd>`:'').join('')}</dl></details>
    <footer><button id="declineHero">Decline</button><button class="primary" id="acceptHero">Accept</button></footer>`;
  const reply=yes=>{
    if(sendRaw({t:'act',name:'controllerReply',args:[o.nonce,yes]}))dlg.remove();
    else M().toast('Reconnect before replying.');
  };
  dlg.oncancel=e=>{e.preventDefault();reply(false);};
  $('#acceptHero',dlg).onclick=()=>reply(true);
  $('#declineHero',dlg).onclick=()=>reply(false);
  document.body.append(dlg);dlg.showModal();
}
MP.manage=()=>{
  if(!host()||G()||$('#controllers'))return;
  const dlg=document.createElement('dialog');
  dlg.id='controllers';dlg.className='party-picker quick-play';
  dlg.onclose=()=>dlg.remove();
  document.body.append(dlg);drawControllers();dlg.showModal();
};
function drawControllers(){
  const dlg=$('#controllers');if(!dlg)return;
  const seats=roomParty();
  const options=[null,me.nick,...(roster?.members||[]).filter(m=>m.role!=='dm'&&m.online).map(m=>m.nick)];
  dlg.innerHTML=`<h2>Party control</h2><p>${seats.length?'Choose who plays each hero. Players can accept multiple heroes.':'Seat a hero from the catalog or generate a party first.'}</p>
    ${seats.map((c,i)=>{
      const who=controller(c);
      return `<div class="roll-row"><img src="${esc(M().CARD[c.classCard]?.portrait||M().CARD[c.classCard]?.img)}" alt="">
      <span><b>${esc(c.name)}</b><br>${esc(c.style)}</span>
      <select aria-label="Controller for ${esc(c.name)}" data-controller="${i}" ${offer?'disabled':''}>
        ${options.includes(who)?'':`<option selected disabled>${esc(who)} (offline)</option>`}
        ${options.map((nick,j)=>`<option value="${j}" ${who===nick?'selected':''}>${j===0?'NPC':j===1?'DM · '+esc(nick):esc(nick)}</option>`).join('')}
      </select></div>`;
    }).join('')}
    ${offer?`<p>Waiting for ${esc(offer.to)} to accept ${esc(offer.name)}.</p><button id="cancelOffer">Withdraw offer</button>`:''}
    <footer><button id="controlDone" class="primary">Done</button></footer>`;
  $$('[data-controller]',dlg).forEach(el=>el.onchange=()=>offerHero(seats[+el.dataset.controller],options[+el.value]));
  if(offer)$('#cancelOffer',dlg).onclick=()=>{offer=null;sendSetup();drawControllers();};
  $('#controlDone',dlg).onclick=()=>dlg.close();
}

function syncJoinBtn() {
  const b = $('#joinTable'); if (!b) return;
  const n = localStaged().length + remoteChars().length;
  b.disabled = !n || n > window.CONFIG.maxHeroes;
  b.textContent = n > window.CONFIG.maxHeroes ? 'Remove extra heroes to start' : n ? `Start Adventure (${n} hero${n > 1 ? 'es' : ''} + DM)` : 'Start Adventure';
}

// ---------- DM: send the game to the players (each sees only their own cards) ----------
const bodyCls = () => { if (!MP.active) return; document.body.classList.add('mp'); document.body.classList.toggle('mp-player', !!MP.remote); };   // app.js resets body.className on every screen
MP.onRender = () => { bodyCls(); if(MP.remote)bar(); if (!MP.active || MP.role !== 'dm') return; clearTimeout(renderTimer); renderTimer = setTimeout(() => publish(false), 40); checkOffline(); };
function publish(phaseChanged) {
  const g = G(); const phase = g ? 'table' : 'lobby';
  if (!g) { if (sentPhase !== 'lobby') sendRaw({ t: 'state', phase: 'lobby', per: {}, pub: null, full: null, phaseChanged: true }); sentPhase = 'lobby'; return; }
  const snap = M().snapshotGame(g), txt = JSON.stringify(snap), undoTop = (M().UNDO.stack[M().UNDO.stack.length - 1] || {}).label || '';
  const nicks = (roster?.members || []).filter(m => m.role !== 'dm').map(m => m.nick);
  const per = {};
  for (const nick of nicks) {
    const s = JSON.parse(txt);
    const heroes = Array.isArray(s.state.heroes) ? s.state.heroes : s.state.heroes.$arr;
    heroes.forEach(h => { if (h && (h.owner !== nick || h.control==='npc')) { ['hand', 'deck'].forEach(k => { const cards=h[k]?.$arr||h[k]; if(Array.isArray(cards)) cards.fill('hidden'); }); } });
    s.mp = { undoTop, dm: me.nick, you: nick };
    per[nick] = s;
  }
  sendRaw({ t: 'state', phase, per, pub: null, full: snap, phaseChanged: phaseChanged || sentPhase !== phase });
  sentPhase = phase;
}
function kickAI() {
  const g = G(), u = M().current(); if (!g || g.phase !== 'battle' || g.over || !u) return;
  if (u.side === 'pc' && u.control === 'npc') M().autoHeroTurn(u); else if (u.side === 'npc' && g.dmMode === 'auto') M().autoMonsterTurn(u);
}

// ---------- DM: run a player's action (only for their own hero, on its turn) ----------
const ownerOf = u => u ? (u.comp ? M().byId(u.ownerId)?.owner : u.owner) : null;
async function runAct(m) {
  const g = G(), from = m.from, deny = msg => sendRaw({ t: 'toast', to: from, msg });
  if (!g) return deny('No battle is running.');
  if (M().paused()) return deny('The DM paused the battle.');
  const fn = M().MP_ACTIONS[m.name]; if (!fn) return deny('Unknown action.');
  const args = (m.args || []).map(a => a && typeof a === 'object' && a.u ? M().byId(a.u) : a);
  const cu = M().current();
  if (m.name === 'renameHero') { if (ownerOf(args[0]) !== from) return deny('Not your hero.'); return fn(...args); }
  if (g.phase === 'setup') { if (m.name !== 'tryMove' || ownerOf(args[0]) !== from) return deny('Wait for the DM to start the battle.'); const err = fn(...args); if (err) deny(err); M().renderTable(); return; }
  if (g.over) return deny('The battle is over.');
  if (!cu || cu.side !== 'pc' || cu.owner !== from || cu.control === 'npc') return deny("It isn't your turn.");
  if (g.busy || g.aiTurn) return deny('Wait: something is still resolving.');
  if (args[0] && args[0].side && ownerOf(args[0]) !== from) return deny('Not your hero.');
  if (m.name === 'doUndo') { const top = (M().UNDO.stack[M().UNDO.stack.length - 1] || {}).label; if (top !== `move ${cu.name}`) return deny('You can only take back a move, before anything else happens.'); return fn(); }
  if (m.name === 'selectFor' || m.name === 'setAtkTarget' || m.name === 'setAtkWeapon') return M().askAs(cu, () => fn(...args));
  if (m.name === 'tryMove' && !m.label && args[0]) m.label = `move ${args[0].name}`;   // a move is always undoable (take-back)
  let pushed = false; if (m.label) pushed = M().pushUndo(m.label, m.name === 'tryMove');
  const r = await M().askAs(cu, () => fn(...args));
  if (m.name === 'tryMove' && typeof r === 'string') { deny(r); if (pushed) M().UNDO.stack.pop(); M().renderTable(); }
  M().renderTable();   // always re-publish after a player's action (some actions don't redraw on their own)
}

// ---------- player: send actions, show the DM's game ----------
const enc = a => a && typeof a === 'object' && a.side && a.id ? { u: a.id } : a;
MP.send = (name, args) => {
  const g = G(); const label = MP.lastLabel || ''; MP.lastLabel = '';
  const PR = M().PICK.react; if (name === 'tryMove' && PR && args[0] && args[0].id === PR.id) { const to = args[1] || {}, p = PR.cells.find(x => x.c === to.c && x.r === to.r); if (!p) return `${PR.label}: pick one of the highlighted spaces.`; M().endPick('react', p); return null; }
  if (name === 'selectFor' && args[0]) { const UI = M().UI; if (args[1]) UI.sel[args[0].id] = args[1]; else delete UI.sel[args[0].id]; M().renderTable(); }
  if (name === 'pressAttack' && args[0] && g) { const UI = M().UI, s = UI.sel[args[0].id]; if (s && s.kind === 'spell') delete UI.sel[args[0].id]; else UI.armed[args[0].id] = `${g.round}:${g.turn}`; M().renderTable(); }
  if (!sendRaw({ t: 'act', name, args: args.map(enc), label })) M().toast('Not connected to the table: reconnecting…');
  return undefined;
};
let lastSnapMp = null, lastTurnKey = null;
function applyState(snap) {
  if (!snap) { pending=null; window.NARR?.stop(); if (G()) { M().setG(null); M().showLobby(); } return; }
  if (holdState && holdState(snap)) return;   // M3: let the walk / attack animation finish first
  $('#heroOffer')?.remove();
  const wasTable = !!G();
  try { M().restoreGame(snap); } catch (e) { M().toast(e.message); return; }
  lastSnapMp = snap.mp || null;
  M().renderTable();
  const g = G(), cu = M().current(), tk = g && `${g.round}:${g.turn}`;
  if (cu && cu.side === 'pc' && cu.owner === me.nick && cu.control !== 'npc' && tk !== lastTurnKey && g.phase === 'battle') M().toast(`Your turn: ${cu.name}.`);
  lastTurnKey = tk;
  if (!wasTable) window.scrollTo(0, 0);
  bar();
}
MP.viewer = () => {
  if (!MP.remote || !me) return null;
  const g = G(); if (!g) return null;
  const mine = g.heroes.filter(h => h.owner === me.nick && h.control!=='npc');
  const cu = M().current();
  const h = (cu && mine.includes(cu) && cu) || mine.find(x => x.id === M().VIEW.last) || mine[0];
  if (h) { M().VIEW.last = h.id; return { kind: 'hero', id: h.id }; }
  return { kind: 'hero', id: g.heroes[0]?.id };   // a spectator: hero view (no DM information)
};
MP.isRemoteHero = h => !!(MP.active && MP.role === 'dm' && h && h.owner && me && h.owner !== me.nick && (roster?.members || []).some(m => m.nick === h.owner && m.role !== 'dm'));

// ---------- questions for a player's hero go to that player's device ----------
MP.routeAsk = (who, title, body, buttons) => {
  if (!MP.active || MP.role !== 'dm' || MP.bypassAsk) return null;
  const h = who && who.side === 'pc' ? who : null;
  if (!h || !MP.isRemoteHero(h) || h.control === 'npc') return null;
  const id = ++pid;
  return new Promise(res => {
    asks[id] = { res, buttons, nick: h.owner, title, body };
    sendRaw({ t: 'prompt', to: h.owner, pid: id, title, body, buttons: buttons.map(b => ({ label: b.label, cls: b.cls || '' })) });
    waitChip();
  });
};
MP.clearBattlePrompts=()=>{
  for(const id of Object.keys(asks)){
    sendRaw({t:'unprompt',to:asks[id].nick,pid:+id});
    delete asks[id];
  }
  waitChip();
};
MP.resumeAnswer=()=>{
  for(const [id,q] of Object.entries(asks)){
    const m=q.pendingAnswer;
    if(!m) continue;
    delete asks[id];waitChip();
    q.res(q.pick ? checkPick(q,m.v) : (q.buttons[m.i] || q.buttons[0]).value);
  }
};
function waitChip() {
  $('#mpWait')?.remove(); const open = Object.entries(asks); if (!open.length) return;
  const [id, q] = open[0];
  const d = document.createElement('div'); d.id = 'mpWait'; d.className = 'mpwait';
  d.innerHTML = `⏳ Waiting for <b>${esc(q.nick)}</b>: ${q.title} <button class="small" id="mpAnswerFor">${q.pick ? 'Pick for them' : 'Answer for them'}</button>`;
  document.body.appendChild(d);
  if (q.pick) { $('#mpAnswerFor').onclick = () => { if (!asks[id]) return; delete asks[id]; sendRaw({ t: 'unprompt', to: q.nick, pid: +id }); waitChip(); q.res(autoPick(q)); }; return; }
  $('#mpAnswerFor').onclick = async () => { MP.bypassAsk = true; let v; try { v = await M().ask(q.title, q.body, q.buttons); } finally { MP.bypassAsk = false; }
    if (asks[id]) { delete asks[id]; sendRaw({ t: 'unprompt', to: q.nick, pid: +id }); waitChip(); q.res(v); } };
}
function showPrompt(q) {
  $(`.modal-back[data-pid="${q.pid}"]`)?.remove();
  const m = M().modal(`<h3>${q.title}</h3><div class="ask-body">${q.body}</div><div class="btnrow">${q.buttons.map((b, i) => `<button class="${esc(b.cls)}" data-i="${i}">${b.label}</button>`).join('')}</div>`, 'ask');
  m.dataset.pid = q.pid;
  $$('button[data-i]', m).forEach(b => b.onclick = () => { m.remove(); sendRaw({ t: 'answer', pid: q.pid, i: +b.dataset.i }); });
}

// ---------- DM: a player is offline on their turn: wait, computer plays, or skip ----------
function checkOffline() {
  $('#mpOffline')?.remove();
  const g = G(); if (!MP.active || MP.role !== 'dm' || !g || g.phase !== 'battle' || g.over) return;
  const cu = M().current(); if (!cu || cu.side !== 'pc' || !MP.isRemoteHero(cu) || cu.control === 'npc') return;
  const mm = (roster?.members || []).find(m => m.nick === cu.owner); if (!mm || mm.online) return;
  const tk = `${g.round}:${g.turn}`; if (dismissedTurn === tk) return;
  const d = document.createElement('div'); d.id = 'mpOffline'; d.className = 'mpwait warn';
  d.innerHTML = `📴 <b>${esc(cu.owner)}</b> is offline on ${esc(cu.name)}'s turn. <button class="small" data-off="wait">Wait</button> <button class="small" data-off="ai">🤖 Computer plays</button> <button class="small" data-off="skip">Skip turn</button>`;
  document.body.appendChild(d);
  $$('[data-off]', d).forEach(b => b.onclick = async () => { d.remove(); const k = b.dataset.off;
    if (k === 'wait') { dismissedTurn = tk; return; }
    if (k === 'skip') { dismissedTurn = tk; await M().MP_ACTIONS.endTurn(); return; }
    if(g.busy||g.aiTurn||g.atk||Object.keys(asks).length||Object.values(M().PICK).some(Boolean)){
      M().toast('Finish the active choice first.');checkOffline();return;
    }
    cu.offlineCover=true;
    cover(cu,'npc');M().renderTable();await M().autoHeroTurn(cu); });
}
// Offline cover never changes the assigned owner. Finish the AI turn before resuming.
function cover(hero,mode){
  hero.control=mode;
  for(const c of G().comps||[])if(c.ownerId===hero.id)c.control=mode;
}
function handBack(nick){
  const g=G();
  if(!g||g.over||!host())return;
  for(const h of g.heroes){
    if(!h.offlineCover||h.owner!==nick||(M().current()===h&&g.aiTurn))continue;
    delete h.offlineCover;
    cover(h,'user');
    M().toast(nick+' is back and controls '+h.name+'.');
    M().renderTable();
  }
}
MP.returnOnlineHeroes=()=>{
  if(host())for(const m of roster?.members||[])if(m.online)handBack(m.nick);
};

// ---------- the small status bar (code, who is online, take back) ----------
function bar() {
  let b = $('#mpBar'); if (!MP.active) { b?.remove(); return; }
  if (!b) { b = document.createElement('div'); b.id = 'mpBar'; document.body.appendChild(b); }
  const on = (roster?.members || []).filter(m => m.online).length, all = (roster?.members || []).length;
  const g = G(), cu = g && M().current();
  const canTake = MP.remote && g && cu && cu.owner === me?.nick && lastSnapMp && lastSnapMp.undoTop === `move ${cu.name}`;
  b.innerHTML = `<span title="Table code">🌐 <b>${esc(code)}</b></span> <span class="${ws && ws.readyState === 1 ? '' : 'err'}">${ws && ws.readyState === 1 ? `${on}/${all} online` : 'reconnecting…'}</span> · <span>${esc(me?.nick || '')}${MP.role === 'dm' ? ' (DM)' : ''}</span>${canTake ? ' <button class="small" id="mpTakeBack" title="Take back your last move (before anything else happens)">↶ Take back move</button>' : ''}`;
  const mine=MP.remote&&g?g.heroes.filter(h=>h.owner===me.nick&&h.control!=='npc'):[];
  if(mine.length>1&&!mine.includes(cu)){
    const sel=document.createElement('select');
    sel.id='myHeroes';sel.setAttribute('aria-label','View my hero');
    for(const h of mine)sel.add(new Option(h.name,h.id,false,h.id===M().VIEW.last));
    sel.onchange=()=>{M().VIEW.last=sel.value;M().renderTable();};
    b.append(sel);
  }
  const tb = $('#mpTakeBack', b); if (tb) tb.onclick = () => MP.send('doUndo', []);
}

// ======================= M3 =======================
// ---------- map picks (reaction moves, area spots, snares) on the player's own device ----------
const label = (kind, d) => kind === 'react' ? d.label : `${(M().CARD[d.id] || {}).name || 'Area'}: place the area`;
MP.routePick = (kind, data) => {
  if (!MP.active || MP.role !== 'dm') return null;
  const h = M().byId(kind === 'react' ? data.id : data.h);
  if (!h || h.side !== 'pc' || !MP.isRemoteHero(h) || h.control === 'npc') return null;
  const mm = (roster?.members || []).find(m => m.nick === h.owner); if (!mm || !mm.online) return null;   // offline: the DM picks on this screen
  const id = ++pid;
  return new Promise(res => {
    asks[id] = { res, pick: true, kind, data, nick: h.owner, title: esc(label(kind, data)) };
    const d2 = { ...data, centres: (data.centres || []).map(x => ({ c: x.c, r: x.r })) };
    sendRaw({ t: 'prompt', to: h.owner, pid: id, pick: { kind, data: d2 } });
    waitChip(); M().toast(`${h.owner} is picking a space for ${h.name}…`);
  });
};
const same = (a, b) => a && b && a.c === b.c && a.r === b.r;
function checkPick(q, v) {   // the DM checks the player's answer against the offered spaces
  const d = q.data;
  if (q.kind === 'react' && d.stag==='move' && v?.stay) return {stay:true};
  if (q.kind === 'react') return (v && d.cells.find(x => same(x, v))) || d.auto || null;
  if (!v) return null;   // Cancel
  if (d.shape && d.shape.kind === 'self') return d.at;
  if (Array.isArray(v.ids)) { const ids = v.ids.filter(i => M().byId(i)).slice(0, 1 + (d.shape.jumps || 0)); return ids.length ? { ids } : null; }
  return d.centres.some(x => same(x, v)) ? { c: v.c, r: v.r } : null;
}
autoPick = q => { if (q.kind === 'react') return q.data.auto || null; const a = M().autoArea(M().byId(q.data.h), q.data.id); return a ? a.at : null; };
showPick = m => {
  const { kind, data } = m.pick, P = M().PICK;
  P[kind] = { ...data, pid: m.pid, res: v => { sendRaw({ t: 'answer', pid: m.pid, v: v || null }); setTimeout(() => M().renderTable(), 0); } };
  M().renderTable(); M().toast(kind === 'react' ? `${data.label}: pick a highlighted space.` : `${label(kind, data)}.`);
};

// ---------- the DM's animations and narrator lines replayed on the players' devices ----------
MP.fx = (k, a) => { if (MP.active && MP.role === 'dm') sendRaw({ t: 'fx', fx: [k, a] }); };
if (window.NARR && NARR.say) { const say0 = NARR.say; MP.say0 = say0;
  NARR.say = (key, vars, extra) => { if (MP.active && MP.role === 'dm') sendRaw({ t: 'fx', fx: ['say', [key, vars || {}, extra || {}]] }); return say0(key, vars, extra); }; }
let hold = 0, holdUntil = 0, pending; const HOLD_MAX = 2500;
holdState = snap => { if (hold > 0 || Date.now() < holdUntil) { pending = { snap }; setTimeout(flush, Math.min(HOLD_MAX, Math.max(30, holdUntil - Date.now()))); return true; } return false; };
const flush = () => { if (!pending || hold > 0 || Date.now() < holdUntil) { if (pending) setTimeout(flush, 60); return; } const p = pending; pending = null; applyState(p.snap); };
const holdFor = ms => { holdUntil = Math.max(holdUntil, Date.now() + Math.min(HOLD_MAX, ms || 0)); };
MP.fxSeen = { n: 0, kinds: {} };
playFx = async ([k, a]) => {
  MP.fxSeen.n++; MP.fxSeen.kinds[k] = (MP.fxSeen.kinds[k] || 0) + 1;
  if (k === 'say') { if (MP.say0) MP.say0(a[0], a[1], a[2]); return; }
  if (!G()) return;
  const u = id => M().byId(id);
  try {
    if (k === 'atk') { const ms = M().animateAttack(u(a[0]), u(a[1]), a[2]); holdFor((ms || 0) + 120); }
    else if (k === 'hurt' && u(a[0])) M().flashHurt(u(a[0]));
    else if (k === 'miss' && u(a[0])) { M().missPuff(u(a[0])); holdFor(700); }
    else if (k === 'walk') { const m = u(a[0]), pts = a[1]; if (!m || !pts || pts.length < 2) return;
      const end = pts[pts.length - 1]; m.c = end.c; m.r = end.r; M().WALK[m.id] = pts;
      hold++; try { await M().playWalk(m); } finally { hold--; } }
  } catch (e) { console.warn('fx', k, e); }
};

// ---------- the map and encounter setup is shared by the whole table ----------
allowSetup = true;   // the host can lock it (checkbox in the room panel)
setupKey = () => { const S = A().store; return JSON.stringify({ mapId: S.mapId || null, pool: S.pool || null, encMode: S.encMode || null, dmMode: S.dmMode || null, custom: S.custom || null }); };
sendSetup = () => { if (!MP.active || MP.role !== 'dm') return; lastSetup = setupKey(); sendRaw({ t: 'setup', setup: { ...JSON.parse(lastSetup), allow: allowSetup, chairs: MP.chairs, offer, seats:rosterSummary(), ready:[...ready], reviews:[...reviews].map(([nick,r])=>[nick,r.token]) } }); };
MP.onSave = () => {
  if (!MP.active || applying) return; const k = setupKey(); if (k === lastSetup) return;
  if (MP.role === 'dm') { sendSetup(); return; }
  if (!allowSetup) { const o = JSON.parse(lastSetup); applySetup(o); M().toast('The host has locked the map and encounter.'); return; }
  const S = JSON.parse(k); delete S.dmMode; lastSetup = k; sendRaw({ t: 'setreq', setup: S });
};
let applying = false;
applySetup = (o, fromPlayer) => {
  if (!o) return; const S = A().store;
  if(MP.remote&&Array.isArray(o.seats)){
    MP.seatInfo=o.seats;
    ready.clear();
    for(const nick of o.ready||[])ready.add(nick);
    MP.readyToken=new Map(o.reviews||[]).get(me.nick);
    receiveOffer(o.offer);
    const {ready:states,reviews:tokens,offer:invite,seats,...config}=o;
    const key=JSON.stringify(config);
    if(key===MP.roomConfig && setupKey()===lastSetup){drawRoom();return;}
    MP.roomConfig=key;
  }
  if (MP.remote && Array.isArray(o.chairs)) MP.chairs = o.chairs.slice(0, 6);
  if (MP.remote && 'allow' in o) allowSetup = o.allow !== false;
  applying = true;
  try { ['mapId', 'pool', 'encMode', 'custom'].forEach(k => { if (k in o) S[k] = o[k]; }); if (!fromPlayer && 'dmMode' in o && o.dmMode) S.dmMode = o.dmMode; M().save(); } finally { applying = false; }
  lastSetup = setupKey();
  if (MP.role === 'dm') sendSetup();
  refreshSetup();
};
function refreshSetup() {
  const b = document.body.classList;
  if (G() && b.contains('table')) return;   // a battle is running: the next battle uses it
  if (b.contains('dmsetup')) { M().showDmSetup(); return; }
  if (b.contains('lobby')) { const y = window.scrollY; M().showLobby(); window.scrollTo(0, y); return; }
  M().lobbyBg();
}
function lobbyBudget() {
  const el = $('#lobbyBudget'); if (!el || !el.parentElement) return; const PI = M().partyInfo();
  el.parentElement.innerHTML = `Monsters (EP budget = ${PI.n || 0} PCs × (Level ${PI.lvl} + ${window.CONFIG.epBudgetLevelAdd ?? 2}) = <b id="lobbyBudget">${PI.budget}</b>)`;
}
lockPanel = () => {   // players: the DM panel works for map and encounter when the host allows it; Auto/Human DM and starting stay with the host
  const dm = $('.dmpanel'); if (!dm || !MP.remote) return;
  $$('select, button', dm).forEach(e => { if (e.closest('#mpRoom')) return; if (e.closest('#dmToggle') || !allowSetup) e.disabled = true; });
  let n = $('#mpSetupNote', dm); if (!n) { n = document.createElement('p'); n.id = 'mpSetupNote'; n.className = 'muted small'; dm.appendChild(n); }
  n.textContent = allowSetup ? 'Anyone at the table can change the map and the encounter; the host picks Auto or Human DM and starts the battle.' : 'The host has locked the map and the encounter.';
};
MP.afterDmSetup = () => { bodyCls(); if(host()&&!G()&&sentPhase==='table'){ready.clear();reviews.clear();publish(true);syncAssignments();} if (!MP.remote) return; $('#encUse')?.remove();
  if (!allowSetup) { $$('.dm-grid button, .dm-grid select, .dm-grid input').forEach(e => { if (!/dmBack/.test(e.id)) e.disabled = true; }); } };
hostAllowBox = () => MP.role === 'dm' ? `<label class="small mpallow"><input type="checkbox" id="mpAllow" ${allowSetup ? 'checked' : ''}> Players may change the map and encounter</label>` : '';
wireAllow = el => { const c = $('#mpAllow', el); if (c) c.onchange = () => { allowSetup = c.checked; sendSetup(); }; };
})();
