/* Adventures Inc — game table (v1.10). Plain JS, no build step. */
(() => {
'use strict';
const C = window.CONFIG, FX = window.CARD_FX;
// v1.8: every Basic map from maps/maps_catalog.csv (js/maps.js, tools/build_maps.py); the 3 old ids are kept (same pictures)
if (Array.isArray(window.MAPS_CATALOG) && window.MAPS_CATALOG.length) C.maps = window.MAPS_CATALOG.map(m => ({ ...m }));
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// ---- M1 (multiplayer plan §4.4): ONE dice function for every game random number. Unseeded it uses Math.random (hot-seat, and
// the e2e tests that stub Math.random); DICE.seed(n) makes a game reproducible (mulberry32), e.g. one seed per room. ----
const DICE = { fn: null, state: null,
  seed(n) { let a = (n >>> 0) || 1; DICE.state = a; DICE.fn = () => { a = (a + 0x6D2B79F5) >>> 0; DICE.state = a; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; },
  unseed() { DICE.fn = null; DICE.state = null; } };
const rnd = () => (DICE.fn ? DICE.fn() : Math.random());
const roll = (n = 6) => 1 + Math.floor(rnd() * n);
const shuffle = a => { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const MP = window.MP || { remote: false };   // multiplayer hooks (js/net.js); inactive in hot-seat play
// Each wait belongs to one battle. Never let a stopped fight wake up in a new one.
const battleWaits = new Set();
let pausedBattle = null;
const battleWait = schedule => new Promise(resolve => {
  const game=G;
  const wait={game,finish(){
    if (!battleWaits.has(wait)) return;
    if (pausedBattle===game && game) { wait.ready=true; return; }
    battleWaits.delete(wait);
    if (G===game) resolve();
  }};
  battleWaits.add(wait);
  wait.timer=schedule(wait.finish);
});
const sleep = ms => battleWait(done=>setTimeout(done,ms));
function stopBattle(leave=true) {
  if (!G || MP.remote) return;
  for (const wait of battleWaits) clearTimeout(wait.timer);
  battleWaits.clear();
  MP.clearBattlePrompts?.();
  window.NARR?.stop();
  $('#fxLayer')?.replaceChildren();
  $$('.modal-back,.toast,#battlePause').forEach(el=>el.remove());
  for (const k of Object.keys(PICK)) PICK[k]=null;
  for (const cache of [WALK,HURT]) for (const k of Object.keys(cache)) delete cache[k];
  HOLD.n=0; HOLD.downs.length=0; AI_ACTOR=ASK_FOR=null;
  UI.sel={}; UI.armed={};
  VIEW.pin=VIEW.temp=VIEW.last=null;
  UNDO.stack=[]; UI.dmPop=UI.dmTarget=null;
  pausedBattle=null;
  if (!leave) {
    delete G.aiPlay;
    G.busy=false; G.aiTurn=null; G.atk=null; G.over='stopped';
    log('Encounter stopped by the DM.', 'sys', {b:'Encounter stopped by the DM.'});
    renderTable();
    return;
  }
  G=null;
  showLobby();
}
function pauseBattle(action='pause') {
  if (!G || MP.remote || pausedBattle || G.over || G.phase!=='battle') return;
  pausedBattle=G;
  window.NARR?.stop();
  const running=document.getAnimations().filter(a=>a.playState==='running' && a.effect?.target?.closest?.('#map,#fxLayer,.tray,#aiPlay'));
  running.forEach(a=>a.pause());
  const dialog=document.createElement('dialog');
  dialog.id='battlePause';
  const leave=action==='leave';
  const title=leave?'Leave encounter?':action==='stop'?'Stop all actions?':'Battle paused';
  const message=leave?'Are you sure you want to end this encounter and return to the tavern?':
    'Are you sure you want to stop all current and queued actions? This ends the fight and keeps the board open for review.';
  dialog.innerHTML=`<h2>${title}</h2><p>${message}</p>
    <div class="btnrow"><button class="primary" id="resumeBattle">Resume</button><button class="danger" id="confirmStop">${leave?'Leave Encounter':'Stop'}</button></div>`;
  document.body.appendChild(dialog);
  const resume=()=>{
    dialog.close(); dialog.remove();
    pausedBattle=null;
    running.forEach(a=>{if(a.playState==='paused')a.play();});
    for (const w of battleWaits) if(w.ready)w.finish();
    MP.resumeAnswer?.();
  };
  dialog.oncancel=e=>{e.preventDefault();resume();};
  $('#resumeBattle',dialog).onclick=resume;
  $('#confirmStop',dialog).onclick=()=>stopBattle(leave);
  dialog.showModal();
}
document.addEventListener('keydown',e=>{
  if(pausedBattle){e.stopImmediatePropagation();return;}
  if(!MP.remote && G?.phase==='battle' && !G.over && (e.key==='Pause' || (e.key==='Escape' && !$('.modal-back')))){
    e.preventDefault();pauseBattle();
  }
},true);

// =====================================================================
// v1.7 PACING, ATTACK ANIMATION, NARRATOR
// =====================================================================
const SET = () => (store.settings = Object.assign({ pace: 'normal', narrator: true, voice: '', volume: 0.9 }, store.settings || {}));
const paceKey = () => window.__TEST_PACE || SET().pace;
// ms per Auto DM / NPC action. CONFIG.pace = Slow / Normal / Fast (+ 'test' for the e2e run). Old CONFIG.autoDmDelayMs still wins if a test sets it.
const paceMs = () => C.autoDmDelayMs != null ? C.autoDmDelayMs : (C.pace[paceKey()] ?? C.pace.normal);
const heroPaceMs = () => C.heroAI.delayMs != null ? C.heroAI.delayMs : paceMs();
const narrCap = () => paceKey() === 'test' ? 60 : C.narrator.maxWaitMs;
// v1.14: everyone (DM and players) turns the narrator voice on or off for themselves; saved in this browser
function narrBtn() {
  if (!document.body) return; let b = document.getElementById('narrToggle');
  if (!b) { b = document.createElement('button'); b.id = 'narrToggle'; b.className = 'small narr-toggle';
    b.onclick = () => { const S = SET(); S.narrator = !S.narrator; save(); applySettings(); if (!S.narrator) window.NARR?.stop?.(); toast(S.narrator ? 'Narrator voice on (only on this device).' : 'Narrator voice off (only on this device). Captions still show.'); };
    document.body.appendChild(b); }
  const on = !!SET().narrator; b.textContent = on ? 'Narrator: On' : 'Narrator: Off'; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on);
  b.title = 'Turn the narrator voice on or off for you only (saved in this browser). Captions always show.';
}
function applySettings() {
  const S = SET(); narrBtn(); if (!window.NARR) return;
  NARR.cfg.on = !!S.narrator; NARR.cfg.voice = S.voice || ''; NARR.cfg.volume = +S.volume;
  window.NARR_WAIT_CAP = narrCap(); NARR.captionOnlyMs = Math.min(1600, Math.max(250, paceMs()));
}
// one readable beat: the pace, then wait for the narrator to finish its line (never longer than CONFIG.narrator.maxWaitMs)
async function beat(frac = 1, ms) {
  const npc = current()?.side === 'npc' ? (C.anim.npcPaceFactor || 1) : 1;
  await sleep((ms ?? paceMs()) * frac * npc);
  if (window.NARR) await battleWait(done=>{ NARR.idle(narrCap()).then(done); });
}
// v1.9: ms per hex when an NPC token walks (CONFIG.anim.npcStepMs at Normal pace; scaled with the table speed; off in the e2e 'test' pace)
const walkStepMs = () => paceKey() === 'test' ? 0 : Math.round((C.anim.npcStepMs || 300) * paceMs() / C.pace.normal);
async function playWalk(m) {
  const pts = WALK[m.id]; delete WALK[m.id]; if (!pts || pts.length < 2) return;
  ANIM.walks.push({ id: m.id, steps: pts.length - 1, at: Date.now() });
  const per = combatMotion()?walkStepMs():0; renderTable(); if (!per) return;
  const e = tokEl(m); if (!e || !e.animate) return;
  const kf = pts.map(p => { const q = hexPx(p.c, p.r); return { left: q.x / GR.imgW * 100 + '%', top: q.y / GR.imgH * 100 + '%' }; });
  const ms = per * (pts.length - 1); e.style.transition = 'none'; e.animate(kf, { duration: ms, easing: 'linear' }); await sleep(ms + 40);
}
const ANIM = { n: 0, hurts: [], misses: [], walks: [], last: null };
const WALK = {};   // v1.9: NPC id -> hexes it just walked (played back slowly by playWalk)
const PICK = { react: null, area: null, unit: null };   // v1.9: pending hex choices (kept outside G so undo snapshots stay cloneable)
try { document.documentElement.style.setProperty('--hurt-ms', (C.anim.hurtMs || 1000) + 'ms'); document.documentElement.style.setProperty('--miss-ms', (C.anim.missMs || 950) + 'ms'); } catch (e) { /* no DOM */ }
const HURT = {};
const HOLD = { n: 0, downs: [] };   // during an attack, 'X is down' is narrated after the hit line
function releaseHold() { HOLD.n = Math.max(0, HOLD.n - 1); if (!HOLD.n) HOLD.downs.splice(0).forEach(t => narrate('down', { t })); }
const fxLayer = () => document.getElementById('fxLayer') || (() => { const d = document.createElement('div'); d.id = 'fxLayer'; document.body.appendChild(d); return d; })();
const tokEl = u => u && document.querySelector(`.token[data-tok="${u.id}"]`);
function centerOf(u) { const e = tokEl(u); if (!e) return null; const r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }
// Purely visual. Travel never depends on distance beyond the cap, and outcome
// labels use the actual change in Life, after reactions and damage prevention.
const combatMotion=()=>store.settings?.combatMotion ?? !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const animMs=()=>Math.max(90,Math.min(150,paceMs()*.26));
const arrivals=new WeakMap();
function impactRing(unit,color,delay,duration){
  const box=tokEl(unit)?.getBoundingClientRect();
  if(!box)return;
  const ring=document.createElement('i');
  ring.className='fx-ring '+color;
  Object.assign(ring.style,{left:box.left+'px',top:box.top+'px',width:box.width+'px',height:box.height+'px'});
  fxLayer().append(ring);
  ring.animate([{opacity:0,transform:'scale(.92)'},{opacity:1,transform:'scale(1.07)',offset:.23},
    {opacity:0,transform:'scale(1.35)'}],{duration,delay,fill:'both'}).onfinish=()=>ring.remove();
}
function showOutcome(u,type,value=0,critical=false,blocked=0){
  if(!combatMotion()||!u)return;
  const p=centerOf(u),bounds=$('.center')?.getBoundingClientRect();
  if(!p||!bounds||p.x<bounds.left||p.x>bounds.right||p.y<bounds.top||p.y>bounds.bottom)return;
  const layer=fxLayer(),el=document.createElement('div');
  el.className='fx-result fx-'+type+(critical?' critical':'');
  el.dataset.unit=u.id;
  el.setAttribute('aria-hidden','true');
  if(critical){
    const tag=document.createElement('b');tag.textContent='CRIT';el.append(tag);
  }
  if(type==='block'||blocked>0){
    const guard=document.createElement('span');
    guard.className='fx-guard';
    guard.innerHTML='<svg viewBox="0 0 20 22"><path d="M10 1L19 4V11Q18 17 10 21Q2 17 1 11V4Z"/><path d="M10 4V17Q16 13 16 10V6Z" fill="#17405b"/></svg>';
    if(blocked>0&&type!=='block')guard.append(String(blocked));
    el.append(guard);
  }
  el.append(type==='block'?'Blocked':type==='miss'?'Miss':type==='heal'?'+'+value:'−'+value);
  const active=[...layer.querySelectorAll('.fx-result')].filter(x=>x.dataset.unit===u.id);
  if(active.length>=3)active.shift().remove();
  const lane=[0,1,2].find(i=>active.every(x=>+x.dataset.lane!==i));
  el.dataset.lane=lane;
  layer.append(el);
  const pad=el.offsetWidth/2+4, rise=p.y-bounds.top<135?1:-1;
  el.style.left=Math.max(bounds.left+pad,Math.min(bounds.right-pad,p.x))+'px';
  el.style.top=Math.min(bounds.bottom-44,Math.max(bounds.top+44,p.y+rise*(32+lane*32)))+'px';
  const delay=type==='heal'?0:Math.max(0,(arrivals.get(u)||0)-performance.now());
  if(type==='heal'||type==='block'||critical)impactRing(u,type==='heal'?'restored':type==='block'?'guarded':'struck',delay,245);
  const frame=(y,scale,opacity,offset)=>({opacity,offset,transform:`translate(-50%,calc(-50% + ${rise*y}px)) scale(${scale})`});
  el.animate([frame(0,.75,0,0),frame(3,1.08,1,.12),frame(9,1,1,.64),frame(25,.97,0,1)],
    {duration:critical?680:560,delay,fill:'both',easing:'linear'}).onfinish=()=>el.remove();
}
function outcome(u,type,value,crit,blocked){
  if(!u)return;
  MP.fx?.('outcome',[u.id,type,value,!!crit,blocked]);
  showOutcome(u,type,value,crit,blocked);
}
function damageCue(u,before,crit,mit=[]){
  const lost=before-u.life;
  const prevented=mit.reduce((n,part)=>n+Math.max(0,-part[1]),0);
  outcome(u,lost>0?'damage':'block',lost,crit,prevented);
}

// melee = a short lunge + slash at the target; ranged / spell = a projectile travelling the distance
function animateAttack(a, t, kind) {
  const P = centerOf(a), Q = centerOf(t); ANIM.n++; ANIM.last = { a: a?.id, t: t?.id, kind, at: Date.now() };
  if(!combatMotion())return 0;
  // Use the existing attack broadcast so remote seats replay the same cone.
  if (kind === 'dragonBreath') return animateBreath(a, t, npcModes(a).find(x => x.area === 'cone') || {range:3});
  if (!P || !Q) return 0; // A newly summoned companion may not have a token yet.
  const L = fxLayer(), ms = animMs(), dx = Q.x - P.x, dy = Q.y - P.y, ang = Math.atan2(dy, dx) * 180 / Math.PI;
  const flight=kind==='melee'?ms:Math.min(240,ms+Math.hypot(dx,dy)*.18);
  arrivals.set(t,performance.now()+flight*.85);
  impactRing(a,'attacker',0,220);
  impactRing(t,'target',flight*.55,235);
  if (kind === 'melee') {
    const te = tokEl(a); te?.animate([{ transform: 'translate(-50%,-50%)' }, { transform: `translate(calc(-50% + ${dx * 0.35}px),calc(-50% + ${dy * 0.35}px))` }, { transform: 'translate(-50%,-50%)' }], { duration: ms, easing: 'ease-in-out' });
    const s = document.createElement('div'); s.className = 'fx-slash'; s.style.left = Q.x + 'px'; s.style.top = Q.y + 'px'; L.appendChild(s);
    s.animate([{ opacity: 0, transform: `translate(-50%,-50%) rotate(${ang - 50}deg) scale(.4)` }, { opacity: 1, transform: `translate(-50%,-50%) rotate(${ang + 20}deg) scale(1.1)`, offset: .55 }, { opacity: 0, transform: `translate(-50%,-50%) rotate(${ang + 45}deg) scale(1.2)` }],
      { duration: ms * 1.4, easing: 'ease-out', delay: ms * 0.3 }).onfinish = () => s.remove();
    setTimeout(() => s.remove(), ms * 2 + 400);
  } else {
    const pr = document.createElement('div'); pr.className = 'fx-proj ' + (kind === 'spell' ? 'spell' : 'arrow'); pr.style.left = P.x + 'px'; pr.style.top = P.y + 'px'; L.appendChild(pr);
    const d=flight;
    pr.animate([{ transform: `translate(-50%,-50%) rotate(${ang}deg)`, opacity: .2 }, { transform: `translate(calc(-50% + ${dx}px),calc(-50% + ${dy}px)) rotate(${ang}deg)`, opacity: 1 }], { duration: d, easing: 'cubic-bezier(.3,.1,.6,1)' }).onfinish = () => pr.remove();
    setTimeout(() => pr.remove(), d + 400);
    return d;
  }
  return ms * 1.5;
}
// Short red flash only after Life was lost.
function flashHurt(u) {
  if(!combatMotion())return;
  HURT[u.id] = Date.now() + 260; ANIM.hurts.push({ id: u.id, at: Date.now() });
  const e = tokEl(u); if (e) { e.classList.remove('hurt'); void e.offsetWidth; e.classList.add('hurt'); }
  setTimeout(() => { if (HURT[u.id] && HURT[u.id] <= Date.now()) { delete HURT[u.id]; tokEl(u)?.classList.remove('hurt'); } }, 290);
}
function missPuff(u) {
  ANIM.misses.push({id:u?.id,at:Date.now()});
  showOutcome(u,'miss');
}
const COND_WORDS = { poisoned: n => n ? 'poisoned for '+n+(n===1?' turn':' turns') : 'poisoned', pounced: () => 'pounced upon, minus one Attack', weakened: () => 'weakened, minus one Attack', held: () => 'held fast', pushed: () => 'knocked back', pulled: () => 'dragged off balance', hidden: () => 'hidden from sight' };
function narrate(kind, d) {
  if (!window.NARR || !G) return;
  if (kind === 'attack') {
    const pc = d.a.side === 'pc', k = (pc ? 'pc' : 'npc') + (d.hit ? (d.dmg > 0 ? (d.crit ? 'HitCrit' : 'Hit') : 'HitNoDmg') : 'Miss');
    NARR.say(k, { a: d.a.name, t: d.t.name, d: d.dmg, w: (d.w || (d.ranged ? 'shot' : pc ? 'blade' : 'attack')).toLowerCase() });
  } else if (kind === 'cond') NARR.say(d.t.side === 'pc' ? 'condPc' : 'condNpc', { t: d.t.name, c: (COND_WORDS[d.cond] || (() => d.cond))(d.n) });
  else if (kind === 'down') NARR.say(d.t.side === 'pc' ? 'downPc' : 'downNpc', { t: d.t.name });
  else if (kind === 'dying') NARR.say('dyingPc', { t: d.t.name, n: d.n });
  else if (kind === 'dyingHit') NARR.say('dyingHit', { t: d.t.name });
  else if (kind === 'dead') NARR.say('deadPc', { t: d.t.name });
  else if (kind === 'up') NARR.say('upPc', { t: d.t.name });
  else if (kind === 'legendary') NARR.say('legendary', { a: d.a.name, w: d.w });
  else if (kind === 'end') NARR.say(d.win ? 'victory' : 'defeat', {});
}
// caption on screen for every narrated line
function showCaption(it) {
  let c = document.getElementById('narrCaption');
  if (!c) { c = document.createElement('div'); c.id = 'narrCaption'; document.body.appendChild(c); }
  if (!it) { c.classList.remove('show'); return; }
  c.className = 'show ' + it.mood; c.innerHTML = `<span class="who">Narrator</span> ${esc(it.text)}`;
}
if (window.NARR) { NARR.caption = showCaption; NARR.onVoices = () => { if (document.querySelector('.settings-modal')) openSettings(true); }; }
function openSettings(refresh) {
  const S = SET(); document.querySelector('.settings-modal')?.closest('.modal-back')?.remove();
  const vs = window.NARR ? NARR.voices() : [], cur = window.NARR ? NARR.pick() : null;
  const m = modal(`<h3>⚙ Table settings</h3>
    <label class="set-row">Action speed (Auto DM and NPC heroes)
      <span class="toggle" id="setPace">${['slow', 'normal', 'fast'].map(k => `<button data-pace="${k}" class="${S.pace === k ? 'on' : ''}">${k[0].toUpperCase() + k.slice(1)}</button>`).join('')}</span></label>
    <label class="set-row"><input type="checkbox" id="setMotion" ${combatMotion()?'checked':''}> Combat animations and floating results (this device)</label>
    <label class="set-row"><input type="checkbox" id="setNarr" ${S.narrator ? 'checked' : ''}> Narrator (spoken lines; captions always show)</label>
    <label class="set-row">Voice <select id="setVoice"><option value="">Automatic (${esc(cur?.name || 'none found')})</option>${vs.map(v => `<option value="${esc(v.name)}" ${S.voice === v.name ? 'selected' : ''}>${esc(v.name)} — ${esc(v.lang)}</option>`).join('')}</select></label>
    <label class="set-row">Volume <input type="range" id="setVol" min="0" max="1" step="0.05" value="${S.volume}"></label>
    <div class="muted small" id="setVoiceNow">Speaking with: ${esc(window.NARR ? NARR.voiceName() : 'none')}</div>
    <div class="btnrow"><button id="setTest">▶ Test the narrator</button><button data-close class="primary">Done</button></div>`, 'settings-modal');
  const save_ = () => { store.settings=S; save(); applySettings(); };
  m.querySelector('#setMotion').onchange=e=>{
    S.combatMotion=e.target.checked;save_();
    if(!S.combatMotion){
      $('#fxLayer')?.replaceChildren();
      Object.keys(HURT).forEach(k=>delete HURT[k]);
      $$('.token.hurt').forEach(el=>el.classList.remove('hurt'));
    }
  };
  m.querySelectorAll('[data-pace]').forEach(b => b.onclick = () => { S.pace = b.dataset.pace; save_(); m.querySelectorAll('[data-pace]').forEach(x => x.classList.toggle('on', x === b)); });
  m.querySelector('#setNarr').onchange = e => { S.narrator = e.target.checked; save_(); if (!S.narrator) NARR?.stop(); };
  m.querySelector('#setVoice').onchange = e => { S.voice = e.target.value; save_(); m.querySelector('#setVoiceNow').textContent = 'Speaking with: ' + NARR.voiceName(); };
  m.querySelector('#setVol').oninput = e => { S.volume = +e.target.value; save_(); };
  m.querySelector('#setTest').onclick = () => { NARR?.say('pcHit', { a: 'Gorham', t: 'the Skeleton Archer', d: 1 }); NARR?.say('npcMiss', { a: 'The Skeleton Archer', t: 'Gorham', w: 'short bow' }); };
  m.querySelectorAll('[data-close]').forEach(b => b.onclick = () => m.remove());
  m.onclick = e => { if (e.target === m) m.remove(); };
}
const uid = () => Math.random().toString(36).slice(2, 10);
// v1.10.1: cache-busting for card images (CONFIG.assetVersion), so re-rendered art reloads
const copiesMax = lvl => (C.powerupCopies && C.powerupCopies[lvl]) || 1;   // v1.11: max copies of one power-up card per level
const IMGV = p => {
  if(typeof p!=='string'||!p.startsWith('img/')||p.includes('?'))return p;
  const version=p.startsWith('img/maps/')?'atlas1':window.CONFIG.assetVersion||'0';
  return p+'?v='+version;
};
for (const c of [...Object.values(window.DECKS).flat(), ...(window.NPC_CARDS || []), ...(window.MONSTERS_L1 || [])]) for (const k of ['img', 'imgFull', 'full']) if (c && c[k]) c[k] = IMGV(c[k]);
// Apply the same face before constructing CARD, the NPC index, or any UI.
// The rendered asset is keyed independently of a card's display name.
// Keep the previous illustration as a fallback for a partial deployment.
const studioFallbacks = new Map();
for (const c of [...Object.values(window.DECKS).flat(), ...(window.NPC_CARDS || [])]) {
  const face = window.STUDIO_FACES?.[c.id];
  if (!face) continue;
  const src = face + '?v=1.21.0-studio1';
  if (c.img && c.img.split('?')[0] !== face) studioFallbacks.set(src, c.img);
  c.img = c.imgFull = src;
  if (c.imgCaster) c.imgCaster = src;
  c.hasArt = true;
}
document.addEventListener('error', event => {
  const el = event.target;
  if (el.tagName !== 'IMG') return;
  const failed = el.getAttribute('src');
  const backup = studioFallbacks.get(failed);
  if (!backup || failed === backup) return;
  // A direct cardImg onerror would otherwise overwrite the backup.
  event.stopImmediatePropagation();
  el.src = backup;
}, true);
const CARD = {}; Object.values(window.DECKS).flat().forEach(c => CARD[c.id] = c);
CARD.hidden = { id: 'hidden', name: 'Hidden card', type: 'Power-Up', text: "Another player's card.", img: IMGV(window.CONFIG.deckBacks?.Fighter || 'img/decks/back_fighter.jpg') };   // online tables: other heroes' cards arrive face down
(window.NPC_META?.rulings || []).forEach((r, i, a) => { if (Array.isArray(r) && typeof r[1] === 'string') r[1] = r[1].replace(' that mirrors the hero caster Ranged Attack cantrip (rulebook §13)', ' (rulebook §13)'); });
// Alternate class looks (same card text): e.g. ASN-CLS-01b
Object.values(CARD).filter(c => c.looks).forEach(c => c.looks.slice(1).forEach(id => CARD[id] = { ...c, id, img: IMGV(`img/cards/${id}.jpg`) }));
// Hero cards and circular portraits are separate assets. Keep alternate IDs
// valid for existing characters without changing the deck or combat data.
for (const code of ['ARC','ASN','BAR','BRD','CLR','DRU','PAL','RNG','WAR','WIZ']) {
  const base = CARD[code + '-CLS-01'];
  if (!base) continue;
  for (const id of new Set([base.id, ...(base.looks || [])])) {
    const c = CARD[id];
    if (!c) continue;
    c.img = c.imgFull = IMGV('img/heroes/' + code + '.webp');
    c.portrait = IMGV('img/heroes/' + code + '-token.webp');
  }
}
const heroPortrait = id => CARD[id]?.portrait || IMGV('img/cards/' + encodeURIComponent(id) + '.jpg');
const typeOfStyle = s => Object.keys(C.styles).find(t => C.styles[t].includes(s));
const isPlayable = s => !!((window.DECK_META[s]?.playable ?? window.DECK_META[s]?.complete) && C.playableTypes.includes(typeOfStyle(s)) && !C.forceComingSoon.includes(s));
// The Wolf companion attack works like a weapon. (v1.13 note 8: cantrips are gone, so Casters have no basic attack.)
const VWEAPON = {
  'wolf': { kind: 'melee', companion: 'wolf' },
  'mount': { kind: 'melee', companion: 'mount' },   // v1.19: the Hybrid Mount attacks like the Wolf
};
CARD['wolf'] = { id: 'wolf', name: 'Wolf (companion)', text: 'Melee from the Wolf: 1d6 + 1, 1 Damage. Each turn, even if you attack.' };
CARD['mount'] = { id: 'mount', name: 'Mount (companion)', text: 'Melee from the Mount: 1d6 + 1, 1 Damage. Instead of your attack.' };
const isCompWpn = w => w === 'wolf' || w === 'mount';   // v1.19: companion attacks that stand in for the hero's attack
const STAG_CARD = 'D2-DRU-CMP-01';
CARD[STAG_CARD] = {id:STAG_CARD, name:'Stag', type:'Druid companion', level:1,
  img:IMGV('img/studio-v23/D2-DRU-CMP-01.webp'), flavor:'',
  text:'Place adjacent to the Druid at setup. After the Druid’s turn, move up to 3 hexes, then make one melee attack at +1 for 1 damage.'};
const COMPANIONS = { stag:{name:'Stag',icon:'Stag',life:3,tough:3,speed:3,atk:1,res:1,color:'#966330'}, mount: { name: 'Mount', icon: '🐴', life: 3, tough: 3, speed: 6, atk: 1, color: '#7a5a3a', large: true }, wolf: { name: 'Wolf', icon: '🐺', life: 2, tough: 3, speed: 3, atk: 1, color: '#6b5a3a' }, hawk: { name: 'Hawk', icon: '🦅', life: 1, tough: 4, speed: 5, flies: true, color: '#8a6d1f' } };
const isOnce = id => /once per fight/i.test(CARD[id]?.text || '');
const classCardOf = s => (window.DECKS[s] || []).find(c => c.type === 'Class');
// creature roster (Core Stats "Level 1 NPCs"); `name` = sheet spelling, `display` = typo-fixed label
const MON = {}; window.MONSTERS_L1.forEach(m => MON[m.name] = m);
const NPCC = {}; (window.NPC_CARDS || []).forEach(n => { NPCC[n.id] = n;
  if (n.img) CARD[n.id] = { id: n.id, name: n.name, type: 'NPC · ' + n.creatureType, level: n.level, text: n.text, flavor: n.flavor, img: n.img };
  FX[n.id] = FX[n.id] || { auto: true, note: [n.attackKind === 'melee' ? `${n.attackName}: melee (adjacent).` : n.attackKind === 'ranged' ? `${n.attackName}: ranged, Range ${n.range}.` : `${n.attackName}: Spell Attack, Range ${n.range}; Close Quarters ${C.npc.spellCloseQuarters} while Engaged.`,
    ...n.abilities.map(a => `${parseNpcAbility(a).def.note || 'not automated yet (apply by hand).'}`)].join(' ') }; });
const npcCardOf = name => NPCC[MON[name]?.card];
const monLabel = m => m.display || m.name;
function creatureToken(name) {
  const t = C.creatureTokens?.[name]; if (t) return t;
  let h = 0; for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) % 360;
  return { tag: name.split(/[\s/-]+/).map(w => w[0]).join('').toUpperCase().slice(0, 2), color: `hsl(${h} 45% 32%)` };
}
// Horizontal focus of off-centre subjects in the original bestiary illustrations.
const portraitFocus = {'NPC-01':86,'NPC-02':26,'NPC-04':75,'NPC-05':30,'NPC-11':73,'NPC-14':25,'NPC-20':73,'NPC-22':28,'NPC-26':18,'NPC-29':76};
function portraitStyle(card) {
  const id = card === STAG_CARD ? 'stag' : card;
  if (id !== 'stag' && !Object.hasOwn(NPCC,id)) return '';
  return `background-image:url(${IMGV('img/tokens/bestiary/'+id+'.webp')});background-position:${portraitFocus[id] ?? 50}% center;background-size:cover`;
}
function tokenDisc(name, txt, cls = '') {
  const card = MON[name]?.card;
  return `<span class="ctok ${cls}" title="${esc(name)}" style="--tc:${creatureToken(name).color};${portraitStyle(card)}">${txt ? `<small>${esc(txt)}</small>` : card ? '' : esc(creatureToken(name).tag)}</span>`;
}

// v1.8 map dropdown: every Basic map, grouped by environment (<optgroup>)
function mapOptions() {
  const envs = [...new Set(C.maps.map(m => m.env || 'Maps'))];
  return envs.map(env => `<optgroup label="${esc(env)} (${C.maps.filter(m => (m.env || 'Maps') === env).length})">${C.maps.filter(m => (m.env || 'Maps') === env).map(m => `<option value="${m.id}" ${m.id === store.mapId ? 'selected' : ''}>${esc(m.name)}</option>`).join('')}</optgroup>`).join('');
}
// ---------------- storage ----------------
const KEY = 'adventuresInc.v1';
const store = Object.assign({ players: [], current: null, characters: [], dmMode: 'auto', mapId: C.maps[0].id, pool: Object.keys(C.encounterPools)[0], seats: [], encMode: 'random', custom: { items: [], area: 'east' }, savedEncounters: {}, settings: { pace: 'normal', narrator: true, voice: '', volume: 0.9 } },
  JSON.parse(localStorage.getItem(KEY) || '{}'));
// Upgrade names without changing custom nicknames, map IDs or NPC card IDs.
const oldCreatures = new Map([['Goblin','Skeleton Warrior'],['Hob-Goblin','Skeleton Archer'],
  ['Goblin Mage','Skeleton Mage'],['Goblin Warchief','Skeleton Champion']]);
if (store.pool === 'Goblins (Goblin, Hob-Goblin, Goblin Mage)') store.pool = 'Skeletons';
if (store.pool === 'Basic Goblins only') store.pool = 'Skeleton Warriors only';
for (const enc of [store.custom, ...Object.values(store.savedEncounters || {})]) {
  for (const it of enc?.items || []) if (oldCreatures.has(it.kind)) it.kind = oldCreatures.get(it.kind);
}
// Generated heroes live in this tab. Only explicit saves put them in the catalog.
const partyKey=KEY+'.temporary';
const temporary=JSON.parse(sessionStorage.getItem(partyKey)||'[]');
for(const {hero,index} of temporary){
  if(!store.characters.some(c=>c.id===hero.id) && store.seats.length<C.maxHeroes){
    store.characters.push(hero);
    store.seats.splice(index,0,hero.id);
  }
}
function persistParty(){
  const guests=store.characters.filter(c=>c.temporary && store.seats.includes(c.id));
  const saved=store.characters.filter(c=>!c.temporary);
  sessionStorage.setItem(partyKey,JSON.stringify(guests.map(hero=>({hero,index:store.seats.indexOf(hero.id)})).sort((a,b)=>a.index-b.index)));
  localStorage.setItem(KEY,JSON.stringify({...store,characters:saved,seats:store.seats.filter(id=>saved.some(c=>c.id===id))}));
}
function openPartyRoll(){
  const remote=()=>MP.extraChars?.()||[];
  const local=store.seats.map(id=>store.characters.find(c=>c.id===id));
  if(partyInfo().n>C.maxHeroes){toast("Remove extra seats before generating a party.");return;}
  const stamp=()=>JSON.stringify([store.seats.map(id=>[id,!!MP.reserved?.(id)]),remote().map(c=>[c.id,c.style])]);
  const initial=stamp(), visitors=remote();
  const fixed=c=>c && (!c.temporary || c.control==='user' || MP.reserved?.(c.id));
  const slots=local.slice();
  while(slots.length+visitors.length<C.maxHeroes)slots.push(null);
  const locked=new Set(slots.flatMap((c,i)=>c?.locked?[i]:[]));
  const key=()=>slots.map(c=>c?.style).sort().join('|');
  function roll(one){
    const before=key();
    const free=slots.flatMap((c,i)=>!fixed(c)&&!locked.has(i)&&(one==null||one===i)?[i]:[]);
    if(!free.length)return;
    const taken=new Set([...visitors,...slots.filter((_,i)=>!free.includes(i))].map(c=>c.style));
    const pool=window.QUICK_PLAY.heroes.filter(h=>!taken.has(h.style));
    const old=new Set(slots.map(c=>c?.style));
    // Choose at least one class outside the previous lineup, even for a single reroll.
    const fresh=pool.filter(h=>!old.has(h.style));
    if(!fresh.length || pool.length<free.length)return;
    const pick=a=>a[Math.floor(Math.random()*a.length)];
    free.forEach((i,j)=>{
      const h=pick(j?pool:fresh);
      pool.splice(pool.indexOf(h),1);
      const c={id:uid(),temporary:true,owner:store.current,control:'npc',level:1,
        name:h.name,style:h.style,type:typeOfStyle(h.style),classCard:classCardOf(h.style).id};
      for(const g of CGROUPS)c[g]=h[g].slice();
      c.build=buildFromChar(c);
      slots[i]=c;
    });
    if(key()!==before)draw();
  }
  const dlg=quickDialog(document.body,'Adventure Party',
    '<p>Saved and assigned heroes stay seated. Lock a favorite or reroll a single seat.</p><div id="partyRoll"></div><button id="rerollAll">Reroll unlocked</button>',()=>{
      if(initial!==stamp()||MP.remote){toast('The party changed. Open Generate Party again.');return;}
      store.characters=store.characters.filter(c=>!c.temporary).concat(slots.filter(c=>c.temporary));
      slots.forEach((c,i)=>{if(c.temporary)c.locked=locked.has(i);});
      store.seats=slots.map(c=>c.id);
      save();showLobby();
    },'Seat Party');
  function draw(){
    $('#partyRoll',dlg).innerHTML=[...slots,...visitors].map((c,i)=>{
      const pinned=fixed(c)||i>=slots.length;
      return `<div class="roll-row"><img alt="" src="${esc(heroPortrait(c.classCard))}"><span><b>${esc(c.name)}</b><br>${esc(c.style)}</span>
        ${pinned?'Seated':`<button data-lock="${i}" aria-pressed="${locked.has(i)}" class="${locked.has(i)?'on':''}">${locked.has(i)?'Unlock':'Lock'}</button>
        <button data-roll="${i}" ${locked.has(i)?'disabled':''}>Reroll</button>`}</div>`;
    }).join('');
    $$('[data-lock]',dlg).forEach(b=>b.onclick=()=>{const i=+b.dataset.lock; if(locked.has(i))locked.delete(i);else locked.add(i);draw();});
    $$('[data-roll]',dlg).forEach(b=>b.onclick=()=>roll(+b.dataset.roll));
    $('#rerollAll',dlg).disabled=slots.every((c,i)=>fixed(c)||locked.has(i));
  }
  $('#rerollAll',dlg).onclick=()=>roll();
  if(slots.includes(null))roll();else draw();
}
const save = () => { persistParty(); if (MP.onSave) MP.onSave(); };   // M3: an online table shares the map / encounter setup

// ---------------- modal helpers ----------------
function modal(html, cls = '') {
  const m = document.createElement('div'); m.className = 'modal-back';
  m.innerHTML = `<div class="modal ${cls}">${html}</div>`;
  document.body.appendChild(m); return m;
}
// NPC-controlled heroes answer prompts themselves (AI_ACTOR is set while the computer acts for a hero)
let AI_ACTOR = null;
function aiAnswer(buttons) {
  const units = typeof G !== 'undefined' && G ? buttons.map(b => byId(b.value)).filter(Boolean) : [];
  if (units.length === buttons.length && units.length) { // choosing a creature: weakest, then nearest
    const me = AI_ACTOR; return units.sort((a, b) => a.life - b.life || (me ? dist(me, a) - dist(me, b) : 0))[0].id; }
  return buttons[0].value; // "Play …" / "Yes" / first option
}
// v1.10: ASK_FOR = whose question this is (a hero, or 'dm'). In hero view the screen switches to that seat while the prompt is open,
// so one hero never sees another hero's cards or the DM's Legendary Action options. (Per-device play: the prompt goes to that device.)
let ASK_FOR = null;
async function asHero(h, fn) {
  if (h && h.side === 'pc' && h.control !== 'npc' && !AI_ACTOR) { const pa = ASK_FOR; ASK_FOR = h; try { return await fn(); } finally { ASK_FOR = pa; } }
  if (!h || h.control !== 'npc' || AI_ACTOR) return fn(); const prev = AI_ACTOR; AI_ACTOR = h; try { return await fn(); } finally { AI_ACTOR = prev; } }
async function askAs(who, fn) { const pa = ASK_FOR; ASK_FOR = who; try { return await fn(); } finally { ASK_FOR = pa; } }
function seatView(who) {
  // Companions share the controlling hero's hand, sheet and prompts.
  if (who?.comp) who = compOwner(who);
  return who === 'dm' ? { kind: 'dm' } : who && who.side === 'pc' ? { kind: 'hero', id: who.id } : null; }
async function withView(v, fn) {   // show the screen from v while fn runs (only needed when the current view is a hero's)
  const cur = G ? viewer() : null; if (!v || !cur || cur.kind !== 'hero' || (v.kind === 'hero' && v.id === cur.id)) return fn();
  const prev = VIEW.temp; VIEW.temp = v; renderTable();
  try { return await fn(); } finally { VIEW.temp = prev; if (G) renderTable(); }
}
function ask(title, body, buttons, cls = '') { // buttons: [{label, value, cls}]
  if (AI_ACTOR) return Promise.resolve(aiAnswer(buttons));
  if (MP.routeAsk) { const p = MP.routeAsk(ASK_FOR, title, body, buttons, cls); if (p) return p; }   // M1 pending choice: the question goes to that seat's device
  return withView(seatView(ASK_FOR), () => new Promise(res => {
    const m = modal(`<h3>${title}</h3><div class="ask-body">${body}</div><div class="btnrow">${buttons.map((b, i) => `<button class="${b.cls || ''}" data-i="${i}">${b.label}</button>`).join('')}</div>`, 'ask ' + cls);
    if (G?.phase==='battle' && !MP.remote && !G.over) {
      const stop=document.createElement('button');
      stop.textContent='Stop battle';stop.className='danger small';
      stop.onclick=()=>pauseBattle('stop');
      $('.ask',m).append(stop);
    }
    $$('button[data-i]', m).forEach(b => b.onclick = () => { m.remove(); res(buttons[+b.dataset.i].value); });
  }));
}
function previewFrame({c,hero,category,index,total,heading,description,acts,back,warning,universal}){
    const div = document.createElement('div');
    div.className = 'cz hero-preview' + (hero ? '' : ' card-preview');
    const nav = (key,label,arrow) => `<button class="cznav" id="cz${key}" aria-label="${label} ${hero ? 'hero' : 'card'}" ${total > 1 ? '' : 'disabled'}>${arrow}</button>`;
    div.innerHTML = `<button id="czExit" aria-label="Close preview" title="Close preview (Esc)">×</button>${nav('Prev','Previous','‹')}<figure>
      <img draggable="false" src="${esc(c.imgFull || c.img)}" alt="${esc(c.name)}">
      <div class="czside">
        <figcaption>
          <span class="guide-meta">${esc(category)} <b aria-hidden="true">◆</b> ${index + 1} of ${total}</span>
          <strong>${esc(heading)}</strong>
          ${universal ? '<span class="preview-universal">Universal</span>' : ''}
          ${c.textOnly ? '<p>Text only · not yet playable</p>' : ''}
          <p>${esc(description)}</p>
          ${warning?`<p class="deck-warning">⚠ ${esc(warning)}</p>`:''}
        </figcaption>
        <div class="czacts">${acts}<button id="czClose">${esc(back)}</button></div>
      </div></figure>${nav('Next','Next','›')}`;
    return div;
}
function catalogPreview(id){
  const list=store.characters.filter(c=>!c.temporary&&CARD[c.classCard]);
  let index=list.findIndex(c=>c.id===id);
  if(index<0)return;
  const dialog=document.createElement('dialog');
  dialog.className='catalog-view';
  dialog.setAttribute('aria-label','Character catalog');
  dialog.onclose=()=>dialog.remove();
  function draw(step=0){
    index=(index+step+list.length)%list.length;
    const character=list[index], seated=store.seats.includes(character.id);
    const findAction=key=>$$('[data-'+key+']').find(b=>b.dataset[key]===character.id);
    const action=seated?'unstage':'stage', button=findAction(action);
    const acts=`<button class="primary" id="czSelect" ${!button||button.disabled?'disabled':''}>${seated?'Leave Table':'Join Table'}</button><button id="czEdit">Edit Character</button>`;
    const div=previewFrame({c:CARD[character.classCard],hero:true,category:'Character Catalog',index,total:list.length,
      heading:character.name,description:'Created by '+character.owner,acts,back:'Back to catalog',
      warning:character.needsCardReview?'Edit to replace retired cards':button?.disabled?(isPlayable(character.style)?'Party full':'Deck unavailable'):''});
    dialog.replaceChildren(div);
    div.onclick=e=>{
      const el=e.target;
      if(el===div||el.tagName==='FIGURE'||['czExit','czClose'].includes(el.id))dialog.close();
      else if(el.id==='czPrev'||el.id==='czNext')draw(el.id==='czNext'?1:-1);
      else if(el.id==='czEdit'||el.id==='czSelect'){
        dialog.close();
        findAction(el.id==='czEdit'?'edit':action)?.click();
      }
    };
    if(step)$(step>0?'#czNext':'#czPrev',div).focus({preventScroll:true});
  }
  dialog.onkeydown=e=>{
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
      e.preventDefault();e.stopPropagation();draw(e.key==='ArrowRight'?1:-1);
    }
  };
  document.body.append(dialog);
  draw();
  dialog.showModal();
}
function zoomCard(id, actions = [], full = false) { // actions: [{label, fn, disabled, why}]; full = full-size close-up (card browser)
  const c = CARD[id]; const fx = FX[id] || {};
  const m = modal(`<div class="zoom ${full ? 'full' : ''}"><img src="${full && c.imgFull ? c.imgFull : c.img}" alt="${esc(c.name)}"><div class="zoom-info">
    <h3>${esc(c.name)}</h3><div class="muted">${esc(c.type)} · Level ${c.level} · ${esc(c.id)}</div>
    <p>${esc(c.text)}</p><p class="flavor">${esc(c.flavor)}</p>
    ${fx.note ? `<p class="note">Site: ${esc(fx.note)}</p>` : ''}${fx.auto === false ? '<p class="note">Applied by hand in v1.</p>' : ''}
    <div class="btnrow">${actions.map((a, i) => `<button data-a="${i}" class="primary" ${a.disabled ? 'disabled' : ''} title="${esc(a.why || '')}">${esc(a.label)}</button>`).join('')}<button data-close>Close</button></div>
    ${actions.filter(a => a.disabled && a.why).map(a => `<div class="muted small">${esc(a.label)}: ${esc(a.why)}</div>`).join('')}
  </div></div>`, 'zoom-modal');
  $('[data-close]', m).onclick = () => m.remove();
  m.onclick = e => { if (e.target === m) m.remove(); };
  $$('[data-a]', m).forEach(b => b.onclick = () => { m.remove(); actions[+b.dataset.a].fn(); });
}
const faceOf = (id, h, full) => id === 'hidden' && C.deckBacks?.[h?.type] ? IMGV(C.deckBacks[h.type]) :
  h && h.type === 'Caster' && CARD[id]?.imgCaster ? IMGV(CARD[id].imgCaster) : (full && CARD[id].imgFull) || CARD[id].img;   // v1.15: shared power-ups show the blue Caster face in a Caster's hand
const CARD_PLACEHOLDER = 'img/cards/placeholder-card.svg';
function cardSrc(id, h = null) {
  if (id === 'hidden') return faceOf(id, h);
  const c = CARD[id]; if (!c) return IMGV(CARD_PLACEHOLDER);
  // Old hasArt=false may denote a text face, not a missing file.
  const raw = h && h.type === 'Caster' && c.imgCaster ? c.imgCaster : c.img;
  return raw ? IMGV(raw) : IMGV(CARD_PLACEHOLDER);
}
const cardImg = (id, cls = '', h = null) => {
  const c = CARD[id]; if (!c) return '';
  const src = cardSrc(id, h);
  return `<img class="cardimg ${cls}" src="${src}" alt="${esc(c.name)}" title="${esc(c.name)}: ${esc(c.text)}" data-zoom="${id}" onerror="this.onerror=null;this.src='${IMGV(CARD_PLACEHOLDER)}'">`;
};
function wireZoom(root = document) { $$('[data-zoom]', root).forEach(el => el.onclick = e => { e.stopPropagation(); zoomCard(el.dataset.zoom); }); }

// ---------------- stats from cards ----------------
// v1.9 USER RULE: +1 Life, +1 Attack, +1 Skill per level above 1 (CONFIG.levelGrowth)
function levelBase(type, level, style) {
  // v1.11.1: the Style's class card can set its own line (Barbarian 6/3/3/1/1/1)
  const b = { ...((style && C.styleStats?.[style]) || C.baseStats[type]) }, g = C.levelGrowth || {}, n = Math.max(0, (level || 1) - 1);
  Object.keys(b).forEach(k => { if (typeof g[k] === 'number') b[k] += g[k] * n; });
  return b;
}
// v1.9: what a hero actually adds to each kind of attack roll (passive cards like Weapon Training only show up here and in the roll)
function atkSummary(baseAtk, ids, type) {
  const fx = id => FX[id] || {}, nm = id => CARD[id]?.name || id, mods = k => ids.filter(id => fx(id).mods?.[k]);
  const out = [], ws = ids.filter(id => fx(id).weapon);
  const melee = ws.filter(id => fx(id).weapon.kind === 'melee'), ranged = ws.filter(id => fx(id).weapon.kind === 'ranged' || fx(id).weapon.throwRange);
  const mv = id => { const w = fx(id).weapon; return (w.atk || 0) + (w.hands === 1 ? mods('oneHandMeleeAtk').reduce((s, x) => s + fx(x).mods.oneHandMeleeAtk, 0) : 0) + (w.paired ? mods('pairedAtk').reduce((s, x) => s + fx(x).mods.pairedAtk, 0) : 0); };
  if (type !== 'Caster' || melee.length) {
    const bw = [...melee].sort((a, b) => mv(b) - mv(a))[0], parts = [['Base Attack', baseAtk]];
    if (bw) { const w = fx(bw).weapon; if (w.atk) parts.push([nm(bw), w.atk]); if (w.hands === 1) mods('oneHandMeleeAtk').forEach(x => parts.push([nm(x), fx(x).mods.oneHandMeleeAtk])); if (w.paired) mods('pairedAtk').forEach(x => parts.push([nm(x), fx(x).mods.pairedAtk])); }
    mods('meleeAtk').forEach(x => parts.push([nm(x), fx(x).mods.meleeAtk]));
    out.push({ k: 'Melee', v: parts.reduce((s, p) => s + p[1], 0), parts, w: bw ? nm(bw) : 'Basic Attack' });
  }
  if (ranged.length) {
    const bw = [...ranged].sort((a, b) => (fx(b).weapon.atk || 0) - (fx(a).weapon.atk || 0))[0], parts = [['Base Attack', baseAtk]];
    if (fx(bw).weapon.atk) parts.push([nm(bw), fx(bw).weapon.atk]); mods('rangedAtk').forEach(x => parts.push([nm(x), fx(x).mods.rangedAtk]));
    out.push({ k: 'Ranged', v: parts.reduce((s, p) => s + p[1], 0), parts, w: nm(bw) });
  }
  if (type === 'Caster' || mods('spellAtk').length) {
    const parts = [['Base Attack', baseAtk]]; mods('spellAtk').forEach(x => parts.push([nm(x), fx(x).mods.spellAtk]));
    out.push({ k: 'Spell', v: parts.reduce((s, p) => s + p[1], 0), parts, w: 'Spell Attacks' });
  }
  return out;
}
const atkLinesHtml = (sum, cls = '') => `<div class="atklines ${cls}">${sum.map(x => `<span class="atkline" data-kind="${x.k}" title="${esc(x.parts.map(p => `${p[0]} ${p[1] >= 0 ? '+' : ''}${p[1]}`).join(', '))}">⚔ ${x.k} <b>+${x.v}</b> <small>(${esc(x.parts.map(p => `${p[0]} ${p[1] >= 0 ? '+' : ''}${p[1]}`).join(', '))})</small></span>`).join('')}</div>`;
function cardBonuses(ids) {
  const s = { life: 0, speed: 0, tough: 0, atk: 0, res: 0, skill: 0 };
  ids.forEach(id => { const f = FX[id] || {}; Object.entries(f.stats || {}).forEach(([k, v]) => s[k] += v); });
  return s;
}
// LOCKED stat cap check (Level 1: Equipment + Abilities add at most +2 to any one stat).
// Only one weapon's Attack bonus applies per attack, so Attack = best weapon + ability bonuses.
function capCheck(ids, level) {
  const cap = C.statCap[level]; if (cap == null) return { ok: true, totals: {} };
  const t = { life: 0, speed: 0, tough: 0, atk: 0, res: 0, skill: 0 };
  let bestWeapon = 0;
  ids.forEach(id => { const f = FX[id] || {};
    Object.entries(f.stats || {}).forEach(([k, v]) => { if (v > 0) t[k] += v; });
    Object.entries(f.capStats || {}).forEach(([k, v]) => t[k] += v);
    if (f.weapon) bestWeapon = Math.max(bestWeapon, f.weapon.atk || 0);
  });
  t.atk += bestWeapon;
  const over = Object.entries(t).filter(([, v]) => v > cap).map(([k]) => k);
  return { ok: !over.length, over, totals: t, cap };
}
const STATN = { life: 'Life', speed: 'Speed', tough: 'Toughness', atk: 'Attack', res: 'Resilience', skill: 'Skill' };

// =====================================================================
// SCREEN 1: start page
// =====================================================================
const app = $('#app');
function showStart() {
  document.body.className = 'start';
  app.innerHTML = `<div class="start-wrap"><div class="start-card parchment">
    <h1>Adventures Inc</h1><div class="tag">A card-built adventure game</div>
    <label>Who's playing?</label>
    <div class="row"><select id="pickPlayer"><option value="">— pick a player —</option>${store.players.map(p => `<option ${p === store.current ? 'selected' : ''}>${esc(p)}</option>`).join('')}</select></div>
    <div class="row"><input id="newPlayer" placeholder="…or type a new player name" maxlength="24"></div>
    <button id="join" class="primary big">Enter the Tavern</button>
    <p class="muted small">Names are saved in this browser only. No passwords.</p>
  </div></div>`;
  $('#join').onclick = () => {
    const typed = $('#newPlayer').value.trim(), picked = $('#pickPlayer').value;
    const name = typed || picked; if (!name) { $('#newPlayer').focus(); $('#newPlayer').classList.add('err'); return; }
    if (!store.players.includes(name)) store.players.push(name);
    store.current = name; save(); showLobby();
  };
  $('#newPlayer').onkeydown = e => { if (e.key === 'Enter') $('#join').click(); };
}

// =====================================================================
// SCREEN 2: waiting room
// =====================================================================
// Chair centers in the original 1672 x 941 illustration, clockwise from noon.
// Cosmetic only: never shuffle the actual party or affect combat dice.
const chairs = [[835,284],[987,364],[987,537],[835,620],[679,537],[679,364]];
function drawTavern() {
  const board = $('#tavernSeats');
  if (!board) return;
  const local = store.seats.map(id => store.characters.find(c => c.id === id)).filter(Boolean);
  const guests = [...local, ...(MP.extraChars?.() || [])];
  const key = c => c.remoteOf ? c.id : MP.active ? `r_${MP.tavernNick()}_${c.id}` : c.id;
  const party = new Map(guests.map(c => [key(c), c]));
  const old = MP.active ? MP.chairs : store.tavernChairs;
  const seats = chairs.map((_, i) => party.has(old?.[i]) ? old[i] : null);
  if (!MP.remote) {
    for (const id of party.keys()) {
      if (seats.includes(id)) continue;
      const free = seats.map((v,i) => v ? -1 : i).filter(i => i >= 0);
      if (!free.length) break;
      seats[free[Math.floor(Math.random() * free.length)]] = id;
    }
    // Keep one occupied chair fixed. This also covers departures and older saves.
    if (party.size === 2) {
      const occupied = seats.map((v,i)=>v ? i : -1).filter(i=>i>=0);
      const anchor = occupied.find(i => old?.[i] === seats[i]) ?? occupied[0];
      const other = occupied.find(i => i !== anchor);
      const across = (anchor + 3) % chairs.length;
      if (other !== across) {
        seats[across] = seats[other];
        seats[other] = null;
      }
    }
    if (JSON.stringify(seats) !== JSON.stringify(old)) {
      if (MP.active) MP.placeChairs(seats);
      else { store.tavernChairs = seats; save(); }
    }
  }
  const full = guests.length >= chairs.length;
  $('#stageCount').textContent = guests.length + ' / ' + chairs.length + (guests.length > chairs.length ? ' · Remove extra heroes' : '');
  $$('[data-stage]').forEach(b => {
    const c = store.characters.find(c => c.id === b.dataset.stage);
    b.disabled = full || !c || store.seats.includes(c.id) || !isPlayable(c.style);
  });
  board.innerHTML = chairs.map(([x,y],i) => {
    const c = party.get(seats[i]);
    const style = `left:${100*x/1672}%;top:${100*y/941}%`;
    if (!c) return `<button class="chair vacant" style="${style}" aria-label="Join the table" title="Choose a hero to join the table" ${full ? 'disabled' : ''}>+</button>`;
    const art = CARD[c.classCard] && heroPortrait(c.classCard);
    return `<span class="chair occupied" style="${style}" title="${esc(c.name)} · ${esc(c.style)} · ${esc(c.remoteOf || c.owner || '')}">
      ${art ? `<i style="background-image:url(&quot;${esc(art)}&quot;)"></i>` : esc(c.name.slice(0,1))}
      <b>${esc(c.name)}</b></span>`;
  }).join('');
  $$('.vacant',board).forEach(btn => btn.onclick = choosePartyHero);
}
function quickDialog(parent, heading, body, accept, label) {
  const dlg=document.createElement('dialog');
  dlg.className='party-picker quick-play';
  dlg.setAttribute('aria-label',heading);
  dlg.innerHTML=`<h2>${esc(heading)}</h2>${body}
    <footer><button data-cancel autofocus>Cancel</button><button class="primary" data-load>${esc(label)}</button></footer>`;
  dlg.onclose=()=>dlg.remove();
  $('[data-cancel]',dlg).onclick=()=>dlg.close();
  $('[data-load]',dlg).onclick=()=>{if(accept()!==false) dlg.close();};
  parent.append(dlg);
  dlg.showModal();
  return dlg;
}
function groupedNames(ids, render) {
  const counts=new Map();
  for(const id of ids) counts.set(id,(counts.get(id)||0)+1);
  return Array.from(counts,([id,n])=>render(id)+(n>1?' ×'+n:'')).join(' · ');
}

// Each group spends one level-one hero's budget. Keep the first group as the encounter theme.
function presetItems(preset,n,difficulty) {
  const groups=difficulty==='Hard'&&preset.hardGroups||preset.groups;
  const kinds=groups.slice(0,n).flat();
  if(difficulty==='Light'){
    if(kinds.length===1) kinds.splice(0,1,...preset.reserve);
    else {
      const cheapest=Math.min(...kinds.map(k=>MON[k].ep));
      kinds.splice(kinds.findLastIndex(k=>MON[k].ep===cheapest),1);
    }
  }
  if(difficulty==='Hard'&&!preset.hardGroups){
    const extra=preset.heavy.find(k=>Object.hasOwn(MON,k));
    if(extra) kinds.push(extra);
  }
  return kinds.map(kind=>({kind,label:''}));
}
function showPresets(source,setup) {
  const list=window.QUICK_PLAY.encounters;
  let selected=0,difficulty='Standard',items,party;
  const dlg=quickDialog(document.body,'Preset Encounters',`
    <div class="qp-grid"><div class="qp-list">${list.map((p,i)=>`<button data-scenario="${i}">${esc(p.name)}</button>`).join('')}</div>
      <div><div id="qpMap"></div>
      <div class="qp-level">${['Light','Standard','Hard'].map(s=>`<button data-diff="${s}">${s}</button>`).join('')}</div>
      <div id="qpRoster" aria-live="polite"></div></div>
    </div><div id="qpNote"></div>`,()=>{
      if(!source.isConnected || source.disabled) return;
      const now=partyInfo();
      if(now.n!==party.n || now.lvl!==party.lvl){preview();return false;}
      const preset=list[selected];
      const load=()=>{
        if(!source.isConnected||source.disabled||!dlg.open)return;
        const current=partyInfo();
        if(current.n!==party.n||current.lvl!==party.lvl){preview();return;}
        store.custom={area:preset.area,items};
        store.mapId=preset.map;
        store.encMode='custom';
        save();
        dlg.close();
        if(setup)showDmSetup();else showLobby();
      };
      if(store.custom.items.length){
        const warning=quickDialog(dlg,'Replace encounter?',
          `<p>Load <strong>${esc(preset.name)}</strong> and replace the current map and creatures?</p>
           <p>Unsaved encounter changes will be lost.</p>`,load,'Replace Encounter');
        warning.id='replaceEncounter';
        $('[data-cancel]',warning).textContent='Keep Current';
        return false;
      }
      load();
      return false;
    },'Load Encounter');
  dlg.classList.add('qp-wide');
  function preview(){
    party=partyInfo();
    const n=party.n||1,p=list[selected],map=C.maps.find(x=>x.id===p.map);
    items=presetItems(p,n,difficulty);
    for(const b of $$('[data-scenario],[data-diff]',dlg)){
      const on=+b.dataset.scenario===selected || b.dataset.diff===difficulty;
      b.classList.toggle('on',on);
      b.setAttribute('aria-pressed',String(on));
    }
    $('#qpMap',dlg).innerHTML=`<div class="qp-land"><img src="${esc(IMGV(map.img))}" alt=""><strong>${esc(map.name)}</strong></div><p>${esc(difficulty==='Hard' && p.hardStory || p.story)}</p>`;
    $('#qpRoster',dlg).innerHTML=`<b>${n} hero${n===1?'':'es'} · ${encEp(items,party.lvl)} / ${C.epBudget(n,party.lvl)} EP</b>
      <div>${groupedNames(items.map(it=>it.kind),k=>tokenDisc(k)+' '+esc(monLabel(MON[k])))}</div>
      Deployment · ${esc(C.monsterAreas[p.area].name)}`;
    $('#qpNote',dlg).textContent=party.n?'Loading sets the map and roster for this party. You can edit both before battle.':'No heroes seated. Loading creates a solo encounter. Reload after seating more heroes.';
  }
  $$('[data-scenario]',dlg).forEach(b=>b.onclick=()=>{selected=+b.dataset.scenario;preview();});
  $$('[data-diff]',dlg).forEach(b=>b.onclick=()=>{difficulty=b.dataset.diff;preview();});
  preview();
}

function choosePartyHero() {
  const available = store.characters.filter(c=>isPlayable(c.style) && !store.seats.includes(c.id));
  const picker = document.createElement('dialog');
  picker.className = 'party-picker';
  picker.setAttribute('aria-labelledby','partyHeading');
  picker.innerHTML = `<h2 id="partyHeading">Join the Table</h2>
    <p>${available.length ? 'Choose a hero to take an open seat.' : store.seats.length ?
      'All your available heroes are seated. Create another hero to join the party.' :
      'Create a hero to take your first seat at the table.'}</p>
    <div class="party-choices">${available.map((c,index)=>`
      <button data-choose="${index}"><img alt="" src="${esc(heroPortrait(c.classCard))}">
      <span><b>${esc(c.name)}</b><small>Level ${c.level} · ${esc(c.style)} · ${esc(c.owner)}</small></span>
      <strong>Join</strong></button>`).join('')}</div>
    <footer><button data-cancel>Cancel</button><button class="primary" data-new>Create Character</button></footer>`;
  document.body.append(picker);
  picker.onclose = () => picker.remove();
  $('[data-cancel]',picker).onclick = () => picker.close();
  $('[data-new]',picker).onclick = () => { picker.close(); $('#create')?.click(); };
  $$('[data-choose]',picker).forEach(btn => btn.onclick = () => {
    const hero = available[Number(btn.dataset.choose)];
    const join = $$('[data-stage]').find(b => b.dataset.stage === hero.id);
    picker.close();
    if (!join || join.disabled) return toast('That seat is no longer available.');
    join.click();
  });
  picker.showModal();
  if (!available.length) $('[data-new]',picker).focus();
}
// Encounter art belongs in the DM preview and encounter builder.
function lobbyBg() {
  const mp = C.maps.find(x => x.id === store.mapId) || C.maps[0];
  const preview = $('#destination');
  if (preview && mp) {
    preview.src = IMGV(mp.img);
    preview.alt = mp.name;
    $('#mapInfo').textContent = mp.description || '';
  }
  if (mp && mp.img && document.body.classList.contains('dmsetup')) document.body.style.setProperty('--lobby-bg', `url("${new URL(IMGV(mp.img), location.href).href}")`); else document.body.style.removeProperty('--lobby-bg');
  document.body.dataset.lobbyMap = mp ? mp.id : '';
  return mp ? mp.id : null;
}
window.addEventListener('storage', e => { if (e.key !== KEY || !e.newValue) return;
  try { const o = JSON.parse(e.newValue); if (o.mapId && o.mapId !== store.mapId) { store.mapId = o.mapId; if (document.body.classList.contains('lobby')) { lobbyBg(); const sel = $('#mapSel'); if (sel) sel.value = o.mapId; } } } catch (_) {} });
function showLobby(flashId) {
  store.characters=store.characters.filter(c=>!c.temporary||store.seats.includes(c.id));
  document.body.className = 'lobby tavern';
  store.seats = store.seats.filter(id => store.characters.some(c => c.id === id && isPlayable(c.style))).slice(0, C.maxHeroes || 99);
  const staged = store.seats.map(id => store.characters.find(c => c.id === id));
  const lvl = Math.max(1, ...staged.map(c => c.level)), PI = partyInfo();
  const ctl = c => c.control === 'npc' ? 'npc' : 'user';
  const catalog = store.characters.filter(c=>!c.temporary).map(c => { const on = store.seats.includes(c.id), ok = isPlayable(c.style);
    return `<div class="cat-tile ${on ? 'staged' : ''} ${flashId === c.id ? 'flash' : ''}" data-char="${c.id}" draggable="${ok && !on}" title="${ok ? (on ? 'At the table' : 'Drag to the table or choose Join') : 'This deck is not playable yet'}">
      ${CARD[c.classCard] ? cardImg(c.classCard) : ''}
      <div class="cat-info"><b>${esc(c.name)}</b><div class="muted small">L${c.level} ${esc(c.style)} · ${esc(c.type || typeOfStyle(c.style))}</div><div class="muted small">by ${esc(c.owner)}</div>
        ${c.needsCardReview ? '<div class="stagedtag">Edit to replace retired cards</div>' : on ? '<div class="stagedtag">Seated</div>' : ''}</div>
      <div class="cat-btns"><button class="small" data-stage="${c.id}" ${ok && !on && !(C.maxHeroes && staged.length >= C.maxHeroes) ? '' : 'disabled'}>Join</button><button class="small" data-edit="${c.id}">Edit</button><button class="small danger" data-delc="${c.id}">Delete</button></div>
    </div>`; }).join('');
  const stagedHtml = staged.map(c => `<div class="stg ${ctl(c)}" data-char="${c.id}" draggable="true" title="Drag back to the catalog to leave the table">
      ${CARD[c.classCard] ? `<img class="cardimg" data-zoom="${esc(c.classCard)}" src="${esc(heroPortrait(c.classCard))}" alt="${esc(c.style)}">` : ''}
      <div class="stg-info"><b>${esc(c.name)}</b><div class="muted small">L${c.level} ${esc(c.style)}</div>
        ${MP.active&&!MP.remote?`<div class="ctl"><button data-manage title="Assign controller">${esc(MP.controllerName(c))} ▾</button></div>`:`        <div class="toggle ctl"><button data-ctl="${c.id}|user" aria-pressed="${ctl(c) === 'user'}" class="${ctl(c) === 'user' ? 'on' : ''}" title="You control this hero">Player</button><button data-ctl="${c.id}|npc" aria-pressed="${ctl(c) === 'npc'}" class="${ctl(c) === 'npc' ? 'on' : ''}" title="An AI controls this hero.">NPC</button></div>`}</div>
      ${c.temporary?`<button class="saveGuest" data-saveguest="${c.id}">Save to Catalog</button>`:''}
      <button class="unstage" data-unstage="${c.id}" title="Leave the table">Leave Table</button></div>`).join('');
  app.innerHTML = `<header class="topbar"><b>Adventures Inc</b><i title="${esc(C.version)}">The Tavern</i><span>Signed in as <b>${esc(store.current)}</b></span><button id="signout">Switch player</button></header>
  <div class="lobby-grid three">
    <section class="panel catpanel" id="catalog"><h2>Character Catalog <small>${store.characters.filter(c=>!c.temporary).length}</small></h2>
      <button id="create">Create Character</button>
      ${MP.remote?'':'<button id="generateParty">Generate Party</button>'}
      <div class="catalog">${catalog}</div><div id="charView"></div>
    </section>
    <main class="inn">
      <div class="room"><div id="tavernSeats" aria-label="Tavern party table"></div></div>
      <section class="stagepanel"><h2>Adventure Party <small id="stageCount"></small></h2>
        <div class="dropzone ${staged.length ? '' : 'empty'}" id="staging">${stagedHtml || '<p class="drophint">Choose a + at the table, drag a hero here, or select Join in the catalog.</p>'}</div>
      </section>
    </main>
    <section class="panel dmpanel"><h2>DM Panel</h2>
      <img id="destination" alt=""><label for="mapSel">Adventure map</label>
      <select id="mapSel">${mapOptions()}</select><div class="muted small" id="mapInfo"></div>
      <label>Monsters (EP budget = ${PI.n || 0} PCs × (Level ${PI.lvl} + ${C.epBudgetLevelAdd ?? 2}) = <b id="lobbyBudget">${PI.budget}</b>)</label>
      <div class="toggle" id="encToggle"><button data-enc="random" class="${store.encMode !== 'custom' ? 'on' : ''}">Random</button><button data-enc="custom" class="${store.encMode === 'custom' ? 'on' : ''}">DM's encounter</button></div>
      ${store.encMode === 'custom' ? `<div class="enc-sum">${encSummary(staged.length, lvl)}</div>`
        : `<select id="poolSel">${Object.keys(C.encounterPools).map(p => `<option ${p === store.pool ? 'selected' : ''}>${esc(p)}</option>`).join('')}</select>`}
      <button id="presets">Preset Encounters</button><button id="dmSetup">Choose Creatures</button>
      <label>Who runs the monsters?</label>
      <div class="toggle" id="dmToggle"><button data-dm="auto" class="${store.dmMode === 'auto' ? 'on' : ''}">Auto DM</button><button data-dm="human" class="${store.dmMode === 'human' ? 'on' : ''}">Human DM</button></div>
      <button id="joinTable" class="primary big everyone" ${staged.length ? '' : 'disabled title="Have a hero join the table first"'}>Start Adventure${staged.length ? ` (${staged.length} hero${staged.length > 1 ? 'es' : ''} + DM)` : ''}</button>
    </section>
  </div>`;
  lobbyBg();
  MP.drawTavern = drawTavern;
  drawTavern();
  const stage = id => { if (C.maxHeroes && store.seats.length + (MP.extraChars?.().length || 0) >= C.maxHeroes && !store.seats.includes(id)) { toast(`The table is full. Maximum of ${C.maxHeroes} characters.`); showLobby(); return; }
    if (!store.seats.includes(id) && isPlayable(store.characters.find(c => c.id === id)?.style)) { store.seats.push(id); save(); } showLobby(); };
  const unstage = id => { store.seats = store.seats.filter(x => x !== id); save(); showLobby(); };
  $('#signout').onclick = showStart;
  $('#create').onclick = () => openCreator();
  if($('#generateParty'))$('#generateParty').onclick=openPartyRoll;
  $$('[data-saveguest]').forEach(b=>b.onclick=()=>{
    const c=staged.find(x=>x.id===b.dataset.saveguest);
    delete c.temporary; delete c.locked; c.created=new Date().toISOString();
    save();showLobby(c.id);
  });
  $$('[data-stage]').forEach(b => b.onclick = () => stage(b.dataset.stage));
  $$('[data-unstage]').forEach(b => b.onclick = () => unstage(b.dataset.unstage));
  $$('[data-edit]').forEach(b => b.onclick = () => openCreator(store.characters.find(c => c.id === b.dataset.edit)));
  $$('[data-manage]').forEach(b=>b.onclick=MP.manage);
  $$('[data-ctl]').forEach(b => b.onclick = () => { const [id, v] = b.dataset.ctl.split('|'); const c = store.characters.find(x => x.id === id); c.control = v; save(); showLobby(); });
  // drag and drop: catalog tile -> Adventure Party; staged tile -> back to the catalog
  $$('[draggable="true"][data-char]').forEach(el => el.addEventListener('dragstart', e => { e.dataTransfer.setData('text/plain', (el.classList.contains('stg') ? 'out:' : 'in:') + el.dataset.char); e.dataTransfer.effectAllowed = 'move'; el.classList.add('dragging'); }));
  const zone = (el, prefix, fn) => { el.addEventListener('dragover', e => { e.preventDefault(); el.classList.add('over'); }); el.addEventListener('dragleave', () => el.classList.remove('over'));
    el.addEventListener('drop', e => { e.preventDefault(); el.classList.remove('over'); const v = e.dataTransfer.getData('text/plain'); if (v.startsWith(prefix)) fn(v.slice(prefix.length)); }); };
  $$('[data-char][draggable]').forEach(el => el.ondragend = () => el.classList.remove('dragging'));
  zone($('#tavernSeats'), 'in:', stage); zone($('#staging'), 'in:', stage); zone($('#catalog'), 'out:', unstage);
  $$('.cat-tile .cardimg, .stg .cardimg').forEach(img => img.setAttribute('draggable', 'false'));
  $$('[data-delc]').forEach(b => b.onclick = async () => { const id = b.dataset.delc; const c = store.characters.find(x => x.id === id);
    if (await ask('Delete character?', `Delete <b>${esc(c.name)}</b> (L${c.level} ${esc(c.style)}) from this browser? This can't be undone.`, [{ label: 'Delete', value: true, cls: 'danger' }, { label: 'Cancel', value: false }])) {
      store.characters = store.characters.filter(x => x.id !== id); store.seats = store.seats.filter(x => x !== id); save(); showLobby(); toast(`Deleted ${c.name}.`); } });
  $('#mapSel').onchange = e => { store.mapId = e.target.value; save(); lobbyBg(); };
  if ($('#poolSel')) $('#poolSel').onchange = e => { store.pool = e.target.value; save(); };
  $$('[data-enc]').forEach(b => b.onclick = () => { store.encMode = b.dataset.enc; save(); showLobby(); });
  $('#presets').onclick = e => showPresets(e.currentTarget,false);
  $('#dmSetup').onclick = () => showDmSetup();
  $$('[data-dm]').forEach(b => b.onclick = () => { store.dmMode = b.dataset.dm; save(); showLobby(); });
  $('#joinTable').onclick = () => startTable();
  wireZoom();
  $$('.cat-tile').forEach(tile=>{
    const img=$('.cardimg',tile);
    if(!img)return;
    img.tabIndex=0;
    img.setAttribute('role','button');
    img.setAttribute('aria-label','Preview '+$('.cat-info b',tile).textContent);
    img.onclick=e=>{e.stopPropagation();catalogPreview(tile.dataset.char);};
    img.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();img.click();}};
    tile.onclick=e=>{if(!e.target.closest('button'))img.click();};
  });
  if (flashId) $(`.cat-tile[data-char="${flashId}"]`)?.scrollIntoView({ block: 'nearest' });
  if (MP.afterLobby) MP.afterLobby();
}

// =====================================================================
// SCREEN 2b: DM setup — pick the creatures for the battle
// =====================================================================
function partyInfo() {
  const seated = [...store.seats.map(id => store.characters.find(c => c.id === id)), ...(MP.extraChars ? MP.extraChars() : [])].filter(Boolean);   // M3: an online table counts every player's staged heroes
  const lvl = Math.max(1, ...seated.map(c => c.level));
  return { n: seated.length, lvl, budget: C.epBudget(seated.length, lvl) };
}
// Printed copy counts are inventory metadata only. Preserve all valid copies.
function cleanItems(items) {
  return (items || []).map(it => ({
    kind:oldCreatures.get(it.kind) || it.kind, label:String(it.label || '').slice(0,32)
  })).filter(({kind})=>Object.hasOwn(MON,kind));
}
// v1.8 EP pricing (Malcom, OPEN): a lower-level NPC costs +1 EP per level below the party (CONFIG.npcPricing.levelGapEp)
const priceOf = (m, lvl) => !m ? 0 : m.ep + Math.max(0, (lvl || 1) - (m.level || 1)) * (C.npcPricing?.levelGapEp ?? 1);
const encEp = (items, lvl = partyInfo().lvl) => items.reduce((s, it) => s + priceOf(MON[it.kind], lvl), 0);
// encounter warnings (OPEN rules from npc_levels_v0.1 §3 / rulebook §15): shown, never enforced
function encWarnings(items, P) {
  const w = [], ms = items.map(it => MON[it.kind]).filter(Boolean); if (!ms.length || !P.n) return w;
  const ep = encEp(items, P.lvl), atLvl = ms.filter(m => (m.level || 1) === P.lvl);
  if (ms.some(m => (m.level || 1) > P.lvl)) w.push(`Above the party's Level: ${[...new Set(ms.filter(m => (m.level || 1) > P.lvl).map(m => monLabel(m)))].join(', ')} (allowed, much harder).`);
  if (C.npcPricing?.encounterLevelRule && P.lvl > 1 && (!atLvl.length || atLvl.reduce((s, m) => s + priceOf(m, P.lvl), 0) * 2 < ep)) w.push(`Encounter Level rule: a Level ${P.lvl} fight should have at least 1 Level ${P.lvl} NPC and at least half its EP at Level ${P.lvl} (OPEN).`);
  if (C.npcPricing?.soloBuysLowerOnly && P.n === 1 && atLvl.length && P.lvl > 1) w.push(`A solo hero: Malcom suggests lower-level NPCs only (a same-level NPC is a near-boss for 1 hero, OPEN).`);
  if (P.n <= 3 && ms.filter(m => (m.level || 1) === 3 && /elite|boss/i.test(m.role || '')).length >= 2) w.push('Two 2-Damage Level 3 elites/bosses against 3 or fewer heroes: Malcom says never do this (heroes win 0-16%).');
  return w;
}
function encSummary(n, lvl) {
  const items = cleanItems(store.custom.items), budget = C.epBudget(n, lvl), ep = encEp(items, lvl);
  if (!items.length) return '<span class="warn">No creatures picked yet. Open DM setup.</span>';
  const cnt = {}; items.forEach(it => cnt[it.kind] = (cnt[it.kind] || 0) + 1);
  return `${Object.entries(cnt).map(([k, v]) => `${tokenDisc(k)} ${esc(monLabel(MON[k]))}${v > 1 ? ' ×' + v : ''}`).join(' · ')}
    <div class="${ep > budget ? 'warn' : 'muted'} small">${ep}/${budget} EP${ep > budget ? ' (over budget, harder fight)' : ''}</div>`;
}
function showDmSetup() {
  document.body.className = 'lobby dmsetup'; lobbyBg();
  store.custom = { area: 'east', ...store.custom, items: cleanItems(store.custom?.items) };
  store.savedEncounters = store.savedEncounters || {};
  const P = partyInfo(), items = store.custom.items, ep = encEp(items, P.lvl), over = P.n ? ep - P.budget : 0;
  const lvTab = store.dmLevel ?? 'all', warns = encWarnings(items, P);
  const rngTab = store.dmRangeFilter || 'all';
  const npcRangeCat = m => {
    const nc = npcCardOf(m.name);
    const opts = nc ? npcAttackOptions(m.name, nc) : [];
    const hasRanged = opts.some(o => !o.melee);
    const hasSpell = opts.some(o => !o.melee && o.spell);
    const hasWeaponRanged = opts.some(o => !o.melee && !o.spell);
    if (!hasRanged) return 'melee';
    if (hasSpell && !hasWeaponRanged) return 'spell';
    return 'ranged';
  };
  const lvShown = window.MONSTERS_L1.filter(m => lvTab === 'all' || (m.level || 1) === +lvTab);
  const shown = lvShown.filter(m => rngTab === 'all' ? true : rngTab === 'melee' ? npcRangeCat(m) === 'melee' : npcRangeCat(m) !== 'melee');
  const count = k => items.filter(it => it.kind === k).length;
  const pct = P.budget ? Math.min(100, ep / P.budget * 100) : (ep ? 100 : 0);
  const saved = Object.keys(store.savedEncounters).sort();
  const num = {};
  app.innerHTML = `<header class="topbar"><b>Adventures Inc</b><span>DM setup · signed in as <b>${esc(store.current)}</b></span><button id="dmBack">‹ Tavern</button></header>
  <div class="dm-grid">
    <section class="panel parchment roster"><h2>Creatures <span class="muted small">Level 1-3 NPCs (Core Stats sheet)</span></h2>
      <div class="lvtabs" id="lvTabs">${(DM_MAXL === 1 ? [1] : ['all', 1, 2, 3]).map(v => `<button class="small ${String(lvTab) === String(v) ? 'on' : ''}" data-lv="${v}">${v === 'all' ? 'All levels' : 'Level ' + v} <span class="muted">${v === 'all' ? window.MONSTERS_L1.length : window.MONSTERS_L1.filter(m => (m.level || 1) === v).length}</span></button>`).join('')}</div>
      <div class="lvtabs rngtabs" id="rngTabs" aria-label="Filter NPCs by weapon range">${[['all', 'All weapons', lvShown.length], ['melee', '⚔ Melee only', lvShown.filter(m => npcRangeCat(m) === 'melee').length], ['ranged', '🏹 Has Ranged / Spell', lvShown.filter(m => npcRangeCat(m) !== 'melee').length]].map(([k, lbl, cnt]) => `<button class="small ${rngTab === k ? 'on' : ''}" data-rng="${k}">${lbl} <span class="muted">${cnt}</span></button>`).join('')}</div>
      <div class="muted small">Cards: ${esc(window.NPC_META?.file || '')} ${esc((window.NPC_META?.version || '').split(' - ')[0])} · click a card to zoom.${(window.NPC_META?.diffs || []).length ? ` <span class="warn">NPC deck differs from Core Stats (deck used): ${esc(window.NPC_META.diffs.join('; '))}</span>` : ''}</div>
      <div class="ctiles">${shown.map(m => { const n = count(m.name), pr = priceOf(m, P.lvl), nc = npcCardOf(m.name), fxn = nc && window.NPC_FX[nc.id];
        return `<div class="ctile ${n ? 'picked' : ''} lv${m.level || 1}" data-kind="${esc(m.name)}" data-level="${m.level || 1}">
          ${m.card && CARD[m.card] ? `<img class="cardimg ctcard" src="${CARD[m.card].img}" data-zoom="${m.card}" alt="${esc(monLabel(m))} card" title="Zoom: ${esc(CARD[m.card].text)}">` : ''}
          <div class="ct-head">${tokenDisc(m.name)}<div><b>${esc(monLabel(m))}</b>${m.display && m.display !== m.name && !m.renamed ? `<div class="muted small" title="Spelling in the sheet">sheet: ${esc(m.name)}</div>` : ''}</div><span class="ep" title="${pr !== m.ep ? `${m.ep} EP + ${pr - m.ep} (Level ${m.level} NPC in a Level ${P.lvl} fight: +1 EP per level below, Malcom, OPEN)` : 'EP cost'}">${pr} EP${pr !== m.ep ? `<small> (${m.ep}+${pr - m.ep})</small>` : ''}</span></div>
          <div class="ct-badges"><span class="st lvl">L${m.level || 1}</span>${m.role && !/^L\d$/.test(m.role) ? `<span class="st role" title="${esc(m.role)}">${esc(m.role.replace(/\s*\(.*\)$/, ''))}</span>` : ''}<span class="st tac" title="Auto DM tactic">${esc(m.tactic || 'Charger')}</span>${(() => { const rc = npcRangeCat(m); return rc === 'melee' ? '<span class="st rng melee" title="Melee weapons only">⚔ Melee only</span>' : rc === 'spell' ? '<span class="st rng spell" title="Has ranged spell attack">✨ Spell Ranged</span>' : '<span class="st rng ranged" title="Has ranged weapon attack">🏹 Ranged</span>'; })()}${fxn?.la ? `<span class="st la" title="Legendary Action: ${esc(fxn.la.text)}">⚡ ${esc(fxn.la.name)}</span>` : ''}</div>
          <div class="ct-stats"><span title="Life">❤ ${m.life}</span><span title="Speed">🏃 ${m.speed}</span><span title="Toughness">🛡️ ${m.tough}</span><span title="Attack">⚔ ${m.atk}</span><span title="Resilience">✦ ${m.res}</span><span title="Skill">★ ${m.skill}</span></div>
          ${nc ? `<div class="ct-abil small">${npcAttackOptions(m.name, nc).map(o => `<b title="${esc(o.type || '')}">${o.melee ? '⚔' : o.spell ? '🔥' : '🏹'} ${esc(o.name)}</b> ${o.melee ? 'melee' : `R${o.range}`}${o.area ? ' area' : ''} ${o.noDamage ? '(no Dmg)' : o.dmg + ' Dmg'}`).join(' / ')}${nc.abilities.map(a => { const pa = parseNpcAbility(a); return ` · <span class="st ab ${pa.def.auto === false ? 'partial' : ''}" title="${esc(pa.def.note || '')}">${esc(pa.def.badge || a)}</span>`; }).join('')}</div>` : ''}
          <div class="ct-qty"><button class="small" data-minus="${esc(m.name)}" ${n ? '' : 'disabled'}>−</button><b class="cnt">${n}</b><button class="small" data-plus="${esc(m.name)}">+</button></div>
        </div>`; }).join('')}</div>
    </section>
    <section class="panel parchment encpanel"><h2>This encounter</h2><button id="presets">Preset Encounters</button>
      <div class="epmeter ${over > 0 ? 'over' : ''}" id="epMeter"><div class="bar"><i style="width:${pct}%"></i></div>
        <div><b id="epSpent">${ep}</b> / <b id="epBudget">${P.budget}</b> EP <span class="muted small">(budget = ${P.n} PCs × (Level ${P.lvl} + ${C.epBudgetLevelAdd ?? 2}))</span></div>
        ${over > 0 ? `<div class="warn" id="epWarn">⚠ Over budget by ${over} EP. Allowed: this will be a harder fight.</div>` : P.n ? '' : '<div class="muted small">Have heroes join the table to set the budget.</div>'}
        ${warns.map(x => `<div class="warn small encwarn">⚠ ${esc(x)}</div>`).join('')}
        <div class="muted small">Prices: Level ${P.lvl} party; lower-level NPCs cost +${C.npcPricing?.levelGapEp ?? 1} EP per level below.</div></div>
      <div class="btnrow"><button id="encRandom">🎲 Random encounter</button><button id="encClear" class="danger" ${items.length ? '' : 'disabled'}>Clear</button></div>
      <label class="small muted">Random encounters use the pool: <select id="dmPool">${Object.keys(C.encounterPools).map(p => `<option ${p === store.pool ? 'selected' : ''}>${esc(p)}</option>`).join('')}</select></label>
      <div class="enclist">${items.length ? items.map((it, i) => { num[it.kind] = (num[it.kind] || 0) + 1; const m = MON[it.kind];
        return `<div class="encrow">${tokenDisc(it.kind, creatureToken(it.kind).tag + num[it.kind])}<input data-rename="${i}" value="${esc(it.label)}" maxlength="32" placeholder="${esc(monLabel(m))} ${num[it.kind]}" title="Optional name, e.g. Grak the Troll"><span class="muted small">L${m.level || 1} · ${priceOf(m, P.lvl)} EP</span><button class="small" data-del="${i}" title="Remove">✕</button></div>`; }).join('')
        : '<p class="muted">Pick creatures with + on the left, or roll a random encounter.</p>'}</div>
      <label>Starting area <span class="muted small">(drag tokens to exact hexes at the table before Start Battle)</span></label>
      <select id="encArea">${Object.entries(C.monsterAreas).map(([k, a]) => `<option value="${k}" ${k === store.custom.area ? 'selected' : ''}>${esc(a.name)}</option>`).join('')}</select>
      <h3>Saved encounters</h3>
      <div class="row"><input id="encName" placeholder="Name this encounter" maxlength="40"><button id="encSave" ${items.length ? '' : 'disabled'}>💾 Save encounter</button></div>
      ${saved.length ? `<div class="row"><select id="encLoadSel">${saved.map(n => `<option>${esc(n)}</option>`).join('')}</select><button id="encLoad">Load</button><button id="encDelSaved" class="danger">Delete</button></div>` : '<p class="muted small">No saved encounters yet.</p>'}
      <button id="encUse" class="primary big" ${items.length && P.n ? '' : 'disabled'}>Use this encounter → game table</button>
      ${P.n ? '' : '<div class="muted small">Have a hero join the table to play.</div>'}
    </section>
  </div>`;
  const commit = () => { save(); showDmSetup(); };
  wireZoom(app);
  $('#dmBack').onclick = () => showLobby();
  $$('[data-lv]').forEach(b => b.onclick = () => { store.dmLevel = b.dataset.lv === 'all' ? 'all' : +b.dataset.lv; commit(); });
  $$('[data-rng]').forEach(b => b.onclick = () => { store.dmRangeFilter = b.dataset.rng; commit(); });
  $$('[data-plus]').forEach(b => b.onclick = () => { const k = b.dataset.plus; items.push({ kind: k, label: '' }); store.encMode = 'custom'; commit(); });
  $$('[data-minus]').forEach(b => b.onclick = () => { const k = b.dataset.minus; const i = items.map(it => it.kind).lastIndexOf(k); if (i >= 0) items.splice(i, 1); commit(); });
  $$('[data-del]').forEach(b => b.onclick = () => { items.splice(+b.dataset.del, 1); commit(); });
  $$('[data-rename]').forEach(inp => inp.onchange = () => { items[+inp.dataset.rename].label = inp.value.trim(); save(); });
  $('#encRandom').onclick = () => { const e = buildEncounter(P.n || 1, P.lvl); store.custom.items = e.list.map(m => ({ kind: m.name, label: '' })); store.encMode = 'custom'; commit(); };
  $('#presets').onclick = e => showPresets(e.currentTarget,true);
  $('#encClear').onclick = () => { store.custom.items = []; commit(); };
  $('#dmPool').onchange = e => { store.pool = e.target.value; save(); };
  $('#encArea').onchange = e => { store.custom.area = e.target.value; save(); };
  $('#encSave').onclick = () => { const n = $('#encName').value.trim(); if (!n) { $('#encName').classList.add('err'); $('#encName').focus(); return; }
    store.savedEncounters[n] = { items: items.map(it => ({ ...it })), area: store.custom.area, savedAt: new Date().toISOString() }; commit(); toast(`Saved "${n}".`); };
  if ($('#encLoad')) {
    $('#encLoad').onclick = () => { const s = store.savedEncounters[$('#encLoadSel').value]; if (!s) return;
      const before = (s.items || []).length; store.custom = { items: cleanItems(s.items), area: C.monsterAreas[s.area] ? s.area : 'east' }; store.encMode = 'custom'; commit();
      if (store.custom.items.length < before) toast('Some creatures were dropped: no longer in the catalog.'); };
    $('#encDelSaved').onclick = async () => { const n = $('#encLoadSel').value;
      if (await ask('Delete saved encounter?', `Delete <b>${esc(n)}</b>?`, [{ label: 'Delete', value: true, cls: 'danger' }, { label: 'Cancel', value: false }])) { delete store.savedEncounters[n]; commit(); } };
  }
  $('#encUse').onclick = () => { store.encMode = 'custom'; save(); startTable(); };
  if (MP.afterDmSetup) MP.afterDmSetup();
}

// =====================================================================
// Character creation dialog
// =====================================================================

// =====================================================================
// v1.12.0 CHARACTER CREATOR — three screens (slides 2-12): deck backs → hero cards → level picks (+ Spells screen for Casters/Hybrids).
// Every pool, pick count, swap limit and copy limit comes from js/creator_pools.js (tools/build_creator_pools.py reads Malcom's grid).
// Level-up model (brief v0.4): at level L you ADD the level's picks from any level you can reach (this level's cards by default, "earlier
// levels" shows the rest) and may REPLACE (drop) older cards of that type; Caster spells must drop 1 at L2/L3 (Wizard 3 → 4 → 5 known).
// Power-ups: deck of 10 at L1 (max 2 copies); at L2/L3 add up to the swap limit and drop the same number so the deck stays 10.
// The saved character keeps the old shape (equipment/abilities/spells/powerups/level) plus build = { v:112, add, drop } for re-editing.
// =====================================================================
const CPOOL = window.CREATOR_POOLS;
const CGROUPS = ['equipment', 'abilities', 'powerups', 'spells'];
const CGLBL = { equipment: 'Equipment', abilities: 'Abilities', powerups: 'Power-Ups', spells: 'Spells' };
const CGTY = { equipment: 'equip', abilities: 'abil', powerups: 'pu', spells: 'spell' };
const emptyLv = () => ({ equipment: [], abilities: [], powerups: [], spells: [] });
const gridCard = (type, id) => CPOOL.cards.find(c => c.cls === type && c.id === id);
const DM_MAXL = C.dmMaxLevel || 3;   // v1.18: the DM / encounter builder keep every NPC (Level 1-3) even though hero creation is Level 1 only
const MAXL = C.maxLevel || 3, LEVELS = () => [1, 2, 3].filter(l => l <= MAXL);   // v1.14: Level 1 only
const gridLevel = (type, id) => gridCard(type, id)?.level ?? CARD[id]?.level ?? 1;
const groupOfType = t => ({ Equipment: 'equipment', Ability: 'abilities', 'Power-up': 'powerups', Spell: 'spells' })[t];
// a saved character without a build (made before v1.12) gets one from its cards: each card goes in at its level (nothing is lost)
function buildFromChar(ch) {
  const type = ch.type || typeOfStyle(ch.style), lv = Math.max(1, Math.min(MAXL, ch.level || 1)), add = { 1: emptyLv(), 2: emptyLv(), 3: emptyLv() };
  for (const g of CGROUPS) for (const id of ch[g] || []) add[Math.max(1, Math.min(lv, gridLevel(type, id)))][g].push(id);
  return { v: 112, add, drop: { 1: emptyLv(), 2: emptyLv(), 3: emptyLv() }, migrated: true };
}
function migrateV112() {
  if (!CPOOL) return 0; let n = 0;
  const active = new Set(CPOOL.cards.map(row => row.id));
  for (const ch of store.characters) {
    const retired = ch.level > MAXL || CGROUPS.some(g => ch[g]?.some(id => !active.has(id)));
    if (retired) {
      ch.retiredBuild ??= {level:ch.level, build:ch.build, ...Object.fromEntries(CGROUPS.map(g=>[g,ch[g]]))};
      ch.needsCardReview = true;
      ch.level = 1;
      for (const g of CGROUPS) ch[g] = (ch[g] || []).filter(id => active.has(id));
    }
    if (retired || !ch.build) { ch.build = buildFromChar(ch); n++; }
  }
  if (n) save(); return n;
}
function openCreator(edit) {
  const b0 = edit ? JSON.parse(JSON.stringify(edit.build || buildFromChar(edit))) : null;
  const d = { type: edit ? edit.type || typeOfStyle(edit.style) : null, style: edit?.style || null, classCard: edit?.classCard || null, name: edit?.name || '',
    level: 1, screen: edit ? 'cards' : 'deck', add: b0?.add || { 1: emptyLv(), 2: emptyLv(), 3: emptyLv() }, drop: b0?.drop || { 1: emptyLv(), 2: emptyLv(), 3: emptyLv() }, earlier: { spells: true } };   // spells: any level reached is shown by default
  for (const L of [1, 2, 3]) { d.add[L] = { ...emptyLv(), ...(d.add[L] || {}) }; d.drop[L] = { ...emptyLv(), ...(d.drop[L] || {}) }; }
  const m = modal('<div id="cr2" class="cr2"></div>', 'creator2'); const root = $('#cr2', m);
  const close = () => { m.remove(); document.removeEventListener('keydown', onKey); };
  const PK = L => CPOOL.picks[d.type][L], DROP = (L, g) => CPOOL.mustDrop?.[d.type]?.[L]?.[g] || 0, MAXC = CPOOL.maxCopies || 2, DECK = CPOOL.deckSize || 10;
  const hasSpells = () => !!(d.type && PK(1).spells);
  const universalIds = new Set(window.STUDIO_CARDS.filter(row => row[4] === 'Universal').map(row => row[1]));
  const access=new Map(window.STUDIO_CARDS.map(row=>[row[1],row[4].split(' / ')]));
  let activeFilter='all';
  const take = (arr, rm) => { const a = [...arr]; for (const x of rm) { const i = a.indexOf(x); if (i >= 0) a.splice(i, 1); } return a; };
  const held = (L, g) => { let a = []; for (let l = 1; l <= L; l++) a = [...take(a, d.drop[l][g]), ...d.add[l][g]]; return a; };
  // Eligibility belongs to the deck row. A card can be shared in one deck
  // and specific to a single hero in another, regardless of its ID prefix.
  const pool = (L, g, earlier) => {
    const rows = CPOOL.cards.filter(row => row.cls === d.type && row.type === g
      && (earlier ? row.level <= L : row.level === L) && CARD[row.id] && !CARD[row.id].textOnly);
    const ids = new Set(rows.filter(row => (row.style === 'Shared' || row.style === d.style)).map(row => row.id));
    return [...ids];
  };

  // Only clean the editor's private copy. Cancel preserves the original build.
  const replacements = new Set();
  if (edit) for (const L of LEVELS()) for (const g of CGROUPS) {
    const allowed = new Set(pool(L, g, true));
    d.add[L][g] = d.add[L][g].filter(id => {
      if (allowed.has(id)) return true;
      replacements.add(CARD[id]?.name || id);
      return false;
    });
  }
  const need = (L, g) => { const n = g === 'powerups' && L === 1 ? DECK : (PK(L)[g] || 0); if (g === 'powerups') return n;
    const avail = pool(L, g, true).filter(id => !held(L - 1, g).includes(id)).length; return Math.min(n, avail); };
  const full = (L, g) => d.add[L][g].length >= need(L, g);
  const done = (L, g) => { const a = d.add[L][g].length, r = d.drop[L][g].length;
    if (g === 'powerups') return L === 1 ? a === DECK : held(L, g).length === DECK && a <= need(L, g);
    if (g === 'spells') return a === need(L, g) && r === Math.min(DROP(L, g), held(L - 1, g).length);
    return a === need(L, g) && r >= Math.min(DROP(L, g), held(L - 1, g).length) && r <= a; };
  const groupsOf = scr => scr === 'spells' ? ['spells'] : ['equipment', 'abilities', 'powerups'];
  const lvDone = (L, scr) => (scr === 'all' ? [...groupsOf('cards'), ...(hasSpells() ? ['spells'] : [])] : groupsOf(scr)).every(g => done(L, g));
  const upTo = (L, scr) => [1, 2, 3].filter(l => l <= L).every(l => lvDone(l, scr));
  // keep later levels consistent after an earlier level changes
  function sanitize() { for (const g of CGROUPS) for (const L of [1, 2, 3]) {
    if (g === 'spells' && !DROP(L, g)) d.drop[L][g] = [];   // only Casters replace spells
    const before = held(L - 1, g);
    d.drop[L][g] = d.drop[L][g].filter((id, i, a) => a.slice(0, i + 1).filter(x => x === id).length <= before.filter(x => x === id).length);
    if (g !== 'powerups') d.add[L][g] = d.add[L][g].filter((id, i, a) => !take(before, d.drop[L][g]).includes(id) && a.indexOf(id) === i);
    else d.add[L][g] = d.add[L][g].filter((id, i, a) => held(L - 1, g).filter(x => x === id).length - d.drop[L][g].filter(x => x === id).length + a.slice(0, i + 1).filter(x => x === id).length <= MAXC);
  } }
  const copies = (L, id) => held(L, 'powerups').filter(x => x === id).length;
  const countOf = (g,id) => d.add[d.level][g].filter(x=>x===id).length;
  // One transaction for previews, quick controls and drag/drop. Cancel never spends a slot.
  function changeCount(g,id,count) {
    const L=d.level, selected=d.add[L][g], current=countOf(g,id);
    if (count===current || count<0 || !pool(L,g,true).includes(id)) return;
    if (g==='powerups' ? copies(L,id)+count-current>MAXC : count>1) return;
    if (count>current && g!=='powerups' && held(L-1,g).includes(id)) return;
    const extra=count-current;
    const commit=indices=>{
      const next=selected.slice();
      if (extra<0) {
        for (let i=0;i< -extra;i++) next.splice(next.lastIndexOf(id),1);
      } else {
        for (const i of indices) next[i]=id;
        for (let i=indices.length;i<extra;i++) next.push(id);
      }
      d.add[L][g]=next;
      render();
      if (Z) drawZoom();
    };
    const slots=selected.length+extra-need(L,g);
    if (slots<=0) return commit([]);
    const dialog=document.createElement('dialog');
    dialog.className='deck-swap';
    const choices=selected.map((old,i)=>old===id?'':`<button data-out="${i}" aria-pressed="false">
      <img draggable="false" src="${esc(CARD[old].img)}" alt=""><span>${esc(CARD[old].name)}</span></button>`).join('');
    dialog.innerHTML=`<h2 id="swapTitle">Replace ${slots===1?'a card':slots+' cards'}</h2>
      <p>Your ${CGLBL[g].toLowerCase()} slots are full. Choose ${slots===1?'which card':slots+' cards'} to replace with <b>${esc(CARD[id].name)}</b>.</p>
      <div class="swap-choices">${choices}</div>
      <div class="swap-actions"><button id="swapCancel">Cancel</button>
      ${slots>1?'<button id="swapApply" class="primary" disabled>Replace selected</button>':''}</div>`;
    dialog.setAttribute('aria-labelledby','swapTitle');
    m.append(dialog);
    const chosen=new Set(), apply=$('#swapApply',dialog);
    const finish=()=>{dialog.close();commit([...chosen]);};
    $$('[data-out]',dialog).forEach(bt=>bt.onclick=()=>{
      const i=Number(bt.dataset.out);
      if (chosen.has(i)) chosen.delete(i);
      else if (chosen.size<slots) chosen.add(i);
      if (slots===1) return finish();
      bt.setAttribute('aria-pressed',String(chosen.has(i)));
      apply.disabled=chosen.size!==slots;
    });
    if (apply) apply.onclick=finish;
    $('#swapCancel',dialog).onclick=()=>dialog.close();
    dialog.onclick=e=>{
      if(e.target!==dialog)return;
      const r=dialog.getBoundingClientRect();
      if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();
    };
    dialog.onclose=()=>dialog.remove();
    dialog.showModal();
  }
  function wirePicks() {
    $$('[data-quick]',root).forEach(bt=>bt.onclick=()=>{
      const [g,id,delta]=bt.dataset.quick.split('|');
      changeCount(g,id,countOf(g,id)+Number(delta));
    });
    const pool=$('.cr2-pool',root),help=$('.pool-help',root),initial=help.textContent;
    let dragging;
    const reset=()=>{
      pool.classList.remove('return-card');
      help.textContent=initial;
      dragging=null;
      $$('[data-cg]',root).forEach(b=>b.classList.remove('accepts','over'));
    };
    $$('.cslot.new [data-chz]',root).forEach(el=>{
      el.draggable=true;
      el.ondragstart=e=>{
        const [g,id]=el.dataset.chz.split('|');
        dragging={g,id,removing:true};
        e.dataTransfer.effectAllowed='move';
        e.dataTransfer.setData('text/plain',CARD[id].name);
        pool.classList.add('return-card');
        help.textContent='Drop in the highlighted area to remove one copy of '+CARD[id].name;
      };
      el.ondragend=reset;
    });
    pool.ondragover=e=>{
      if(!dragging?.removing)return;
      e.preventDefault();
      e.dataTransfer.dropEffect='move';
    };
    pool.ondrop=e=>{
      if(!dragging?.removing)return;
      e.preventDefault();
      const {g,id}=dragging;
      reset();
      changeCount(g,id,countOf(g,id)-1);
    };
    $$('[data-pz]',root).forEach(el=>{
      el.draggable=true;
      el.ondragstart=e=>{
        const [g,id]=el.dataset.pz.split('|');
        if(countOf(g,id)>=(g==='powerups'?MAXC:1)){e.preventDefault();return;}
        dragging={g,id};
        e.dataTransfer.effectAllowed='copy';
        e.dataTransfer.setData('text/plain',CARD[id].name);
        $(`[data-cg="${g}"]`,root).classList.add('accepts');
      };
      el.ondragend=reset;
    });
    $$('[data-cg]',root).forEach(box=>{
      box.ondragover=e=>{
        if(dragging?.removing || dragging?.g!==box.dataset.cg)return;
        e.preventDefault();e.dataTransfer.dropEffect='copy';box.classList.add('over');
      };
      box.ondragleave=e=>{if(!box.contains(e.relatedTarget))box.classList.remove('over');};
      box.ondrop=e=>{
        if(dragging?.removing || dragging?.g!==box.dataset.cg)return;
        e.preventDefault();
        const {g,id}=dragging;
        reset();
        changeCount(g,id,countOf(g,id)+1);
      };
    });
  }
  // Only check persistent loadout requirements. Combat timing and targets vary by turn.
  function deckAdvice() {
    const gear=held(d.level,'equipment'), spells=held(d.level,'spells');
    const weapons=gear.map(weaponOf).filter(Boolean);
    const ranged=weapons.some(w=>w.kind==='ranged'), thrown=weapons.some(w=>w.throwRange);
    const melee=weapons.some(w=>w.kind==='melee'), shield=gear.some(id=>FX[id]?.shield);
    const attacks=spells.map(id=>FX[id]?.spell).filter(sp=>sp?.kind==='attack'&&!sp.weaponAttack);
    const damaging=attacks.filter(sp=>!sp.noDamage);
    function warning(id) {
      const fx=FX[id]||{}, req=fx.req||[];
      if(req.includes('hasShield')&&!shield)return 'Equip a shield to use this card.';
      if((fx.spell?.weaponAttack || id==='ARC-PWR-01') && !weapons.some(w=>w.kind==='ranged'&&!w.slow))
        return 'Equip a ranged weapon without Slow.';
      if(!ranged && (fx.spell?.kind==='archerStep' || id==='D2-RNG-PWR-04'))
        return 'Equip a ranged weapon such as a bow.';
      if(!ranged && !thrown && (req.includes('ranged') || ['ARC-ABL-03','D2-ARC-ABL-03','D2-ARC-PWR-03','D2-ARC-PWR-04','WAR-EQP-15','D2-RNG-SPL-04'].includes(id)))
        return 'Equip a weapon that can make ranged attacks.';
      if(!melee && ['WAR-ABL-02','WAR-PWR-15'].includes(id))return 'Equip a melee weapon.';
      if(!weapons.length && ['L1X-011','L1X-013','L1X-022','RNG-SPL-01','D2-RNG-PWR-05'].includes(id))return 'Equip a weapon for this effect.';
      if(id==='L1X-015'&&!weapons.length&&!attacks.length)return 'Choose a weapon or a Spell Attack.';
      if(req.includes('spell')&&!damaging.length)return 'Choose a damaging Spell Attack.';
      if(id==='L1X-024'&&!damaging.some(sp=>!sp.area&&!sp.line&&!(sp.count>1)))return 'Choose a damaging single-target Spell Attack.';
      return '';
    }
    const issues=[];
    if(!weapons.length)issues.push(d.type==='Caster'?'No weapon equipped. Casters have no basic attack.':'No weapon equipped. You can still make a basic melee attack.');
    for(const id of new Set(CGROUPS.flatMap(g=>held(d.level,g)))){
      const msg=warning(id);
      if(msg)issues.push(CARD[id].name+' — '+msg);
    }
    return {warning,issues};
  }
  function toggleDrop(id, g) { const L = d.level, r = d.drop[L][g], i = r.indexOf(id);
    if (i >= 0) { r.splice(i, 1); return; }
    if (g === 'spells' && !DROP(L, g)) { toast(`${d.type}s never swap spells: they keep every spell they know.`); return; }   // ruling: only Casters replace a spell
    if (g === 'spells' && r.length >= DROP(L, g)) { toast(`Level ${L}: replace exactly ${DROP(L, g)} spell.`); return; }
    const lim = g === 'powerups' ? need(L, g) : d.add[L][g].length || need(L, g);
    if (r.length >= lim) { toast(g === 'powerups' ? `Level ${L}: swap up to ${need(L, g)} Power-Ups.` : 'Each new pick can replace one older card.'); return; }
    r.push(id); }
  // ---------- zoom (up to 90% of the screen; ‹ › step through the group) ----------
  const heroGuide = {
    Warrior: ['Frontline Defender', 'When the gate splinters, the Warrior steps into the breach. Behind his battered shield, the wounded find shelter and the wavering find their nerve.'],
    Barbarian: ['Heavy Hitter', 'The half-giant laughs when the spears come down. One swing of his axe can open a path through a shield wall wide enough for a warband.'],
    Archer: ['Long-Range Marksman', 'The elf draws his bow at the first glint of steel among the trees. By the time the ambush begins, its captain already wears a feathered shaft.'],
    Assassin: ['Mobile Striker', 'A crowded battlefield gives the Assassin a hundred places to hide. A momentary opening, a blade between the ribs, and she is gone in the press of bodies.'],
    Wizard: ['Offensive Spellcaster', 'The Wizard knows the secret names of fire and storm. A whisper kindles a spark in his palm. When he speaks the last syllable, the sky splits open.'],
    Druid: ['Battlefield Control', 'The forest remembers the Druid’s footsteps. At her call, roots coil around marching boots and healing herbs push through the trampled earth.'],
    Bard: ['Party Support', 'With a silver flute and a wicked ear for rhyme, this halfling can rally a broken company or make a proud knight stumble over his own sword.'],
    Paladin: ['Holy Champion', 'The oath he swore at dawn still burns along his blade. When darkness closes around his companions, the Paladin carries that first light into the fray.'],
    Cleric: ['Armored Healer', 'The dwarf kneels beside the fallen, his prayer barely audible above the clash of steel. Beneath his hand, a faltering heartbeat grows strong again.'],
    Ranger: ['Ranged Skirmisher', 'A bent fern tells her how long ago her quarry passed. A thread of wild magic binds the hunt, and the elf slips through the brush with an arrow ready.']
  };
  let Z = null;
  function zoom(list, i, kind, g) { Z = { list, i, kind, g }; drawZoom(); }
  function drawZoom() {
    $('.cz', m)?.remove(); if (!Z) return; const id = Z.list[Z.i], c = CARD[id]; if (!c) return;
    const hero = Z.kind === 'hero' || Z.g === 'hero';
    const category = hero ? d.type : CGLBL[Z.g];
    const [heading, description] = hero ? (heroGuide[c.name] || [c.name, '']) : [c.name, c.text || ''];
    const back = Z.kind === 'view' ? 'Back to deck' : hero ? 'Back to heroes' : 'Back to ' + category.toLowerCase();
    let acts = '';
    if (Z.kind === 'hero') acts = `<button class="primary big" id="czSelect">Select ${esc(c.name)}</button>`;
    else if (Z.g === 'powerups') {
      const n = d.add[d.level].powerups.filter(x => x === id).length;
      acts = `<div class="copy-count"><span id="copiesLabel">Copies this level</span>
        <div class="czqty" role="group" aria-labelledby="copiesLabel">${[0,1,2].map(q =>
          `<button data-czq="${q}" aria-pressed="${n === q}" class="${n === q ? 'on' : ''}">${q}</button>`).join('')}</div></div>`;
    } else if (!hero) {
      const on = d.add[d.level][Z.g].includes(id);
      acts = `<button class="primary big" id="czPick">${on ? 'Remove' : 'Select'} ${esc(c.name)}</button>`;
    }
    const preset=Z.kind==='hero' && window.QUICK_PLAY.heroes.find(h=>classCardOf(h.style)?.id===id);
    if(preset) acts+='<button id="czPremade">Load Premade</button>';
    const div=previewFrame({c,hero,category,index:Z.i,total:Z.list.length,heading,description,acts,back,
      warning:hero?'':deckAdvice().warning(id),universal:universalIds.has(id)});
    m.appendChild(div);
    div.onclick = e => { if (e.target === div || e.target.tagName==='FIGURE' || e.target.id==='czExit') { Z=null; drawZoom(); } };
    $('#czClose', div).onclick = () => { Z = null; drawZoom(); };
    $('#czPrev', div).onclick = () => { Z.i = (Z.i - 1 + Z.list.length) % Z.list.length; drawZoom(); };
    $('#czNext', div).onclick = () => { Z.i = (Z.i + 1) % Z.list.length; drawZoom(); };
    if(preset) $('#czPremade',div).onclick=()=>{
      const rows=CGROUPS.filter(g=>preset[g].length).map(g=>
        `<dt>${CGLBL[g]}</dt><dd>${groupedNames(preset[g],key=>esc(CARD[key].name))}</dd>`).join('');
      const note=edit ? 'Saving will update '+esc(edit.name)+'. Cancel the editor to keep the original.' :
        'You can edit the build before saving.';
      quickDialog(m,'Load premade '+preset.style+'?',`
        <div class="qp-hero"><img src="${esc(heroPortrait(id))}" alt=""><div><strong>${esc(preset.name)}</strong><br>${esc(preset.role)} · Level 1</div></div>
        <p>${esc(preset.tip)}</p><dl>${rows}</dl>
        <div>This replaces the name and all picks in your draft. ${note}</div>`,()=>{
          const build=buildFromChar({...preset,level:1,type:d.type});
          Object.assign(d,{style:preset.style,name:preset.name,classCard:id,level:1,screen:'cards',add:build.add,drop:build.drop});
          keepName=false; title=''; activeFilter='all'; replacements.clear();
          Z=null; drawZoom(); render();
        },'Load Premade');
    };
    if ($('#czSelect', div)) $('#czSelect', div).onclick = () => { const st = Object.keys(CPOOL.heroOrder).length && heroStyles().find(s => classCardOf(s)?.id === id);
      if (st !== d.style) { d.add = { 1: emptyLv(), 2: emptyLv(), 3: emptyLv() }; d.drop = { 1: emptyLv(), 2: emptyLv(), 3: emptyLv() }; }
      if (st !== d.style) { activeFilter='all'; title = ''; replacements.clear(); }
      if (!d.name.trim() || (!keepName && st !== d.style)) d.name = rollName(st);
      d.style = st; d.classCard = id; d.level = 1; d.screen = 'cards'; Z = null; drawZoom(); render(); };
    if ($('#czPick',div)) $('#czPick',div).onclick=()=>changeCount(Z.g,id,countOf(Z.g,id)?0:1);
    $$('[data-czq]',div).forEach(bt=>bt.onclick=()=>changeCount('powerups',id,+bt.dataset.czq));
  }
  const onKey = e => { if (!document.body.contains(m)) return document.removeEventListener('keydown', onKey);
    if (!Z || $('dialog[open]',m)) return; if (e.key === 'Escape') { Z = null; drawZoom(); } else if (e.key === 'ArrowRight') $('#czNext', m)?.click(); else if (e.key === 'ArrowLeft') $('#czPrev', m)?.click(); };
  document.addEventListener('keydown', onKey);
  const heroStyles = () => CPOOL.heroOrder[d.type].filter(s => classCardOf(s));
  const img = (id, cls = '', attrs = '') => `<img draggable="false" class="crc ty-${tyOf(id)} ${cls}" src="${CARD[id].img}" alt="${esc(CARD[id].name)}" title="${esc([CARD[id].name, CARD[id].text].filter(Boolean).join(': '))}" ${attrs}>`;
  // v1.13 note 11: cards scale to fill their area. For each box, choose the number of rows that gives the biggest card that still fits.
  // Cards in a row may overlap (each card shows at least `vis` of its width; hover lifts it) when that gives a bigger card.
  function fitBox(box, n, vis = 1, gap = 6, ratio = 1.4) {
    if (!box || !n) return; const W = box.clientWidth - 4, H = box.clientHeight - 4; let best = { h: 0, slot: 0, cols: 1 };
    for (let r = 1; r <= n; r++) {
      const cols = Math.ceil(n / r); let h = (H - gap * (r - 1)) / r, w = h / ratio, slot = w + gap;
      if (cols * w + (cols - 1) * gap > W) {                       // too wide side by side: overlap, or shrink if the overlap would hide too much
        slot = cols > 1 ? (W - w) / (cols - 1) : W;
        if (cols > 1 && slot < w * vis) { w = W / (1 + (cols - 1) * vis); h = w * ratio; slot = w * vis; }
        if (cols === 1) { w = Math.min(w, W); h = w * ratio; slot = w; }
      }
      if (h > best.h + 0.5) best = { h, slot, cols };
    }
    box.style.setProperty('--ch', Math.max(48, Math.floor(best.h)) + 'px');
    box.style.setProperty('--slot', Math.max(10, Math.floor(best.slot)) + 'px');
    box.style.setProperty('--cols', best.cols);
  }
  let keepName = !!edit;
  let title = edit?.nameTitle || '';
  const titled = base => title ? title.replace('@', () => base) : base;
  // Saved names from older games and manual table renames are already complete.
  if (title && edit.baseName && titled(edit.baseName) === edit.name) d.name = edit.baseName;
  else title = '';
  function rollName(style) {
    const names = window.HERO_NAMES?.[style]?.names || [];
    const used = new Set(store.characters.map(c => (c.baseName || c.name || '').trim().toLowerCase()));
    const others = names.filter(n => n.toLowerCase() !== d.name.trim().toLowerCase());
    const fresh = others.filter(n => !used.has(n.toLowerCase()));
    const pool = fresh.length ? fresh : others;
    return pool[Math.floor(Math.random() * pool.length)] || names[0] || style;
  }
  function fitCards() {
    $$('.cr2 .pfan', root).forEach(b => fitBox(b, b.querySelectorAll('.pc').length, 0.5));
    $$('.cr2 .crow', root).forEach(b => fitBox(b, b.querySelectorAll('.cslot').length, 0.45));
  }
  if (!window.__crFit) { window.__crFit = true; window.addEventListener('resize', () => { const r = document.querySelector('#cr2'); if (r && r.__fit) r.__fit(); }); }
  root.__fit = () => fitCards();
  // ---------- screens ----------
  function render() {
    sanitize();
    const top = (title, back) => `<div class="cr2-head hero-heading"><h2>${title}</h2><span class="sp"></span>${back ? `<button id="crBack2">‹ Back</button>` : ''}<button id="crCancel2">Cancel</button></div>`;
    if (d.screen === 'deck') {
      const guides = {
        Fighter: 'Fighters master steel and bow. Hold the line with a shield or pick off foes from afar.',
        Caster: 'Casters weave spells to unleash fire, bind their foes or turn the tide with a song.',
        Hybrid: 'Hybrids pair weapons with magic. Strike with steel, then call on divine or wild powers to aid your allies.'
      };
      root.innerHTML = top(edit ? 'Edit ' + esc(edit.name) : 'Character Creation', false) + `<div class="decks">${C.playableTypes.map(t => `
        <button class="deckback db-${t.toLowerCase()} ${d.type === t ? 'on' : ''}" data-deck="${t}" aria-label="${t} deck" aria-describedby="guide-${t}"><div class="dbface"><span class="dbname">${t}</span><span class="dborn">◆</span><span class="dbsub">Adventures Inc</span></div>
          <img draggable="false" src="${IMGV(C.deckBacks?.[t] || `img/decks/back_${t.toLowerCase()}.jpg`)}" alt="${t} deck" onerror="this.remove()">
          <span class="deck-guide" role="tooltip" id="guide-${t}">${esc(guides[t] || t)}</span></button>`).join('')}</div>
        <p class="hero-hint">Choose Your Deck</p>`;
    } else if (d.screen === 'hero') {
      root.innerHTML = top(esc(d.type), true) + `<div class="heroes" style="--n:${heroStyles().length}">${heroStyles().map(s => { const id = classCardOf(s).id; return `<button type="button" class="herofig ${d.style === s ? 'on' : ''}" data-hero="${id}" aria-label="Preview ${esc(s)}">${img(id, 'hero')}</button>`; }).join('')}</div>
        <p class="hero-hint">Choose Your Hero!</p>`;
    } else {
      const L = d.level, scr = d.screen, gs = groupsOf(scr);
      const base = levelBase(d.type, L, d.style), bon = cardBonuses([...held(L, 'equipment'), ...held(L, 'abilities')]);
      const lvBtn = l => { const ok = l === 1 || upTo(l - 1, scr); return `<button data-lv="${l}" class="${l === L ? 'on' : ''}" ${ok ? '' : 'disabled title="Finish the earlier level first"'}>Level ${l}</button>`; };
      const cardsDone = lvDone(L, 'cards'), spellsDone = !hasSpells() || lvDone(L, 'spells'), allDone = upTo(L, 'all');
      const btns = scr === 'cards'
        ? `${hasSpells() ? `<button id="crSpells" class="${cardsDone ? 'ready' : ''}">Choose Spells (L${L})</button>` : ''}${L < MAXL ? `<button id="crNextLv" class="${cardsDone ? 'ready' : ''}" ${cardsDone ? '' : 'disabled'}>Next Level Choices</button>` : ''}`
        : `<button id="crCardsScr">‹ Equipment, Abilities & Power-Ups</button>${L < MAXL ? `<button id="crNextLv" class="${spellsDone ? 'ready' : ''}" ${spellsDone ? '' : 'disabled'}>Next Spell Level</button>` : ''}`;
      const {warning,issues}=deckAdvice();
      const filterOptions=['all','Universal','Spellcasters',d.type,d.style]
        .filter(key=>key==='all' || gs.some(g=>pool(L,g,true).some(id=>access.get(id)?.includes(key))));
      if (!filterOptions.includes(activeFilter)) activeFilter='all';
      const filterBar=filterOptions.map(key=>{
        const active=activeFilter===key;
        return `<button data-filter="${key}" ${key==='all'||key==='Universal'?`data-universal="${key==='all'?0:1}"`:''} aria-pressed="${active}" class="${active?'on':''}" title="${key==='all'?'Every eligible card':'Cards printed for '+key}">${key==='all'?'All Eligible':key}</button>`;
      }).join('');
      const advice=issues.length?`<details class="deck-check"><summary title="${esc(issues.join('\n'))}">⚠ ${issues.length} ${issues.length===1?'tip':'tips'}</summary>
        <ul>${issues.map(text=>`<li>${esc(text)}</li>`).join('')}</ul></details>`:'';
      const badge=id=>warning(id)?`<span class="needs" title="${esc(warning(id))}" aria-label="${esc(warning(id))}">!</span>`:'';
      const categoryLabel = g => `<span class="card-category">${CGLBL[g]}</span>`;
      const chosen = g => { const before = held(L - 1, g), drops = d.drop[L][g], adds = d.add[L][g];
        let olds = before.map((id, i) => ({ id, dropped: before.slice(0, i + 1).filter(x => x === id).length <= drops.filter(x => x === id).length }));
        const items = [...olds.map(o => ({ ...o, old: true })), ...adds.map(id => ({ id }))].sort((a, b) => g === 'powerups' ? (a.id < b.id ? -1 : a.id > b.id ? 1 : 0) : 0);
        // Later Power-Up swaps are optional. Show the actual deck size there.
        const swaps = g === 'powerups' && L > 1;
        const target = swaps ? DECK : need(L, g);
        const count = swaps ? held(L, g).length : adds.length;
        const empty = target ? `Choose ${target} ${target === 1 ? 'card' : 'cards'} from below` : '';
        const requiredDrops = Math.min(DROP(L, g), before.length);
        const extra = swaps ? `Swaps ${adds.length}/${need(L, g)}` :
          requiredDrops ? `Replaced ${drops.length}/${requiredDrops}` : '';
        return `<section class="chosen g-${g} ${done(L, g) ? 'done' : ''}" data-cg="${g}"><h4>${categoryLabel(g)} <small>Level ${L}</small> <span class="cnt" data-cnt="${g}" aria-label="${count} of ${target}">${count}/${target}</span>${extra ? `<small>${extra}</small>` : ''}</h4>
          <div class="crow${items.length ? '' : ' awaiting-cards'}">${items.map(o => `<div class="cslot ${o.old ? 'old' : 'new'} ${o.dropped ? 'dropped' : ''}">${img(o.id, '', `data-chz="${g}|${o.id}"`)}${badge(o.id)}${o.old && L > 1 && (g !== 'spells' || DROP(L, g)) ? `<button class="small repl" data-drop="${g}|${o.id}" title="Replace this older card with one of this level's picks">${o.dropped ? '↺ Keep' : '✕ Replace'}</button>` : ''}${!o.old ? `<button class="small rm" data-rm="${g}|${o.id}" title="Remove">✕</button>` : ''}${o.old ? `<span class="lvtag">L${d.add[1][g].includes(o.id) ? 1 : 2}</span>` : ''}</div>`).join('') || `<span class="choose-count">${empty}</span>`}</div></section>`; };
      const poolHtml = g => { const eligible = pool(L, g, !!d.earlier[g] || pool(L, g).length === 0), fl = full(L, g);
        const ids=eligible.filter(id=>activeFilter==='all'||access.get(id)?.includes(activeFilter));
        return `<div class="pgrp g-${g} ${fl ? 'full' : ''}" data-pg="${g}" style="flex:${Math.max(3, ids.length)} 1 0"><div class="plbl">${categoryLabel(g)} <small>L${L}${d.earlier[g] || !pool(L, g).length ? ' + earlier' : ''} · ${ids.length} cards</small>${L > 1 ? `<label class="small"><input type="checkbox" data-earlier="${g}" ${d.earlier[g] ? 'checked' : ''}> earlier levels</label>` : ''}</div>
          ${ids.length?'':'<div class="empty-filter">No matching cards</div>'}<div class="pfan" style="--n:${ids.length}">${ids.map(id => { const on = d.add[L][g].includes(id), heldOld = g !== 'powerups' && held(L - 1, g).includes(id);
            const grey = !on && heldOld;
            const n=countOf(g,id), canAdd=n<(g==='powerups'?MAXC:1);
            const quick=delta=>{
              const label=(delta<0?'Remove ':fl?'Replace a card with ':'Add ')+CARD[id].name;
              return `<button class="quick" data-quick="${g}|${id}|${delta}" title="${esc(label)}" aria-label="${esc(label)}">${delta<0?'−':'+'}</button>`;
            };
            return `<div class="pc ${on ? 'on' : ''} ${grey ? 'grey' : ''}">${img(id, '', `data-pz="${g}|${id}"`)}${badge(id)}<div class="pick-tools">${canAdd?quick(1):''}${n?quick(-1):''}</div>${CARD[id].textOnly ? '<span class="tonly">text only</span>' : ''}${g === 'powerups' && copies(L, id) ? `<span class="copies">×${copies(L, id)}</span>` : ''}</div>`; }).join('')}</div></div>`; };
      root.innerHTML = `<div class="cr2-head"><h2>${esc(d.style)} · ${scr === 'spells' ? 'Spells' : 'Cards'}</h2>${MAXL > 1 ? `<div class="toggle lvtog">${LEVELS().map(lvBtn).join('')}</div>` : '<span class="muted small lvone">Level 1</span>'}<div class="toggle deck-filters" aria-label="Card availability">${filterBar}</div>${advice}<span class="sp"></span>
          <button id="crBack2">‹ Hero cards</button><button id="crCancel2">Cancel</button>
          <div class="cr2-btns">${btns}<button id="crSave" class="primary ${allDone ? 'ready' : ''}" ${allDone ? '' : 'disabled title="Finish the picks of every level up to this one"'}>Save Character</button></div></div>
        ${replacements.size && !allDone ? `<div role="status" class="class-notice">Replace ineligible cards before saving · ${esc([...replacements].join(', '))}. Cancel keeps your original hero.</div>` : ''}
        <div class="cr2-main"><div class="cr2-hero"><h4 id="crFullName" aria-live="polite"></h4>${img(d.classCard, 'hero', `data-chz="hero|${d.classCard}"`)}
            <div class="name-picker">
              <input id="crName" aria-label="Character name" maxlength="50" placeholder="Character name" value="${esc(d.name)}">
              <label title="Choose a preset name">▾<select id="crPreset" aria-label="Choose a preset name">
                <option value="" disabled>Choose a name</option>
                ${(window.HERO_NAMES?.[d.style]?.names || []).map(n => `<option>${esc(n)}</option>`).join('')}
              </select></label>
              <button type="button" id="crRoll" title="Roll another name" aria-label="Roll another name">Roll</button>
            </div>
            <select id="crTitle" aria-label="Optional class title"><option value="">No title</option></select>
            <div class="crstats">${Object.keys(base).map(k => `<span data-stat="${k}">${STATN[k]} <b>${base[k] + bon[k]}</b></span>`).join('')}</div></div>
          <div class="cr2-chosen">${gs.map(chosen).join('')}</div></div>
        <div class="pool-help">Drag up to equip · Drag back here to remove · Click to inspect · Use + or − to change picks</div>
        <div class="cr2-pool">${gs.map(poolHtml).join('')}</div>`;
      const field = $('#crName', root), preset = $('#crPreset', root);
      const titles = $('#crTitle', root), preview = $('#crFullName', root);
      const patterns = window.HERO_NAMES?.[d.style]?.titles || [];
      for (const pattern of patterns) titles.add(new Option('', pattern));
      titles.value = title;
      function showTitle() {
        const base = d.name.trim() || 'Name';
        preview.textContent = titled(base);
        preview.title = preview.textContent;
        for (const option of titles.options) {
          if (option.value) option.text = option.value.replace('@', () => base);
        }
        field.setCustomValidity(preview.textContent.length > 50 ? 'Shorten the name or remove the title to stay within 50 characters.' : '');
      }
      titles.onchange = () => { title = titles.value; showTitle(); };
      function updateName(name, custom) {
        d.name = name;
        keepName = custom;
        showTitle();
        if (field.value !== name) field.value = name;
        preset.value = name;
        field.title = name;
        field.style.fontSize = name.length > 17 ? '12px' : '';
      }
      updateName(d.name, keepName);
      field.oninput = () => updateName(field.value, true);
      preset.onchange = () => updateName(preset.value, false);
      $('#crRoll', root).onclick = () => updateName(rollName(d.style), false);
      $$('[data-pz],[data-chz]',root).forEach(el=>{
        const id=(el.dataset.pz||el.dataset.chz).split('|')[1];
        const msg=warning(id);
        if(msg)el.title='⚠ '+msg+'\n'+el.title;
      });
      wirePicks();
      $$('[data-filter]',root).forEach(bt=>bt.onclick=()=>{activeFilter=bt.dataset.filter;render();});
      const tips=$('.deck-check',root);
      if(tips)tips.onfocusout=e=>{if(!tips.contains(e.relatedTarget))tips.open=false;};
      $$('[data-lv]', root).forEach(bt => bt.onclick = () => { d.level = +bt.dataset.lv; render(); });
      $$('[data-pz]', root).forEach(el => el.onclick = () => { const [g, id] = el.dataset.pz.split('|'); zoom([...$$(`[data-pg="${g}"] [data-pz]`, root)].map(x => x.dataset.pz.split('|')[1]), [...$$(`[data-pg="${g}"] [data-pz]`, root)].indexOf(el), 'pool', g); });
      $$('[data-chz]', root).forEach(el => el.onclick = () => { const [g, id] = el.dataset.chz.split('|'); const l = [...$$(`[data-chz^="${g}|"]`, root)].map(x => x.dataset.chz.split('|')[1]); zoom(l, $$('[data-chz]',root).filter(x=>x.dataset.chz.startsWith(g+'|')).indexOf(el), 'view', g); });
      $$('[data-drop]', root).forEach(bt => bt.onclick = () => { const [g, id] = bt.dataset.drop.split('|'); toggleDrop(id, g); render(); });
      $$('[data-rm]', root).forEach(bt => bt.onclick = () => { const [g, id] = bt.dataset.rm.split('|'); changeCount(g,id,countOf(g,id)-1); });
      $$('[data-earlier]', root).forEach(cb => cb.onchange = () => { d.earlier[cb.dataset.earlier] = cb.checked; render(); });
      if ($('#crSpells', root)) $('#crSpells', root).onclick = () => { d.screen = 'spells'; render(); };
      if ($('#crCardsScr', root)) $('#crCardsScr', root).onclick = () => { d.screen = 'cards'; render(); };
      if ($('#crNextLv', root)) $('#crNextLv', root).onclick = () => { d.level++; render(); };
      $('#crSave', root).onclick = finish;
    }
    $('#crCancel2', root).onclick = close;
    if ($('#crBack2', root)) $('#crBack2', root).onclick = () => { d.screen = d.screen === 'hero' ? 'deck' : 'hero'; render(); };
    $$('[data-deck]', root).forEach(bt => bt.onclick = () => { if (d.type !== bt.dataset.deck) { d.type = bt.dataset.deck; d.style = null; d.add = { 1: emptyLv(), 2: emptyLv(), 3: emptyLv() }; d.drop = { 1: emptyLv(), 2: emptyLv(), 3: emptyLv() }; } d.screen = 'hero'; render(); });
    $$('[data-hero]', root).forEach(el => el.onclick = () => { const l = heroStyles().map(s => classCardOf(s).id); zoom(l, l.indexOf(el.dataset.hero), 'hero'); });
    fitCards();
  }
  function finish() {
    const L = d.level; if (!upTo(L, 'all')) return;
    if (!$('#crName', root).reportValidity()) return;
    const baseName = d.name.trim() || rollName(d.style);
    const name = titled(baseName), trimL = o => ({ 1: o[1], 2: L >= 2 ? o[2] : emptyLv(), 3: L >= 3 ? o[3] : emptyLv() });
    const fields = { name, baseName, nameTitle: title, type: d.type, style: d.style, level: L, classCard: d.classCard, equipment: held(L, 'equipment'), abilities: held(L, 'abilities'), spells: held(L, 'spells'), powerups: held(L, 'powerups'),
      build: { v: 112, add: trimL(d.add), drop: trimL(d.drop) }, needsCardReview: false };
    let id;
    if (edit) { const c = store.characters.find(x => x.id === edit.id); Object.assign(c, fields, { edited: new Date().toISOString() }); id = c.id; }
    else { id = uid(); store.characters.push({ id, owner: store.current, ...fields, created: new Date().toISOString() }); }
    save(); close(); showLobby(id);
    toast(edit ? `Saved changes to ${name}.` : `${name} is ready. Select Join to take a seat.`);
  }
  render();
}

// =====================================================================
// HEX GRID (matches maps/hexgrid.py: pointy-top, radius 40px on 1920x1080, odd rows shifted right)
// =====================================================================
// v1.11: the grid is per map (C.mapGrids[id].hexRadius; default C.grid.hexRadius = 40, drawn by battleGrid).
// Start hexes / avoid lists / monster areas are authored on the base 40px grid and are converted by pixel position.
let WALLS = new Set();
let WALLEDGES = new Set();   // v1.19: invisible per-map wall hexes (map.walls = [[c,r],...], authored on the base grid): nothing may stand on or walk through them
let GR = { ...C.grid }, HW = Math.sqrt(3) * GR.hexRadius, HH = 1.5 * GR.hexRadius, GMAX = { c: 28, r: 18 }, GK = 1;
function setGrid(map) {
  const rad = (map && C.mapGrids && C.mapGrids[map.id] && C.mapGrids[map.id].hexRadius) || C.grid.hexRadius;
  GR = { ...C.grid, hexRadius: rad }; HW = Math.sqrt(3) * rad; HH = 1.5 * rad; GK = C.grid.hexRadius / rad;
  GMAX = { c: Math.ceil(GR.imgW / HW) + 1, r: Math.ceil(GR.imgH / HH) + 1 };
  WALLS = new Set(((map && map.walls) || []).map(([c, r]) => { const q = GK === 1 ? { c, r } : fromBase(c, r); return `${q.c},${q.r}`; }));
  // v1.19.1: wall LINES = blocked edges between two adjacent hexes (map.wallEdges = [[[c1,r1],[c2,r2]],...]). A hex a line only clips is still standable.
  WALLEDGES = new Set();
  const cv = ([c, r]) => { const q = GK === 1 ? { c, r } : fromBase(c, r); return `${q.c},${q.r}`; };
  for (const e of ((map && map.wallEdges) || [])) { if (!e || e.length !== 2) continue; const A = cv(e[0]), B = cv(e[1]); if (A !== B) { WALLEDGES.add(A + '|' + B); WALLEDGES.add(B + '|' + A); } }
}
const baseHexPx = (c, r) => { const w = Math.sqrt(3) * C.grid.hexRadius; return { x: c * w + (r & 1 ? w / 2 : 0), y: r * 1.5 * C.grid.hexRadius }; };
const fromBase = (c, r) => { if (GK === 1) return { c, r }; const p = baseHexPx(c, r); return pxToHex(p.x, p.y); };
function allHexes() { const out = []; for (let r = 0; r <= GMAX.r; r++) for (let c = 0; c <= GMAX.c; c++) if (inMap(c, r)) out.push({ c, r }); return out; }
const hexPx = (c, r) => ({ x: c * HW + (r & 1 ? HW / 2 : 0), y: r * HH });
const inBounds = (c, r) => { const p = hexPx(c, r); const m = Math.min(20, GR.hexRadius / 2); return r >= 1 && p.y <= GR.imgH - m && p.x >= m && p.x <= GR.imgW - m; };
const isWall = (c, r) => WALLS.size > 0 && WALLS.has(`${c},${r}`);
const inMap = (c, r) => inBounds(c, r) && !isWall(c, r);
function pxToHex(x, y) {
  const s = GR.hexRadius; let q = (Math.sqrt(3) / 3 * x - y / 3) / s, rr = (2 / 3 * y) / s;
  let cx = q, cz = rr, cy = -cx - cz; let rx = Math.round(cx), ry = Math.round(cy), rz = Math.round(cz);
  const dx = Math.abs(rx - cx), dy = Math.abs(ry - cy), dz = Math.abs(rz - cz);
  if (dx > dy && dx > dz) rx = -ry - rz; else if (dy > dz) ry = -rx - rz; else rz = -rx - ry;
  return { c: rx + (rz - (rz & 1)) / 2, r: rz };
}
const cube = (c, r) => { const x = c - (r - (r & 1)) / 2; return [x, -x - r, r]; };
function hexDist0(a, b) { const A = cube(a.c, a.r), B = cube(b.c, b.r); return Math.max(Math.abs(A[0] - B[0]), Math.abs(A[1] - B[1]), Math.abs(A[2] - B[2])); }
// v1.11 token sizes: a Giant covers 7 hexes (centre + the 6 around it). Distance/adjacency/range use the nearest footprint hex.
const isGiant = u => !!u && u.size === 'Giant' && u.side === 'npc';
function hexDist(a, b) { const d = hexDist0(a, b); return isGiant(a) || isGiant(b) ? Math.max(0, d - (isGiant(a) ? 1 : 0) - (isGiant(b) ? 1 : 0)) : d; }
const footprint = (u, at) => { const c = at ? at.c : u.c, r = at ? at.r : u.r; return isGiant(u) ? [{ c, r }, ...NB[r & 1].map(([dc, dr]) => ({ c: c + dc, r: r + dr }))] : [{ c, r }]; };
const NB = [[[1, 0], [0, -1], [-1, -1], [-1, 0], [-1, 1], [0, 1]], [[1, 0], [1, -1], [0, -1], [-1, 0], [0, 1], [1, 1]]];
const edgeBlocked = (c, r, c2, r2) => WALLEDGES.size > 0 && WALLEDGES.has(`${c},${r}|${c2},${r2}`);
// neighbours you can STEP to: on the map, not a blocked hex, and no wall line between the two hexes (pathing, movement, pushes, pulls)
const neighbors = (c, r) => NB[r & 1].map(([dc, dr]) => ({ c: c + dc, r: r + dr })).filter(h => inMap(h.c, h.r) && !edgeBlocked(c, r, h.c, h.r));
const hk = h => `${h.c},${h.r}`;
function hexPoly(c, r) { const p = hexPx(c, r), s = GR.hexRadius - 1.5; return [0, 1, 2, 3, 4, 5].map(i => { const a = Math.PI / 180 * (60 * i - 30); return `${(p.x + s * Math.cos(a)).toFixed(1)},${(p.y + s * Math.sin(a)).toFixed(1)}`; }).join(' '); }

// =====================================================================
// GAME STATE + ENGINE
// =====================================================================
let G = null;
const units = () => [...G.heroes, ...(G.comps || []), ...G.monsters];
const byId = id => G && units().find(u => u.id === id);
const alive = a => a.filter(u => u.life > 0);
const liveHeroes = () => alive(G.heroes), liveMonsters = () => alive(G.monsters);
const liveComps = () => alive(G.comps || []);
// v1.8 USER RULE Dying (heroes only): at 0 Life a hero is Down (not dead) until healed, 3 rounds pass, or 3 enemy hits land.
const isDownHero = u => !!u && u.side === 'pc' && !u.comp && u.life <= 0 && !u.dead && C.downedRule === 'dying';
const helpHeroes = () => G.heroes.filter(h => h.life > 0 || isDownHero(h));   // heroes a heal can target (standing or Down)
const compOf = (h, kind) => (G.comps || []).find(c => c.ownerId === h.id && c.comp === kind && c.life > 0);
const cardsOf = u => u.side === 'pc' ? [...u.cards.equipment, ...u.cards.abilities] : [];
const has = (u, id) => cardsOf(u).includes(id);
const hasFlag = (u, k) => cardsOf(u).some(id => FX[id]?.[k]);
const modSum = (u, k) => cardsOf(u).reduce((s, id) => s + (typeof FX[id]?.mods?.[k] === 'number' ? FX[id].mods[k] : 0), 0);
const hasMod = (u, k) => cardsOf(u).some(id => FX[id]?.mods?.[k]);
const dist = (a, b) => hexDist(a, b);
const adjacent = (a, b) => !!a && !!b && a !== b && hexDist(a, b) === 1;
const engaged = u => (u.side === 'pc' ? liveMonsters() : [...liveHeroes(), ...liveComps()]).some(e => adjacent(u, e));
const weaponOf = id => VWEAPON[id] || FX[id.split('|')[0]]?.weapon;
const weaponsOf = h => h.cards.equipment.filter(id => FX[id]?.weapon);
const isHidden = u => u.fx.some(f => f.hidden);
const isInvisible = u => !!(u && (u.fx || []).some(f => f.invisible));
const isConcealed = u => isHidden(u) || isInvisible(u);
const hasMageSight = u => !!(u && hasFlag(u, 'mageSight'));
function canSee(viewer, u) {
  if (!u || !isConcealed(u) || u.fx.some(f=>f.revealed)) return true;
  return hasMageSight(viewer);
}
function isFlying(u) {
  if (!u) return false;
  if (u.flies) return true;
  if (u.side === 'pc' && hasFlag(u, 'flying')) return true;
  if (u.side === 'npc' && typeof npcHas === 'function' && npcHas(u, 'flies')) return true;
  return false;
}
function spellDmgParts(h) {
  const parts = [];
  if (!h) return parts;
  cardsOf(h).forEach(id => { const v = FX[id]?.mods?.spellDmg; if (v) parts.push([CARD[id].name, v, id]); });
  return parts;
}
const spellDmgBonus = h => spellDmgParts(h).reduce((s, p) => s + p[1], 0);
function consumeFocusSpell(h) {
  const v = h && h.focusSpell || 0;
  if (h) h.focusSpell = 0;
  return v;
}
function dazeMax() { return (C.daze && C.daze.maxTurns != null) ? C.daze.maxTurns : 2; }
function dazeApply(caster, t) {
  if (!t) return;
  if ((t.fx || []).some(f => f.dazed)) { log(`${t.name} is already Dazed.`, 'muted'); return; }
  addFx(t, { dazed: true, dazeTurns: 0, speedZero: true }, 'fight', caster, 'Daze');
  log(`${t.name} is Dazed and loses turns until they pass a Resilience check (at most ${dazeMax()} turns).`, 'play');
}
function dazeRelease(u, why) {
  if (!u) return;
  retainEffects(u,f => !f.dazed);
  log(why || `${u.name} is no longer Dazed.`, 'play');
}
function dazeRecheck(u, opts = {}) {
  const fx = (u.fx || []).find(f => f.dazed);
  if (!fx) return { skipped: false };
  const caster = byId(fx.owner);
  const sv = resolveSpellSave(caster, u, Object.assign({ name: 'Daze' }, opts));
  if (sv.ok) {
    dazeRelease(u, `${u.name} passes the Daze check and can act normally.`);
    return { skipped: false, ok: true };
  }
  fx.dazeTurns = (fx.dazeTurns || 0) + 1;
  const max = dazeMax();
  log(`${u.name} fails the Daze check and loses this turn (${fx.dazeTurns} of ${max}).`, 'play');
  u._dazeSkip = true;
  if (fx.dazeTurns >= max) u._dazeEndAfterSkip = true;
  return { skipped: true, ok: false, turns: fx.dazeTurns };
}
function applyDazeSkip(u) {
  if (!u || !u._dazeSkip) return false;
  u._dazeSkip = false;
  u.moveLeft = 0;
  if (u.side === 'pc') { u.attacks = []; u.castThisTurn = true; }
  if (u.side === 'npc') { u.attacksLeft = 0; u.attacked = true; }
  if (u._dazeEndAfterSkip) { u._dazeEndAfterSkip = false; dazeRelease(u, `${u.name}'s Daze ends (${dazeMax()}-turn limit).`); }
  return true;
}

const enforce = () => C.enforceMoveAndRange && !G.freeMove;
// v1.11 Game Log: every log line is kept (G.log, the "Full log" view); DM/NPC actions, damage and hero rolls also get a one-line brief
function briefOf(msg) {
  if (!G || typeof msg !== 'string') return null;
  const us = units().slice().sort((a, b) => b.name.length - a.name.length);
  const a = us.find(u => msg.startsWith(u.name + ' ')); if (!a) return null;
  const rest = msg.slice(a.name.length + 1); let m;
  const res = /→ (CRITICAL HIT|HIT|MISS)/.exec(msg);
  if (res && /^(attacks |casts .+? at |ripostes |.{1,40}?: attacks )/.test(rest)) {
    const t = us.find(u => u !== a && rest.includes(' ' + u.name)); if (!t) return null;
    const outcome = res[1] === 'MISS' ? 'misses' : res[1] === 'CRITICAL HIT' ? 'critically hits' : 'hits';
    return { b: `${a.name} ${outcome} ${t.name}.`, k: a.side === 'npc' ? 'npc' : 'roll' };
  }
  if ((m = rest.match(/^takes (\d+) (?:poison )?Damage/))) return { b: `${a.name} takes ${m[1]} damage.`, k: 'dmg' };
  if (a.side === 'npc' && (m = rest.match(/^uses (.+?)(?: \(|[.:]|$)/))) return { b: `The ${a.name} uses "${m[1]}"`, k: 'npc', abil: true };
  if (a.side === 'pc' && (m = rest.match(/^(?:is (Poisoned \d+|pushed \d+ spaces?|pulled \d+ spaces?)|can't (move or attack on its next turn|attack on its next turn))/))) return { eff: `${a.name} ${m[1] ? 'is ' + m[1].replace(/^P/, 'p') : "can't " + m[2]}` };
  if (/^(is Down|is down|has died)/.test(rest)) return { b: msg.split(' (')[0].replace(/!$/, '') + '.', k: 'dmg' };
  return null;
}
function log(msg, cls = '', extra) {
  const e = { msg, cls, round: G.round }; let b = null; try { if(!extra?.dice)b = briefOf(msg); } catch (_) {}
  if (b && b.eff) { const prev = G.log.slice(0, 6).find(x => x.abil && x.round === G.round); if (prev) (prev.effs = prev.effs || []).push(b.eff); else e.b = b.eff + '.'; }
  else if (b) Object.assign(e, b);
  if (extra) Object.assign(e, extra);
  G.log.unshift(e);
  return e;
}
const briefText = l => l.b + (l.effs ? ` (${l.effs.join('; ')})` : '') + (l.abil && !l.b.endsWith('.') ? '.' : '');
const current = () => G && G.turn >= 0 ? byId(G.order[G.turn]) : null;

// Display and journal entries share the combat engine's own effect clocks.
const statusPaths={
  poison:'M5 15a9 9 0 1 1 14 0l-2 1v5H7v-5z M8 10h1v1H8z M15 10h1v1h-1z M10 19v2 M14 19v2',
  frost:'M12 2v20 M3 7l18 10 M3 17L21 7 M9 4l3 3 3-3 M9 20l3-3 3 3',
  root:'M12 2v17m-5-3 5 5 5-5M2 13c0 4 3 8 10 8s10-4 10-8M8 7h8',
  prone:'M2 20h20 M3 13l5-4 5 6h4 M20 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  stun:'M12 2l3 7 7 1-5 5 1 7-6-4-6 4 1-7-5-5 7-1z',
  veil:'M2 12Q12-3 22 12Q12 27 2 12 M4 3l16 18 M10 10a3 3 0 0 0 4 4',
  shield:'M12 2l9 4v6q0 6-9 10-9-4-9-10V6z M12 7v9 M8 11h8',
  weak:'M4 4l16 16 M16 20h4v-4 M5 14l9-9 M11 4l9 9 M5 10l5 5',
  mute:'M3 9h4l6-5v16l-6-5H3z M17 9l5 6m0-6-5 6',
  mark:'M12 4a8 8 0 1 0 .01 0 M12 1v6m0 10v6M1 12h6m10 0h6 M12 11v2',
  boon:'M12 2l3 7 7 3-7 3-3 7-3-7-7-3 7-3z',
  bane:'M12 21V3 M4 13l8 8 8-8 M5 5l7 7 7-7'
};
function effectClock(u,f){
  const source=byId(f.owner), name=source?.name||'the source';
  const next=(x,count)=>x===current()&&x.turnCount>count?'this turn':(x?.name||name)+"'s next turn";
  if(f.dazed)return 'Until a successful Resilience check or '+Math.max(0,dazeMax()-f.dazeTurns)+' more failed checks';
  if(f.entangleStuck)return 'Until a successful Resilience check or release';
  if(f.guiding)return 'Until the next attack against '+u.name;
  if(f.regenNext)return 'At the start of '+u.name+"'s next turn";
  const clock={
    ownerNextTurn:'At the start of '+name+"'s next turn",
    endTurn:'At the end of '+(source===current()?'this turn':name+"'s turn"),
    ownerEndTurn:'At the end of '+name+"'s turn",
    bearerEndNextTurn:'At the end of '+next(u,f.appliedAt),
    ownerEndNextTurn:'At the end of '+next(source,f.ownerAt),
    nextAttackOrOwnerEndNextTurn:'After the next attack or at the end of '+next(source,f.ownerAt),
    endRound:'At the end of this round',nextAttack:'After the next attack',nextHit:'After the next hit',
    fight:'Until the fight ends or the effect is removed'
  }[f.until]||'Until removed';
  const early=f.grabbedBy?'when the grab breaks':f.prone?'when standing up':f.hidden||f.invisible?'when revealed':
    f.planted?'when moving':f.vigil?'when triggered':f.song||f.inspired?'on the next qualifying attack':
    f.hunt||f.smiteNext?'on a qualifying hit':f.trail||f.hawkEye||f.weave||f.rune?'when used':'';
  return early?clock+' or '+early:clock;
}
function effectInfo(u,f){
  const source=byId(f.owner)?.name;
  const labels=[
    [f.dazed,'Dazed','stun','Speed 0. Failed Resilience checks cost a turn.'],
    [f.prone,'Prone','prone','Speed halved, rounded down. Melee attacks against this unit have advantage.'],
    [f.grabbedBy,'Grabbed','root','Speed 0 while held.'],
    [f.entangleStuck,'Entangled','root','Speed 0.'],
    [f.held,'Held','root','Speed 0.'],
    [f.speedZero,'Immobilized','root','Speed 0.'],
    [f.speed<0,'Slowed','frost'],
    [f.silenced,'Reactions blocked','mute','Cannot take reactions.'],
    [f.hidden||f.invisible,f.hidden?'Hidden':'Invisible','veil','Concealed from enemies.'],
    [f.revealed||f.preventHide,'Revealed','mark',f.preventHide?'Cannot hide.':'Concealment does not prevent targeting.'],
    [f.taunter||f.taunt,'Taunt','mark'],
    [f.rangerMark||f.markedBy||f.guiding,'Marked','mark',f.guiding?'The next attack against this target gets +1 Attack.':'Marked by '+source+'.'],
    [f.atk<0||f.tough<0||f.weakened,'Weakened','weak'],
    [f.tough>0,'Guarded','shield'],
    [f.inspired,'Inspired','boon','+1 Attack on the next attack.']
  ];
  const [,kind,icon,rule]=labels.find(row=>row[0])||[true,f.label||'Effect',f.challenge||f.offGuard?'bane':'boon'];
  const label=f.label&&f.label!=='Effect'?f.label:kind;
  const title=f.studio||kind===label||f.weakened||f.pounce?label:
    f.entangleStuck||f.dazed?kind:kind+' · '+label;
  const stats=Object.entries({speed:'Speed',atk:'Attack',dmg:'Damage',tough:'Toughness',res:'Resilience',skill:'Skill'})
    .filter(([key])=>typeof f[key]==='number'&&f[key]).map(([key,n])=>n+' '+(f[key]>0?'+':'−')+Math.abs(f[key])).join(', ');
  const detail=[rule,stats].filter(Boolean).join(' ')||CARD[f.studio]?.text||
    (f.offGuard?'Attacks treat this target as off guard.':f.regenNext?'Recover 1 Life.':label);
  return {title,icon,detail,clock:effectClock(u,f),source,kind,stats};
}
function conditions(u){
  if(!u||u.dead||(u.side==='npc'&&u.life<=0))return [];
  const list=(u.fx||[]).map(f=>effectInfo(u,f));
  if(u.skipNextAttack)list.unshift({title:'Dazed',icon:'stun',source:byId(u.dazeSource)?.name,detail:'Skips the next attack.',clock:'Ends when that attack is lost'});
  if(u.side==='npc'&&u.life>0)for(const h of G.heroes.filter(h=>h.quarry===u.id)){
    list.push({title:'Quarry',icon:'mark',source:h.name,detail:h.name+' gains +1 Attack against this target.',clock:'Until defeated or a new quarry is chosen'});
  }
  if(u.stunned)list.unshift({title:'Stunned',icon:'stun',detail:'Cannot attack.',clock:'Until the next attack phase is skipped'});
  if(u.poison>0)list.unshift({title:'Poisoned',icon:'poison',source:byId(u.poisonSource)?.name,
    detail:'Takes 1 damage at the start of each turn.',clock:'After '+u.poison+' more poison tick'+(u.poison===1?'':'s')});
  return list;
}
function statusIcon(c){
  return `<i class="sigil sigil-${c.icon}" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="${statusPaths[c.icon]}"/></svg></i>`;
}
function tokenConditions(u){
  const list=conditions(u);
  if(!list.length)return '';
  const icons=list.length>2?statusIcon(list[0])+'<i class="sigil">+'+(list.length-1)+'</i>':list.map(statusIcon).join('');
  return `<span class="token-effects" aria-hidden="true">${icons}</span>`;
}
function panelConditions(u){
  const pets=u.comp||u.side!=='pc'?[]:(G.comps||[]).filter(c=>c.ownerId===u.id&&c.life>0);
  const rows=[u,...pets].flatMap(unit=>conditions(unit).map(c=>{
    const title=(unit===u?'':unit.name+' · ')+c.title;
    const info=[title,c.detail,c.clock,c.source?'Source · '+c.source:''].filter(Boolean).join('\n');
    return `<span tabindex="0" class="status-chip" data-condition="${esc(info)}" aria-label="${esc(info)}">${statusIcon(c)}${esc(title)}</span>`;
  }));
  return rows.length?`<div class="condition-row">${rows.join('')}</div>`:'';
}
function conditionMessage(text){ log(text,'play',{b:text,k:'effect'}); }
function retainEffects(u,keep){
  const removed=[];
  u.fx=(u.fx||[]).filter(f=>{if(keep(f))return true;removed.push(f);return false;});
  for(const f of removed){
    const c=effectInfo(u,f);
    if(u.fx.some(active=>effectInfo(u,active).title===c.title))continue;
    conditionMessage(c.kind==='Prone'?u.name+' is back on their feet.':c.title+' ended for '+u.name+'.');
  }
}
// Keep the label outside the transformed map so zoom never scales the text.
function wireTokenLabels(){
  const board=$('.center'), label=document.createElement('div');
  label.className='token-nameplate';
  label.hidden=true;
  board.append(label);
  let token;
  function hide(){token=null;label.hidden=true;}
  function hover(e){
    const el=e.target.closest('.token[data-tok]');
    if(!el||e.buttons||e.pointerType==='touch')return hide();
    if(el===token)return;
    const unit=byId(el.dataset.tok);
    if(!unit)return hide();
    token=el;
    label.textContent=unit.name;
    const titles=[...new Set(conditions(unit).map(c=>c.title))];
    if(titles.length){
      const line=document.createElement('span');
      line.textContent=titles.join(' · ');
      label.append(line);
    }
    label.hidden=false;
    const r=el.getBoundingClientRect(),b=board.getBoundingClientRect();
    const w=label.offsetWidth,h=label.offsetHeight;
    label.style.left=Math.max(4,Math.min(b.width-w-4,r.left-b.left+(r.width-w)/2))+'px';
    label.style.top=Math.max(4,(r.bottom+h+8<b.bottom?r.bottom+6:r.top-h-6)-b.top)+'px';
  }
  board.addEventListener('pointerover',hover);
  board.addEventListener('pointermove',hover);
  for(const event of ['pointerdown','pointerleave','wheel','pointercancel'])board.addEventListener(event,hide);
}
function wireConditions(){
  wireTokenLabels();
  const side=$('.side');
  if(!side)return;
  const detail=document.createElement('div');
  detail.className='condition-detail';detail.hidden=true;
  side.append(detail);
  function show(el){
    const [label,rule,clock,source]=el.dataset.condition.split('\n');
    detail.innerHTML=`<strong>${esc(label)}</strong><div>${esc(rule)}</div><div class="expires">${esc(clock)}</div>${source?`<small>${esc(source)}</small>`:''}`;
    detail.hidden=false;
    const box=side.getBoundingClientRect(),r=el.getBoundingClientRect();
    detail.style.width=(box.width-16)+'px';
    detail.style.left=(box.left+8)+'px';
    const h=detail.offsetHeight;
    detail.style.top=(r.bottom+h+6<box.bottom?r.bottom+5:Math.max(box.top,r.top-h-5))+'px';
  }
  const hide=()=>{detail.hidden=true;};
  $$('[data-condition]',side).forEach(el=>{
    el.onmouseenter=el.onfocus=()=>show(el);
    el.onmouseleave=el.onblur=hide;
  });
  side.addEventListener('scroll',hide,true);
}

function addFx(u, fx, until, owner, label) {
  if (u.side === 'npc' && (fx.atk < 0 || fx.speedZero || fx.held) && npcHas(u, 'unstoppable')) { log(`${u.name} is Unstoppable: ${label || 'that effect'} has no effect.`, 'play'); return; }
  const onTurn = G && G.phase === 'battle' && current() === u;
  const spent = onTurn ? Math.max(0, effSpeed(u) - (u.moveLeft || 0)) : null;
  // Refresh after measuring movement already spent, before applying the new modifier.
  if (fx.studio) u.fx = u.fx.filter(f => f.studio !== fx.studio);
  u.fx.push({ ...fx, until, owner: owner?.id, label: label || 'Effect', appliedAt: u.turnCount || 0, ownerAt: owner?.turnCount || 0 });
  if (spent != null && (fx.speed || fx.speedZero || fx.prone)) u.moveLeft = Math.max(0, effSpeed(u) - spent);
  const c=effectInfo(u,u.fx.at(-1));
  const summary=c.stats&&!c.title.includes(c.stats)?' ('+c.stats+')':'';
  if(fx.speed<0&&until==='bearerEndNextTurn'){
    conditionMessage(c.title+' slows '+u.name+summary+' until the end of their next turn.');
  }else if(fx.prone){
    conditionMessage(u.name+' is prone until the end of their next turn.');
  }else if(fx.held&&u.stunned){
    conditionMessage(u.name+' is stunned and cannot move or attack next turn.');
  }else{
    conditionMessage(u.name+' · '+c.title+summary+'.');
  }

}
function hide(h) {
  if (h.fx.some(f => f.preventHide)) return;
  h.fx = h.fx.filter(f => !f.hidden);
  addFx(h, { hidden: true }, 'ownerEndNextTurn', h, 'Hidden');
  log(`${h.name} is Hidden.`, 'play');
}
function unhide(h, why) { if (isHidden(h)) { retainEffects(h,f => !f.hidden); log(`${h.name} is no longer Hidden (${why}).`, 'muted'); } }
function unconceal(h, why) {
  unhide(h, why);
  if (isInvisible(h)) { retainEffects(h,f => !f.invisible); log(`${h.name} is no longer Invisible (${why}).`, 'muted'); }
}

function poison(t,n,source){
  if(t.life<=0||!n)return;
  const previous=t.poison||0;
  if(n<=previous)return;
  t.poison=n;
  t.poisonSource=source?.id;
  conditionMessage(t.name+(previous?"'s poison now lasts ":" has been poisoned for ")+n+' turn'+(n===1?'':'s')+'!');
  narrate('cond',{t,cond:'poisoned',n});
}
function tickPoison(u){
  damage(u,1,{parts:[['Poison',1]],why:'Poison'});
  u.poison=Math.max(0,u.poison-1);
  if(!u.poison){
    delete u.poisonSource;
    conditionMessage(u.name+"'s poison has subsided.");
  }
}
// v1.8 USER RULE: no healing unless a spell, card or ability does it. EVERY Life gain goes through gainLife(), names its source
// in the log and is recorded in G.heals; auditLife() (every render) flags any Life increase that did not come through here.
function gainLife(u, n, src) {
  if (!u || !(n > 0) || u.dead) return 0;
  const wasDown = isDownHero(u);
  if (u.life <= 0 && !wasDown) return 0;   // NPCs and companions at 0 Life are defeated: never revived
  const b = u.life; u.life = Math.min(u.maxLife, u.life + n); const k = u.life - b;
  if (!src) console.warn('Adventures Inc: heal without a named source', u.name);
  if (G.lifeSeen) G.lifeSeen[u.id] = u.life;
  if(k>0)outcome(u,'heal',k);
  if (k > 0) (G.heals = G.heals || []).push({ round: G.round, who: u.name, id: u.id, n: k, src: src || '(no source given)' });
  log(k > 0 ? `${u.name} heals ${k} (${u.life}/${u.maxLife}) — source: ${src || 'not named (bug)'}.` : `${u.name} is already at full Life (${u.life}/${u.maxLife}).`, k > 0 ? 'heal' : 'muted',
    k>0 && src===CARD['DRU-PWR-05']?.name ? {b:`${u.name} heals ${k} Life from ${src}.`} : undefined);
  if (wasDown && u.life > 0) { u.downRounds = 0; u.downHits = 0; log(`${u.name} is back up with ${u.life} Life (${src || 'heal'}).`, 'play'); narrate('up', { t: u }); }
  return k;
}
function heal(u, n, src) { return gainLife(u, n, src); }
function auditLife() {
  if (!G || G.noAudit) return;   // G.noAudit: only the e2e rigs set it while they edit Life by hand
  if (!G.lifeSeen || G.phase !== 'battle') { G.lifeSeen = {}; units().forEach(u => G.lifeSeen[u.id] = u.life); return; }
  for (const u of units()) { const s0 = G.lifeSeen[u.id];
    if (s0 != null && u.life > s0) { (G.unexplained = G.unexplained || []).push({ round: G.round, who: u.name, from: s0, to: u.life });
      console.warn('Adventures Inc life audit: unexplained Life gain', u.name, s0, '->', u.life);
      log(`⚠ Life audit: ${u.name} went from ${s0} to ${u.life} Life with no logged source (please report this).`, 'warn'); }
    G.lifeSeen[u.id] = u.life; }
}
const syncLife = () => { if (G) { G.lifeSeen = {}; units().forEach(u => G.lifeSeen[u.id] = u.life); } };
// a Down hero is hit by an enemy: 3 hits kill (CONFIG.dying.hitsToDie)
function downHit(h, src) {
  h.downHits = (h.downHits || 0) + 1;
  log(`${h.name} is Down and takes a hit from ${src.name}: ${h.downHits} of ${C.dying.hitsToDie} hits.`, 'down');
  flashHurt(h);
  if (h.downHits >= C.dying.hitsToDie) heroDies(h, `${C.dying.hitsToDie} enemy hits while Down`); else narrate('dyingHit', { t: h });
}
function heroDies(h, why) {
  h.dead = true; h.life = 0; h.downRounds = 0; retainEffects(h,()=>false); h.poison = 0; delete h.poisonSource;
  log(`☠ ${h.name} has died (${why}). They are removed from the map.`, 'down');
  narrate('dead', { t: h });
  (G.comps || []).filter(c => c.ownerId === h.id && c.life > 0).forEach(c => { c.life = 0; log(`${c.name} leaves the fight.`, 'muted'); });
}
const downBadge = h => `Down: ${h.downRounds} round${h.downRounds === 1 ? '' : 's'} / ${h.downHits || 0} of ${C.dying.hitsToDie} hits`;
// a hero's spell / ability heals another: Oath of Devotion +1, Mistletoe Sprig +1 once per round, Healer's Touch +1 Toughness once per round
function healBy(src, t, n, why) {
  if (!t || (t.life <= 0 && !isDownHero(t))) return;
  let k = n;
  if (src && src.side === 'pc') {
    if (src && hasMod(src, 'healPlus')) k += 1;
    if (src && hasMod(src, 'healSpell')) k += modSum(src, 'healSpell');
    if (src && hasMod(src, 'healBonusRound') && !src.usedRound.has('mistletoe')) { src.usedRound.add('mistletoe'); k += 1; }
    if (src && hasMod(src, 'healTough')) {
      if (!(t.fx || []).some(f => f.label === "Healer's Touch")) addFx(t, { tough: 1, healTouch: true }, 'ownerNextTurn', src, "Healer's Touch");
    }
  }
  gainLife(t, k, why || (src ? `${src.name}` : 'heal'));
}
function dmgNoRoll(t, n, why, o = {}) { if (!t || t.life <= 0) return; return damage(t, n, { byHero: true, why, parts: [[why || 'Damage', n]], ...o }); }
const mostHurt = list => list.filter(u => u && (u.life > 0 || isDownHero(u))).sort((a, b) => (b.maxLife - b.life) - (a.maxLife - a.life) || a.life - b.life)[0];
// push (dir 1) / pull (dir -1) one space at a time; stops at creatures and the map edge
function forceMoveBlocked(src, t, dir) {
  if(t?.side==='pc' && ((dir>0&&has(t,'D2-PAL-ABL-02')&&hasAlly(t)) || liveHeroes().some(x=>dist(x,t)<=2 && x.fx.some(f=>f.banner))))return 'steadfast';
  if (!t || t.life <= 0) return 'dead';
  if (t.side === 'npc' && npcHas(t, 'unstoppable')) { log(`${t.name} is Unstoppable: it can't be ${dir > 0 ? 'pushed' : 'pulled'}.`, 'play'); return 'unstoppable'; }
  if (t.fx.some(f => f.immovable)) { log(`${t.name} can't be moved.`, 'muted'); return 'immovable'; }
  if (dir > 0 && isUnshakable(t)) { log(`${t.name} is Unshakable: it can't be pushed.`, 'play'); return 'unshakable'; }
  if (t.fx.some(f => f.grabbedBy && f.grabbedBy === src?.id)) { log(`${t.name} is Grabbed by ${src.name}: it can't be pushed.`, 'muted'); return 'grabbed'; }
  return null;
}
// Preferred path of up to n steps toward src, stopping at occupied hexes / the map edge, and never entering the caster's hex.
function pullPathToward(src, t, n) {
  if (!src || !t || n <= 0) return [];
  const steps = [];
  let c = t.c, r = t.r;
  for (let i = 0; i < n; i++) {
    const here = { c, r };
    const d0 = hexDist(src, here);
    if (d0 <= 1) break;
    const opts = neighbors(c, r).filter(p => !occupied(p.c, p.r, t) && !(p.c === src.c && p.r === src.r) && hexDist(src, p) === d0 - 1);
    if (!opts.length) break;
    const A = cube(src.c, src.r), T = cube(c, r);
    const line = p => { const P = cube(p.c, p.r); return Math.abs((P[0] - A[0]) * (T[1] - A[1]) - (P[1] - A[1]) * (T[0] - A[0])); };
    const p = opts.sort((a, b) => line(a) - line(b))[0];
    steps.push({ c: p.c, r: p.r });
    c = p.c; r = p.r;
  }
  return steps;
}
function applyPullSteps(t, path, n) {
  const k = Math.max(0, Math.min(n, path.length));
  if (!k) return 0;
  const dest = path[k - 1];
  t.c = dest.c; t.r = dest.r;
  return k;
}
async function pullToward(src, t, n, opts = {}) {
  const blocked = forceMoveBlocked(src, t, -1);
  if (blocked) return { moved: 0, max: 0, path: [], blocked };
  const path = pullPathToward(src, t, n);
  const max = path.length;
  let chosen;
  if (opts.dist != null && opts.dist !== '') chosen = Math.max(0, Math.min(max, +opts.dist));
  else if (opts.auto || !src || src.control === 'npc' || typeof AI_ACTOR !== 'undefined' && AI_ACTOR) {
    chosen = max;
    if (max) log(`${t.name} is pulled ${max} space${max > 1 ? 's' : ''} toward ${src.name} (auto: maximum legal distance).`, 'play');
    else log(`${t.name} can't be pulled (blocked).`, 'play');
    applyPullSteps(t, path, chosen);
    if (chosen) narrate('cond', { t, cond: 'pulled' });
    return { moved: chosen, max, path, auto: true };
  } else {
    const buttons = [];
    for (let i = 0; i <= max; i++) buttons.push({ label: i === 0 ? '0 (stay)' : `${i} space${i > 1 ? 's' : ''}`, value: i, cls: i === max ? 'primary' : '' });
    const pick = await ask(`${esc(src.name)}: Thorn Whip`, `<p>Pull ${esc(t.name)} how far toward you? Along the path, up to ${max} space${max === 1 ? '' : 's'} (0 leaves them where they are; you can't pull into your hex).</p>`, buttons);
    chosen = (pick == null || pick === '') ? max : Math.max(0, Math.min(max, +pick));
    if (pick == null || pick === '') log(`${t.name} is pulled ${chosen} space${chosen === 1 ? '' : 's'} toward ${src.name} (auto: maximum legal distance).`, 'play');
  }
  const moved = applyPullSteps(t, path, chosen);
  if (!moved) log(`${t.name} is not pulled.`, 'muted');
  else log(`${t.name} is pulled ${moved} space${moved > 1 ? 's' : ''}.`, 'play');
  if (moved) narrate('cond', { t, cond: 'pulled' });
  return { moved, max, path, auto: false };
}
// An 'up to' move belongs to the card owner, including on a remote seat.
async function optionalDisplacement(h,t,id,max,dir,straight=false) {
  if (!t || t.life<=0) return;
  let distance=max;
  if (h.control!=='npc') {
    const choices=Array.from({length:max+1},(_,i)=>({
      label:i===0?'0 (stay)':i+(i===1?' hex':' hexes'),value:i,cls:i===max?'primary':''
    }));
    distance=await askAs(h,()=>ask(esc(CARD[id].name),
      (dir>0?'Push ':'Pull ')+esc(t.name)+' how far?',choices));
  }
  if (Number.isInteger(distance) && distance>0 && distance<=max)
    pushUnit(h,t,distance,dir,straight);
}
function pushUnit(src, t, n, dir, straight = false) {
  if (!t || t.life <= 0) return; let moved = 0;
  if (forceMoveBlocked(src, t, dir)) return;
  for (let i = 0; i < n; i++) {
    const d0 = hexDist(src, t);
    if (dir < 0 && d0 <= 1) break;
    // For direct pushes choose the ray before testing walls and occupancy.
    const candidates = straight
      ? NB[t.r & 1].map(([dc,dr]) => ({c:t.c+dc, r:t.r+dr}))
      : neighbors(t.c,t.r).filter(p => !occupied(p.c,p.r,t));
    const opts = candidates.filter(p => hexDist(src,p) === d0 + dir);
    if (!opts.length) break;
    const A = cube(src.c, src.r), T = cube(t.c, t.r);
    const line = p => { const P = cube(p.c, p.r); return Math.abs((P[0] - A[0]) * (T[1] - A[1]) - (P[1] - A[1]) * (T[0] - A[0])); };
    const p = opts.sort((a, b) => line(a) - line(b))[0];
    if (straight && (!fits(t,p.c,p.r) || edgeBlocked(t.c,t.r,p.c,p.r))) break;
    t.c = p.c; t.r = p.r; moved++;
    retainEffects(t,f=>!f.planted);
    if(studioZone(t))break;
  }
  log(moved ? `${t.name} is ${dir > 0 ? 'pushed' : 'pulled'} ${moved} space${moved > 1 ? 's' : ''}.` : `${t.name} can't be ${dir > 0 ? 'pushed' : 'pulled'} (blocked).`, 'play');
  if (moved) narrate('cond', { t, cond: dir > 0 ? 'pushed' : 'pulled' });
}
// returns the Damage actually dealt (after Hardened / Unbreakable / Unyielding). o: { crit, fire, byHero }
// v1.13.1 / v1.15.1: preview (Apply button) and damage() share this, so the number on the button is the Damage actually dealt.
// Hardened / Unbreakable / Unyielding are monster abilities (not a PC level cap). apply=false is a dry run for the preview.
function mitigateHit(t, n, o = {}, apply = false) {
  const parts = [];
  if (!t || t.side !== 'npc' || n <= 0) return { n, parts };
  if (npcHas(t, 'hardened') && n >= 2) { n -= 1; parts.push(['Hardened', -1]); if (apply) log(`Hardened (${t.name}): the hit deals 1 less Damage (${n}).`, 'play'); }
  const ub = npcAbil(t, 'unbreakable'), floor = o.save ? 0 : (C.minHitDamage ?? 1);
  // v1.9 USER RULE: a hit always deals at least 1 Damage. Unbreakable now REDUCES the hit to 1 (it used to cancel it: 0 Damage).
  if (ub && n >= 3 && o.byHero !== false && (t.ubUsed || 0) < ub) {
    const to = Math.max(1, floor);
    parts.push([`Unbreakable (${ub - (t.ubUsed || 0)} left)`, to - n]);
    if (apply) { t.ubUsed = (t.ubUsed || 0) + 1; log(`Unbreakable (${t.name}, ${ub - t.ubUsed} of ${ub} left): the ${n}-Damage hit is reduced to ${to} (minimum Damage rule).`, 'play'); }
    n = to;
  }
  if (npcHas(t, 'unyielding') && !t.usedFight.has('unyielding') && t.life - n <= 0 && t.life >= 2) {
    parts.push(['Unyielding (once per fight)', (t.life - 1) - n]);
    if (apply) { t.usedFight.add('unyielding'); log(`Unyielding (${t.name}, once per fight): it stays at 1 Life.`, 'play'); }
    n = t.life - 1;
  }
  return { n, parts };
}
function formatDmgMath(parts, adjust, raw, mit, dealt) {
  const bits = (parts || []).filter(p => p && p[1] != null).map(p => {
    const name = String(p[0]), n = p[1];
    if (/[+\-−]\s*\d+\s*$/.test(name)) return name;
    if (/^Critical$/i.test(name)) return `Critical ${n >= 0 ? '+' : ''}${n}`;
    return `${name} ${n}`;
  });
  if (adjust) bits.push(`${adjust > 0 ? '+' : '−'} ${Math.abs(adjust)} (manual)`);
  const head = bits.length ? bits.join(' + ').replace(/ \+ − /g, ' − ') : String(raw);
  const mid = `${head} = ${raw}`;
  const red = (mit || []).map(p => `${String(p[0]).replace(/ \([^)]* left\)/, '')} ${p[1]}`).join(', ');
  return red ? `${mid}, ${red} → ${dealt} dealt` : (dealt !== raw ? `${mid} → ${dealt} dealt` : mid);
}
function logDamageMath(t, life0, parts, adjust, raw, mit, dealt, crit) {
  const msg = `Damage: ${formatDmgMath(parts, adjust, raw, mit, dealt)}, ${t.name} ${life0} → ${t.life} Life`;
  log(msg, 'hit', { k:'dmg', b:`${crit ? 'Critical hit! ' : ''}${t.name} takes ${dealt} damage.` });
}
// Resolve passive protection after redirection and before offering a lethal-hit reaction.
function protectHero(t,n,crit,mit) {
  if (crit && n>0 && has(t,'D2-BAR-ABL-02')) {
    n--; mit.push([CARD['D2-BAR-ABL-02'].name,-1]);
  }
  if (n>0 && has(t,'D2-UNI-EQP-07') && !t.usedFight.has('vest')) {
    t.usedFight.add('vest');
    n--; mit.push(['Padded Vest',-1]);
    log(t.name+"'s Padded Vest prevents 1 Damage.",'play');
  }
  if (t.life > 0 && n >= t.life && t.fx.some(f => f.vigil)) {
    mit.push(['Last Vigil', t.life - 1 - n]);
    n = t.life - 1;
    retainEffects(t,f => !f.vigil);
    const b = `Last Vigil • ${t.name} stays at 1 Life.`;
    log(b, 'play', { k:'effect', b });
  }
  return n;
}
function damage(t, n, o = {}) {
  if (n <= 0 || t.life <= 0 || t.dead) return 0;
  const life0 = t.life, raw = n;
  let mit = (o.mitigations || []).slice();
  if (t.side === 'npc') {
    const r = mitigateHit(t, n, o, true); n = r.n; mit = mit.concat(r.parts);
    if ((o.crit || o.fire) && npcHas(t, 'regenerate')) { t.regenStopAt = t.turnCount + 1; log(`${t.name} took a ${o.fire ? 'Fire' : 'Critical'} hit: no Regenerate at the start of its next turn.`, 'muted'); }
  }
  if(t.side==='pc'){
    if(!o.protectionApplied)n=protectHero(t,n,o.crit,mit);
    if(!n){damageCue(t,life0,o.crit,mit);return 0;}
  }
  t.life = Math.max(0, t.life - n);
  damageCue(t,life0,o.crit,mit);
  if (G.lifeSeen) G.lifeSeen[t.id] = t.life;
  if(t.life<life0)flashHurt(t);
  if (t.side === 'pc') unhide(t, 'took Damage');
  if (!o.noLog) logDamageMath(t, life0, o.parts || [[o.why || 'Damage', raw]], o.adjust || 0, raw, mit, n, o.crit);
  if (t.life === 0) {
    if(t.side==='npc')for(const hunter of G.heroes.filter(h=>h.quarry===t.id)){
      conditionMessage(t.name+' is no longer '+hunter.name+"'s Quarry.");
    }
    if (isDownHero(t)) { t.downRounds = C.dying.roundsToHeal; t.downHits = 0; t.downRound = G.round;
      log(`${t.name} is Down! (0 Life — the party has ${C.dying.roundsToHeal} rounds to heal them; ${C.dying.hitsToDie} enemy hits kill them)`, 'down'); }
    else log(`${t.name} is down!`, 'down');
    if (HOLD.n) HOLD.downs.push(t); else narrate('down', { t });
  } else if (t.side === 'npc') checkBloodied(t);
  // Q106: Lifeward Pendant — after a hero takes Damage, offer the reaction (flushed by flushAfterDamage).
  if (n > 0 && t.side === 'pc' && !t.comp && !o.skipLifeward && !(G && G._lifewardQuiet)) {
    (G._afterDmg = G._afterDmg || []).push({ t, dealt: n });
  }
  return n;
}
async function offerLifeward(t, dealt, opts = {}) {
  if (!t || t.side !== 'pc' || t.comp) return [];
  if (G && G._lifewardQuiet) return [];
  const cfg = C.lifeward || {};
  const range = FX['WIZ-EQP-08'].range;
  const healN = cfg.heal != null ? cfg.heal : 1;
  const includeSelf = cfg.includeSelf !== false;
  const autoNpc = cfg.autoNpcWhenWounded !== false;
  const played = [];
  if (dealt != null && !(dealt > 0)) return played;
  if (t.life >= t.maxLife && !isDownHero(t)) return played;
  const holders = (typeof liveHeroes === 'function' ? liveHeroes() : (G.heroes || [])).filter(x => x && !x.comp && x.life > 0);
  for (const wielder of holders) {
    if (!has(wielder, 'WIZ-EQP-08')) continue;
    if (!canUseReaction(wielder)) continue;
    if (!includeSelf && wielder === t) continue;
    const d = wielder === t ? 0 : dist(wielder, t);
    if (d > range) continue;
    const auto = !!(opts.auto || (autoNpc && (wielder.control === 'npc' || AI_ACTOR)));
    const wounded = t.life < t.maxLife || isDownHero(t);
    let yes = false;
    if (auto) yes = wounded;
    else {
      const body = `${esc(t.name)} took Damage (${t.life}/${t.maxLife}). ${esc(wielder.name)}: use <b>Lifeward Pendant</b> to heal ${esc(t.name)} 1?`;
      yes = await askAs(wielder, () => ask('Lifeward Pendant', `${cardImg('WIZ-EQP-08', 'small')}<p>${body}</p>`, [{ label: 'Use Lifeward Pendant', value: true, cls: 'primary' }, { label: 'No', value: false }]));
    }
    if (!yes) continue;
    await previewPlay(wielder,'WIZ-EQP-08','',t); spendReaction(wielder, 'Lifeward Pendant');
    log(`${wielder.name} uses Lifeward Pendant: ${t.name} heals ${healN}.`, 'play');
    if (G) G._lifewardQuiet = true;
    try { healBy(wielder, t, healN, `Lifeward Pendant (${wielder.name})`); }
    finally { if (G) G._lifewardQuiet = false; }
    played.push(wielder.id);
  }
  return played;
}
async function flushAfterDamage(opts = {}) {
  const evs = ((G && G._afterDmg) || []).splice(0);
  const out = [];
  for (const ev of evs) out.push(...(await offerLifeward(ev.t, ev.dealt, opts)));
  return out;
}

function offGuard(m, attacker) {
  if (!m || m.side !== 'npc' || m.life <= 0) return false;
  if (m.fx.some(f => f.offGuard)) return true;
  if (attacker && attacker.fx.some(f => f.targetsOffGuard)) return true;
  if (G.phase !== 'battle') return false;
  if (C.offGuard === 'firstRound' && G.round > 1) return false;
  return !G.acted.has(m.id);
}
function fxSum(u, k) { return u.fx.reduce((a, f) => a + (typeof f[k] === 'number' ? f[k] : 0), 0); }
function isProne(u) { return !!(u && (u.fx || []).some(f => f.prone)); }
function flatSpeed(u) { return Math.max(0, (u.life<u.maxLife && has(u,'D2-BAR-EQP-02')?1:0)+ (u.stats?.speed || 0) + fxSum(u, 'speed')); }
function effSpeed(u) {
  if ((u.fx || []).some(f => f.speedZero)) return 0;
  let sp = flatSpeed(u);
  if (u.dashed) sp *= 2;
  if (isProne(u)) sp = Math.floor(sp / 2);
  return sp;
}
function isUnshakable(t) { return !!(t && ((typeof hasFlag === 'function' && hasFlag(t, 'unshakable')) || (t.fx || []).some(f => f.unshakable))); }
function applyProne(t, src) {
  if(t?.side==='pc' && has(t,'D2-PAL-ABL-02') && hasAlly(t))return;
  if (!t || (t.life <= 0 && !(typeof isDownHero === 'function' && isDownHero(t)))) return;
  if (isUnshakable(t)) { log(`${t.name} is Unshakable: it can't be knocked Prone.`, 'play'); return; }
  if (isProne(t)) return;
  addFx(t, { prone: true }, 'bearerEndNextTurn', src || t, 'Prone');
  log(`${t.name} is Prone: Speed is halved (round down) and melee attacks against ${t.name} have Advantage until the end of ${t.name}'s next turn.`, 'play');
}
// Advantage did not already exist in the engine. Roll the attack d6 twice and keep the higher.
// A natural 6 on the kept die is a crit. Current source: melee vs a Prone target.
function advantageReason(kind, target) {
  if (kind === 'melee' && isProne(target)) return 'Prone';
  return null;
}
function rollAttackDice(A, target, opt = {}) {
  if (!A) return null;
  const why = advantageReason(A.kind, target);
  const forcedSingle = opt.d6 != null && opt.d6b == null && !opt.d6s;
  if (!why || forcedSingle) {
    A.advantage = null;
    A.d6s = null;
    A.d6 = opt.d6 != null ? opt.d6 : roll(C.combat.die);
    return A.d6;
  }
  A.advantage = why;
  const a = opt.d6s ? opt.d6s[0] : (opt.d6 != null ? opt.d6 : roll(C.combat.die));
  const b = opt.d6s ? opt.d6s[1] : (opt.d6b != null ? opt.d6b : roll(C.combat.die));
  A.d6s = [a, b];
  A.d6 = Math.max(a, b);
  return A.d6;
}
// Store the resolved values on the shared log. Never recalculate a past roll
// from a token's current equipment, effects or target.
function formatAttackRoll(A){
  if(A?.d6==null)return "";
  return diceMath(A,A.parts||[['Attack',A.atkTotal]],(A.face??A.d6)+A.atkTotal,C.combat.die);
}
function diceMath(die,parts,total,sides=6){
  const faces=die.d6s?.length>1 ? die.d6s.join(', ')+' (keep '+die.d6+')' : String(die.d6);
  const face=die.face!=null&&die.face!==die.d6?' (counts as '+die.face+')':'';
  const terms=parts.map(([label,n])=>' '+(n<0?'−':'+')+' '+Math.abs(n)+' '+label).join('');
  return 'd'+sides+' '+faces+face+terms+(terms?' = '+total:'');
}
function rollEntry(title,math,result,cls='',note='',detail=''){
  const text=[title,math,result,note].filter(Boolean).join(' · ');
  return log(detail||text,cls,{k:'roll',b:text,dice:{title,math,result,note}});
}
function attackRollEntry(a,t,label,die,parts,tough,hit,crit,detail='',reason=''){
  const atkTotal=parts.reduce((v,p)=>v+p[1],0);
  const total=(die.face??die.d6)+atkTotal;
  const notes=[die.advantage&&'Advantage ('+die.advantage+')',die.deadeye&&'Deadeye',
    crit&&total<tough&&'Automatic critical',reason].filter(Boolean);
  return rollEntry(a.name+' → '+t.name+(label?' · '+label:''),
    formatAttackRoll({...die,parts,atkTotal})+' vs Toughness '+tough,
    hit?(crit?'CRITICAL HIT':'HIT'):'MISS',hit?'hit':'miss',notes.join(' · '),detail);
}
function heroRollEntry(h,A,reason=''){
  const t=byId(A.target),mode=A.tok.mode||{};
  const weapon=A.weapon?.split('|')[0];
  const label=A.spell?mode.label:COMPANIONS[weapon]?.name||CARD[weapon]?.name||mode.label||(A.tok.kind==='normal'?'':A.tok.label);
  const info=[A.kind,dist(originOf(h,A),t)+' sp',A.offGuard&&'Off Guard',A.hiddenAtRoll&&'from Hidden'].filter(Boolean);
  const entry=attackRollEntry(h,t,label,A,A.parts,A.tough,A.hit,A.crit,'',reason);
  entry.msg=h.name+' attacks '+t.name+(label?' with '+label:'')+' ('+info.join(', ')+'): '+
    entry.dice.math+' → '+entry.dice.result+(entry.dice.note?' · '+entry.dice.note:'')+'.';
}
function rollHtml(l){
  const d=l.dice;
  return `<div class="roll dice-line ${l.cls}"><strong>${esc(d.title)}</strong><span>${esc(d.math)}</span>`+
    (d.result?` <b>${esc(d.result)}</b>`:'')+(d.note?`<small>${esc(d.note)}</small>`:'')+'</div>';
}

function formatAtkMathNote(A) {
  if (!A) return '';
  const notes = [];
  if (A.mods && A.mods.atk && (A.played || []).length) {
    const n = A.mods.atk;
    notes.push(`${n >= 0 ? '+' : ''}${n} ${A.played.join(', ')}`);
  }
  for (const p of (A.parts || [])) {
    if (p && /^Charge/.test(String(p[0]))) notes.push(`${p[1] >= 0 ? '+' : ''}${p[1]} ${p[0]}`);
  }
  return notes.length ? ` (${notes.join(', ')})` : '';
}
// v1.7 USER DECISION (2026-10-18): the Pinned condition is removed from the game (CONFIG.pinned = false).
// Cards that used to Pin (Pounce, Snare, Barbed Arrows, Pinning Volley, Vine Snare, Nature's Ally, the pin spells) skip the Pin part
// until Malcom and David's rewritten deck data lands (then rerun tools/build_data.py).
function weaken(t, by, src) {
  if (t.side === 'npc' && npcHas(t, 'unstoppable')) { log(`${t.name} is Unstoppable: it can't be given -1 Attack.`, 'play'); return; }
  t.fx = t.fx.filter(f => !f.weakened); addFx(t, { atk: -1, weakened: true }, 'bearerEndNextTurn', by, `${src || 'Weakened'}: -1 Attack`);
  log(`${t.name} gets -1 Attack until the end of its next turn${src ? ` (${src})` : ''}.`, 'play'); narrate('cond', { t, cond: 'weakened' });
}
// v1.14 §19 Grab (Iron Grip): the target can't move until the start of the grabber's next turn; ends when they are no longer adjacent
function releaseGrabs() { if (!G) return; units().forEach(t => { const g = t.fx.find(f => f.grabbedBy); if (!g) return; const by = byId(g.grabbedBy);
  if (!by || by.life <= 0 || !adjacent(by, t)) { retainEffects(t,f => f !== g); log(`${t.name} is no longer Grabbed.`, 'muted'); } }); }
const grabbable = h => liveMonsters().filter(m => adjacent(m, h) && !isGiant(m) && !m.fx.some(f => f.grabbedBy));
function oppositeHex(h, t) { const k = NB[t.r & 1].findIndex(([dc, dr]) => t.c + dc === h.c && t.r + dr === h.r); if (k < 0) return null;
  const [dc, dr] = NB[t.r & 1][(k + 3) % 6], p = { c: t.c + dc, r: t.r + dr }; return inMap(p.c, p.r) && !occupied(p.c, p.r, h) ? p : null; }
const backstabbable = h => liveMonsters().filter(m => adjacent(m, h) && !isGiant(m) && oppositeHex(h, m));
const flanking = (h, t) => adjacent(h, t) && liveHeroes().some(a => a !== h && !a.comp && adjacent(a, t) && hexDist0(a, h) === 2);
const pinSkipped = (who, src) => log(`${src ? src + ': ' : ''}the Pin part is skipped — Pinned was removed from the game (card being rewritten).`, 'muted');
function effTough(u) {
  let t = u.stats.tough + fxSum(u, 'tough');
  if(u.side==='pc'){
    if(has(u,'L1X-008') && u.life>0 && u.life<=2)t++;
    if(has(u,'D2-DRU-EQP-03')&&stagNear(u))t++;
    if(has(u,'D2-WAR-ABL-03') && hasAlly(u))t++;
    if(has(u,'WIZ-ABL-12') && engaged(u))t++;
  }
  const reactFx = (u.fx || []).filter(f => f.reactionTough && f.tough).reduce((s, f) => s + (f.tough || 0), 0);
  if (u.side === 'pc') {
    let aura = 0;
    G.heroes.forEach(h => {
      if (h !== u && h.life > 0 && hasFlag(h, 'guardian') && adjacent(h, u)) aura += 1;
      if (h !== u && h.life > 0 && hasFlag(h, 'kiteAura') && adjacent(h, u)) aura += 1;
    });
    const cap = (u.level != null && C.statCap && C.statCap[u.level] != null) ? C.statCap[u.level] : null;
    if (cap != null && !u.comp) {
      const base = (typeof levelBase === 'function' ? (levelBase(u.type, u.level, u.style) || {}).tough : 0) || 0;
      const already = Math.max(0, (u.stats.tough || 0) - base);
      aura = Math.min(aura, Math.max(0, cap - already));
    }
    t += aura;
    if (hasFlag(u, 'battleMage') && liveMonsters().some(m => hexDist(u, m) <= 1)) {
      const cap = (u.level != null && C.statCap && C.statCap[u.level] != null) ? C.statCap[u.level] : null;
      const base = (typeof levelBase === 'function' ? (levelBase(u.type, u.level, u.style) || {}).tough : 0) || 0;
      const already = Math.max(0, (u.stats.tough || 0) - base);
      if (cap == null || already < cap) t += 1;
    }
  }
  if (u.side === 'pc' && G.heroes.some(h => h !== u && h.life > 0 && hasFlag(h, 'auraTough') && dist(h, u) <= 1)) t += 1; // Defender's Vow (Aura 1)
  if (u.side === 'npc' && G.monsters.some(w => w !== u && w.life > 0 && npcAbil(w, 'aura') && npcAbil(w, 'aura').tough && npcAbil(w, 'aura').kinds.includes(u.kind) && dist(w, u) <= npcAbil(w, 'aura').radius)) t += 1;
  return Math.max(0, t);
}
function usedOnce(u, key, per) { return per === 'fight' ? u.usedFight.has(key) : u.usedRound.has(key); }
function markUsed(u, key, per) { (per === 'fight' ? u.usedFight : u.usedRound).add(key); }

// ---- engine API handed to keywords.js ----
const E = {
  get G() { return G; }, log, pinSkipped: (t, src) => pinSkipped(t, src), weaken: (t, by, src) => weaken(t, by, src), narrate: (k, d) => narrate(k, d), roll: () => roll(C.combat.die), addFx, hide, poison, heal, adjacent, dist, engaged, isHidden, offGuard, byId,
  liveHeroes: () => liveHeroes(), liveMonsters: () => liveMonsters(), weaponsOf, weapon: weaponOf, hasFlag, hasMod, effSpeed, isProne, applyProne, isUnshakable, flatSpeed,
  ask, evalAttack: () => evalAttack(),
  healBy, dmgNoRoll, mostHurt, push: pushUnit, pullToward, pullPathToward, helpHeroes: () => helpHeroes(), isFire: card => isFireCard(card),
  isInvisible, isConcealed, canSee, isFlying, unconceal, spellDmgBonus, spellDmgParts, dazeApply, dazeRecheck, dazeRelease, applyDazeSkip, offerLifeward, flushAfterDamage,
  resistStun: t => { if (t.side !== 'npc') return false; if (npcHas(t, 'unstoppable')) { log(`${t.name} is Unstoppable: it can't be stunned.`, 'play'); return true; }
    const ub = npcAbil(t, 'unbreakable'); if (ub && (t.ubUsed || 0) < ub) { t.ubUsed = (t.ubUsed || 0) + 1; log(`Unbreakable (${t.name}, ${ub - t.ubUsed} of ${ub} left): the stun is cancelled.`, 'play'); return true; } return false; }, isDown: (h, id) => h.spellDown?.has(id),
  pickAlly: (h, range, title) => pickAlly(h, range, title), flipAllUp: h => flipAllUp(h), flipOneUp: (h, id) => flipOneUp(h, id),
  castSpell: (h, id, o) => castSpell(h, id, o), useOneAction: h => useOneAction(h), mark: (h, t) => markEnemy(h, t), placeSnare: (h, n) => placeSnare(h, n),
  terrain: (h, t, type, radius, until) => addTerrain(h, t, type, radius, until), reactMove: (h, n) => reactMove(h, n, false, 'Reaction move'), counterShot: (h, m) => counterShot(h, m),
  addAttackToken: (h, tok) => h.attacks.push({ uid: uid(), ...tok }),
  resolveAnOpening: (h, m, o) => resolveAnOpening(h, m, o),
  effSpeed: u => effSpeed(u), grabbable: h => grabbable(h), backstabbable: h => backstabbable(h), oppositeHex: (h, t) => oppositeHex(h, t), afterMove: u => afterMove(u),
  attackMode: (h, mode, card) => {
    const replace = !mode.add;
    if (replace) { if (ACT_ON()) useOneAction(h); else h.attacks = h.attacks.filter(t => t.kind !== 'normal'); }   // v1.9: replaces ONE of your attacks
    let n = mode.count === 'adjacentEnemies' ? liveMonsters().filter(m => adjacent(m, h)).length : mode.count;
    if (mode.maxTargets) n=Math.min(n,mode.maxTargets);
    if (mode.sweep) n = Math.min(3,liveMonsters().filter(t => adjacent(t,h) && canSee(h,t)).length);
    const group = uid();
    const tok = { adjacentOnly: !!mode.sweep, kind: 'special', label: mode.label, mode, group };
    if (mode.differentFromLast) tok.exclude = [h.lastRangedTarget || G.lastTarget].filter(Boolean);
    for (let i = 0; i < n; i++) h.attacks.unshift({ uid: uid(), ...tok });
    G.groups[group] = [];
    log(`${mode.label}: ${n} attack${n === 1 ? '' : 's'}${mode.distinct ? ' (different enemies)' : ''}${replace ? ' — replaces your normal attack' : ''}.`, 'play');
  },
  pickUnit: async (title, list, who) => list.length <= 1 ? list[0] : (who && mapPickOK(who)) ? ((await pickOnMap(title, list, 1, who)) || [])[0] : byId(await ask(title, '', list.map(u => ({ label: esc(u.name), value: u.id, cls: 'primary' })))),
  pickUnits: (title, list, max, who) => new Promise(res => {
    if (list.length <= max) return res(list);
    if (AI_ACTOR) return res([...list].sort((a, b) => a.life - b.life || dist(AI_ACTOR, a) - dist(AI_ACTOR, b)).slice(0, max));
    if (who && mapPickOK(who)) return pickOnMap(title, list, max, who).then(r => res(r && r.length ? r : list.slice(0, max)));
    const m = modal(`<h3>${esc(title)}</h3><div class="ask-body">${list.map(u => `<label class="chk"><input type="checkbox" value="${u.id}"> ${esc(u.name)} (${u.life}/${u.maxLife})</label>`).join('')}</div><div class="btnrow"><button class="primary" id="pk">OK</button></div>`, 'ask');
    $$('input', m).forEach(i => i.onchange = () => { const on = $$('input:checked', m); if (on.length > max) i.checked = false; });
    $('#pk', m).onclick = () => { const ids = $$('input:checked', m).map(i => i.value); m.remove(); res(ids.length ? ids.map(byId) : list.slice(0, max)); };
  }),
};

// Fire hits stop Regenerate (Troll Brute / Chieftain). Searing Smite is NOT Fire (David's ruling).
function isFireCard(card) { if (!card) return false; const id = card.id || '';
  return /fire/i.test(card.school || '') || /\b(fire|flame|ember|burn)/i.test(card.name || ''); }
// ---- encounter + setup ----
function buildEncounter(nHeroes, level) {
  const budget = C.epBudget(nHeroes, level);
  const names = C.encounterPools[store.pool];
  const pool = window.MONSTERS_L1.filter(m => names == null ? (m.level || 1) === 1 : names === 'level' ? (m.level || 1) <= level : typeof names === 'number' ? (m.level || 1) === names : names.includes(m.name))
    .map(m => ({ ...m, ep: priceOf(m, level), baseEp: m.ep }));
  let best = [], bestEp = -1;
  for (let t = 0; t < 400; t++) {
    let left = budget; const list = [];
    while (true) {
      const opts = pool.filter(m => m.ep > 0 && m.ep <= left);
      if (!opts.length) break;
      const m = opts[Math.floor(rnd() * opts.length)]; list.push(m); left -= m.ep;
    }
    if (budget - left > bestEp) { best = list; bestEp = budget - left; }
    if (left === 0) break;
  }
  return { list: best, ep: bestEp, budget };
}
function baseUnit(extra) { return { fx: [], poison: 0, turnCount: 0, usedFight: new Set(), usedRound: new Set(), ...extra }; }
function heroStats(ch) {
  ch = { ...ch, equipment: (ch.equipment || []).filter(id => CARD[id]), abilities: (ch.abilities || []).filter(id => CARD[id]), powerups: (ch.powerups || []).filter(id => CARD[id]) };   // v1.18: older saves may name a card id that no longer exists — skip it instead of crashing
  const type = ch.type || typeOfStyle(ch.style);
  const base = levelBase(type, ch.level, ch.style), b = cardBonuses([...ch.equipment, ...ch.abilities]);
  if (C.v114 && C.statCap[ch.level] != null) Object.keys(b).forEach(k => { if (b[k] > C.statCap[ch.level]) b[k] = C.statCap[ch.level]; });   // v1.14 §19: the L1 +2 cap (Equipment + Abilities) also caps Toughness
  const s = {}; Object.keys(base).forEach(k => s[k] = base[k] + b[k]);
  return s;
}
function makeHero(ch,i){
  const type=ch.type||typeOfStyle(ch.style),s=heroStats(ch);
  ch={...ch,equipment:(ch.equipment||[]).filter(id=>CARD[id]),abilities:(ch.abilities||[]).filter(id=>CARD[id]),powerups:ch.powerups||[]};
  return baseUnit({ id: 'h' + i, side: 'pc', name: ch.name, owner: ch.owner, charId: ch.id, control: ch.control === 'npc' ? 'npc' : 'user', style: ch.style, type, level: ch.level, classCard: ch.classCard,
    cards: { equipment: [...ch.equipment], abilities: [...ch.abilities] }, picks: {...C.picks[type][ch.level],slots:C.picks[type][ch.level].slots+Number(ch.equipment.includes('L1X-001'))},
    stats: s, life: s.life, maxLife: s.life, deck: shuffle(ch.powerups.filter(id => CARD[id])), hand: [], discard: [], playsUsed: 0, preplays: 0, attacks: [], thrown: {}, moveLeft: 0, freeMove: 0,
    spells: [...(ch.spells || [])].filter(id => CARD[id]), spellDown: new Set(), spellSpent: new Set(), spellFlip: {}, extraCasts: 0, freeCasts: 0, castThisTurn: false,
    lohLeft: ch.style === 'Paladin' ? (C.classFeatures?.layOnHands === false ? 0 : 1) + modSum({ side: 'pc', cards: { equipment: ch.equipment, abilities: ch.abilities } }, 'lohUses') : 0 });
}
// Companion tokens (Druid Wolf, Ranger Hawk): move on their hero's turn, never in the initiative order
function makeComp(h, kind, i) {
  const k = COMPANIONS[kind];
  return baseUnit({ id: 'c' + i, side: 'pc', comp: kind, ownerId: h.id, name: `${h.name}'s ${k.name}`, owner: h.owner, control: h.control, icon: k.icon, color: k.color, flies: !!k.flies,
    cards: { equipment: [], abilities: [] }, hand: [], picks: { play: 0, slots: 0, draw: 0 }, playsUsed: 0, attacks: [], thrown: {}, spells: [],
    stats: { life: k.life, speed: k.speed, tough: k.tough, atk: k.atk || 0, res: k.res || 0, skill: 0 }, life: k.life, maxLife: k.life, moveLeft: 0, freeMove: 0 });
}
const compOwner = c => G.heroes.find(h => h.id === c.ownerId);
function makeMonster(t, i, idx) {
  const tk = creatureToken(t.name), nc = npcCardOf(t.name), nfx = (nc && window.NPC_FX[nc.id]) || {};
  const abil = {}; (nc?.abilities || []).forEach(a => { const p = parseNpcAbility(a); abil[p.name] = p.def; });
  if (nfx.bloodied && abil.Bloodied) abil.Bloodied.bloodied = nfx.bloodied;
  const atks = npcAttackOptions(t.name, nc), main = atks[0];
  const npcx = { card: nc?.id, level: t.level || nc?.level || 1, tactic: t.tactic || nc?.tactic || 'Charger', role: t.role || nc?.role || '', atks, atkName: main.name, atkKind: main.kind, range: main.range, abil,
    alt: atks.find(x => x.key === 'alt') || null, la: nfx.la ? { ...nfx.la } : null, usesLeft: {}, recharging: {}, attacksLeft: 1 };
  return baseUnit({ id: 'm' + i, side: 'npc', name: t.label || `${monLabel(t)} ${idx}`, kind: t.name, kindLabel: monLabel(t), color: tk.color, ep: t.ep, stats: { life: t.life, speed: t.speed, tough: t.tough, atk: t.atk, res: t.res, skill: t.skill },
    life: t.life, maxLife: t.life, tag: tk.tag + idx, num: idx, size: (nc && window.NPC_SIZES && window.NPC_SIZES[nc.id]) || 'Medium', moveLeft: 0, ...npcx });
}
function occupied(c, r, except) { return units().find(u => u !== except && (u.life > 0 || isDownHero(u)) && (u.c === c && u.r === r || (isGiant(u) && hexDist0(u, { c, r }) === 1))); }
// can u stand with its centre on (c, r)? (Giants need all 7 hexes on the map and free)
function fits(u, c, r) { return footprint(u, { c, r }).every(p => inMap(p.c, p.r) && !occupied(p.c, p.r, u)) && !(isGiant(u) && units().some(o => o !== u && (o.life > 0 || isDownHero(o)) && footprint(u, { c, r }).some(p => footprint(o).some(q => q.c === p.c && q.r === p.r)))); }
// after any spawn: move each Giant whose footprint doesn't fit to the nearest hex where it does
function fitGiants() {
  for (const g of G.monsters.filter(isGiant)) { if (g.c >= 0 && fits(g, g.c, g.r)) continue;
    const from = g.c >= 0 ? { c: g.c, r: g.r } : { c: Math.round(GMAX.c * 0.7), r: Math.round(GMAX.r / 2) };
    const best = allHexes().filter(p => fits(g, p.c, p.r)).sort((a, b) => hexDist0(a, from) - hexDist0(b, from))[0];
    if (best) { g.c = best.c; g.r = best.r; } }
}
function placeLine(list, col, rows) {
  list.forEach((u, i) => {
    let c = col + (i % 2), r = rows[0] + Math.round(i * (rows[1] - rows[0]) / Math.max(1, list.length - 1));
    while (occupied(c, r, u) || !inMap(c, r)) { r++; if (r > GMAX.r - 2) { r = 2; c++; } }
    u.c = c; u.r = r;
  });
}
// Default deployment uses per-map floor areas. Larger groups fall back to lines.
function placeStart(list, cells) {
  if (!cells || cells.length < list.length) return false;
  const free = cells.map(([c, r]) => ({ c, r })).filter(p => inMap(p.c, p.r));
  list.forEach(u => { u.c = -9; u.r = -9; const p = free.find(q => !occupied(q.c, q.r, u)); if (p) { u.c = p.c; u.r = p.r; } });
  return list.every(u => u.c >= 0);
}
// Fill the selected area first. A large custom force can spill outside it.
// Exhausting the board must never stack units or spin forever on a full ring.
function deployArea(list,preferred){
  for(const u of list){u.c=-9;u.r=-9;}
  const taken=new Set(units().filter(u=>u.c>=0).flatMap(u=>footprint(u,u).map(hk)));
  const candidates=preferred.concat(allHexes());
  let next=0;
  for(const u of list){
    while(next<candidates.length&&taken.has(hk(candidates[next])))next++;
    if(next===candidates.length)return;
    const p=candidates[next++];
    u.c=p.c;u.r=p.r;
    for(const cell of footprint(u,p))taken.add(hk(cell));
  }
}
function placeArea(list, area) {
  const A0 = C.monsterAreas[area] || C.monsterAreas.east, A = A0.ring ? { ...A0, ring: Math.round(A0.ring * GK) } : { ...A0, cols: A0.cols.map(n => Math.round(n * GK)), rows: A0.rows.map(n => Math.round(n * GK)) };
  const cells = [];
  if (A.ring) { // hexes at distance ring from the heroes' centre, spread around
    const live = G.heroes; const cc = Math.round(live.reduce((s, h) => s + h.c, 0) / live.length), cr = Math.round(live.reduce((s, h) => s + h.r, 0) / live.length);
    for (let d = A.ring; d <= A.ring + 3 && cells.length < list.length * 3; d++) {
      const ring = []; for (let r = 1; r <= GMAX.r; r++) for (let c = 0; c <= GMAX.c; c++) if (inMap(c, r) && Math.min(...live.map(h => hexDist({ c, r }, h))) === d) ring.push({ c, r, a: Math.atan2(r - cr, c - cc) });
      ring.sort((x, y) => x.a - y.a); cells.push(...ring);
    }
    const step = Math.max(1, Math.floor(cells.length / Math.max(1, list.length)));
    const pick = []; for (let i = 0; pick.length < list.length && i < cells.length * 2; i += step) { const h = cells[i % cells.length]; if (!pick.includes(h)) pick.push(h); }
    deployArea(list,pick.concat(cells));
    return;
  }
  for (let c = A.cols[0]; c <= A.cols[1]; c++) for (let r = A.rows[0]; r <= A.rows[1]; r++) if (inMap(c, r)) cells.push({ c, r });
  // spread evenly: centre-out ordering along the long axis
  const midC = (A.cols[0] + A.cols[1]) / 2, midR = (A.rows[0] + A.rows[1]) / 2;
  cells.sort((x, y) => (Math.abs(x.r - midR) + Math.abs(x.c - midC) * 0.6) - (Math.abs(y.r - midR) + Math.abs(y.c - midC) * 0.6));
  const spaced = cells.filter(h => (A.cols[1] - A.cols[0] > A.rows[1] - A.rows[0]) ? h.c % 2 === 0 : h.r % 2 === 1).concat(cells);
  deployArea(list,spaced);
}
function startTable() {
  if(MP.remote)return;
  if(MP.pendingOffer?.()){MP.manage();return;}
  if(partyInfo().n>C.maxHeroes){toast('Remove extra heroes before starting.');return;}
  Object.assign(camera, { x: 0, y: 0, zoom: 1, log: true });
  UNDO.stack = []; UI.open.clear();
  const chars = [...store.seats.map(id => store.characters.find(c => c.id === id)), ...(MP.extraChars ? MP.extraChars() : [])].filter(c => c && isPlayable(c.style)).slice(0, C.maxHeroes || 99);
  if (!chars.length) { showLobby(); return; }
  const lvl = Math.max(...chars.map(c => c.level));
  const budget = C.epBudget(chars.length, lvl);
  const custom = store.encMode === 'custom' ? cleanItems(store.custom?.items) : [];
  const enc = custom.length ? { list: custom.map(it => ({ ...MON[it.kind], label: it.label })), ep: encEp(custom, lvl), budget, custom: true, area: store.custom.area }
    : buildEncounter(chars.length, lvl);
  const count = {};
  G = { heroes: chars.map((c, i) => makeHero(MP.forAdventure(c), i)), monsters: [], log: [], round: 0, order: [], turn: -1, phase: 'setup', acted: new Set(), groups: {},
    dmMode: store.dmMode, map: C.maps.find(m => m.id === store.mapId) || C.maps[0], atk: null, busy: false, over: null, enc, freeMove: false };
  setGrid(G.map);
  G.monsters = enc.list.map((t, i) => { count[t.name] = (count[t.name] || 0) + 1; return makeMonster(t, i, count[t.name]); });
  G.comps = []; G.terrain = new Map(); G.snares = {}; G.tick = 0;
  G.heroes.forEach(h=>{
    if(h.style==='Druid')G.comps.push(makeComp(h,'stag',G.comps.length));
    for(const id of cardsOf(h)){
      const k=FX[id]?.companion;
      if(k)G.comps.push(makeComp(h,k,G.comps.length));
    }
  });
  function noRoom(){
    G=null;
    showDmSetup();
    toast('Not enough open space for this encounter. Choose a larger map or remove creatures.');
  }
  if(units().reduce((sum,u)=>sum+(isGiant(u)?7:1),0)>allHexes().length)return noRoom();
  units().forEach(u => { u.c = -9; u.r = -9; });
  const SB = cells => cells && cells.map(([c, r]) => { const p = fromBase(c, r); return [p.c, p.r]; }), K = n => Math.round(n * GK);
  placeStart(G.heroes, SB(G.map.heroStart)) || placeLine(G.heroes, K(8), [K(6), K(11)]);
  G.comps.forEach(c => {
    const h = compOwner(c);
    const range = c.comp==='stag'?1:(C.companion && C.companion.placeRange) || 3;
    const spots = (typeof hexesWithin === 'function' ? hexesWithin(h, range) : neighbors(h.c, h.r))
      .filter(p => inMap(p.c, p.r) && !occupied(p.c, p.r, c) && !(p.c === h.c && p.r === h.r))
      .sort((a, b) => hexDist(h, a) - hexDist(h, b) || a.c - b.c || a.r - b.r);
    const p = spots[0] || { c: h.c - 1, r: h.r };
    c.c = p.c; c.r = p.r;
  });
  if (enc.custom && enc.area !== 'east') placeArea(G.monsters, enc.area); else placeStart(G.monsters, SB(G.map.monStart)) || (enc.custom ? placeArea(G.monsters, enc.area) : placeLine(G.monsters, K(16), [K(4), K(13)]));
  fitGiants();
  if(G.monsters.some(m=>m.c<0||!fits(m,m.c,m.r)))return noRoom();
  log(`Encounter: ${G.monsters.map(m => m.name).join(', ')} — ${enc.ep}/${enc.budget} EP (${enc.custom ? "DM's encounter" : store.pool}).`);
  if (enc.ep > enc.budget) log(`⚠ Over the EP budget by ${enc.ep - enc.budget}: a harder fight.`, 'warn');
  log('Place your tokens (they snap to the map hexes), then press Start Battle.');
  renderTable();
}

// ---- triggers from Equipment/Abilities ----
function triggersOf(h, on, filt = {}) {
  const out = [];
  cardsOf(h).forEach(id => (FX[id]?.triggers || []).forEach((t, i) => {
    if (t.on !== on) return;
    if (t.kind && filt.kind && t.kind !== filt.kind) return;
    const key = id + ':' + i;
    if (t.per && usedOnce(h, key, t.per)) return;
    out.push({ ...t, id, key });
  }));
  return out;
}
async function fireTriggers(h, on, x = {}) {
  for (const t of triggersOf(h, on, x)) {
    if (!t.do) continue;
    if (t.ask && !(await ask(CARD[t.id].name, t.ask, [{ label: 'Yes', value: true, cls: 'primary' }, { label: 'Not now', value: false }]))) continue;
    if (t.ask) await previewPlay(h,t.id,'',x.t);
    if (t.per) markUsed(h, t.key, t.per);
    log(`${CARD[t.id].name} triggers.`, 'muted');
    for (const op of t.do) await KW.run(E, { h, t: x.t, A: x.A, card: CARD[t.id] }, op);
  }
}

// ---- initiative (LOCKED: 1d6 + Speed each; Quick Reflexes pause) ----
function isBarbarian(h) {
  return !!(h && h.side === 'pc' && !h.comp && (h.style === 'Barbarian' || h.classCard === 'BAR-CLS-01'));
}
// v1.18 (user 12/11): no Rage toggle or state anywhere. A card that says "while Raging" is simply always on (CONFIG.ragingConditionAlwaysOn); heroes get no class-level Rage bonus (CONFIG.barbarianRage = false).
function ragingCond(h) { return !!(h && C.ragingConditionAlwaysOn !== false); }
function isRaging(h) { return !!(h && (h.raging || (h.fx || []).some(f => f.raging))); }
function isOwnedByMe(h) {
  if (!h || h.side !== 'pc') return false;
  const me = store.current;
  return !!(me && h.owner && h.owner === me && h.control !== 'npc');
}
function startRage(h, why) {
  if (C.barbarianRage === false) return;   // v1.18: no class-level Rage state at all
  if (!h || h.comp || (h.life <= 0 && h.dead)) return;
  if (isRaging(h)) return;
  h.raging = true;
  addFx(h, { raging: true }, 'fight', h, 'Raging');
  log(`${h.name} is Raging${why ? ' (' + why + ')' : ''} — melee hits and hits against ${h.name} deal +1 Damage.`, 'play');
}
function ensureBattleRage() {
  if (C.barbarianRage === false) return;   // v1.18: the Rage line was removed from the Barbarian class card (user 12/6, 'for now')
  (G.heroes || []).forEach(h => { if (isBarbarian(h) && (h.life > 0 || isDownHero(h))) startRage(h, 'Barbarians are always Raging in battle'); });
}
async function startBattle() {
  UNDO.stack = []; HOLD.n = 0; HOLD.downs.length = 0; window.NARR?.stop(); applySettings();
  (G.heroes || []).forEach(h => resetSpellsForBattle(h)); // Q101: all spells face up at battle start
  G.phase = 'battle'; G.round = 1; G.busy = true; G.heals = []; G.unexplained = []; G.laUsed = []; syncLife();
  G.laPool = laPoolSize(); G.laDamaging = 0; G.laRound = 0;
  G.monsters.forEach(m => { const own = npcAbil(m, 'ownPool'); if (own) m.laLeft = own; });
  for (const h of G.heroes) await asHero(h, async () => {
    await fireTriggers(h, 'fightStart');
    if (hasFlag(h, 'quarry')) await chooseQuarry(h);
  });
  G.heroes.forEach(h => draw(h, C.firstDrawFillsSlots ? h.picks.slots-Number(has(h,'L1X-001')) : h.picks.draw, true));
  const initiativeParts=new Map();
  for(const u of units().filter(u=>!u.comp)){
    u.initDie=roll(C.initiative.die);
    const parts=C.initiative.addSpeed?[['Speed',effSpeed(u)]]:[];
    const bonus=modSum(u,'initBonus');
    if(bonus)parts.push(['Initiative bonus',bonus]);
    u.initRoll=u.initDie+parts.reduce((n,p)=>n+p[1],0);
    initiativeParts.set(u,parts);
  }
  renderTable();
  // pause: "Play when initiative is rolled" power-ups (Quick Reflexes) before the order is fixed
  for (const h of G.heroes.filter(x => x.control === 'npc')) {
    for (const id of h.hand.filter(id => FX[id]?.when === 'initiative')) { if (h.preplays >= h.picks.play) break;
      await previewPlay(h,id);
      h.hand.splice(h.hand.indexOf(id), 1); h.discard.push(id); h.preplays++; log(`${h.name} (NPC hero) plays ${CARD[id].name}.`, 'play');
      await asHero(h, async () => { for (const op of FX[id].do) await KW.run(E, { h, card: CARD[id] }, op); }); }
  }
  for (let guard = 0; guard < 10; guard++) {
    const can = G.heroes.filter(h => h.control !== 'npc').flatMap(h => h.hand.filter(id => FX[id]?.when === 'initiative' && h.preplays < h.picks.play).map(id => ({ h, id })));
    if (!can.length) break;
    const rows = units().filter(u => !u.comp).map(u => `<tr class="${u.side}"><td>${esc(u.name)}</td><td>${u.initDie} + ${effSpeed(u)}${modSum(u, 'initBonus') ? ' + ' + modSum(u, 'initBonus') : ''}${u.initRoll - u.initDie - effSpeed(u) - modSum(u, 'initBonus') ? ' + ' + (u.initRoll - u.initDie - effSpeed(u) - modSum(u, 'initBonus')) : ''}</td><td><b>${u.initRoll}</b></td></tr>`).join('');
    const v = await ask('Initiative rolled', `<table class="init">${rows}</table><p>Before the turn order is fixed, a hero may play:</p>`,
      [...can.map((x, i) => ({ label: `${esc(x.h.name)}: ${esc(CARD[x.id].name)}`, value: i, cls: 'primary' })), { label: 'Lock turn order', value: -1 }]);
    if (v === -1) break;
    const { h, id } = can[v];
    h.hand.splice(h.hand.indexOf(id), 1); h.discard.push(id); h.preplays++;
    log(`${h.name} plays ${CARD[id].name}.`, 'play');
    for (const op of FX[id].do) await KW.run(E, { h, card: CARD[id] }, op);
  }
  const list = units().filter(u => !u.comp).map(u => ({ u, sp: effSpeed(u), rnd: rnd() })); // companions act on their owner's turn
  list.sort((a, b) => {
    if (b.u.initRoll !== a.u.initRoll) return b.u.initRoll - a.u.initRoll;
    const alertA = a.u.side === 'pc' && hasMod(a.u, 'winInitTiesVsEnemies'), alertB = b.u.side === 'pc' && hasMod(b.u, 'winInitTiesVsEnemies');
    if (a.u.side !== b.u.side && (alertA || alertB)) return alertA ? -1 : 1;
    return b.sp - a.sp || (a.u.side === 'pc' ? -1 : 0) - (b.u.side === 'pc' ? -1 : 0) || a.rnd - b.rnd;
  });
  G.order = list.map(x => x.u.id);
  // Log in reverse because log() prepends. Include any pre-turn adjustments.
  for(const {u} of [...list].reverse()){
    const parts=initiativeParts.get(u);
    const extra=u.initRoll-u.initDie-parts.reduce((n,p)=>n+p[1],0);
    if(extra)parts.push(['Adjustment',extra]);
    rollEntry(u.name+' · Initiative',diceMath({d6:u.initDie},parts,u.initRoll,C.initiative.die),'','sys');
  }
  log('— Round 1 —', 'round');
  ensureBattleRage();
  G.busy = false; G.turn = -1; await nextTurn();
}
async function chooseQuarry(h) {
  const list = liveMonsters().filter(x=>canSee(h,x));
  const previous=h.quarry;
  h.quarry=null;
  if(!list.length)return;
  const t=await E.pickUnit(h.name+' • Choose your Quarry',list,h);
  if(!t)return;
  h.quarry=t.id;
  if(previous&&previous!==t.id&&byId(previous)?.life>0)conditionMessage(byId(previous).name+' is no longer '+h.name+"'s Quarry.");
  if(previous!==t.id)conditionMessage(h.name+' chooses '+t.name+' as Quarry.');
}
// v1.13 (note 9): "At the start of your turn, draw power-ups until you hold your in-play number." Automatic, every PC.
// An empty draw pile draws nothing (no reshuffle) and says so in the log.
function refillPU(h) {
  const need = Math.max(0, h.picks.slots - Number(has(h,'L1X-001')) - h.hand.length); if (!need) return 0;
  const n = Math.min(need, h.deck.length);
  for (let i = 0; i < n; i++) h.hand.push(h.deck.shift());
  h.drawCount=(h.drawCount||0)+n;
  if (n) log(`${h.name} draws ${n} power-up${n > 1 ? 's' : ''} at the start of the turn (${h.hand.length}/${h.picks.slots} in play; deck ${h.deck.length}).`, 'muted');
  if (n < need) log(`${h.name}'s power-up deck is empty: ${need - n === need ? 'no power-up drawn' : `${need - n} short`} (${h.hand.length}/${h.picks.slots} in play; ${h.discard.length} in the discard pile).`, 'muted');
  return n;
}
function draw(h, n, first) {
  let drew = 0;
  for (let i = 0; i < n && h.hand.length < h.picks.slots; i++) {
    if (!h.deck.length) { if (C.reshuffleDiscard && h.discard.length) { h.deck = shuffle(h.discard); h.discard = []; } else { log(`${h.name}'s power-up deck is empty (no reshuffle during a battle — OPEN).`, 'muted'); break; } }
    h.hand.push(h.deck.shift()); drew++;
  }
  if (!first && drew) h.drawCount=(h.drawCount||0)+drew;
  if (drew) log(`${h.name} draws ${drew} power-up${drew > 1 ? 's' : ''}${first ? ' (fill slots)' : ''}.`, 'muted');
}

// ---- turns ----
async function nextTurn() {
  MP.returnOnlineHeroes?.();
  delete G.aiPlay;
  if (checkEnd()) return;
  for (let guard = 0; guard < 60; guard++) {
    G.turn++;
    if (G.turn >= G.order.length) {
      G.turn = 0; G.round++; G.acted = new Set(); log(`— Round ${G.round} —`, 'round');
      units().forEach(u => { u.blockUsed = false; u.plateUsed = false; u.usedRound = new Set(); retainEffects(u,f => f.until !== 'endRound'); });
    }
    const u = current(); if (u && u.life > 0) break;
    if (u && isDownHero(u) && G.round > (u.downRound ?? 0) && !G.acted.has(u.id)) {   // Dying: one of the 3 rounds passes at the Down hero's turn
      G.acted.add(u.id);
      u.downRounds--;
      if (u.downRounds <= 0) heroDies(u, `not healed within ${C.dying.roundsToHeal} rounds`);
      else { log(`${u.name} is Down (${downBadge(u)}). Heal them before it's too late!`, 'down'); narrate('dying', { t: u, n: u.downRounds }); }
      if (checkEnd()) return;
    }
  }
  const u = current();
  u.turnCount++; G.tick = (G.tick || 0) + 1;
  u.widen=null;u.danceUsed=false;u.steps=0;u.meleeKill=u.quarryKill=u.bloodlustUsed=u.crossbowUsed=u.studioRider=u.backstabUsed=u.emberUsed=u.surge=u.mountUsed=u.blindUsed=u.unarmedUsed=false;
  units().forEach(x => retainEffects(x,f => !(f.owner === u.id && f.until === 'ownerNextTurn')));
  for (const [k, t] of [...G.terrain]) if (t.owner === u.id && t.until === 'ownerNextTurn') G.terrain.delete(k);
  releaseEntangleWhenAreaEnds(u);
  G.atk = null;
  log(`${u.name}'s turn${u.side === 'pc' ? ` (${u.owner})` : ''}.`, 'turn');
  // Poisoned N: 1 Damage at the start of its turn, then N - 1
  if (u.poison > 0) {
    tickPoison(u);
    await flushAfterDamage();
    if (checkEnd()) return;
    if (u.life <= 0) { G.acted.add(u.id); renderTable(); await sleep(150); return nextTurn(); }
  }
  if (u.side === 'npc') { npcTurnStart(u); npcMenace(u); if (checkEnd()) return; }
  if (u.side === 'npc' && u.life > 0 && terrainAt(u)?.type === 'thorns' && !npcHas(u, 'flies')) { u.thornTurn = u.turnCount; dmgNoRoll(u, 1, 'Thorns'); if (checkEnd()) return; if (u.life <= 0) { G.acted.add(u.id); renderTable(); await sleep(150); return nextTurn(); } }
  if (u.side === 'pc') heroTurnStart(u);
  u.moveLeft = effSpeed(u);
  applyDazeSkip(u);
  if (u.side === 'pc') {
    if(u.style==='Bard'){
      const pick=await asHero(u,()=>E.pickUnit('Inspiration',nearbyAllies(u,has(u,'D2-BRD-EQP-02')?5:3),u));
      if(pick){await previewPlay(u,u.classCard,'Inspiration',pick);inspire(u,pick);}
    }
    if(has(u,'PAL-ABL-05')){
      const x=await asHero(u,()=>E.pickUnit('Aura of Vitality',nearbyAllies(u).filter(x=>x.life===1),u));
      if(x){await previewPlay(u,'PAL-ABL-05','',x);heal(x,1,'Aura of Vitality');}
    }
    if (u.drawStarted) refillPU(u); else u.drawStarted = true;   // v1.13 note 9: the opening hand is already full on the first turn
    u.playsUsed = u.preplays || 0; u.preplays = 0; u.attackedThisTurn = false; u.cleaveUsed = false; u.twiceUsed = false;
    u.attacks = [{ uid: uid(), kind: 'normal', label: 'Normal attack' }]; u.acts = []; syncNormals(u);   // v1.9: Fighters 2-3 attacks at L2-L3
    if (compOf(u, 'wolf')) u.attacks.push({ uid: uid(), kind: 'wolf', label: '🐺 Wolf melee attack', mode: { kind: 'melee', label: 'Wolf bite', wolf: true } });   // v1.21 DRU-ABL-01: Wolf attacks every turn even if you attack
    if (u.style==='Ranger' || (hasFlag(u,'quarry') && !byId(u.quarry)?.life)) await asHero(u, () => chooseQuarry(u));
    if (C.v114 && hasFlag(u, 'looseIt')) await asHero(u, () => looseIt(u));
    renderTable();
    if (u.control === 'npc') await autoHeroTurn(u);
  } else {
    u.attacked = false;
    renderTable();
    if (G.dmMode === 'auto') await autoMonsterTurn(u);
  }
}
// start of a hero's turn: spells flip face up, per-turn spell state resets, auras, companions
// v1.14 §19 R9 Loose It: at the start of your turn you may: +1 Attack on your melee attacks this turn; enemy melee attacks vs you +1 Attack until your next turn
async function looseIt(u) {
  const yes = u.control === 'npc' ? liveMonsters().some(m => dist(m, u) <= effSpeed(u) + 1)
    : await ask(`${esc(u.name)}: Loose It?`, '<p>Your melee attacks get <b>+1 Attack</b> this turn, and enemy melee attacks against you get <b>+1 Attack</b> until the start of your next turn.</p>', [{ label: 'Loose It!', value: true, cls: 'primary' }, { label: 'Not this turn', value: false }]);
  if (!yes) return;
  await previewPlay(u,cardsOf(u).find(id=>FX[id]?.looseIt) || u.classCard,'Loose It');
  addFx(u, { meleeAtkBonus: 1 }, 'endTurn', u, 'Loose It'); addFx(u, { looseVsMe: 1 }, 'ownerNextTurn', u, 'Loose It (open to melee)');
  log(`${u.name} Looses It: +1 Attack on melee attacks this turn; enemy melee attacks get +1 Attack against ${u.name} until the start of their next turn.`, 'play');
}
function heroTurnStart(u) {
  if (u.comp) return;
  resetReaction(u);
  u.glaiveUsed = false;
  u.rangedThisTurn = false; u.lastRangedTarget = null;
  u.meleeThisTurn = false;
  if (isBarbarian(u)) startRage(u, 'Barbarians are always Raging in battle');
  tickSpellFlips(u);
  u.flies = hasFlag(u, 'flying');
  entangleRecheck(u);
  dazeRecheck(u);
  u.dashed = false; u.castThisTurn = false; u.extraCasts = 0; u.freeCasts = 0; u.empower = false; u.bigArea = false; u.teleportMove = false; u.checkBonus = 0; u.skirmished = false;
  u.sinceTick = u.curTick ?? 0; u.curTick = G.tick;
  // start-of-turn heals (v1.8 audit: these are the ONLY start-of-turn heals for heroes; each names its card)
  const gb = u.fx.find(f => f.regenNext); if (gb) { retainEffects(u,f => f !== gb); if (u.life > 0) heal(u, 1, `Goodberry (${byId(gb.owner)?.name || 'Ranger'}'s spell, second heal at the start of the next turn)`); }
  if (hasFlag(u, 'auraHeal')) { const t = mostHurt(helpHeroes().filter(x => dist(x, u) <= 2 && x.life < x.maxLife)); if (t) heal(t, 1, `Aura of Vitality (${u.name}'s Paladin ability, start of ${u.name}'s turn)`); }
  (G.comps || []).filter(c => c.ownerId === u.id && c.life > 0).forEach(c => { c.moveLeft = c.comp==='stag'?0:effSpeed(c); c.control = u.control; });
}
function expireEndOfTurn(u) {
  // effects that end at the end of this unit's turn
  units().forEach(x => retainEffects(x,f => {
    if (f.owner === u.id && (f.until === 'endTurn' || f.until === 'ownerEndTurn')) return false;
    if (f.owner === u.id && (f.until === 'ownerEndNextTurn' || f.until === 'nextAttackOrOwnerEndNextTurn') && u.turnCount > f.ownerAt) { return false; }
    if (x === u && f.until === 'bearerEndNextTurn' && u.turnCount > f.appliedAt) return false;
    return true;
  }));
}
async function endTurn() {
  const u = current(); if (!u || G.busy) return;
  if(u.life>0 && compOf(u,'stag') && !G.over){
    const game = G;
    await asHero(u,()=>stagAction(u,3));
    if (G !== game || current() !== u) return; // Undo or leave during the Stag step
    if(checkEnd())return;
  }
  G.acted.add(u.id);
  if(has(u,'L1X-012') && !u.steps)studioBuff(u,u,'L1X-012',{planted:true,tough:1});
  expireEndOfTurn(u);
  u.moveLeft = 0;
  if (u.side === 'pc') { u.freeMove = 0; u.teleportMove = false; u.attacks = []; u.dashed = false;   // v1.13: no end-of-turn draw (refill at the start of the next turn)
    (G.comps || []).filter(c => c.ownerId === u.id).forEach(c => { c.moveLeft = 0; expireEndOfTurn(c); }); }
  // v1.8 Legendary Actions: at the end of a hero's turn (Auto DM uses them itself; Human DM gets a prompt)
  if (u.side === 'pc' && !u.comp && !G.over && liveMonsters().some(m => m.la)) {
    const prevAI = AI_ACTOR; G.busy = true; if (G.dmMode === 'human') AI_ACTOR = null;
    try { await legendaryWindow(u); } finally { AI_ACTOR = prevAI; G.busy = false; }
    if (checkEnd()) return;
  }
  await nextTurn();
}
function checkEnd() {
  if (G.over) return true;
  if (!liveMonsters().length) G.over = 'win'; else if (!liveHeroes().length) G.over = 'lose';   // defeat: every hero dead or Down
  if (G.over) { G.busy = false; log(G.over === 'win' ? 'Victory! All monsters are down.' : `The party has fallen (${G.heroes.map(h => `${h.name} ${h.dead ? 'dead' : 'Down'}`).join(', ')}).`, 'round'); narrate('end', { win: G.over === 'win' }); renderTable(); return true; }
  return false;
}

// ---- movement ----
// Dijkstra over hexes. Enemies of the mover block (unless it Flies / moves through / Teleports);
// Overgrowth and Thorns cost an enemy (NPC) 2 Speed per space; Hold the Line stops NPCs next to the Warrior.
function reachable(u, budget, passOccupied = false) {
  const enemies = u.side === 'pc' ? G.monsters : [...G.heroes, ...(G.comps || [])];
  const flies = isFlying(u);
  const through = passOccupied || (u.side === 'pc' && (hasMod(u, 'moveThroughEnemies') || u.teleportMove)) || flies;
  const holders = u.side === 'npc' && !(flies && C.npc.fliesIgnoresHoldLine) ? liveHeroes().filter(h => hasFlag(h, 'holdLine')) : [];
  const ignoresTerrain=u.side==='pc' && (has(u,'D2-UNI-ABL-08')||has(u,'D2-RNG-ABL-02')||nearbyAllies(u).some(x=>has(x,'D2-RNG-ABL-02')));
  const slowed = !flies && !ignoresTerrain;
  const out = new Map(), parent = new Map(); const start = { c: u.c, r: u.r }; out.set(hk(start), 0);
  let frontier = [{ ...start, cost: 0 }];
  while (frontier.length) {
    frontier.sort((a, b) => a.cost - b.cost); const f = frontier.shift();
    if (f.cost > (out.get(hk(f)) ?? 99)) continue;
    if (f.cost > 0 && holders.some(h => hexDist(h, f) === 1)) continue; // Hold the Line: must stop here
    for (const n of neighbors(f.c, f.r)) {
      if (isGiant(u) && !footprint(u, n).every(p => inMap(p.c, p.r) && (!occupied(p.c, p.r, u) || (!enemies.includes(occupied(p.c, p.r, u)) || through)))) continue;
      const occ = occupied(n.c, n.r, u);
      if (occ && enemies.includes(occ) && !through) continue;
      if (occ && !enemies.includes(occ) && !C.moveThroughAllies && !flies && !passOccupied) continue;
      const tt = slowed && G.terrain?.get(hk(n));
      const difficult=tt && (tt.type==='difficult'||(u.side==='npc' && (tt.type==='overgrowth'||tt.type==='thorns')));
      const cost=f.cost+(difficult?2:1);
      if (cost > budget || cost >= (out.get(hk(n)) ?? 99)) continue;
      out.set(hk(n), cost); parent.set(hk(n), hk(f)); frontier.push({ ...n, cost });
    }
  }
  // you can't end your move on an occupied space
  for (const k of [...out.keys()]) { const [c, r] = k.split(',').map(Number); if (occupied(c, r, u) || (isGiant(u) && k !== hk(start) && !fits(u, c, r))) out.delete(k); }
  out.parent = parent;
  return out;
}
function pathTo(reach, u, to) {
  const path = []; let k = hk(to);
  while (k && k !== hk(u)) { const [c, r] = k.split(',').map(Number); path.unshift({ c, r }); k = reach.parent.get(k); }
  return path;
}
const terrainAt = p => G.terrain?.get(hk(p));
// an NPC walks its path: Snares and Thorns trigger on the way (rulebook §12)
function walkNpc(m, path) {
  if(m.snaredTick!=null && m.snaredTick===G.tick)return 0;
  let steps = 0; WALK[m.id] = [{ c: m.c, r: m.r }, ...path.map(p => ({ c: p.c, r: p.r }))];
  for (const p of path) {
    m.c = p.c; m.r = p.r; steps++;
    if(studioZone(m)){WALK[m.id].length=steps+1;break;}
    const sn = Object.entries(G.snares || {}).find(([, s]) => s.c === p.c && s.r === p.r);
    if (sn && !npcHas(m, 'flies')) { delete G.snares[sn[0]];
      log(`${m.name} steps into ${byId(sn[0])?.name || 'a'}'s Snare.`, 'play'); dmgNoRoll(m, 1, 'Snare'); if (m.life <= 0) break; weaken(m, byId(sn[0]), 'Snare'); }
    const t = terrainAt(p);
    if (t?.type === 'thorns' && !npcHas(m, 'flies') && m.thornTurn !== m.turnCount) { m.thornTurn = m.turnCount; dmgNoRoll(m, 1, 'Thorns'); if (m.life <= 0) break; }
  }
  return steps;
}
function moveBudget(u) { return (u.moveLeft || 0) + (u.freeMove || 0); }
// v1.6 Double move / Dash (USER-APPROVED, CONFIG.dash): give up the attack, move up to 2 x Speed, nothing else
function dashBlock(h) {
  if (!C.dash?.enabled) return 'Dash is turned off in CONFIG.';
  if (!G || G.phase !== 'battle' || G.over || current() !== h || h.side !== 'pc' || h.comp) return 'Only on your own turn.';
  if (h.dashed) return 'Already dashing this turn.';
  if (G.atk && G.atk.d6 != null) return 'Finish the current attack first.';
  if (h.attackedThisTurn || h.castThisTurn || !h.attacks.some(t => t.kind === 'normal')) return 'Only before you attack: your attack is already used this turn.';
  if (effSpeed(h) <= 0) return `${moveBlockReason(h) || 'Speed 0'} (Dash: 2 × 0 = 0).`;
  return null;
}
function doDash(h) {
  if (dashBlock(h)) return false;
  const spent = Math.max(0, effSpeed(h) - (h.moveLeft || 0));
  h.dashed = true; h.attacks = []; G.atk = null;
  h.moveLeft = Math.max(0, effSpeed(h) - spent);
  log(`${h.name} Dashes: gives up the attack to double Speed (${effSpeed(h)} this turn, ${moveBudget(h)} left). No attack, spell or attack power-up this turn.`, 'play');
  return true;
}
const DASHED = 'You Dashed this turn: no attack or spell (only moving and non-attack power-ups).';
const DASHED_CARD = 'You Dashed this turn: no attack, spell or attack power-up.';
// Dash rule (user, 2026-10-17): after a Dash no attack, spell or anything that makes/replaces an attack. Other power-ups are fine.
const DASH_ATTACK_OPS = /"(attackMode|extraAttack|extraCast|castFree|useAction|attack|charge)"/;
const dashBlocksCard = id => { const fx = FX[id] || {}; return id === "WAR-PWR-16" || DASH_ATTACK_OPS.test(JSON.stringify(fx.do || [])) || DASH_ATTACK_OPS.test(JSON.stringify(fx.activate?.do || [])) || !!fx.activate?.usesAction; };
// v1.6: why a unit can't move right now (null = it can). Shown in the dock, on the token and as a toast.
function moveBlockReason(u) {
  if (!G || G.phase !== 'battle' || G.over || !u) return null;
  if (G.freeMove || !C.enforceMoveAndRange) return null;
  if (u.life <= 0) return `${u.name} is down.`;
  const your = u.side === 'pc' ? 'your' : 'its';
  const sz = u.fx.find(f => f.speedZero); if (sz) return `${sz.label}: Speed 0 — can't move until it ends.`;
  if (effSpeed(u) <= 0 && !(u.freeMove > 0)) return 'Speed 0: can\'t move.';
  const cur = current(), mine = u.comp ? compOwner(u) === cur : cur === u;
  if (!mine && !(u.freeMove > 0)) return `It's ${cur ? cur.name + "'s" : 'not your'} turn.`;
  if (moveBudget(u) <= 0) return u.dashed ? 'No movement left (the Dash is used up).' : `No movement left this turn (Speed ${effSpeed(u)} already used).`;
  const reach = reachable(u, moveBudget(u)); if ([...reach.values()].every(c => !c)) return 'Surrounded: every space next to you is occupied (you can\'t move through enemies).';
  return null;
}
function canDrag(u) {
  if (PICK.react) return PICK.react.stag !== 'attack' && PICK.react.id === u.id;
  if (PICK.area || PICK.unit) return false;
  if (G.over) return false;
  if (G.phase === 'setup' || G.freeMove || !C.enforceMoveAndRange) return true;
  if (G.busy || u.life <= 0) return false;
  const cur = current();
  if (u.comp) { const o = compOwner(u); return cur === o && o.control !== 'npc' && moveBudget(u) > 0; }
  if (u.side === 'pc') return u.control !== 'npc' && ((cur === u && moveBudget(u) > 0) || u.freeMove > 0);
  return cur === u && G.dmMode === 'human' && (moveBudget(u) > 0 || u.blinking);
}
function tryMove(u, to) {
  if (PICK.react && PICK.react.id === u.id) { const p = PICK.react.cells.find(x => x.c === to.c && x.r === to.r); if (!p) return `${PICK.react.label}: pick one of the highlighted spaces.`; endPick('react', p); return null; }
  if (isWall(to.c, to.r)) return 'A wall blocks that space.';
  if (!inMap(to.c, to.r)) return 'Off the map.';
  if (occupied(to.c, to.r, u)) return 'That space is taken.';
  if (isGiant(u) && !fits(u, to.c, to.r)) return `${u.name} is Giant: all 7 of its spaces must be free and on the map.`;
  if (to.c === u.c && to.r === u.r) return null;
  if (u.blinking) { const e = blinkTo(u, to); return e; }
  if (G.phase === 'setup' || G.freeMove || !C.enforceMoveAndRange) { const from = { c: u.c, r: u.r }; u.c = to.c; u.r = to.r; afterMove(u, from); return null; }
  const reach = reachable(u, moveBudget(u)); const cost = reach.get(hk(to));
  if (cost == null) return `Too far: ${u.name} can move ${moveBudget(u)} space${moveBudget(u) === 1 ? '' : 's'} this turn.`;
  let c = cost; const fm = Math.min(u.freeMove || 0, c); u.freeMove -= fm; c -= fm; u.moveLeft -= c;
  const prev = { c: u.c, r: u.r };
  if (u.side === 'npc' && G.phase === 'battle') { walkNpc(u, pathTo(reach, u, to)); delete WALK[u.id]; } else { u.c = to.c; u.r = to.r; }
  u.moved = true;
  log(`${u.name} moves ${cost} space${cost === 1 ? '' : 's'}${moveBudget(u) ? ` (${moveBudget(u)} left)` : ''}.`, 'muted');
  afterMove(u, prev);
  if (u.side === 'npc' && G.phase === 'battle' && u.life > 0) { G.busy = true; monsterMoved(u, prev).finally(() => { G.busy = false; if (!checkEnd()) renderTable(); }); }
  return null;
}
function afterMove(u, from) {
  if(from && hexDist(u,from)>0){
    u.steps=(u.steps||0)+hexDist(u,from);
    retainEffects(u,f=>!f.planted);
  }
  maybeEntangleEnter(u, from);
  if (C.v114) releaseGrabs();
  if (u.side !== 'pc') return;
  Object.keys(u.thrown).forEach(w => {
    const all = thrownAt(u, w), keep = all.filter(pos => hexDist(u, pos) > (C.v114 ? 0 : 1)), got = all.length - keep.length;   // v1.14 §19 QTY: enter the space to get it back
    if (!got) return;
    if (keep.length) u.thrown[w] = keep; else delete u.thrown[w];
    const n = carryOf(w);
    log(`${u.name} picks up ${n > 1 ? (got > 1 ? got + ' ' : 'a ') : 'the '}${n > 1 ? CARD[w].name.replace(/s$/, '') + (got > 1 ? 's' : '') : CARD[w].name}${n > 1 ? ` (${n - keep.length} of ${n} carried)` : ''}.`, 'muted');
  });
}
// thrown weapons: h.thrown[id] = list of spaces where a throw landed. carry = how many the hero has (Javelins 2, others 1).
const carryOf = id => weaponOf(id)?.carry || 1;
function thrownAt(h, id) { const v = h.thrown[id]; return !v ? [] : Array.isArray(v) ? v : [v]; }
const inHand = (h, id) => carryOf(id) - thrownAt(h, id).length;
const usableW = (h, id) => inHand(h, id) > 0 && !(id==='D2-ARC-EQP-02' && h.crossbowUsed);

// ---- hero attacks ----
const noBasic = h => h.type === 'Caster';
function weaponChoices(h, tok) {
  if (tok.requiresWeapon) return weaponChoices(h,{...tok,requiresWeapon:false})
    .filter(o=>o.v && !isCompWpn(o.v) && !o.disabled);
  if (tok.weaponOnly) { const t2 = { ...tok, weaponOnly: null }; return weaponChoices(h, t2).filter(o => o.v && o.v.split('|')[0] === tok.weaponOnly); }
  const m = tok.mode || {}; const out = [];
  const usable = id => usableW(h, id);
  const melee = weaponsOf(h).filter(id => weaponOf(id).kind === 'melee' && usable(id));
  const ranged = weaponsOf(h).filter(id => weaponOf(id).kind === 'ranged' && usable(id));
  const multi = m.multi || m.distinct || tok.kind === 'extra';
  const okSlow = id => !(multi && weaponOf(id).slow);
  const basic = !noBasic(h);   // v1.13 note 8: Casters have no basic attack (no cantrips either)
  if (tok.kind === 'wolf') return [{ v: 'wolf', label: '🐺 Wolf melee attack (from the Wolf, 1d6 + 1, 1 Damage)' }];
  if (m.spell) return [{ v: '', label: m.label }];
  if (m.noWeaponBonus) return [{ v: '', label: m.kind === 'ranged' ? `${m.label} (no weapon bonuses)` : 'Basic / shield (no weapon bonuses)' }];
  if (m.useMeleeWeapon) return melee.map(id => ({ v: id, label: `${CARD[id].name} (thrown)` }));
  if (m.kind === 'melee') { if (!m.oneHand && !m.paired) { if (basic && !m.sweep) out.push({ v: '', label: 'Basic Attack' }); } melee.filter(id => (!m.oneHand || weaponOf(id).hands === 1) && (!m.paired || weaponOf(id).paired)).forEach(id => out.push({ v: id, label: CARD[id].name })); return out; }
  if (m.kind === 'ranged') return ranged.filter(okSlow).map(id => ({ v: id, label: CARD[id].name }));
  if (basic) out.push({ v: '', label: 'Basic Attack (melee)' });
  if (tok.kind === 'normal' && compOf(h, 'mount')) out.push({ v: 'mount', label: `🐴 Mount attacks instead (from the Mount, 1d6 + 1)` });
  melee.forEach(id => { out.push({ v: id, label: CARD[id].name + (weaponOf(id).reach > 1 ? ` (reach ${weaponOf(id).reach})` : '') }); if (weaponOf(id).throwRange) out.push({ v: id + '|throw', label: `${CARD[id].name} (throw, range ${weaponOf(id).throwRange})` }); });
  ranged.filter(okSlow).forEach(id => out.push({ v: id, label: `${CARD[id].name} (range ${weaponOf(id).range}${carryOf(id) > 1 ? `, ${inHand(h, id)} of ${carryOf(id)} left` : ''})` }));
  Object.keys(h.thrown).filter(id => !inHand(h, id)).forEach(id => out.push({ v: '#' + id, label: `${CARD[id].name} — ${carryOf(id) > 1 ? 'all thrown' : 'thrown'}, pick ${carryOf(id) > 1 ? 'one' : 'it'} up first (move into or next to its space)`, disabled: true }));
  return out;
}
function attackKind(tok, weapon) {
  const m = tok.mode || {};
  if (m.kind === 'ranged' || m.useMeleeWeapon) return 'ranged';
  if (m.kind === 'melee') return 'melee';
  if (weapon && weapon.endsWith('|throw')) return 'ranged';
  return weapon ? weaponOf(weapon).kind : 'melee';
}
const originOf = (h, A) => (isCompWpn(A?.weapon) && compOf(h, A.weapon)) || h;
const spellRng = (h, r) => r >= 2 ? capRange(r + modSum(h, 'spellRange') + (h.surge?3:0) + (h.widen==='range'?2:0)) : r;
const isSpellA = A => !!(A?.tok?.mode?.spell || (A?.weapon && weaponOf(A.weapon)?.spell));
// v1.10: Range cap (user): the Longbow is exactly CONFIG.range.longestTotal (10); every other ranged/spell attack stops at capOthers (9)
const RG = () => C.range || { default: 3 };
function capRange(r, weaponId) {
  const R = RG(); if (!R.longestTotal) return r;
  const base = weaponId && String(weaponId).split('|')[0];
  return base === R.longest ? Math.min(r, R.longestTotal) : Math.min(r, R.capOthers ?? R.longestTotal - 1);
}
function attackRange(h, A) {
  const m = A.tok.mode || {}; const w = A.weapon ? weaponOf(A.weapon) : null;
  if (m.adjacentOnly) return 1;
  if (A.kind === 'melee') return (w && !m.noWeaponBonus && w.reach) || 1;
  if (m.card && FX[m.card]?.spell?.kind==='attack' && m.range) {
    const focus=m.spell ? h.focusSpell||A.savedFocus||0 : 0;
    return capRange(m.range+modSum(h,'spellRange')+(m.surge||0)+(A.mods.range||0)+focus);
  }
  if(w?.ownRange && !m.range && w.range)return w.range+modSum(h,'rangedRange')+(A.mods.range||0);
  if (m.spell) return capRange(spellRng(h, m.range || RG().default) + (A.mods.range || 0));
  let r = m.range || (A.weapon?.endsWith('|throw') ? w.throwRange : w?.range) || RG().default;
  return capRange(r + modSum(h, 'rangedRange') + (A.mods.range || 0), m.noWeaponBonus || m.range ? null : A.weapon);
}
// v1.10: re-apply the range rule from CONFIG to the card data at load (so CONFIG is the single source of truth)
// v1.10.2: spells marked ownRange (the Wizard L2/L3 spells, Range 7-8, user-approved 2026-10-21) keep their printed range.
function applyRangeRule() {
  const R = C.range; if (!R?.default) return [];
  const out = [];
  for (const [id, fx] of Object.entries(FX)) {
    const w = fx.weapon;
    if (w && !w.ownRange && w.kind === 'ranged') { const v = R.default + (R.weaponBonus?.[id] || 0); if (w.range !== v) { out.push([id, w.range, v]); w.range = v; } }
    if (w && w.throwRange && !w.ownThrowRange && w.throwRange !== R.default) { out.push([id, w.throwRange, R.default]); w.throwRange = R.default; }
    const sp = fx.spell; if (sp && sp.kind === 'attack' && sp.range && !sp.ownRange && sp.range !== R.default) { out.push([id, sp.range, R.default]); sp.range = R.default; }
    const ops = [...(fx.do || []), ...(fx.activate?.do || [])];
    ops.forEach(op => { if (op[0] === 'attackMode' && op[1]?.kind === 'ranged' && op[1].range && op[1].range !== R.default) { out.push([id, op[1].range, R.default]); op[1].range = R.default; } });
  }
  if (out.length) console.info('v1.10 range rule re-applied to', out);
  return out;
}
function targetCheck(h, A, t) {
  if (!t || t.life <= 0) return 'Down.';
  if (isConcealed(t) && !canSee(h, t)) return `${t.name} is ${isInvisible(t) ? 'Invisible' : 'Hidden'} (needs Mage Sight).`;
  if (!A || !A.tok) return 'No attack available.';
  const m = A.tok.mode || {};
  if(A.tok.onlyTarget && t.id!==A.tok.onlyTarget)return A.tok.label === 'Charge' ? 'Attack the enemy you charged.' : 'Attack your Quarry.';
  if (A.tok.fixed) return t.id === A.tok.fixed ? null : `This roll is against ${byId(A.tok.fixed)?.name || 'another enemy'}.`;
  if (noBasic(h) && !A.weapon && !m.spell && !m.kind && !m.range && !m.noWeaponBonus) return 'Casters have no basic attack: cast a spell, or attack with a weapon card.';
  if (m.distinct && G.groups[A.tok.group]?.includes(t.id)) return 'Already attacked with this power-up.';
  if (A.tok.exclude?.includes(t.id)) return 'Must be a different enemy.';
  if ((A.tok.adjacentOnly || m.adjacentOnly) && !adjacent(h, t)) return 'Must be adjacent.';
  if (m.needOffGuardOrHidden && !isHidden(h) && !offGuard(t, h)) return 'Needs an Off Guard target (or you Hidden).';
  if (m.targetLifeMax && t.life > m.targetLifeMax) return `Needs ${m.targetLifeMax} Life or less.`;
  const o = originOf(h, A);
  if (enforce() && dist(o, t) > attackRange(h, A)) return `Out of range (${dist(o, t)} spaces${o !== h ? ' from the ' + o.name : ''}, range ${attackRange(h, A)}).`;
  return null;
}
function newAttack(h) {
  const tok = h.attacks[0]; if (!tok) return null;
  const A = { tok, weapon: '', target: null, d6: null, mods: {}, extraDmg: [], adjust: 0, critical: false, played: [], onHitOps: [], locked: false };
  Object.defineProperty(A, 'spell', { get: () => isSpellA(A), enumerable: false });
  chooseWeapon(h, A);
  return A;
}
// pick the weapon that can reach a target with the best Attack (players can change it)
function chooseWeapon(h, A) {
  let best = null;
  for (const o of weaponChoices(h, A.tok).filter(x => !x.disabled)) {
    A.weapon = o.v; A.kind = attackKind(A.tok, o.v);
    const legal = liveMonsters().filter(m => !targetCheck(h, A, m)).length;
    const score = (legal ? 100 : 0) + attackParts(h, A).reduce((s, p) => s + p[1], 0) + (o.v ? 0.1 : 0);
    if (!best || score > best.score) best = { v: o.v, score };
  }
  A.weapon = best ? best.v : ''; A.kind = attackKind(A.tok, A.weapon); A.target = null;
  pickBestTarget(h, A);
}
function pickBestTarget(h, A) {
  const legal = liveMonsters().filter(m => !targetCheck(h, A, m)).sort((a, b) => dist(h, a) - dist(h, b));
  if (!A.target || targetCheck(h, A, byId(A.target))) A.target = (legal[0] || liveMonsters().filter(m => !(A.tok.mode?.distinct && G.groups[A.tok.group]?.includes(m.id))).sort((a, b) => dist(h, a) - dist(h, b))[0])?.id || null;
}
function targetParts(h, A, parts) {
  const t = A.target && byId(A.target); if (!t) return parts;
  if(t.fx.some(f=>f.guiding))parts.push(['Guiding Light',1]);
  if (h.markId && h.markId === t.id && hasMod(h, 'markAtk')) parts.push(["Hunter's Eye (Marked)", modSum(h, 'markAtk')]);
  if (liveComps().some(c => c.comp === 'hawk' && adjacent(c, t))) parts.push(['Hawk (next to it)', 1]);
  if (!isCompWpn(A.weapon) && hasFlag(h, 'trackingArrows') && (h.trackedIds || []).includes(t.id)) parts.push(['Tracking Arrows', 1]);   // v1.19 RNG-EQP-11
  const vs = fxSum(t, 'atkVsMe'); if (vs) parts.push([t.fx.filter(f => f.atkVsMe).map(f => f.label).join(', '), vs]);
  if (A.kind === 'ranged' && (terrainAt(originOf(h, A))?.type === 'fog' || terrainAt(t)?.type === 'fog')) parts.push(['Fog', -2]);
  return parts;
}
function attackParts(h, A) {
  const m = A.tok.mode || {}; const wid = A.weapon ? A.weapon.split('|')[0] : ''; const w = wid ? weaponOf(wid) : null;
  if (isCompWpn(wid)) return targetParts(h, A, [[`${COMPANIONS[wid].name} 1d6 + 1`, COMPANIONS[wid].atk]]);
  if (m.noAtkStat || m.nature) {
    const parts = [['Nature', 0]];
    if (h.focusSpell && A.spell) { /* nature is not a spell attack */ }
    return targetParts(h, A, parts);
  }
  const parts = [['Base Attack', h.stats.atk]];
  studioAttack(h,A,parts,wid);
  if (A.spell && (A.savedFocus||h.focusSpell)) parts.push(['Focus', A.savedFocus||h.focusSpell]);
  const useW = w && !m.noWeaponBonus;
  if (A.spell) {
    if (modSum(h, 'spellAtk')) cardsOf(h).forEach(id => { const v = FX[id]?.mods?.spellAtk; if (v) parts.push([CARD[id].name, v]); });
    if (A.kind === 'ranged' && engaged(h) && !hasMod(h, 'ignoreCloseQuarters') && !A.mods.ignoreCQ) parts.push(['Close Quarters', C.spells.spellCloseQuarters]);
  }
  if (A.kind === 'melee' && useW && w.paired && hasMod(h, 'pairedAtk')) parts.push(['Dual Wielder', modSum(h, 'pairedAtk')]);
  if (A.kind === 'melee') h.fx.forEach(f => { if (f.meleeAtkBonus) parts.push([f.label, f.meleeAtkBonus]); });
  if (C.v114 && hasFlag(h, 'precision') && liveHeroes().some(a => a !== h && !a.comp && adjacent(a, h))) parts.push(['Precision Attack (Adjacent to an ally)', 1]);
  targetParts(h, A, parts);
  if (useW && w.atk && !(w.bonusNeedsSpace && engaged(h))) parts.push([CARD[wid].name, w.atk]);
  if (A.kind === 'melee') {
    cardsOf(h).forEach(id => { const md = FX[id]?.mods || {}; if (md.meleeAtk && (id !== 'WAR-ABL-02' || (useW && w.kind === 'melee' && !A.spell))) parts.push([CARD[id].name, md.meleeAtk]); if (md.oneHandMeleeAtk && useW && w.hands === 1) parts.push([CARD[id].name, md.oneHandMeleeAtk]); });
  } else {
    cardsOf(h).forEach(id => { const md = FX[id]?.mods || {}; if (md.rangedAtk) parts.push([CARD[id].name, md.rangedAtk]); });
    const thrownW = isThrownWeapon(w, A);
    if (useW && w.closeQuarters && engaged(h) && !hasMod(h, 'ignoreCloseQuarters') && !A.mods.ignoreCQ && !(C.openQuestions?.thrownIgnoreCloseQuarters && thrownW)) parts.push(['Close Quarters', C.closeQuarters]);
  }
  if (m.atk) parts.push([m.label, m.atk]);
  h.fx.forEach(f => { if (f.atk) parts.push([f.label, f.atk]); });
  if (A.mods.atk) parts.push([A.played.join(', ') || 'This attack', A.mods.atk]);
  // Q97 DECIDED: Shortbow, Bracers, and Focused Aim stack with no cap (shortbowRangedCap is null). A numeric cap would still apply here if set.
  const rc = C.openQuestions?.shortbowRangedCap;
  if (rc != null && h.level === 1 && A.kind === 'ranged' && !A.spell) {
    const always = parts.filter(p => {
      const id = Object.keys(CARD).find(k => CARD[k] && CARD[k].name === p[0] && (FX[k]?.weapon?.atk || FX[k]?.mods?.rangedAtk));
      return !!id;
    });
    const sum = always.reduce((s, p) => s + p[1], 0);
    if (sum > rc) parts.push(['L1 ranged cap', rc - sum]);
  }
  // Melee vs Prone grants Advantage (two d6, keep higher), not +1 Attack.
  return parts;
}
function isThrownWeapon(w, A) {
  if (A && typeof A.weapon === 'string' && A.weapon.endsWith('|throw')) return true;
  if (!w) return false;
  return !!(w.thrown || w.noPickup || w.carry || w.impose);
}
function critMin(h, A, t) {
  let c = 6;
  if (hasMod(h, 'critMin')) c = Math.min(c, ...cardsOf(h).map(id => FX[id]?.mods?.critMin || 6));
  t.fx.forEach(f => { if (f.markedBy === h.id) c = Math.min(c, f.markMin); });
  if (A.kind === 'ranged' && h.quarry === t.id && hasFlag(h, 'quarry')) c = Math.min(c, 5);
  if (A.mods.critMin) c = Math.min(c, A.mods.critMin);
  if (A.spell && hasMod(h, 'spellCritMin')) c = Math.min(c, modSum(h, 'spellCritMin'));
  return c;
}
function evalAttack() {
  const h = current(), A = G.atk; if (!A || A.d6 == null) return;
  const t = byId(A.target), m = A.tok.mode || {};
  const wid = A.weapon ? A.weapon.split('|')[0] : ''; const w = wid && !m.noWeaponBonus ? weaponOf(wid) : null;
  A.parts = attackParts(h, A); A.atkTotal = A.parts.reduce((s, p) => s + p[1], 0);
  A.tough = effTough(t); A.face = A.critical ? 6 : A.d6;
  A.hit = A.face + A.atkTotal >= A.tough; A.deadeye = false;
  if (!A.hit && A.kind === 'ranged' && hasMod(h, 'deadeye') && !h.usedRound.has('deadeye') && A.face + A.atkTotal === A.tough - 1) { A.hit = true; A.deadeye = true; }
  A.critMin = critMin(h, A, t); A.crit = A.hit && A.face >= A.critMin;
  A.offGuard = offGuard(t, h); A.hiddenAtRoll = A.hiddenAtRoll ?? isHidden(h);
  const dmg = [];
  if (m.killOnHit) dmg.push([m.label + ': drops to 0', t.life]);
  else if (m.fixedDmg) dmg.push([`${m.label} (fixed)`, m.fixedDmg]);
  else if (m.noDamage) dmg.push([`${m.label}: no Damage`, 0]);
  else if (isCompWpn(wid)) { dmg.push([wid === 'mount' ? 'Mount strike' : 'Wolf bite', C.combat.baseDamage]); if (A.crit && C.combat.critBonusDamage) dmg.push(['Critical', C.combat.critBonusDamage]); }
  else {
    dmg.push(['Hit', m.spell && m.dmg != null ? m.dmg : (m.dmg != null ? m.dmg : C.combat.baseDamage)]);
    if (m.spell && m.dmgBonus) dmg.push([m.label || CARD[m.card]?.name || 'Spell', m.dmgBonus]);
    if (A.spell) spellDmgParts(h).forEach(p => dmg.push([p[0], p[1]]));
    if (A.crit && C.combat.critBonusDamage) dmg.push(['Critical', C.combat.critBonusDamage]);   // USER RULE v1.8: a Critical does +1 Damage
    if (A.spell && A.crit && hasMod(h, 'spellCritDmg')) dmg.push(['Potent Spells (Critical)', modSum(h, 'spellCritDmg')]);
    bonusHits(h, A, t).forEach(b => dmg.push([b.label, b.dmg]));
    if (w?.dmg) dmg.push([CARD[wid].name, w.dmg]);
    if (w?.dmgIfD6AtLeast && A.face >= w.dmgIfD6AtLeast) dmg.push([`${CARD[wid].name} (d6 ${A.face})`, 1]);
    if (w?.critDmg && A.crit) dmg.push([`${CARD[wid].name} (Critical)`, w.critDmg]);
    if (w?.dmgVsOffGuard && A.offGuard) dmg.push([`${CARD[wid].name} (Off Guard)`, w.dmgVsOffGuard]);
    if (w?.dmgVsUnengaged && !liveHeroes().some(x => adjacent(x, t))) dmg.push([`${CARD[wid].name} (not Engaged)`, w.dmgVsUnengaged]);
    if (w?.hands === 2 && A.face === 6 && hasFlag(h, 'heavyHitter')) dmg.push(['Heavy Hitter (d6 6)', 1]);
    triggersOf(h, 'hitDmg').forEach(tr => { if (condOK(tr, A)) dmg.push([CARD[tr.id].name, tr.dmg]); });
    if (C.v114 && A.kind === 'melee' && hasFlag(h, 'precision') && flanking(h, t)) dmg.push(['Precision Attack (Flanking)', 1]);
    if (rangedWeaponAttack(A) && hasFlag(h, 'huntersInstinct') && t && !units().some(x => x !== t && x.life > 0 && adjacent(x, t))) dmg.push(["Hunter's Instinct (alone)", 1]);
    if (hasFlag(h, 'opportunist') && t && liveHeroes().some(x => x !== h && !x.comp && x.life > 0 && adjacent(x, t))) dmg.push(['Opportunist', 1]);
    if (A.crit) triggersOf(h, 'crit', { kind: A.kind }).forEach(tr => { if (tr.dmg) dmg.push([`${CARD[tr.id].name} (Critical)`, tr.dmg]); });
    h.fx.forEach(f => { if (f.dmg) dmg.push([f.label, f.dmg]); });
    if (isRaging(h) && A.kind === 'melee' && !dmg.some(p => p[0] === 'Raging')) dmg.push(['Raging', 1]);
    if (A.mods.dmgOnHit) dmg.push([A.played.join(', '), A.mods.dmgOnHit]);
    A.extraDmg.forEach(e => dmg.push(e));
  }
  if(!m.noDamage && !m.fixedDmg && !m.killOnHit){
    if(h.quarry===t?.id && A.kind==='melee' && has(h,'D2-RNG-ABL-03'))dmg.push(['Close Quarters',1]);
    if(wid==='WAR-EQP-02' && h.steps>=2)dmg.push(['Battle Axe',1]);
    if(wid && !A.spell && A.kind==='ranged' && t && dist(t,h)===3 && has(h,'WAR-EQP-15'))dmg.push(['Flickerguard Bracers',1]);
    if(h.style==='Assassin' && A.kind==='melee' && !h.backstabUsed && t && nearbyAllies(t).some(x=>x!==h))dmg.push(['Backstab',1]);
    if(h.style==='Barbarian' && h.life*2<=h.maxLife && A.kind==='melee' && !isRaging(h))dmg.push(['Rage',1]);
    if(A.spell && t && t.life<t.maxLife && has(h,'WIZ-EQP-02') && !h.emberUsed)dmg.push(['Ember Wand',1]);
    if(m.card==='L1X-044' && woundedNear(t))dmg.push(['Hammer of Daybreak',1]);
    if(wid==='D2-PAL-EQP-02' && woundedNear(t))dmg.push(['Sunblade',1]);
    if(A.spell && has(h,'WIZ-ABL-02') && !h.usedFight.has('blaster'))dmg.push(['Spell Blaster',1]);
    if(A.kind==='melee' && h.fx.some(f=>f.smiteNext))dmg.push(['Divine Smite',2]);
    if(wid && !A.spell && h.quarry===t?.id && h.fx.some(f=>f.hunt))dmg.push(["Hunter's Mark",2]);
  }
  A.dmgParts = dmg; A.dmg = Math.max(A.hit && !(A.tok.mode || {}).noDamage ? (C.minHitDamage ?? 1) : 0, dmg.reduce((s, p) => s + p[1], 0) + A.adjust);   // v1.9: a hit deals at least 1
  const fire = isFireCard(m.card ? CARD[m.card] : m.school ? { name: m.label, school: m.school } : null);
  const mit = mitigateHit(t, A.dmg, { crit: !!A.crit, fire, byHero: true }, false);
  A.mitigations = mit.parts; A.dmgDealt = A.hit ? mit.n : 0;
}
function condOK(tr, A) {
  if (tr.cond === 'offGuardOrHidden') return A.offGuard || A.hiddenAtRoll;
  if (tr.cond === 'spell') return A.spell;
  if (tr.cond === 'emberWand') return /fire/i.test(A.tok.mode?.school || '');
  return false;
}
// once-per-round bonus Damage from Marks, Oath of Vengeance, Crusader's Mantle (used up in finishAttack)
function bonusHits(h, A, t) {
  const out = [];
  if (h.markId === t.id && !h.usedRound.has('mark')) out.push({ key: 'mark', label: "Hunter's Mark", dmg: 1 });
  if (A.kind === 'melee' && hasFlag(h, 'vengeance') && (t.hurtTick || 0) > (h.sinceTick || 0) && !h.usedRound.has('vengeance')) out.push({ key: 'vengeance', label: 'Oath of Vengeance', dmg: 1 });
  if (A.kind === 'melee' && !h.usedRound.has('mantle') && G.heroes.some(p => p.life > 0 && p.fx.some(f => f.mantle) && dist(p, h) <= 2)) out.push({ key: 'mantle', label: "Crusader's Mantle", dmg: 1 });
  return out;
}
// Only the regular player action owns automatic resolution. AI turns and
// An Opening have separate resolution paths and must never deal damage twice.
async function rollHeroAttack() {
  const game=G, h=current(), A=G.atk;
  if (!A || A.d6!=null || G.busy || G.over) return;
  await rollHeroDice();
  if (G!==game || G.atk!==A || A.d6==null || G.dmMode!=='auto' || h.control==='npc') return;
  G.busy=true;
  renderTable();
  try {
    while (G===game && !G.over && G.atk===A) {
      const choices=[];
      for (const id of new Set(h.hand)) {
        if (!['afterRoll','onHit','onCrit'].includes(FX[id]?.when)) continue;
        if (playOptions(h,id).some(o=>!o.disabled)) choices.push({id,run:playCard});
      }
      if (!A.locked) for (const id of activations(h,'afterRoll')) choices.push({id,run:useActivation});
      for (const id of smiteOptions(h,A)) choices.push({id,run:castSmite});
      if (!choices.length) break;
      const result=A.hit ? `${A.crit?'Critical hit':'Hit'} · ${A.dmgDealt ?? A.dmg} damage` : 'Miss';
      const pick=await askAs(h,()=>ask(`${esc(h.name)} · ${result}`,
        `<p>Target: ${esc(byId(A.target).name)}. Use an effect or pass to resolve the attack.</p>`+
        choices.map(({id})=>`<p><b>${esc(CARD[id].name)}</b> — ${esc(CARD[id].text)}</p>`).join(''),
        [...choices.map(({id},i)=>({label:esc(CARD[id].name),value:i})),{label:'Pass',value:-1,cls:'primary'}]));
      if (G!==game || G.over || G.atk!==A) return;
      if (!choices[pick]) break;
      await choices[pick].run(h,choices[pick].id);
    }
    if (G===game && !G.over && G.atk===A) await finishAttack(A.hit);
  } finally {
    if (G===game && G.busy) { G.busy=false; renderTable(); }
  }
}
async function rollHeroDice() {
  const h = current(), A = G.atk; const t = byId(A.target); if (!t) return;
  const why = targetCheck(h, A, t); if (why && enforce()) { toast(why); return; }
  A.hiddenAtRoll = isHidden(h);
  rollAttackDice(A, t); evalAttack(); heroRollEntry(h,A);
  if (A.spell && h.focusSpell) { A.savedFocus=h.focusSpell;h.focusSpell = 0; }
  const tw = A.weapon && weaponOf(A.weapon)?.rerollMiss;
  if(!A.hit&&tw&&!h.usedRound.has('twin')){
    h.usedRound.add('twin');
    rollAttackDice(A,t);evalAttack();heroRollEntry(h,A,'Weapon reroll');
  }
  if(!A.hit && liveHeroes().some(x=>x!==h && x.hand.includes('D2-BRD-PWR-05'))){
    const busy=G.busy;G.busy=true;
    try{
      if(await offerAllyReaction(h,'studioMiss','Perfect Timing','Reroll the missed attack?',{notSelf:true})){
        rollAttackDice(A,t);evalAttack();heroRollEntry(h,A,'Perfect Timing reroll');
      }
    }finally{G.busy=busy;}
  }
  animateAttack(originOf(h, A), t, A.spell ? 'spell' : A.kind);
  renderTable();
}
// v1.14 §19: extra attacks are separate rolls (Twin Daggers 2nd attack); Javelin Impose
async function afterAttack114(h, A, t, wid) {
  const w = wid ? weaponOf(wid) : null;
  if (w?.twice && A.tok.kind === 'normal' && !h.twiceUsed) { h.twiceUsed = true;
    h.attacks.unshift({ uid: uid(), kind: 'extra', label: `${CARD[wid].name}: 2nd attack (-1 Attack)`, weaponOnly: wid, mode: { atk: -1, label: `${CARD[wid].name} 2nd attack` } });
    log(`${CARD[wid].name}: ${h.name} may attack a second time (-1 Attack).`, 'play'); }
  if (w?.impose && A.hit && t.life > 0) {
    if (isGiant(t)) { log(`Impose: ${t.name} is Giant — immune.`, 'muted'); return; }
    const r=roll(6),ok=r>=C.v114.imposeOn;
    rollEntry(h.name+' · '+CARD[wid].name+' · Impose','d6 '+r+' vs '+C.v114.imposeOn+'+',ok?'SUCCESS':'NO EFFECT',ok?'hit':'miss');
    if(!ok)return;
    const pick = h.control === 'npc' ? 'prone' : await asHero(h, () => ask(`Impose (d6 ${r})`, `<p>${esc(t.name)} is knocked about. Choose one:</p>`, [{ label: 'Prone', value: 'prone', cls: 'primary' }, { label: `Push ${C.v114.imposePush}`, value: 'push', cls: 'primary' }]));
    if (pick === 'push') { log(`Impose: ${h.name} pushes ${t.name}.`, 'play'); pushUnit(h, t, C.v114.imposePush, 1); }
    else { log(`Impose: ${h.name} knocks ${t.name} Prone.`, 'play'); applyProne(t, h); }
  }
}
async function finishAttack(applyIt) {
  if (!G?.atk || G.over || G.atk.d6==null) return;
  { const hh = current(); if (hh && UI.armed) delete UI.armed[hh.id]; }   // v1.11: each attack needs Attack pressed again (the weapon stays selected)
  const h = current(), A = G.atk, t = byId(A.target), m = A.tok.mode || {};
  G.busy = true;
  const life0 = t ? t.life : 0, wName = A.weapon && !isCompWpn(A.weapon) ? CARD[A.weapon.split('|')[0]]?.name : A.spell ? m.label : isCompWpn(A.weapon) ? 'bite' : A.kind === 'ranged' ? 'shot' : 'blade';
  if (!(A.hit && applyIt) && t) missPuff(t);
  HOLD.n++;
  // Spend the prior mark before this hit can create a new one.
  if (t) retainEffects(t,f=>!f.guiding);
  if (A.hit && applyIt) {
    if (A.deadeye) h.usedRound.add('deadeye');
    if (t && !isCompWpn(A.weapon) && hasFlag(h, 'trackingArrows') && !(h.trackedIds || (h.trackedIds = [])).includes(t.id)) { h.trackedIds.push(t.id); log(`Tracking Arrows: ${h.name}'s attacks against ${t.name} get +1 Attack for the rest of the battle.`, 'play'); }
    triggersOf(h, 'hitDmg').forEach(tr => { if (condOK(tr, A)) markUsed(h, tr.key, tr.per); });
    if (!m.killOnHit && !m.fixedDmg && !m.noDamage && !isCompWpn(A.weapon)) bonusHits(h, A, t).forEach(b => h.usedRound.add(b.key));
    const dealt = damage(t, m.noDamage ? A.dmg : Math.max(C.minHitDamage ?? 1, A.dmg || 0), { crit: !!A.crit, fire: isFireCard(m.card ? CARD[m.card] : m.school ? { name: m.label, school: m.school } : null), byHero: true, parts: A.dmgParts, adjust: A.adjust });
    await studioHit(h,A,t,dealt);
    const x = { h, t, A, card: m.card ? CARD[m.card] : { name: m.label || 'Attack' } };
    for (const op of m.onHit || []) await KW.run(E, x, op);
    for (const [card, op] of A.onHitOps) await KW.run(E, { ...x, card }, op);
    if (t.life > 0) await fireTriggers(h, 'hit', { kind: A.kind, t, A });
    const wh = A.weapon && weaponOf(A.weapon);
    if (wh?.healOnD6 && A.face >= wh.healOnD6) { const ht = mostHurt([h, ...liveHeroes().filter(u => adjacent(u, h))]); if (ht) heal(ht, 1, `${CARD[A.weapon].name} (${h.name}'s weapon, d6 ${A.face})`); }
    if (t.life === 0 && h.markId === t.id) { h.markId = null; if (hasMod(h, 'slayerMark')) { const nx = liveMonsters().filter(mm => dist(mm, h) <= 5); if (nx.length) { const n2 = await asHero(h, () => E.pickUnit(`${h.name}: Slayer's Mark — move the Mark`, nx)); if (n2) markEnemy(h, n2); } } }
    retainEffects(h,f => f.until !== 'nextHit');
  }
  // thrown weapons land in the target's space
  const wid = A.weapon ? A.weapon.split('|')[0] : '';
  if (wid && (A.weapon.endsWith('|throw') || m.thrown || weaponOf(wid).carry) && !weaponOf(wid).noPickup) {
    h.thrown[wid] = [...thrownAt(h, wid), { c: t.c, r: t.r }];
    const n = carryOf(wid);
    log(n > 1 ? `A ${CARD[wid].name.replace(/s$/, '')} lands in ${t.name}'s space (${inHand(h, wid)} of ${n} left) — move into or next to that space to pick it up.`
      : `The ${CARD[wid].name} lands in ${t.name}'s space — move next to it to pick it up.`, 'muted');
  }
  h.firstAttackDone=true;
  for(const [label] of A.parts||[]){
    if(label==='Blindside')h.blindUsed=true;
    if(label==='Sure Strike')h.unarmedUsed=true;
    if(label==='Mount')h.mountUsed=true;
  }
  retainEffects(h,f=>{
    if(!f.inspired)return true;
    const bard=byId(f.owner);
    if(A.hit||f.encore||!bard||!has(bard,'D2-BRD-ABL-02'))return false;
    f.encore=true;f.until='endRound';return true;
  });
  retainEffects(h,f=>!(f.song || (f.hawkEye && wid && A.kind==='ranged' && !A.spell) ||
    (f.trail===t.id && wid && !A.spell) || (f.rune && wid==='L1X-005') || (f.weave && A.spell) ||
    (A.hit && applyIt && ((f.smiteNext && A.kind==='melee') || (f.hunt && wid && !A.spell && h.quarry===t.id)))));

  if(wid==='D2-ARC-EQP-02')h.crossbowUsed=true;
  if(!A.hit && wid && A.kind==='ranged' && !A.spell && studioRound(h,'D2-ARC-ABL-03'))
    await studioMove(h,1,'Quick Draw');
  if (C.v114 && t) await afterAttack114(h, A, t, wid);
  retainEffects(h,f => f.until !== 'nextAttack' && f.until !== 'nextAttackOrOwnerEndNextTurn');
  if (m.distinct || A.tok.group) (G.groups[A.tok.group] = G.groups[A.tok.group] || []).push(t.id);
  G.lastTarget = t.id;
  h.attacks = h.attacks.filter(x => x.uid !== A.tok.uid);
  if (A.tok.kind === 'normal' && ACT_ON()) { (h.acts = h.acts || []).push('W'); syncNormals(h); }   // v1.9: one weapon attack used
  if (A.tok.kind !== 'wolf') {
    h.attackedThisTurn = true;
    if (rangedWeaponAttack(A)) { h.rangedThisTurn = true; h.lastRangedTarget = t.id; }
    if (A.kind === 'melee') h.meleeThisTurn = true;
  }
  unconceal(h, 'attacked');
  for (const op of m.after || []) await KW.run(E, { h, t, A, card: { name: m.label } }, op);
  if (h.style === 'Ranger' && !has(h,'ARC-ABL-07') && !h.usedRound.has('skirmish') && h.life > 0 && (C.classFeatures?.skirmish !== false || modSum(h, 'skirmish') > 0)) { h.usedRound.add('skirmish'); const n = Math.max(C.classFeatures?.skirmish === false ? 0 : 1, modSum(h, 'skirmish')); h.freeMove = (h.freeMove || 0) + n; log(`Skirmish: ${h.name} may move ${n} space${n > 1 ? 's' : ''} now (Disengage).`, 'muted'); }
  if (A.crit && applyIt && A.hit) await fireTriggers(h, 'crit', { kind: A.kind, t, A });
  await fireTriggers(h, 'afterAttack', { t, A });
  if (t) narrate('attack', { a: originOf(h, A), t, hit: !!(A.hit && applyIt), dmg: Math.max(0, life0 - t.life), crit: !!A.crit, w: wName, ranged: A.kind === 'ranged' });
  releaseHold();
  G.atk = null; G.busy = false;
  if (checkEnd()) return;
  renderTable();
}

// ---- power-ups ----
const canPlay = h => h.playsUsed < h.picks.play;
// v1.11.1 (user rule, note 6): every POWER-UP has exactly one timing read from its text: before attack, after attack or anytime.
// CONFIG.puTiming overrides the text reading for a card. The timing decides when it can be played and when it is greyed; the popup shows it.
const PUT_LBL = { before: 'Before attack', after: 'After attack', anytime: 'Anytime' };
function puTiming(id) {
  const c = CARD[id]; if (!c || c.type !== 'Power-up') return null;
  if (C.puTiming?.[id]) return C.puTiming[id];
  const t = (c.text || '').toLowerCase();
  if (/after you roll|after your attack|after you attack|when you hit|when you score a critical|when your [a-z ]*?(attack|shot|strike) hits/.test(t)) return 'after';
  if (/before you roll|when you attack|replaces (your normal|one of your) attacks?|\bmake (one|a) (extra |melee |ranged )?(weapon )?attack|then make a melee attack/.test(t)) return 'before';
  return 'anytime';
}
const isReactPU = id => { const w = FX[id]?.when || ''; return w.startsWith('react') || w === 'initiative'; };
function rangedWeaponAttack(A) {
  return !!(A?.weapon && !A.spell && !isCompWpn(A.weapon) && A.kind === 'ranged');
}
function reqCheck(h, id, A) {
  if (id === 'ARC-PWR-02' && !rangedWeaponAttack(A)) return 'Needs a ranged weapon attack.';
  for (const r of FX[id]?.req || []) { const ok = KW.REQS[r] ? KW.REQS[r](E, h, A) : true; if (ok !== true) return ok; }
  return null;
}
// Studio effects. Select before spending a card, so cancelling costs nothing.
const nearbyAllies = (h,n=1) => liveHeroes().filter(x=>x!==h && dist(x,h)<=n);
const nearbyFoes = (h,n=1) => liveMonsters().filter(x=>canSee(h,x) && dist(x,h)<=n);
const hasAlly = h => nearbyAllies(h).length>0;
const woundedNear = h => nearbyAllies(h).some(x=>x.life<x.maxLife);
function inspire(bard,t){
  t.fx=t.fx.filter(f=>!f.inspired);
  addFx(t,{inspired:true},'ownerNextTurn',bard,'Inspiration');
}
function studioBuff(h,t,id,data,until='ownerNextTurn') {
  addFx(t,{...data,studio:id},until,h,CARD[id].name);
}
// Keep the Stag out of initiative. A local Undo restores the snapshot from
// immediately before End Turn or Sic ’Em, including any movement already made.
async function stagAction(h,n) {
  const game=G, pet=compOf(h,'stag');
  if (!pet) return;
  const busy=game.busy;
  game.busy=true;
  try {
    let target;
    if (h.control==='npc') {
      const dest=reactCells(pet,n,false).sort((a,b)=>nearMon(a)-nearMon(b))[0];
      if(dest && nearMon(dest)<nearMon(pet)){const from={c:pet.c,r:pet.r};pet.c=dest.c;pet.r=dest.r;afterMove(pet,from);}
      target=await E.pickUnit('Stag • melee attack',nearbyFoes(pet),h);
    } else {
      const pick=(stag,cells,label)=>pickHex('react',{stag,cells,label,n,id:pet.id,noAuto:true});
      const cells=pet.fx.some(f=>f.speedZero || f.held || f.grabbedBy) ? [] : reactCells(pet,n,false);
      const to=await pick('move',cells,'Move the Stag');
      if (G!==game || !to || !pet.life) return;
      if (!to.stay) {
        const cell=cells.find(x=>x.c===to.c && x.r===to.r);
        if (!cell) return;
        const from={c:pet.c,r:pet.r};
        pet.c=cell.c; pet.r=cell.r;
        afterMove(pet,from);
        log(pet.name+' moves '+cell.cost+' spaces.','play');
      }
      if (!pet.life || game.over) return;
      const foes=nearbyFoes(pet);
      if (!foes.length) {
        toast('No enemy adjacent to the Stag.');
        return;
      }
      const choice=await pick('attack',foes.map(t=>({c:t.c,r:t.r,target:t.id})),'Stag melee attack');
      if (G!==game || !choice) return;
      target=nearbyFoes(pet).find(t=>t.id===choice.target);
    }
    if (!target) return;
    await previewPlay(h,STAG_CARD,'Stag attack',target);
    const roll={kind:'melee'};
    rollAttackDice(roll,target);
    const hit=roll.d6+pet.stats.atk>=effTough(target);
    animateAttack(pet,target,'melee');
    attackRollEntry(pet,target,'Melee',roll,[['Attack',pet.stats.atk]],effTough(target),hit,false);
    if(hit) dmgNoRoll(target,1,'Stag');else missPuff(target);
  } finally {
    game.busy=busy;
  }
}
function stagNear(h,t=h){
  const stag=compOf(h,'stag');
  return !!stag && adjacent(stag,t);
}
async function studioMove(h,n,label,toward) {
  const cells=reactCells(h,n,false).filter(p=>!toward || (toward.away?dist(p,toward)>dist(h,toward):dist(p,toward)<dist(h,toward)));
  if(!cells.length || h.fx.some(f=>f.speedZero || f.held || f.grabbedBy)) return;
  const to=humanPicks(h) ? await withView(seatView(h),()=>pickHex('react',{id:h.id,cells,label,n,cancelable:true,noAuto:true}))
    : toward ? cells.sort((a,b)=>dist(a,toward)-dist(b,toward))[0] : cells.at(-1);
  if(!to || !cells.some(p=>p.c===to.c && p.r===to.r)) return;
  const from={c:h.c,r:h.r};
  h.c=to.c; h.r=to.r; afterMove(h,from);
  log(label+' • '+h.name+' moves '+hexDist(from,to)+' spaces.','play');
}
async function studioHeal(h,t,n,id,spell=true) {
  const before=t.life;
  if(spell && has(h,'DRU-EQP-02') && h.sprigCast!==h.casts && t.life<t.maxLife){
    if(await asHero(h,()=>ask('Mistletoe Sprig','Heal '+esc(t.name)+' 1 more Life?',[{label:'Heal',value:true},{label:'Pass',value:false}]))){h.sprigCast=h.casts;n++;}
  }
  if(spell) healBy(h,t,n,CARD[id].name); else heal(t,n,CARD[id].name);
  if(t.life<=before) return;
  if(spell && has(t,'D2-DRU-ABL-03') && compOf(t,'stag'))heal(compOf(t,'stag'),1,'Shared Life');
  if(h.style==='Cleric' && h!==t && h.mercyTick!==G.tick && h.life<h.maxLife){
    h.mercyTick=G.tick;heal(h,1,'Mercy');
  }
  if(before===0 && studioRound(h,'L1X-014')) studioBuff(h,t,'L1X-014',{tough:1});
  if(before===0 && has(h,'D2-CLR-ABL-02') && !h.usedFight.has('rites')) {
    h.usedFight.add('rites'); heal(t,1,'Last Rites');
  }
  if(spell && has(h,'DRU-ABL-08') && h.touchTurn!==h.turnCount) {
    h.touchTurn=h.turnCount; studioBuff(h,t,'DRU-ABL-08',{tough:1});
  }
  if(spell && h!==t && studioRound(h,'L1X-006')) await studioMove(h,1,'Dawn Censer',t);
}
// Use the same legal targets and distance for the map, NPC decisions and resolution.
const healingSpells = new Set(['DRU-SPL-03','D2-CLR-SPL-01','D2-CLR-SPL-02','D2-CLR-SPL-04','L1X-042','L1X-034']);
function healingRange(h,id) {
  if (id === 'D2-CLR-SPL-02') return 2 + Number(h.widen === 'radius');
  const base = id === 'DRU-SPL-03' ? 1 : FX[id].spell.range;
  return spellRng(h,base) + (has(h,'D2-CLR-EQP-03') ? 2 : 0);
}
function bindingEffects(t) {
  return t.fx.filter(f=>f.held || f.grabbedBy || f.speedZero || f.prone || f.dazed || f.entangleStuck);
}
function healingTargets(h,id) {
  const r = healingRange(h,id);
  if (id === 'L1X-034') return nearbyAllies(h,r); // Song also buffs healthy allies.
  return helpHeroes().filter(t => dist(h,t) <= r &&
    (id !== 'D2-CLR-SPL-04' || isDownHero(t)) &&
    (id !== 'L1X-042' || t !== h) &&
    (id === 'D2-CLR-SPL-02' || t.life < t.maxLife));
}
async function studioPlan(h,id) {
  const sp=FX[id].spell, label=CARD[id].name;
  const r=spellRng(h,sp.range);
  const radius=n=>n+Number(h.widen==='radius');
  const allies=nearbyAllies(h,r), foes=nearbyFoes(h,r);
  const save=t=>resolveSpellSave(h,t,{name:label}).ok;
  const buff=(t,data,until)=>studioBuff(h,t,id,data,until);
  const one=async(list,apply)=>{
    const t=h.control==='npc'?list.slice().sort((a,b)=>a.life-b.life)[0]:await E.pickUnit(label,list,h);
    return t && (()=>apply(t));
  };
  const patients=()=>healingTargets(h,id);
  switch(id) {
    case 'D2-UNI-SPL-02': case 'D2-RNG-SPL-04': return ()=>{
      for(const m of liveMonsters().filter(m=>dist(h,m)<=r)) buff(m,{revealed:true});
      if(id==='D2-RNG-SPL-04') buff(h,{hawkEye:true},'endTurn');
    };
    case 'D2-UNI-SPL-04':return one([h,...allies],t=>buff(t,{tough:1}));
    case 'D2-PAL-SPL-03':return one(nearbyAllies(h),t=>buff(t,{tough:2}));
    case 'DRU-SPL-03':return one(patients(),t=>studioHeal(h,t,2,id));
    case 'D2-CLR-SPL-01':return one(patients(),t=>studioHeal(h,t,1,id));
    case 'D2-CLR-SPL-04':return one(patients(),t=>studioHeal(h,t,2,id));
    case 'D2-CLR-SPL-02':return async()=>{for(const t of patients()) await studioHeal(h,t,1,id);};
    case 'WIZ-SPL-09':return one(foes,t=>{if(!save(t)){
      t.skipNextAttack=true;t.dazeSource=h.id;
      conditionMessage(t.name+' is dazed and will skip the next attack.');
    }});
    case 'BRD-SPL-01':return one(foes,t=>{dmgNoRoll(t,1,label);if(t.life && !save(t)) buff(t,{atk:-1},'nextAttack');});
    case 'D2-BRD-SPL-03':case 'L1X-036':return one(foes,async t=>{
      if(!save(t))await optionalDisplacement(h,t,id,id==='L1X-036'?3:2,-1,id==='L1X-036');
    });
    case 'D2-BRD-SPL-04':case 'D2-PAL-SPL-04':return ()=>{
      for(const t of nearbyFoes(h,radius(1))) if(!save(t)){
        if(id==='D2-PAL-SPL-04') dmgNoRoll(t,1,label); else buff(t,{silenced:true});
      }
    };
    case 'RNG-SPL-01':case 'PAL-SPL-01':return ()=>buff(h,id==='RNG-SPL-01'?{hunt:true}:{smiteNext:true},'endTurn');
    case 'L1X-030':return one(allies,async t=>{
      if(humanPicks(t) || !adjacent(t,h))await studioMove(t,2,label,humanPicks(t)?null:h);
      if(adjacent(t,h))await studioHeal(h,t,1,id);});
    case 'L1X-031':{
      const ts=await E.pickUnits(label,allies,2,h);
      return ts.length && (async()=>{for(const t of ts)await studioMove(t,2,label);});
    }
    case 'L1X-032':return one(foes,t=>{if(!save(t)) buff(t,{silenced:true,tough:-1});});
    case 'L1X-034':return one(patients(),async t=>{await studioHeal(h,t,1,id);buff(t,{song:true},'bearerEndNextTurn');});
    case 'L1X-037':return ()=>buff(h,{banner:true});
    case 'L1X-040':return one(foes,async t=>{await studioMove(h,3,label,t);buff(h,{trail:t.id},'ownerEndNextTurn');});
    case 'L1X-042':return one(patients(),t=>studioHeal(h,t,t.life?2:1,id));
    case 'L1X-043': {
      const patients=allies.filter(t=>bindingEffects(t).length || t.stunned);
      const t=await E.pickUnit(label,patients,h);
      if(!t)return;
      const effects=bindingEffects(t);
      const choices=effects.map((f,i)=>({label:esc(f.label || (f.prone?'Prone':'Immobilized')),value:i}));
      if(t.stunned && !effects.some(f=>f.held))choices.push({label:'Stunned',value:-1});
      const index=choices.length===1?choices[0].value:await askAs(h,()=>ask(label,'End which effect?',choices));
      if(index==null)return;
      return async()=>{
        const chosen=effects[index];
        if(t.stunned&&(index===-1 || chosen?.held)){t.stunned=false;conditionMessage(t.name+' is no longer stunned.');}
        if(chosen)retainEffects(t,f=>f!==chosen);
        await studioMove(t,1,label);
      };
    }
    case 'L1X-045':return one([h,...allies],t=>buff(t,{vigil:true}));
    case 'L1X-029':case 'L1X-038':case 'D2-WIZ-SPL-03':case 'DRU-SPL-02':case 'D2-RNG-SPL-03':{
      const trap=id.startsWith('L1X-');
      const cells=allHexes().filter(p=>inMap(p.c,p.r) && hexDist(p,h)<=r && (!trap || !occupied(p.c,p.r)));
      if(!cells.length)return;
      const center=humanPicks(h)?await withView(seatView(h),()=>pickHex('react',{id:h.id,cells,label,n:r,cancelable:true,noAuto:true}))
        :cells.sort((a,b)=>nearMon(a)-nearMon(b))[0];
      if(!center || !cells.some(p=>p.c===center.c && p.r===center.r))return;
      return ()=>{
        if(trap){
          buff(h,{zone:{c:center.c,r:center.r},entered:[]});
          log(label+' at '+center.c+', '+center.r+'.','play');
        }else if(id==='D2-WIZ-SPL-03'){
          for(const t of units().filter(t=>t.life>0 && dist(t,center)<=radius(2))) dmgNoRoll(t,2,label,{fire:true});
        }else for(const t of liveMonsters().filter(t=>dist(t,center)<=radius(1))){
          if(save(t))continue;
          if(id==='DRU-SPL-02')buff(t,{speedZero:true},'bearerEndNextTurn');
          else dmgNoRoll(t,1,label);
        }
      };
    }
  }
}
function studioZone(m,from) {
  if(m.side!=='npc')return false;
  for(const h of G.heroes) for(const f of h.fx.filter(x=>x.zone)){
    const d=hexDist(m,f.zone);
    if(f.studio==='L1X-038' && d===0){
      retainEffects(h,x=>x!==f);dmgNoRoll(m,1,'Bramble Snare');
      m.moveLeft=m.freeMove=0; m.snaredTick=G.tick; return true;
    }
    if(f.studio==='L1X-029' && d===1 && !f.entered.includes(m.id)){
      f.entered.push(m.id);dmgNoRoll(m,1,'Briar Ring');
    }
  }
  return m.life<=0;
}
function studioRound(h,id) {
  if(!has(h,id)||h.usedRound.has(id))return false;
  h.usedRound.add(id);return true;
}
const studioPowers=new Set(['DRU-PWR-05','WAR-PWR-16','WAR-PWR-07','DRU-PWR-14','FTR-PWR-05','D2-DRU-PWR-04','D2-DRU-PWR-05','D2-WIZ-PWR-05','D2-UNI-PWR-11','D2-UNI-PWR-12','D2-BAR-PWR-04','D2-ARC-PWR-05','D2-BRD-PWR-03','D2-BRD-PWR-04','D2-PAL-PWR-04','D2-CLR-PWR-01','D2-CLR-PWR-02','D2-CLR-PWR-03','D2-RNG-PWR-01','D2-RNG-PWR-02','D2-RNG-PWR-03','D2-RNG-PWR-04','D2-RNG-PWR-05','FTR-PWR-04','ARC-PWR-06','FTR-PWR-09','FTR-PWR-10','ARC-PWR-01',
'L1X-015','L1X-016','L1X-017','L1X-018','L1X-020','L1X-021','L1X-023','L1X-024','L1X-025','L1X-026',
  'D2-UNI-PWR-07','D2-UNI-PWR-09','D2-UNI-PWR-10','D2-BAR-PWR-05','D2-ARC-PWR-03','D2-ARC-PWR-04','D2-ASN-PWR-04','D2-PAL-PWR-01','D2-PAL-PWR-02']);
// Resolve one card move separately from normal movement and free movement.
function followUpInRange(h,target,from,ranged) {
  const tok={kind:'extra',requiresWeapon:true,mode:ranged?{kind:'ranged'}:{}};
  return weaponChoices(h,tok).some(({v})=>dist(from,target)<=attackRange(h,{
    tok,weapon:v,kind:attackKind(tok,v),mods:{}
  }));
}
function powerCells(h,id,target) {
  const charge = id === 'WAR-PWR-16';
  const blocked = h.fx.some(f => f.speedZero || f.held || f.grabbedBy);
  if (id==='D2-RNG-PWR-04') {
    if (blocked) return [];
    return reactCells(h,2,false).filter(p=>hexDist(h,p)===2 && dist(p,target)>dist(h,target)
      && followUpInRange(h,target,p,true));
  }
  if (id==='D2-PAL-PWR-04') {
    return cellsOf(reachable(h,blocked?0:2)).filter(p=>nearbyFoes(h,3).some(t=>adjacent(t,p)));
  }
  const cells = cellsOf(reachable(h,blocked ? 0 : charge ? 3 : 4,!charge));
  if (!charge) return cells.filter(p => p.cost > 0);
  const melee = weaponChoices(h,{kind:'extra',mode:{kind:'melee'}});
  const reach = Math.max(0,...melee.map(o => weaponOf(o.v)?.reach || 1));
  return cells.filter(p => dist(p,target) <= reach && (!p.cost || dist(p,target) < dist(h,target)));
}
async function pickPowerCell(h,id,target) {
  const cells = powerCells(h,id,target);
  if (cells.length <= 1) return cells[0];
  if (!humanPicks(h) && id==='D2-RNG-PWR-04') return cells.sort((a,b)=>dist(b,target)-dist(a,target))[0];
  if (!humanPicks(h)) return cells.sort((a,b) =>
    (target ? dist(a,target)-dist(b,target) : nearMon(a)-nearMon(b)) || a.cost-b.cost)[0];
  const to = await withView(seatView(h),()=>pickHex('react',{
    id:h.id,cells,label:CARD[id].name,n:id==='WAR-PWR-16'?3:id==='DRU-PWR-14'?4:2,cancelable:true,noAuto:true
  }));
  return to && cells.find(p => p.c === to.c && p.r === to.r);
}
function powerTargets(h,id,A){
  switch(id){
    case 'WAR-PWR-16':return nearbyFoes(h,5).filter(t => powerCells(h,id,t).length);
    case 'WAR-PWR-07':return grabbable(h).filter(t => canSee(h,t));
    case 'FTR-PWR-05':return nearbyFoes(h,3);
    case 'D2-UNI-PWR-12':return nearbyAllies(h);
    case 'D2-CLR-PWR-01':return helpHeroes().filter(t=>t!==h && t.life<t.maxLife && dist(h,t)<=4);
    case 'D2-CLR-PWR-02':return [h,...nearbyAllies(h,4)].filter(t=>t.entangled||t.fx.some(f=>f.prone||f.speedZero||f.speed<0||f.held||f.grabbedBy));
    case 'D2-CLR-PWR-03':return helpHeroes().filter(t=>t!==h && dist(t,h)<=4 && t.life<t.maxLife && h.life>1);
    case 'D2-ARC-PWR-05':case 'FTR-PWR-04':return nearbyFoes(h);
    case 'D2-RNG-PWR-05':return nearbyFoes(h,Infinity).filter(t=>followUpInRange(h,t,h,false));
    case 'D2-RNG-PWR-04':return nearbyFoes(h,Infinity).filter(t=>t.id===h.quarry && powerCells(h,id,t).length);
    case 'D2-RNG-PWR-01':case 'D2-RNG-PWR-02':case 'D2-RNG-PWR-03':
      return nearbyFoes(h,id==='D2-RNG-PWR-02'?4:Infinity).filter(t=>t.id===h.quarry);
    case 'L1X-023':return nearbyAllies(h,4).filter(t=>t.hand.length);
    case 'L1X-024':case 'D2-ARC-PWR-04':return liveMonsters().filter(t=>A?.target && t.id!==A.target && adjacent(t,byId(A.target)));
    case 'L1X-025':return nearbyFoes(h,5);
    case 'L1X-026':return helpHeroes().filter(t=>isDownHero(t)&&dist(h,t)<=4);
    case 'D2-UNI-PWR-09':return nearbyAllies(h,3);
    case 'D2-ASN-PWR-04':return nearbyFoes(h);
    case 'D2-PAL-PWR-01':return helpHeroes().filter(t=>t!==h&&adjacent(t,h)&&t.life<t.maxLife);
    case 'D2-PAL-PWR-02':return nearbyFoes(h,3);
  }
}
function swapPlaces(x,y){
  const a={c:x.c,r:x.r},b={c:y.c,r:y.r};
  Object.assign(x,b);Object.assign(y,a);afterMove(x,a);afterMove(y,b);
}
function blessingPatients(h) {
  return [...helpHeroes(), ...liveComps()].filter(t=>!t.dead && t.life<t.maxLife && dist(h,t)<=2);
}
async function studioPower(h,id,A,t){
  const label=CARD[id].name;
  switch(id){
    case 'DRU-PWR-05':
      for (const ally of blessingPatients(h)) heal(ally,1,label);
      break;
    case 'DRU-PWR-14':break; // Movement already resolved.
    case 'WAR-PWR-07':studioBuff(h,t,id,{speedZero:true,held:true,grabbedBy:h.id});break;
    case 'WAR-PWR-16':
      h.attacks.unshift({uid:uid(),kind:'extra',label,onlyTarget:t.id,mode:{kind:'melee',label}});
      break;
    case 'FTR-PWR-05':studioBuff(h,t,id,{taunter:h.id},'bearerEndNextTurn');break;
    case 'D2-DRU-PWR-04':await stagAction(h,2);break;
    case 'D2-DRU-PWR-05':{
      const pet=G.comps.find(x=>x.ownerId===h.id && x.comp==='stag');
      if(pet.life>0)heal(pet,2,label);
      else{
        const p=neighbors(h.c,h.r).find(p=>fits(pet,p.c,p.r));
        if(p){Object.assign(pet,{c:p.c,r:p.r,life:1,dead:false,fx:[]});if(G.lifeSeen)G.lifeSeen[pet.id]=1;}
      }
      break;
    }
    case 'D2-WIZ-PWR-05':
      h.widen=await ask(label,'Enhance your next spell.',[{label:'Range +2',value:'range'},{label:'Radius +1',value:'radius'}]);break;
    case 'D2-UNI-PWR-11':
      standFree(h);await studioMove(h,1,label);break;
    case 'D2-UNI-PWR-12':swapPlaces(h,t);break;
    case 'D2-BAR-PWR-04':
      E.attackMode(h,{add:true,count:1,kind:'melee',label,adjacentOnly:true},CARD[id]);h.meleeKill=false;break;
    case 'D2-ARC-PWR-05':await studioMove(h,2,label,{...t,away:true});break;
    case 'D2-BRD-PWR-03':{
      const pair=await E.pickUnits(label,nearbyAllies(h,4),2,h);
      if(pair.length===2)swapPlaces(...pair);break;
    }
    case 'D2-BRD-PWR-04':for(const x of nearbyAllies(h,3))inspire(h,x);break;
    case 'D2-PAL-PWR-04':{
      const x=await E.pickUnit(label,nearbyFoes(h),h);if(x)pushUnit(h,x,2,1);break;
    }
    case 'D2-CLR-PWR-01':await studioMove(h,3,label,t);if(adjacent(h,t))await studioHeal(h,t,1,id,false);break;
    case 'D2-CLR-PWR-02': {
      const before=effSpeed(t);
      retainEffects(t,f=>!(f.speedZero||f.speed<0||f.prone||f.held||f.grabbedBy));
      if(current()===t)t.moveLeft+=effSpeed(t)-before;
      break;
    }
    case 'D2-CLR-PWR-03':{
      const max=Math.min(2,h.life-1,t.maxLife-t.life);
      const n=max===2?await ask(label,'How much Life?',[{label:'1 Life',value:1},{label:'2 Life',value:2}]):1;
      h.life-=n;outcome(h,'damage',n);if(G.lifeSeen)G.lifeSeen[h.id]=h.life;
      await studioHeal(h,t,n,id,false);break;
    }
    case 'D2-RNG-PWR-01':await studioMove(h,4,label,t);break;
    case 'D2-RNG-PWR-02':studioBuff(h,t,id,{speedZero:true},'bearerEndNextTurn');break;
    case 'D2-RNG-PWR-03':for(const x of nearbyAllies(h,Infinity))studioBuff(h,x,id,{huntTarget:t.id});break;
    case 'D2-RNG-PWR-04':
      h.attacks.unshift({uid:uid(),kind:'extra',label,mode:{kind:'ranged',label},onlyTarget:t.id});break;
    case 'D2-RNG-PWR-05':
      h.quarry=t.id;h.quarryKill=false;conditionMessage(h.name+' chooses '+t.name+' as Quarry.');
      if(h.quarry)h.attacks.unshift({uid:uid(),kind:'extra',label,requiresWeapon:true,mode:{label},onlyTarget:h.quarry});break;
    case 'FTR-PWR-04':await optionalDisplacement(h,t,id,2,1);break;
    case 'ARC-PWR-06':h.freeMove=(h.freeMove||0)+3;break;
    case 'FTR-PWR-09':for(const x of [h,...nearbyAllies(h,3)])studioBuff(h,x,id,{atk:1},'endRound');break;
    case 'FTR-PWR-10':E.attackMode(h,{add:true,count:1,kind:'melee',label},CARD[id]);break;
    case 'ARC-PWR-01':E.attackMode(h,{add:true,count:1,kind:'ranged',label,differentFromLast:true},CARD[id]);break;
    case 'D2-UNI-PWR-10':case 'L1X-015':
      rollAttackDice(A,byId(A.target));evalAttack();
      heroRollEntry(h,A,label+' reroll');
      break;
    case 'D2-UNI-PWR-07':case 'L1X-016':heal(h,1,label);if(id==='L1X-016')draw(h,1);break;
    case 'L1X-017':await studioMove(h,3,label);break;
    case 'L1X-018':h.surge=true;break;
    case 'L1X-020':{
      const drawn=h.deck.splice(0,2);
      if(!drawn.length)break;
      const i=await ask(label,'Discard one of these cards.',drawn.map((k,i)=>({label:CARD[k].name,value:i})));
      h.discard.push(...drawn.splice(i||0,1));
      for(const k of drawn)(h.hand.length<h.picks.slots?h.hand:h.discard).push(k);
      break;
    }
    case 'D2-BAR-PWR-05':for(const m of nearbyFoes(h))pushUnit(h,m,1,1);break;
    case 'L1X-021':
      for(const m of nearbyFoes(h))await optionalDisplacement(h,m,id,2,1,true);
      break;
    case 'L1X-023':{
      const k=await askAs(t,()=>ask(label,'Discard one to draw two.',[...t.hand.map(k=>({label:CARD[k].name,value:k})),{label:'Pass',value:null}]));
      if(k&&discardPowerUp(t,k))draw(t,2);
      break;
    }
    case 'L1X-024':case 'D2-ARC-PWR-04':case 'D2-ARC-PWR-03':
      A.locked=true;A.played.push(label);
      (A.studioHits ||= []).push({id,target:t?.id});break;
    case 'L1X-025':studioBuff(h,t,id,{silenced:true},'endTurn');break;
    case 'L1X-026':await studioMove(h,3,label,t);if(adjacent(h,t))await studioHeal(h,t,1,id,false);break;
    case 'D2-UNI-PWR-09':await studioMove(t,2,label);break;
    case 'D2-ASN-PWR-04':studioBuff(h,t,id,{tough:-1});break;
    case 'D2-PAL-PWR-01':await studioHeal(h,t,2,id,false);break;
    case 'D2-PAL-PWR-02':studioBuff(h,t,id,{challenge:h.id});break;
  }
}
function studioAttack(h,A,parts,wid){
  const t=byId(A.target);
  const flank=t && nearbyAllies(t).some(x=>x!==h);
  if(t && has(h,'D2-DRU-ABL-01')&&stagNear(h,t))parts.push(['Pack Tactics',1]);
  if(t && h.style==='Ranger' && h.quarry===t.id)parts.push(['Quarry',1]);
  if(t && h.style==='Archer' && !h.steps && !h.rangedThisTurn && wid && !A.spell && A.kind==='ranged')parts.push(['Take Aim',1]);
  if(wid==='WAR-EQP-14' && t && dist(h,t)===2)parts.push(['Glaive',1]);
  if(flank && has(h,'D2-UNI-ABL-07'))parts.push(['Teamwork',1]);
  if(flank && wid && !A.spell && has(h,'L1X-013') && !h.blindUsed)parts.push(['Blindside',1]);
  if(!wid && !A.spell && A.kind==='melee' && has(h,'D2-UNI-ABL-05') && !h.unarmedUsed)parts.push(['Sure Strike',1]);
  if(!h.firstAttackDone && has(h,'D2-ASN-ABL-02'))parts.push(['Ambush',2]);
  if(wid==='D2-CLR-EQP-01' && woundedNear(h))parts.push(['Temple Mace',1]);
  if(wid==='D2-PAL-EQP-03' && h.steps>=2)parts.push(['Cavalry Lance',1]);
  if(has(h,'D2-PAL-ABL-03') && h.steps>=3 && !h.mountUsed && A.kind==='melee')parts.push(['Mount',1]);
  for(const f of h.fx){
    if(f.inspired)parts.push(['Inspiration',1]);
    if(f.huntTarget && f.huntTarget===t?.id)parts.push(['Call the Hunt',1]);
    if(f.song || (f.trail && f.trail===t?.id && wid && !A.spell) || (f.rune && wid==='L1X-005') || (f.weave && A.spell))parts.push([f.label,1]);
    if(f.hawkEye && wid && A.kind==='ranged' && !A.spell)parts.push([f.label,2]);
  }
}
async function studioHit(h,A,t,dealt){
  const id=A.tok.mode?.card,w=A.weapon?.split('|')[0];
  const others=()=>liveMonsters().filter(x=>x!==t && adjacent(t,x));
  if(dealt>0 && has(h,'D2-BAR-ABL-01')){
    for(const x of await E.pickUnits('Cleave',others(),2,h))dmgNoRoll(x,Math.max(1,Math.floor(dealt/2)),'Cleave');
  }
  if(A.dmgParts.some(([k])=>k==='Backstab'))h.backstabUsed=true;
  if(A.dmgParts.some(([k])=>k==='Ember Wand'))h.emberUsed=true;
  if(A.spell && dealt>0)h.usedFight.add('blaster');
  if(w && !A.spell && studioRound(h,'L1X-011'))studioBuff(h,h,'L1X-011',{weave:true},'ownerEndNextTurn');
  for(const hit of A.studioHits||[]){
    if(hit.id==='D2-ARC-PWR-03')studioBuff(h,t,hit.id,{speedZero:true},'bearerEndNextTurn');
    else if ((hit.id!=='L1X-024'||dealt>0) && others().includes(byId(hit.target))) dmgNoRoll(byId(hit.target),1,CARD[hit.id].name);
  }
  if(id==='L1X-027'){
    const target=await E.pickUnit('Storm Fork',others(),h);
    if(target)dmgNoRoll(target,1,'Storm Fork');
  }
  if(w==='D2-BRD-EQP-03'){
    const ally=await E.pickUnit('Fiddle Bow',nearbyAllies(h),h);
    if(ally)await studioMove(ally,1,'Fiddle Bow');
  }
  if(t.life===0){
    if(A.kind==='melee')h.meleeKill=true;
    if(t.id===h.quarry)h.quarryKill=true;
    if(has(h,'D2-BAR-ABL-03') && !h.bloodlustUsed){h.bloodlustUsed=true;await studioMove(h,2,'Bloodlust');}
  }
  if(w==='RNG-EQP-11') {
    unhide(t,'Tracking Arrows');
    studioBuff(h,t,w,{preventHide:true});
  }
  if(h.quarry===t.id && has(h,'ARC-ABL-07') && h.fleetTurn!==h.turnCount && current()===h && !isCompWpn(w)){
    h.fleetTurn=h.turnCount;
    await studioMove(h,2,'Fleet-Footed');
  }
  if(t.life<=0)return;
  if(id==='D2-CLR-SPL-03')studioBuff(h,t,id,{guiding:true},'fight');
  if(id==='L1X-028')studioBuff(h,t,id,{speed:-2},'bearerEndNextTurn');
  if(id==='L1X-033'||id==='L1X-039')pushUnit(h,t,id==='L1X-033'?2:1,1,true);
  else if(w==='D2-BAR-EQP-03')pushUnit(h,t,1,1);
  if(w==='D2-DRU-EQP-02')pushUnit(h,t,1,-1);
  if(w==='D2-WAR-EQP-03' && await askAs(h,()=>ask('War Hammer','Push '+esc(t.name)+' 1 hex?',[{label:'Push',value:true},{label:'Pass',value:false}])))pushUnit(h,t,1,1);
  if(id==='DRU-SPL-01')await optionalDisplacement(h,t,id,3,-1);
}

function playOptions(h, id) {
  const fx = Object.assign({}, FX[id] || {});
  if (CARD[id]?.type === 'Power-up' && !fx.when) fx.when = 'manual';   // single-use: unmapped Power-Ups can still be discarded and applied by hand
  const me = current() === h, A = G.atk;
  if (G.phase !== 'battle' || G.over) return [];
  const lim = !canPlay(h) ? `You've used your ${h.picks.play} play${h.picks.play > 1 ? 's' : ''} this round.` : null;
  const isAttackCard = (fx.do || []).some(op => op[0] === 'attackMode' && !op[1].add);
  let w = (me && h.dashed && dashBlocksCard(id) ? DASHED_CARD : null) || lim, label = 'Play';
  switch (fx.when) {
    case 'turn':
      w = w || (!me ? 'Play on your own turn.' : null) || (A && A.d6 != null ? 'Finish the current attack first.' : null);
      if (!w && puTiming(id) === 'after' && !h.attackedThisTurn) w = 'After attack: play it once you have attacked this turn.';   // v1.11.1 audit (Vanish, Hit and Run)
      if (!w && isAttackCard) {
        const replace = fx.attackCard !== 'warrior' || C.attackPowerups.warriorReplace;
        if (replace && !h.attacks.some(t => t.kind === 'normal')) w = 'This replaces your normal attack, which is already used.';
      }
      break;
    // v1.11.1 audit: a before-attack card is usable from the start of your turn (it was greyed until an attack was armed); playing it starts the attack
    case 'beforeRoll': w = w || (!me || (A && A.d6 != null) ? 'Play before you roll an attack.' : !A && (!h.attacks.length || h.dashed) ? 'No attack left this turn.' : null); label = A ? 'Play on this attack' : 'Play on your next attack'; break;
    case 'afterRoll': w = w || (!me || !A || A.d6 == null ? 'Play right after you roll your attack d6.' : A.critical ? 'Already played.' : A.locked ? 'A hit power-up was already played on this roll.' : null); label = 'Play (d6 counts as 6)'; break;
    case 'onHit': w = w || (!me || !A || A.d6 == null || !A.hit ? 'Play after one of your attacks hits.' : A.played.includes(CARD[id].name) ? 'Already played on this hit.' : null); label = 'Play on this hit'; break;
    case 'onCrit': w = w || (!me || !A || A.d6 == null || !A.crit ? 'Play when you score a Critical hit.' : A.played.includes(CARD[id].name) ? 'Already played.' : null); label = 'Play on this Critical'; break;
    case 'manual': label = 'Play (apply by hand)'; break;
    default: return [{ label: 'Play', disabled: true, why: 'The site asks you when this can be played (initiative, or when an enemy attacks you).', fn: () => {} }];
  }
  if (!w && id==='DRU-PWR-14' && !powerCells(h,id).length) w='No legal destination within four hexes.';
  if (!w && id==='WIZ-PWR-14' && !h.spells.some(s => h.spellDown.has(s))) w='No spent spell to ready.';
  if(id==='DRU-PWR-05'&&!blessingPatients(h).length)w='No wounded ally within 2 hexes.';
  if(id==='D2-DRU-PWR-04'&&!compOf(h,'stag'))w='Needs a standing Stag.';
  if(id==='D2-DRU-PWR-05'){
    const pet=G.comps.find(x=>x.comp==='stag'&&x.ownerId===h.id);
    if(!pet||pet.life===pet.maxLife||(!pet.life&&!neighbors(h.c,h.r).some(p=>fits(pet,p.c,p.r))))w='Needs a wounded Stag or space to revive it.';
  }
  if(id==='D2-PAL-PWR-04'&&!powerCells(h,id).length)w='No enemy in reach after moving.';
  if(id==='D2-UNI-PWR-11'&&!isProne(h))w='You are already standing.';
  if(id==='D2-BRD-PWR-03'&&nearbyAllies(h,4).length<2)w='Needs two nearby allies.';
  if(id==='D2-BAR-PWR-04'&&(!h.meleeKill||!nearbyFoes(h).length))w='Needs a melee kill and an adjacent enemy.';
  if(id==='D2-RNG-PWR-04'&&!heroRangedWeapon(h))w='Equip a ranged weapon.';
  if(id==='D2-RNG-PWR-05'&&(!h.quarryKill||!nearbyFoes(h,Infinity).length))w='Defeat your Quarry first.';
  if(['FTR-PWR-02','WIZ-PWR-01'].includes(id)&&!A?.dmg)w='Needs a damaging hit.';
  if(id==='FTR-PWR-10'&&!h.meleeThisTurn)w='Make a melee attack first.';
  if (id === 'ARC-PWR-01' && !w) {
    if (!h.rangedThisTurn) w = 'Make a ranged weapon attack first.';
    else if (!weaponChoices(h,{kind:'special',mode:{kind:'ranged'}}).length) w = 'No ranged weapon ready.';
    else if (!liveMonsters().some(t => t.id !== (h.lastRangedTarget || G.lastTarget) && canSee(h,t)))
      w = 'Needs a different enemy.';
  }
  if(['L1X-015','D2-UNI-PWR-10'].includes(id))label='Reroll and keep the new result';
  if(id==='L1X-015' && !A?.spell && (!A?.weapon || isCompWpn(A.weapon)))w='Needs a weapon or Spell Attack roll.';
  if(id==='D2-UNI-PWR-10' && A?.hit)w='Only after a miss.';
  if(id==='D2-ASN-PWR-05' && A?.target && byId(A.target).life>2)w='Target must have 2 Life or less.';
  if(id==='L1X-022' && (!A?.weapon||A.spell||isCompWpn(A.weapon)))w='Needs a weapon hit.';
  if(id==='L1X-024' && (!A?.spell||!A.dmg||A.tok.mode?.multipleTargets||A.tok.mode?.distinct||A.tok.mode?.count>1))w='Needs a damaging single-target Spell Attack.';
  if(['D2-ARC-PWR-03','D2-ARC-PWR-04'].includes(id) && (!A?.weapon||A.spell||A.kind!=='ranged'))w='Needs a ranged weapon hit.';
  if(id==='L1X-020' && (!h.castThisTurn||!h.deck.length))w='Cast first and have a card to draw.';
  if(id==='L1X-018' && h.surge)w='Arcane Surge is already active.';
  if(!w && powerTargets(h,id,A)?.length===0)w='No eligible target in range.';
  if (id === 'WAR-PWR-15') {
    label = 'Sweep • up to 3 adjacent enemies';
    if (!weaponChoices(h,{mode:{kind:'melee'}}).some(o=>o.v && !o.disabled)) w = 'Equip a melee weapon first.';
    if (!liveMonsters().some(t=>adjacent(h,t) && canSee(h,t))) w = 'Move next to an enemy first.';
  }
  if (!w) w = reqCheck(h, id, A || (fx.when === 'beforeRoll' && me ? newAttack(h) : null));
  return [{ label, disabled: !!w, why: w || '', fn: () => { pushUndo(`play ${CARD[id].name}`); return playFromHand(h, id); } }];
}
async function playCard(h, id) {
  const c = CARD[id], fx = FX[id] || {};
  if ((studioPowers.has(id)||id==='WAR-PWR-15'||id==='ARC-PWR-02') && playOptions(h,id)[0]?.disabled) return;
  const candidates=powerTargets(h,id,G.atk);
  const selected=candidates && await E.pickUnit(c.name,candidates,h);
  if(candidates && !selected)return;
  const moving = ['WAR-PWR-16','DRU-PWR-14','D2-RNG-PWR-04','D2-PAL-PWR-04'].includes(id);
  const dest = moving && await pickPowerCell(h,id,selected);
  if (moving && !dest) return;
  if(id==='D2-UNI-PWR-12' && !await askAs(selected,()=>ask(c.name,'Trade places with '+esc(h.name)+'?',[{label:'Swap',value:true},{label:'Decline',value:false}])))return;
  if (h.hand.includes(id)) await previewPlay(h,id,'',selected || (G.atk?.target ? byId(G.atk.target) : null));
  if (!discardPowerUp(h, id)) { log(`${h.name} can't play ${c?.name || id}: it is not in hand.`, 'muted'); return; }
  h.playsUsed++;
  log(`${h.name} plays ${c.name}.`, 'play');
  const A = G.atk; const x = { h, A, t: A ? byId(A.target) : null, card: c };
  if (dest && dest.cost) {
    const from={c:h.c,r:h.r};
    h.c=dest.c; h.r=dest.r; h.moved=true;
    afterMove(h,from);
    log(c.name+' • '+h.name+' moves '+dist(from,h)+' spaces.','play');
  }
  if(studioPowers.has(id)) {
    const game=G;
    await studioPower(h,id,A,selected);
    if (G!==game) return;
    if (id==='D2-DRU-PWR-04' && checkEnd()) return;
  }
  else if (fx.when === 'onHit' || fx.when === 'onCrit') {
    A.played.push(c.name); A.locked = true;
    for (const op of fx.do || []) { if (['hitDmg', 'chooseOne', 'attackMode', 'thisAttack'].includes(op[0])) await KW.run(E, x, op); else A.onHitOps.push([c, op]); }
    evalAttack();
  } else if (fx.do) {
    for (const op of fx.do) {
      if (op[0] === 'attackMode' && fx.attackCard === 'warrior' && !C.attackPowerups.warriorReplace) await KW.run(E, x, ['attackMode', { ...op[1], add: true }]);
      else await KW.run(E, x, op);
    }
  } else log(`Apply by hand: ${c.text}`, 'muted');
  if (fx.when === 'turn' && G.atk && G.atk.d6 == null) G.atk = null; // re-aim with the new attack options
  renderTable();
}
const FLUTE_ID = 'BRD-EQP-01';
function hasSilverFlute(h) { return !!(h && h.cards && (h.cards.equipment || []).includes(FLUTE_ID)); }
function fluteOnCooldown(h) { return !!(h && h.fluteUsedRound != null); }
function fluteWhy(h) {
  if (!h || !hasSilverFlute(h)) return "You don't have Silver Flute.";
  if (!G || G.phase !== 'battle' || G.over) return 'Not in a fight.';
  if (current() !== h) return 'Only on your turn.';
  if (G.atk && G.atk.d6 != null) return 'Finish the current attack first.';
  if (h.fluteUsedRound != null && G.round === h.fluteUsedRound) return 'Already used this round.';
  if (fluteOnCooldown(h)) return 'Already used this battle.';
  return null;
}
function fluteCells(h) {
  const cells = [];
  if (!h || !G) return cells;
  for (let r = 1; r < GMAX.r; r++) for (let c = 0; c < GMAX.c; c++) {
    if (!inMap(c, r)) continue;
    const d = hexDist(h, { c, r });
    if (d < 1 || d > 5) continue;
    if (!fits(h, c, r)) continue;
    cells.push({ c, r, cost: d });
  }
  return cells;
}
function fluteActHtml(h, midAtk) {
  if (!hasSilverFlute(h) || !ownTurn(h)) return '';
  const why = fluteWhy(h) || (midAtk ? 'Finish the current attack first.' : null);
  return `<button type="button" class="flute-act" data-act="${FLUTE_ID}" data-flute-act ${why ? `disabled title="${esc(why)}"` : 'title="Free: teleport up to 5 spaces"'}">Activate</button>${why ? `<span class="flute-why muted small">${esc(why)}</span>` : ''}`;
}
async function useSilverFlute(h) {
  const why = fluteWhy(h);
  if (why) { toast(why); return null; }
  const cells = fluteCells(h);
  if (!cells.length) { log(`${h.name} has nowhere to teleport with Silver Flute.`, 'muted'); toast('No empty space within 5.'); return null; }
  if (!humanPicks(h)) { toast('Silver Flute: pick a highlighted space.'); return null; }
  const dest = await withView(seatView(h), () => pickHex('react', { id: h.id, cells, label: 'Silver Flute', n: 5, teleport: true, cancelable: true, noAuto: true }));
  if (!dest) { renderTable(); return null; }   // cancel: no move, no cooldown
  const d = hexDist(h, dest);
  if (d < 1 || d > 5 || !cells.some(p => p.c === dest.c && p.r === dest.r) || !fits(h, dest.c, dest.r)) {
    toast('Pick a highlighted empty space within 5.');
    renderTable();
    return null;
  }
  const from = { c: h.c, r: h.r };
  h.c = dest.c; h.r = dest.r;
  h.fluteUsedRound = G.round;
  afterMove(h, from);
  log(`${h.name} used Silver Flute: teleported ${d} space${d === 1 ? '' : 's'}.`, 'play');
  renderTable();
  return dest;
}
function selectWolfAttack(h) {
  if (!h || !ownTurn(h) || (G.atk && G.atk.d6 != null)) return;
  const i = h.attacks.findIndex(t => t.kind === 'wolf');
  if (i < 0) return;
  if (i > 0) { const [tok] = h.attacks.splice(i, 1); h.attacks.unshift(tok); }
  G.atk = newAttack(h);
  UI.armed[h.id] = turnKey();
  renderTable();
}
function standFree(h) {
  const prev=effSpeed(h);
  retainEffects(h,f=>!f.prone);
  if (current()===h) h.moveLeft+=effSpeed(h)-prev;
}
function flaskPatients(h) {
  return helpHeroes().filter(t => t.life<t.maxLife && (t===h || adjacent(t,h)));
}
async function useActivation(h, id) {
  if(id==='D2-BRD-ABL-03'||id==='D2-UNI-ABL-03'){
    if(current()!==h || !activations(h,'turn').includes(id))return;
    if(id==='D2-BRD-ABL-03'){
      const x=await E.pickUnit('Dance Partner',nearbyAllies(h),h);
      if(!x)return;
      await previewPlay(h,id,'',x);
      h.danceUsed=true;await studioMove(x,1,'Dance Partner');
    }else{
      await previewPlay(h,id);
      standFree(h);h.usedFight.add(id+':act');
    }
    renderTable();return;
  }
  if (id === FLUTE_ID) return useSilverFlute(h);
  const a = FX[id].activate;
  if(['L1X-007','D2-UNI-EQP-12'].includes(id)){
    if(!activations(h,'turn').includes(id)||current()!==h||G.atk?.d6!=null)return;
    const patients=flaskPatients(h).filter(t=>id!=='L1X-007'||t!==h);
    const t=await E.pickUnit(CARD[id].name,patients,h);
    if(!t){toast('No wounded hero in reach.');return;}
    await previewPlay(h,id,'',t);
    await studioHeal(h,t,id==='L1X-007'?2:1,id,false);
  }
  if (a.usesReaction && !canUseReaction(h)) { toast('Reaction already used.'); return; }
  if (!['L1X-007','D2-UNI-EQP-12'].includes(id)) await previewPlay(h,id);
  markUsed(h, id + ':act', a.per);
  if (a.usesAction) { useOneAction(h); h.castThisTurn = true; G.atk = null; }
  if (a.usesReaction) spendReaction(h, CARD[id].name);
  log(`${h.name} uses ${CARD[id].name}.`, 'play');
  for (const op of a.do) await KW.run(E, { h, A: G.atk, card: CARD[id] }, op);
  renderTable();
}
function activations(h, phase) {
  return h.cards.equipment.concat(h.cards.abilities).filter(id => {
    const a = FX[id]?.activate; if (!a || a.phase !== phase) return false;
    if(id==='D2-BRD-ABL-03')return !h.danceUsed && h.steps>0 && hasAlly(h);
    if(id==='D2-UNI-ABL-03'&&!isProne(h))return false;
    if(id==='L1X-007'&&!flaskPatients(h).some(t=>t!==h))return false;
    if(id==='D2-UNI-EQP-12'&&!flaskPatients(h).length)return false;
    if (id === FLUTE_ID) return !fluteOnCooldown(h);
    return !(h.dashed && current() === h && dashBlocksCard(id)) && !usedOnce(h, id + ':act', a.per)
      && !(a.usesAction && !h.attacks.some(t => t.kind === 'normal'))
      && !(a.usesReaction && !canUseReaction(h))
      && !(a.do.some(o => o[0] === 'attackMode') && !h.attacks.some(t => t.kind === 'normal'));
  });
}
// =====================================================================
// SPELLS (v1.5, rulebook §13): face up / face down, one cast per turn as your action (OPEN), Smites / Strikes on hits
// =====================================================================
function spellFlipValue(id) {
  const c = CARD[id] || {};
  const fx = FX[id]?.spell;
  let n;
  if (c.flip != null && c.flip !== '') n = +c.flip;
  else if (fx && fx.flip != null && fx.flip !== '') n = +fx.flip;
  else n = C.spells?.flipEnabled ? 1 : 0;
  if (!Number.isFinite(n) || n < 0) n = 0;
  const max = (C.spells && C.spells.flipMax != null) ? +C.spells.flipMax : 3;
  if (Number.isFinite(max) && max >= 0) n = Math.min(n, max);
  return n;
}
function flipCountdown(h, id) {
  if (!h?.spellDown?.has(id)) return 0;
  const n = (h.spellFlip || {})[id];
  if (n == null || n <= 0) return 1;
  return n;
}
function flipCountdownText(h, id) {
  const n = flipCountdown(h, id);
  if (!n) return '';
  return `Flips up in ${n} turn${n === 1 ? '' : 's'}`;
}
function spellStatusTitle(h, id) {
  if (h.spellSpent?.has(id)) return 'Cast (once per fight)';
  if (h.spellDown?.has(id)) return flipCountdownText(h, id) || 'Face down';
  return `Face up · Flip ${spellFlipValue(id)}`;
}
function resetSpellsForBattle(h) {
  if (!h) return;
  if (!C.spells?.resetFaceUpAtBattleStart) return;
  h.spellDown = new Set();
  h.spellSpent = new Set();
  h.spellFlip = {};
}
function tickSpellFlips(u) {
  if (!u || u.comp) return;
  u.spellDown = u.spellDown || new Set();
  u.spellSpent = u.spellSpent || new Set();
  u.spellFlip = u.spellFlip || {};
  if (!C.spells?.flipEnabled) {
    const down = [...u.spellDown].filter(id => !u.spellSpent.has(id));
    u.spellDown = new Set(u.spellSpent);
    if (down.length) log(`${u.name}'s spells flip face up: ${down.map(id => CARD[id]?.name || id).join(', ')}.`, 'muted');
    return;
  }
  for (const id of [...u.spellDown]) {
    const left = u.spellFlip[id];
    if (left == null || left <= 0) {
      u.spellDown.delete(id);
      delete u.spellFlip[id];
      log(`${u.name}'s ${CARD[id]?.name || id} flips face up.`, 'play');
      continue;
    }
    u.spellFlip[id] = left - 1;
  }
}
function flipDown(h, id) {
  if (!h || !id) return;
  h.spellDown = h.spellDown || new Set();
  h.spellSpent = h.spellSpent || new Set();
  h.spellFlip = h.spellFlip || {};
  if (C.spells?.flipEnabled) {
    const n = spellFlipValue(id);
    if (n <= 0) return;
    h.spellDown.add(id);
    const off = (C.spells && C.spells.flipCountdownOffset != null) ? +C.spells.flipCountdownOffset : 0;
    h.spellFlip[id] = n + off; // default offset 0 = v1.17.0 timing; -1 = Flip N comes back one turn sooner
    log(`${h.name}'s ${CARD[id]?.name || id} flips face down (Flip ${n}).`, 'play');
    return;
  }
  h.spellDown.add(id);
  if (isOnce(id)) h.spellSpent.add(id);
}
function flipAllUp(h) {
  const down = [...(h.spellDown || [])];
  h.spellDown = new Set();
  h.spellSpent = new Set();
  h.spellFlip = {};
  const n = down.length;
  if (n) log(`${h.name}: all spells face up (${n} flipped).`, 'play');
  else log(`${h.name}: all spells face up.`, 'play');
}
async function flipOneUp(h, already) {
  const down = (h.spells || []).filter(id => h.spellDown?.has(id)); if (!down.length) return null;
  let id = already && down.includes(already) ? already : null;
  if (!id) id = down.length === 1 ? down[0] : await ask('Flip face up', 'Flip which spell face up?', down.map(id => ({ label: esc(CARD[id].name), value: id, cls: 'primary' })));
  if (!id) return null;
  h.spellDown.delete(id); h.spellSpent.delete(id); if (h.spellFlip) delete h.spellFlip[id];
  log(`${h.name} flips ${CARD[id].name} face up.`, 'play');
  return id;
}
function markEnemy(h, t) {
  G.monsters.forEach(m => { retainEffects(m,f => f.rangerMark !== h.id); });
  h.markId = t.id; addFx(t, { rangerMark: h.id }, 'fight', h, `Marked (${h.name})`); log(`${t.name} is ${h.name}'s Marked enemy.`, 'play');
}
async function pickAlly(h, range, title) {
  const list = range === 0 ? [h] : helpHeroes().filter(u => u === h || dist(u, h) <= (range === 'adj' ? 1 : range));
  if (list.length <= 1) return list[0];
  if (AI_ACTOR) return mostHurt(list) || h;
  return byId(await ask(esc(title || 'Choose a hero'), '', list.map(u => ({ label: `${esc(u.name)} (${u.life}/${u.maxLife})`, value: u.id, cls: 'primary' }))));
}
function hexesWithin(center, r) { const out = []; for (let rr = 0; rr <= GMAX.r; rr++) for (let c = 0; c <= GMAX.c; c++) if (inMap(c, rr) && hexDist(center, { c, r: rr }) <= r) out.push({ c, r: rr }); return out; }
function entangleCfg() { return C.entangle || C.spells?.entangle || {}; }
function isEntangleId(id) { return (FX[id]?.spell?.kind === 'entangle') || id === 'DRU-SPL-02'; }
function entangleCellsAt(at, radius) { return hexesWithin(at, radius).filter(p => inMap(p.c, p.r)); }
function entangleTargets(h, cells, cfg) {
  cfg = cfg || entangleCfg();
  const inA = u => cells.some(p => footprint(u).some(q => q.c === p.c && q.r === p.r));
  return units().filter(u => u.life > 0 && inA(u) && (u !== h || cfg.affectsCaster) && (u === h || u.side !== 'pc' && !u.comp || cfg.affectsAllies !== false));
}
function autoEntangleAt(h, range, radius) {
  let best = null;
  for (const at of hexesWithin(h, range)) {
    const cells = entangleCellsAt(at, radius);
    const foes = liveMonsters().filter(m => m.life > 0 && cells.some(p => footprint(m).some(q => q.c === p.c && q.r === p.r))).length;
    const score = foes * 10 - hexDist(h, at);
    if (!best || score > best.score) best = { at, cells, score };
  }
  return best;
}
async function pickEntangle(h, id, opts = {}) {
  const sp = FX[id].spell, cfg = entangleCfg();
  const range = spellRng(h, sp.range ?? cfg.range ?? 7);
  const radius = (h.bigArea && !sp.wall) ? (sp.radius ?? cfg.radius ?? 3) + 1 : (sp.radius ?? cfg.radius ?? 3);
  if (opts.at) return { at: opts.at, cells: entangleCellsAt(opts.at, radius), radius, range };
  if (h.control === 'npc' || !humanPicks(h)) {
    const a = autoEntangleAt(h, range, radius);
    if (!a) { log(`${CARD[id].name}: no space in range.`, 'muted'); return null; }
    return { ...a, radius, range };
  }
  const shape = { kind: 'burst', range, radius, enemiesOnly: false };
  const centres = hexesWithin(h, range);
  const at = await pickHex('area', { h: h.id, id, shape, centres, at: null });
  if (!at) { log(`${CARD[id].name}: cancelled (nothing spent).`, 'muted'); return null; }
  return { at, cells: entangleCellsAt(at, radius), radius, range };
}
function entangleStick(caster, t) {
  if ((t.fx || []).some(f => f.entangleStuck)) return;
  addFx(t, { speedZero: true, entangleStuck: true }, 'fight', caster, 'Entangled (Speed 0)');
  t.moveLeft = 0;
  log(`${t.name} is entangled: Speed 0 until it passes a Resilience check.`, 'play');
}
function entangleRelease(t, why) {
  if (!(t.fx || []).some(f => f.entangleStuck)) return false;
  retainEffects(t,f => !f.entangleStuck);
  if (t.life > 0) t.moveLeft = Math.max(t.moveLeft || 0, effSpeed(t));
  log(why || `${t.name} is no longer entangled and can move again.`, 'play');
  return true;
}
function entangleCheck(caster, t, opts = {}) {
  const r = resolveSpellSave(caster, t, { name: opts.name || 'Entangle', d6: opts.d6, dc: opts.dc });
  if (r.ok) {
    if ((t.fx || []).some(f => f.entangleStuck)) entangleRelease(t, `${t.name} passes its Entangle check and can move again.`);
    else log(`${t.name} resists Entangle.`, 'play');
  } else {
    entangleStick(caster, t);
  }
  return r;
}
async function resolveEntangle(h, id, area, opts = {}) {
  const sp = FX[id].spell, cfg = entangleCfg(), c = CARD[id];
  const radius = area.radius ?? sp.radius ?? cfg.radius ?? 3;
  const until = cfg.until || sp.until || 'ownerNextTurn';
  const cells = area.cells || entangleCellsAt(area.at, radius);
  if (h.bigArea && !sp.wall && !opts.at) { h.bigArea = false; log('Rapid Growth: the Entangle area is larger.', 'play'); }
  cells.forEach(p => G.terrain.set(hk(p), { type: 'overgrowth', owner: h.id, until, entangle: true }));
  log(`${cells.length} space${cells.length > 1 ? 's' : ''} become Overgrown (Entangle, ${radius}-space radius) until the start of ${h.name}'s next turn.`, 'play');
  const ts = entangleTargets(h, cells, cfg);
  const rolls = opts.saves || {};
  for (const t of ts) entangleCheck(h, t, { d6: rolls[t.id] != null ? rolls[t.id] : opts.d6 });
  return { cells, targets: ts.map(t => t.id) };
}
function entangleRecheck(u, opts = {}) {
  const stuck = (u.fx || []).find(f => f.entangleStuck);
  if (!stuck) return null;
  if (!entangleCfg().recheckAtTurnStart) return null;
  const caster = byId(stuck.owner) || u;
  const r = resolveSpellSave(caster, u, { name: 'Entangle', d6: opts.d6 });
  if (r.ok) entangleRelease(u, `${u.name} passes its Entangle check and can move again.`);
  else log(`${u.name} is still entangled (Speed 0).`, 'play');
  return r;
}
function releaseEntangleWhenAreaEnds(owner) {
  if (entangleCfg().recheckAtTurnStart) return;
  units().forEach(x => {
    if ((x.fx || []).some(f => f.entangleStuck && f.owner === owner.id)) {
      entangleRelease(x, `${x.name} is no longer entangled (${owner.name}'s Overgrowth ended).`);
    }
  });
}
function maybeEntangleEnter(u, from, opts = {}) {
  if (!entangleCfg().checkOnEnter || !u || u.life <= 0) return;
  if ((u.fx || []).some(f => f.entangleStuck)) return;
  const now = terrainAt(u);
  if (!now || !now.entangle) return;
  if (from) {
    const prev = terrainAt(from);
    if (prev && prev.entangle && prev.owner === now.owner) return;
  }
  const caster = byId(now.owner);
  if (!caster) return;
  if (u === caster && entangleCfg().affectsCaster === false) return;
  if ((u.side === 'pc' || u.comp) && u !== caster && entangleCfg().affectsAllies === false) return;
  entangleCheck(caster, u, Object.assign({ name: 'Entangle' }, opts));
}
function addTerrain(h, center, type, radius, until, wall) {
  let cells = hexesWithin(center, radius);
  if (wall) { const row = []; for (let dc = -2; dc <= 2; dc++) { const p = { c: center.c + dc, r: center.r }; if (inMap(p.c, p.r)) row.push(p); } cells = row.slice(0, wall); }
  cells.forEach(p => G.terrain.set(hk(p), { type, owner: h.id, until }));
  log(`${cells.length} space${cells.length > 1 ? 's' : ''} become ${type === 'fog' ? 'Fog' : type === 'thorns' ? 'Thorns' : 'Overgrowth'}${until === 'fight' ? ' for the rest of the fight' : ' until the start of ' + h.name + "'s next turn"}.`, 'play');
}
async function placeSnare(h, n) {
  const foes = liveMonsters().filter(m => dist(m, h) <= n + 1);
  const t = foes.length ? (await E.pickUnit(`${h.name}: place the Snare next to which enemy?`, foes) || foes[0]) : liveMonsters().sort((a, b) => dist(a, h) - dist(b, h))[0];
  if (!t) return;
  const spot = hexesWithin(h, n).filter(p => !occupied(p.c, p.r) && hexDist(p, h) >= 1).sort((a, b) => hexDist(a, t) - hexDist(b, t) || hexDist(a, h) - hexDist(b, h))[0];
  if (!spot) { log('No empty space for the Snare.', 'muted'); return; }
  G.snares[h.id] = spot; log(`${h.name} places a Snare ${hexDist(spot, h)} space${hexDist(spot, h) === 1 ? '' : 's'} away (${hexDist(spot, t)} from ${t.name}).`, 'play');
}
// ---- v1.9 actions per turn (CONFIG.turnActions): W = weapon attack, S = any action spell, S1-S3 = exact spell level ----
const ACT_ON = () => !!C.turnActions?.enabled;
function actCombos(h) { const T = C.turnActions[h.type] || C.turnActions.Fighter; return T[Math.min(3, Math.max(1, h.level || 1))] || [['W']]; }
function actFits(used, combo) {
  const left = [...combo];
  for (const u of [...used].sort((a, b) => (b.length - a.length))) {   // exact spell levels first
    let i = u === 'W' ? left.indexOf('W') : u.startsWith('S') ? left.indexOf(u) : -1;
    if (i < 0 && u.startsWith('S')) i = left.indexOf('S');
    if (i < 0) return null; left.splice(i, 1);
  }
  return left;
}
const actLeft = (h, extra = []) => actCombos(h).map(c => actFits([...(h.acts || []), ...extra], c)).filter(Boolean);
const wLeft = (h, extra = []) => Math.max(0, ...actLeft(h, extra).map(l => l.filter(x => x === 'W').length));
const spellSlotOK = (h, lvl) => actLeft(h, ['S' + (lvl || 1)]).length > 0;
const spellLevelOf = id => Math.max(1, CARD[id]?.level || 1);
function actText(h) {
  const L = actLeft(h); if (!L.length || L.every(l => !l.length)) return 'nothing (your actions are used)';
  const nm = x => x === 'W' ? 'a weapon attack' : x === 'S' ? 'a spell' : `a Level ${x.slice(1)} spell`;
  return [...new Set(L.filter(l => l.length).map(l => l.map(nm).join(' + ')))].join(', or ');
}
// keep the hero's 'normal' attack tokens equal to the weapon attacks it may still make this turn
function syncNormals(h) {
  if (!ACT_ON() || h.dashed || h.side !== 'pc' || h.comp) return;
  const want = wLeft(h), cur = h.attacks.filter(t => t.kind === 'normal');
  if (cur.length > want) { const drop = new Set(cur.slice(want).map(t => t.uid)); h.attacks = h.attacks.filter(t => !drop.has(t.uid)); if (G.atk && drop.has(G.atk.tok?.uid) && G.atk.d6 == null) G.atk = null; }
  else for (let i = cur.length; i < want; i++) h.attacks.push({ uid: uid(), kind: 'normal', label: 'Normal attack' });
}
function useOneAction(h) {   // a power-up / item that "uses your action" (or replaces your attack) takes one weapon-attack slot
  if (!ACT_ON()) { h.attacks = h.attacks.filter(t => t.kind !== 'normal'); h.castThisTurn = true; return; }
  const i = h.attacks.findIndex(t => t.kind === 'normal'); if (i < 0) return;
  h.attacks.splice(i, 1); (h.acts = h.acts || []).push('W'); syncNormals(h);
}
// what stops a cast right now (null = castable)
function canCast(h, id) {
  const sp = FX[id]?.spell; if (!sp) return 'Not a spell.';
  if (['reaction', 'smite', 'strike'].includes(sp.kind)) return sp.kind === 'reaction' ? 'Reaction: the site offers it when its trigger happens.' : `${sp.kind === 'smite' ? 'Smite' : 'Strike'}: offered right after your ${sp.kind === 'smite' ? 'melee' : 'weapon'} attack hits.`;
  if (G.phase !== 'battle' || G.over || current() !== h) return 'Cast on your own turn.';
  if (h.dashed) return DASHED;
  if (G.atk && G.atk.d6 != null) return 'Finish the current attack first.';
  if(h.studioRider && !h.extraCasts)return 'You already cast a spell this turn.';
  if(id==='RNG-SPL-01' && !byId(h.quarry)?.life)return 'Choose a living Quarry.';
  if (h.spellSpent.has(id)) return 'Once per fight: already cast.';
  if (h.spellDown.has(id)) return flipCountdownText(h, id) || 'Face down.';
  if (h.fx.some(f => f.bear)) return 'You are a Bear: no spells.';
  if (ACT_ON()) { if (!spellSlotOK(h, spellLevelOf(id)) && !(h.extraCasts > 0)) return `Not with this turn's actions (Level ${h.level} ${h.type}). You can still make: ${actText(h)}.`; }
  else { const hasAction = h.attacks.some(t => t.kind === 'normal') && !(C.spells.oneSpellPerTurn && h.castThisTurn);
    if (C.spells.castIsYourAction && !hasAction && !(h.extraCasts > 0)) return h.castThisTurn ? 'One spell per turn (Mana Potion / Mana Surge give one more).' : 'Your action is used (casting replaces your attack — OPEN).'; }
  const R = r => spellRng(h, r);
  const foes = r => liveMonsters().filter(m => canSee(h, m) && (!enforce() || dist(m, h) <= R(r)));
  if(id==='L1X-043'&&!nearbyAllies(h,R(sp.range)).some(t=>bindingEffects(t).length||t.stunned))return 'No ally in range needs freeing.';
  if (sp.kind === 'archerStep' && !heroRangedWeapon(h)) return 'Needs a ranged weapon.';
  if (sp.kind === 'attack') {
    if (sp.weaponAttack && !weaponChoices(h,{kind:'special',mode:{kind:'ranged',multi:true}}).length)
      return 'Needs a ready ranged weapon.';
    if (id === 'L1X-041' && nearbyFoes(h,R(sp.range)).length < 2) return 'Needs two different enemies in range.';
    if (sp.melee ? !liveMonsters().some(m => adjacent(m, h)) : !foes(sp.range+(sp.weaponAttack ? 0 : h.focusSpell||0)).length) return sp.melee ? 'No adjacent enemy.' : `No enemy within Range ${R(sp.range)}.`; }
  if (sp.kind === 'check' || sp.kind === 'save') { const t = sp.targets || 'one'; if ((t === 'adjacent' && !liveMonsters().some(m => adjacent(m, h) && canSee(h, m))) || (t === 'within' && !liveMonsters().some(m => dist(m, h) <= sp.within && canSee(h, m))) || ((t === 'one' || t === 'area') && !foes(sp.range).length)) return 'No enemy in range.'; }
  if (sp.kind === 'entangle' || sp.pickHex) { /* caster picks any hex in range; no enemy required */ }
  if ((sp.kind === 'enemy' || sp.kind === 'mark' || sp.kind === 'terrain') && !foes(sp.range).length) return `No enemy within Range ${R(sp.range)}.`;
  if (sp.kind === 'shape' && h.fx.some(f => f.bear)) return 'Already a Bear.';
  return null;
}
function spendCast(h, opts, id) {
  if (opts.scroll) return;
  if (h.freeCasts > 0) { h.freeCasts--; h.extraCasts = Math.max(0, h.extraCasts - 1); return; }
  if(['PAL-SPL-01','RNG-SPL-01'].includes(id)){
    h.studioRider=h.castThisTurn=true;
    return; // These riders reserve the spell for this turn and leave the weapon action.
  }
  if (ACT_ON()) { const L = spellLevelOf(id);
    if (spellSlotOK(h, L)) { (h.acts = h.acts || []).push('S' + L); h.castThisTurn = true; syncNormals(h); }
    else h.extraCasts = Math.max(0, h.extraCasts - 1);
    return; }
  const hasAction = h.attacks.some(t => t.kind === 'normal') && !(C.spells.oneSpellPerTurn && h.castThisTurn);
  if (hasAction) { h.attacks = h.attacks.filter(t => t.kind !== 'normal'); h.castThisTurn = true; }
  else h.extraCasts = Math.max(0, h.extraCasts - 1);
}
function consumeCheckBonus(h) {
  const weave=h.fx.find(f=>f.weave);
  if(!weave)return 0;
  retainEffects(h,f=>f!==weave);
  return 1;
}
async function castSpell(h, id, opts = {}) {
  const surge=(h.surge?3:0)+(h.widen==='range'?2:0);
  const sp = FX[id]?.spell, c = CARD[id];
  if (!opts.scroll) { const why = canCast(h, id); if (why) { toast(why); return false; } }
  G.atk = null;
  // v1.9 area spells (rulebook §16, provisional): place the area first; cancelling costs nothing
  if(h.style==='Wizard' && sp.kind!=='mistyStep' && h.craftTurn!==h.turnCount && !opts.scroll && h.control!=='npc' &&
    await askAs(h,()=>ask('Spellcraft','Move 1 hex before targeting?',[{label:'Cast here',value:false},{label:'Move',value:true}]))){
    const old={c:h.c,r:h.r};await studioMove(h,1,'Spellcraft');
    if(hexDist(old,h))h.craftTurn=h.turnCount;
    const why=canCast(h,id);if(why){toast(why);return false;}
  }
  const apply=sp.kind==='studio' && await studioPlan(h,id);
  if(sp.kind==='studio' && !apply){toast('No target selected in range.');renderTable();return false;}
  let mistDest;
  if (sp.kind === 'mistyStep') {
    const n = sp.move, cells = reactCells(h,n,true);
    if (!cells.length) return false;
    mistDest = h.control !== 'npc' && !AI_ACTOR
      ? await withView(seatView(h), () => pickHex('react', { id:h.id,cells,label:c.name,n,teleport:true,cancelable:true,noAuto:true }))
      : cells.sort((a,b)=>nearMon(b)-nearMon(a))[0];
    if (!mistDest || !cells.some(p=>p.c===mistDest.c && p.r===mistDest.r)) { renderTable(); return false; }
  }
  let area = null;
  if (isAreaSave(id)) { area = await chooseArea(h, id); if (!area) { renderTable(); return false; } }
  if (sp.kind === 'entangle') { area = await pickEntangle(h, id, opts); if (!area) { renderTable(); return false; } }
  await previewPlay(h,id);
  spendCast(h, opts, id); if (!opts.scroll) flipDown(h, id);
  unconceal(h, 'cast a spell');
  h.casts = (h.casts || 0) + 1;
  log(`${h.name} casts ${c.name}${opts.scroll ? ' (from a scroll)' : ''}${(!C.spells?.flipEnabled && isOnce(id)) ? ' (once per fight)' : ''}.`, 'play');
  const x = { h, card: c };
  const R = r => spellRng(h, r);
  const inR = r => liveMonsters().filter(m => canSee(h, m) && (!enforce() || dist(m, h) <= R(r)));
  const pick = async (list, title) => E.pickUnit(`${c.name}: ${title}`, list, h);
  const empower = () => { if (h.empower) { h.empower = false; log('Empower: one more target.', 'play'); return 1; } return 0; };
  if (apply) await apply();
  else if (area) await resolveAreaSave(h, id, area);
  else if (sp.kind === 'manual') log(`${c.name} is a text-only card (v0.3): apply its text by hand.`, 'sys');
  else if (sp.kind === 'attack') {
    const mode = { surge, multipleTargets:!!(sp.area || sp.line || id==='L1X-027'), fixedDmg:id==='L1X-041'?1:undefined, label: c.name, card: c.id, spell: !sp.weaponAttack, kind: sp.melee ? 'melee' : 'ranged', range: sp.range, atk: sp.atk, dmg: sp.dmg, noDamage: !!sp.noDamage, onHit: sp.onHit, after: sp.after, school: c.school, add: true, multi: sp.weaponAttack };
    let fixed = null;
    if (sp.area) { const ctr = await pick(inR(sp.range), 'centre on which enemy?'); if (ctr) fixed = liveMonsters().filter(m => hexDist(m, ctr) <= sp.area); }
    else if (sp.line) { const dir = await pick(inR(sp.range), 'aim the line at which enemy?'); if (dir) { const line = hexLine(h, dir, sp.line); fixed = liveMonsters().filter(m => line.some(p => p.c === m.c && p.r === m.r)); } }
    if (fixed) { const g = uid(); G.groups[g] = []; fixed.forEach(m => h.attacks.unshift({ uid: uid(), kind: 'special', label: `${c.name} → ${m.name}`, mode, group: g, fixed: m.id })); log(`${c.name}: ${fixed.length} roll${fixed.length === 1 ? '' : 's'} (${fixed.map(m => m.name).join(', ')}).`, 'play'); }
    else { const n = (sp.count || 1) + empower(); KW.OPS.attackMode(E, x, { ...mode, count: n, distinct: n > 1 || sp.distinct }); }
  } else if (sp.kind === 'check') {
    const t = sp.targets || 'one'; let list = [];
    if (t === 'adjacent') list = liveMonsters().filter(m => adjacent(m, h));
    else if (t === 'within') list = liveMonsters().filter(m => dist(m, h) <= sp.within);
    else if (t === 'area') { const ctr = await pick(inR(sp.range), 'centre on which enemy?'); list = ctr ? liveMonsters().filter(m => hexDist(m, ctr) <= 1) : []; }
    else { const n = 1 + empower(); list = n > 1 ? await E.pickUnits(`${c.name}: choose up to ${n} enemies`, inR(sp.range), n, h) : [await pick(inR(sp.range), 'target which enemy?')].filter(Boolean); }
    for (const tg of list) {
      const d = opts.d6 != null ? +opts.d6 : roll(6), baseBonus=modSum(h,'spellCheck'), weave=consumeCheckBonus(h), bonus=baseBonus+(h.checkBonus||0)+weave, rParts = spellSaveResParts(tg), need = C.spells.spellCheckBase + rParts.reduce((s, p) => s + p[1], 0), tot = d + h.stats.skill + bonus;
      const ok = tot >= need;
      const parts=[['Skill',h.stats.skill]];
      if(baseBonus)parts.push(['Spell Check',baseBonus]);
      if(h.checkBonus)parts.push(['Check bonus',h.checkBonus]);
      if(weave)parts.push(['Weave',weave]);
      rollEntry(h.name+' → '+tg.name+' · '+c.name+' Spell Check',diceMath({d6:d},parts,tot)+' vs '+need,
        ok?'SUCCESS':'FAIL',ok?'hit':'miss',C.spells.spellCheckBase+' + '+formatResParts(rParts));
      if (ok) for (const op of sp.success) await KW.run(E, { ...x, t: tg }, op);
    }
    h.checkBonus = 0;
    for (const op of sp.after || []) await KW.run(E, x, op);
  } else if (sp.kind === 'save') {
    const maxT = sp.maxTargets || sp.count || 1;
    const pool = inR(sp.range);
    let list = [];
    if (opts.targets) list = opts.targets.map(id => typeof id === 'string' ? byId(id) : id).filter(Boolean);
    else if (maxT > 1) list = (h.control === 'npc' || opts.auto) ? pool.slice(0, maxT) : (await E.pickUnits(`${c.name}: choose up to ${maxT} targets`, pool, maxT, h)) || [];
    else { const one = opts.target ? (typeof opts.target === 'string' ? byId(opts.target) : opts.target) : await pick(pool, 'target which enemy?'); if (one) list = [one]; }
    for (const tg of list) {
      const saveOpts = { name: c.name };
      if (opts.d6 != null) saveOpts.d6 = opts.d6;
      if (opts.d6s && (opts.d6s[tg.id] != null || opts.d6s[list.indexOf(tg)] != null)) saveOpts.d6 = opts.d6s[tg.id] != null ? opts.d6s[tg.id] : opts.d6s[list.indexOf(tg)];
      const sv = resolveSpellSave(h, tg, saveOpts);
      const xx = { ...x, t: tg, opts };
      if (sp.always) for (const op of sp.always) await KW.run(E, xx, op);
      if (sv.ok) { if (sp.success) for (const op of sp.success) await KW.run(E, xx, op); }
      else { if (sp.fail) for (const op of sp.fail) await KW.run(E, xx, op); }
    }
    for (const op of sp.after || []) await KW.run(E, x, op);
  } else if (sp.kind === 'enemy') {
    const n = 1 + empower(); const list = n > 1 ? await E.pickUnits(`${c.name}: choose up to ${n} enemies`, inR(sp.range), n, h) : [await pick(inR(sp.range), 'target which enemy?')].filter(Boolean);
    for (const t of list) for (const op of sp.do) await KW.run(E, { ...x, t }, op);
  } else if (sp.kind === 'ally') {
    let t = opts.target ? (typeof opts.target === 'string' ? byId(opts.target) : opts.target) : null;
    if (!t) t = await pickAlly(h, sp.range === 'adj' ? 'adj' : sp.range === 0 ? 0 : R(sp.range), c.name);
    if (t) { const f0 = t.fx.length; for (const op of sp.do) await KW.run(E, { ...x, t }, op); if (t.fx.length > f0) log(`${t.name} gains ${c.name}.`, 'play'); }
  } else if (sp.kind === 'allWithin') {
    const radius = id === 'PAL-SPL-03' ? spellRangeOf(h,id) : R(sp.range);
    const ts = helpHeroes().filter(u => dist(u, h) <= radius), f0 = ts.map(u => u.fx.length);
    for (const t of ts) for (const op of sp.do) await KW.run(E, { ...x, t }, op);
    const got = ts.filter((u, i) => u.fx.length > f0[i]); if (got.length) log(`${c.name} on ${got.map(u => u.name).join(', ')}.`, 'play');
  } else if (sp.kind === 'entangle') {
    await resolveEntangle(h, id, area, opts);
  } else if (sp.kind === 'terrain') {
    const ctr = await pick(inR(sp.range), sp.wall ? 'place the wall next to which enemy?' : 'centre on which enemy?');
    if (ctr) { const big = h.bigArea && !sp.wall ? 1 : 0; if (big) { h.bigArea = false; log('Rapid Growth: 5x5 area.', 'play'); } addTerrain(h, ctr, sp.terrain, (sp.radius || 0) + big, sp.until, sp.wall); }
  } else if (sp.kind === 'snare') await placeSnare(h, sp.range);
  else if (sp.kind === 'mark') { const t = await pick(inR(sp.range), 'mark which enemy?'); if (t) markEnemy(h, t); }
  else if (sp.kind === 'mistyStep') {
    const from = { c:h.c, r:h.r };
    h.c=mistDest.c; h.r=mistDest.r; afterMove(h,from);
    log(h.name+' teleports '+hexDist(from,h)+' spaces.', 'play');
  }
  else if (sp.kind === 'archerStep') {   // RNG-SPL-11: Teleport 3 spaces, then make a Ranged Attack
    const n = sp.teleport || 4, cells = [];
    for (let r = 1; r < GMAX.r; r++) for (let q = 0; q < GMAX.c; q++) { if (!inMap(q, r)) continue; const d = hexDist(h, { c: q, r }); if (d >= 1 && d <= n && fits(h, q, r)) cells.push({ c: q, r, cost: d }); }
    let dest = null;
    if (cells.length) {
      if (humanPicks(h)) dest = await withView(seatView(h), () => pickHex('react', { id: h.id, cells, label: c.name, n, teleport: true, cancelable: false, noAuto: true }));
      else { const foe = liveMonsters().sort((a, b) => dist(h, a) - dist(h, b))[0]; dest = foe ? cells.sort((a, b) => Math.abs(hexDist(a, foe) - 4) - Math.abs(hexDist(b, foe) - 4))[0] : cells[0]; }
    }
    if (dest && cells.some(q => q.c === dest.c && q.r === dest.r)) { const from = { c: h.c, r: h.r }; h.c = dest.c; h.r = dest.r; afterMove(h, from); log(`${h.name} casts ${c.name}: teleports ${hexDist(from, dest)} space${hexDist(from, dest) === 1 ? '' : 's'}.`, 'play'); }
    else log(`${h.name} casts ${c.name}: stays put (no space chosen).`, 'muted');
    h.attacks.unshift({ uid: uid(), kind: 'extra', label: `${c.name}: Ranged Attack`, mode: { kind: 'ranged', label: `${c.name} Ranged Attack` } });
    log(`${c.name}: ${h.name} may make a Ranged Attack now.`, 'play');
  }
  else if (sp.kind === 'shape') { addFx(h, { tough: 2, bear: true }, 'fight', h, 'Bear form'); log(`${h.name} becomes a Bear: +2 Toughness, Touch Attack +1 Damage, no spells.`, 'play'); }
  h.surge=false;h.widen=null;
  if(has(h,'L1X-005'))studioBuff(h,h,'L1X-005',{rune:true},'ownerEndNextTurn');
  if(has(h,'L1X-009') && !h.usedFight.has('reservoir') && h.spellDown.has(id) && !h.spellSpent.has(id) &&
    await askAs(h,()=>ask('Arcane Reservoir','Ready '+esc(c.name)+' now? Once per battle.',[{label:'Ready',value:true},{label:'Save it',value:false}]))){
    h.usedFight.add('reservoir');h.spellDown.delete(id);delete h.spellFlip[id];
  }
  // Archdruid: once per round, after you cast a spell, you or a hero within 3 heals 1
  if (hasMod(h, 'archdruid') && !h.usedRound.has('archdruid')) { const t = mostHurt(helpHeroes().filter(u => dist(u, h) <= 3 && u.life < u.maxLife)); if (t) { h.usedRound.add('archdruid'); healBy(h, t, 1, `Archdruid (${h.name}'s Druid ability, after casting a spell)`); } }
  if (checkEnd()) return true;
  renderTable(); return true;
}
// Studio Countercharm grants Resilience only.
// Effect-spell saves: the holder and heroes within 2 get +1 Resilience (no stack).
function countercharmHolders() {
  return liveHeroes().filter(h => !h.comp && hasFlag(h, 'countercharm'));
}
function countercharmAtkPenalty(t) {   // only the holder, only vs an enemy spell attack
  return !!(t && t.side === 'pc' && !t.comp && t.life > 0 && hasFlag(t, 'countercharm'));
}
function countercharmResBonus(t) {    // +1 once: holder, or any hero within 2 of a living holder
  if (!t || t.side !== 'pc' || t.comp || t.life <= 0) return 0;
  const hs = countercharmHolders();
  if (!hs.length) return 0;
  if (hs.some(h => h.id === t.id) || hs.some(h => hexDist(h, t) <= 2)) return 1;
  return 0;
}
function spellSaveResParts(u) {
  const parts = [['Resilience', (u && u.stats && u.stats.res) || 0]];
  if(u?.side==='pc'){
    const allies=nearbyAllies(u);
    const druid=u.comp==='stag'?compOwner(u):u;
    if(druid && has(druid,'D2-DRU-ABL-02')&&stagNear(druid))parts.push(['Wild Roots',1]);
    if(u.life<u.maxLife && has(u,'D2-BAR-EQP-02'))parts.push(['Hide Armor',1]);
    if(allies.some(t=>has(t,'L1X-010')))parts.push(['Protective Aura',1]);
    if(has(u,'D2-CLR-ABL-03'))parts.push(['Faithful',Math.min(2,allies.length)]);
  }
  if (countercharmResBonus(u)) parts.push(['Countercharm', 1]);
  return parts;
}
function formatResParts(parts) {
  return (parts || []).map(p => p[0] === 'Resilience' ? `Resilience ${p[1]}` : `${p[1] >= 0 ? '+' : ''}${p[1]} ${p[0]}`).join(' ');
}
async function heroSave(caster,target,opts){
  const result=resolveSpellSave(caster,target,opts);
  if(result.ok || target.side!=='pc' || target.comp)return result;
  const coin='D2-UNI-EQP-11';
  const retry=reroll=>resolveSpellSave(caster,target,{...opts,reroll,d6:undefined});
  if(has(target,coin) && !target.usedFight.has(coin) && await asHero(target,()=>ask('Lucky Coin','Reroll this failed save?',[{label:'Reroll',value:true},{label:'Pass',value:false}]))){
    target.usedFight.add(coin);return retry('Lucky Coin');
  }
  const aid=await offerAllyReaction(target,'studioSave','Divine Favor','Reroll the failed save?');
  return aid?retry('Divine Favor'):result;
}
function resolveSpellSave(caster, target, opts = {}) {
  const name = opts.name || 'Spell', dc = opts.dc != null ? opts.dc : ((C.areaSpells && C.areaSpells.dcBase) || 3) + ((caster && caster.stats && caster.stats.skill) || 0);
  const parts = spellSaveResParts(target).slice();
  if (caster && hasFlag(caster, 'boneWand')) parts.push(['Bone Wand', -1]);
  const res = parts.reduce((s, p) => s + p[1], 0);
  const d = opts.d6 != null ? +opts.d6 : roll((C.areaSpells && C.areaSpells.saveDie) || 6), tot = d + res, ok = tot >= dc;
  const line = `${name} save — ${target.name}: d6 ${d} + ${formatResParts(parts)} = ${tot} vs DC ${dc} → ${ok ? 'SAVED' : 'FAILED'}.`+(opts.reroll?' '+opts.reroll+' reroll.':'');
  rollEntry(target.name+' · '+name+' save',diceMath({d6:d},parts,tot,C.areaSpells?.saveDie||6)+' vs DC '+dc,
    ok?'SAVED':'FAILED',ok?'miss':'hit',opts.reroll?opts.reroll+' reroll':'',line);
  return { d, res, tot, dc, ok, parts, line };
}
// ---- v1.9 AREA SPELLS (rulebook §16, provisional; CONFIG.areaSpells) ----
// Each creature in the area rolls 1d6 + Resilience vs DC 3 + caster Skill: meet or beat = half Damage (rounded down, may be 0), fail = full Damage + effect.
const isAreaSave = id => !!(C.areaSpells?.enabled && (C.areaSpells.cards || []).includes(id) && FX[id]?.spell && spellLevelOf(id) >= (C.areaSpells.minSpellLevel || 2));
function areaShape(h, id) {
  const sp = FX[id].spell, eo = !!sp.enemiesOnly;
  // v1.10.2 chain (Chain Lightning II): a first enemy in range, then up to `jumps` more enemies, each within `within` of the one before
  if (sp.chain) return { kind: 'chain', jumps: sp.chain.jumps, within: sp.chain.within, range: capRange(spellRng(h, sp.range || RG().default)), enemiesOnly: true };
  if (sp.line) return { kind: 'line', len: sp.line, range: sp.line, enemiesOnly: eo };
  if (sp.targets === 'within') return { kind: 'self', radius: sp.within, range: 0, enemiesOnly: eo };
  return { kind: 'burst', radius: sp.area || 1, range: capRange(spellRng(h, sp.range || RG().default)), enemiesOnly: eo };
}
// chain: the enemies that can be the next link (first link: within the spell's range of the caster)
function chainNext(h, shape, ids) {
  if (ids.length >= 1 + shape.jumps) return [];
  const last = ids.length ? byId(ids[ids.length - 1]) : null;
  return liveMonsters().filter(m => !ids.includes(m.id) && (last ? hexDist(m, last) <= shape.within : (!enforce() || dist(m, h) <= shape.range)));
}
function autoChain(h, shape) {
  let best = null;
  const walk = ids => {
    const nx = chainNext(h, shape, ids);
    const life = ids.reduce((a, id) => a + byId(id).life, 0);
    if (ids.length && (!best || ids.length > best.ids.length || (ids.length === best.ids.length && life < best.life))) best = { ids: [...ids], life };
    nx.forEach(m => walk([...ids, m.id]));
  };
  walk([]);
  if (!best) return null;
  const at = { ids: best.ids }, cells = areaCellsAt(h, shape, at);
  return { at, cells, score: best.ids.length, shape };
}
function areaCellsAt(h, shape, at) {
  if (shape.kind === 'self') return hexesWithin(h, shape.radius).filter(p => !(p.c === h.c && p.r === h.r));
  if (!at) return [];
  if (shape.kind === 'chain') return (at.ids || []).map(byId).filter(u => u && u.life > 0).map(u => ({ c: u.c, r: u.r }));
  if (shape.kind === 'line') return hexLine(h, at, shape.len).filter(p => inMap(p.c, p.r));
  return hexesWithin(at, shape.radius);
}
function areaCreatures(h, cells, shape) {
  const inA = u => cells.some(p => footprint(u).some(q => p.c === q.c && p.r === q.r));   // v1.11: a Giant is hit once if the area touches any of its 7 hexes
  const foes = liveMonsters().filter(inA);
  const allies = C.areaSpells.hitsAllies && !shape?.enemiesOnly ? [...liveHeroes(), ...liveComps()].filter(u => u !== h && inA(u)) : [];   // v1.10.2: Frost Nova II / Chain Lightning II hit enemies only
  return { foes, allies, all: [...foes, ...allies] };
}
function areaDmg(h, sp) {
  if (sp.weaponAttack) { const w = heroRangedWeapon(h); return (C.combat.baseDamage || 1) + (w ? (weaponOf(w).dmg || 0) : 0); }
  return sp.dmg || 0;
}
function areaCentres(h, shape) {
  if (shape.kind === 'self') return [{ c: h.c, r: h.r }];
  return hexesWithin(h, shape.range).filter(p => hexDist(p, h) >= 1);
}
function autoArea(h, id) {
  const shape = areaShape(h, id); let best = null;
  if (shape.kind === 'chain') return autoChain(h, shape);
  for (const at of areaCentres(h, shape)) {
    const cells = areaCellsAt(h, shape, at), cr = areaCreatures(h, cells, shape), score = cr.foes.length - 1.5 * cr.allies.length;
    if (cr.foes.length && score > 0 && (!best || score > best.score)) best = { at, cells, score, shape };
  }
  return best;
}
async function chooseArea(h, id) {
  const shape = areaShape(h, id);
  if (h.control === 'npc' || !humanPicks(h)) { const a = autoArea(h, id); if (!a) log(`${CARD[id].name}: no good place for the area (it would hit no enemy, or more allies than enemies).`, 'muted'); return a; }
  const busy0 = G.busy; G.busy = true;
  try {
    const at = await pickHex('area', { h: h.id, id, shape, centres: shape.kind === 'chain' ? chainNext(h, shape, []) : areaCentres(h, shape), chain: [], at: shape.kind === 'self' ? { c: h.c, r: h.r } : null });
    if (!at) { log(`${CARD[id].name}: cancelled (nothing spent).`, 'muted'); return null; }
    const cells = areaCellsAt(h, shape, at); return { at, cells, shape };
  } finally { G.busy = busy0; }
}
async function resolveAreaSave(h, id, area) {
  const c = CARD[id], sp = FX[id].spell, cr = areaCreatures(h, area.cells, area.shape), full = areaDmg(h, sp);
  const dc = (C.areaSpells.dcBase ?? 3) + (h.stats.skill || 0), fire = isFireCard(c);
  const effects = sp.success || sp.onHit || [];
  log(`${c.name}: ${area.shape?.kind === 'chain' ? `chain of ${cr.all.length} enem${cr.all.length === 1 ? 'y' : 'ies'}` : `area of ${area.cells.length} spaces${area.shape?.enemiesOnly ? ' (enemies only)' : ''}`} — ${cr.all.length ? cr.all.map(u => u.name).join(', ') : 'nobody'} inside. Each rolls 1d6 + Resilience vs DC ${dc} (3 + ${h.name}'s Skill ${h.stats.skill}); success = half Damage${full ? '' : ' (no effect)'}.`, 'play');
  G.areaSaves = G.areaSaves || [];
  for (const u of cr.all) {
    if (u.life <= 0) continue;
    const {d,parts:rParts,res,tot,ok}=await heroSave(null,u,{name:c.name,dc});
    const dealt = ok ? Math.floor(full * (C.areaSpells.successFraction ?? 0.5)) : full;
    G.areaSaves.push({ spell: c.name, who: u.name, d, res, dc, ok, dmg: dealt, parts: rParts });
    // heroSave already logged each attempt, including retries.
    if(ok&&full>0&&!dealt)outcome(u,'block');
    if (dealt > 0) damage(u, dealt, { byHero: true, fire, save: true, crit: false, parts: [[`${c.name}${ok ? ' (saved, half)' : ''}`, dealt]] });
    if (!ok && u.life > 0) for (const op of effects) await KW.run(E, { h, t: u, card: c }, op);
    renderTable(); await sleep(Math.min(250, paceMs() * 0.2));
    if (checkEnd()) return;
  }
  for (const op of sp.after || []) await KW.run(E, { h, card: c }, op);   // v1.10.2: Frost Nova II "then you may move 1"
}
// straight hex line from a toward b, n spaces long
function hexLine(a, b, n) {
  const A = cube(a.c, a.r), B = cube(b.c, b.r), d = Math.max(1, hexDist(a, b)), out = [];
  for (let i = 1; i <= n; i++) { const f = i / d; let x = A[0] + (B[0] - A[0]) * f + 1e-6, y = A[1] + (B[1] - A[1]) * f + 1e-6, z = A[2] + (B[2] - A[2]) * f - 2e-6;
    let rx = Math.round(x), ry = Math.round(y), rz = Math.round(z); const dx = Math.abs(rx - x), dy = Math.abs(ry - y), dz = Math.abs(rz - z);
    if (dx > dy && dx > dz) rx = -ry - rz; else if (dy > dz) ry = -rx - rz; else rz = -rx - ry;
    out.push({ c: rx + (rz - (rz & 1)) / 2, r: rz }); }
  return out;
}
// Smite (Paladin) / Strike (Ranger) spells offered right after a hit, before Damage
// v1.11.1 fix: post-hit spells (Divine Smite, Ensnaring Strike…) are offered in the roll result itself, so they show in every layout (v1.11 hid the spell bar)
function smiteBtns(h, A) { const ids = A && A.d6 != null ? smiteOptions(h, A) : []; return ids.length ? `<div class="smiterow" id="smiteRow">${ids.map(id => `<button class="primary small" data-smite="${id}">⚡ ${esc(CARD[id].name)} on this hit</button>`).join('')}</div>` : ''; }
function smiteOptions(h, A) {
  if (!A || !A.hit || A.smites >= C.spells.smitesPerHit || isCompWpn(A.weapon)) return [];
  const w = A.weapon ? weaponOf(A.weapon) : null;
  return (h.spells || []).filter(id => { const sp = FX[id]?.spell; if (!sp || h.spellDown.has(id)) return false;
    if (sp.kind === 'smite') return A.kind === 'melee' && !A.spell;
    if (sp.kind === 'strike') return !!w && !A.spell && (!sp.ranged || A.kind === 'ranged');
    return false; });
}
async function castSmite(h, id) {
  const A = G.atk, sp = FX[id].spell, c = CARD[id], t = byId(A.target);
  await previewPlay(h,id,'',t);
  flipDown(h, id); A.smites = (A.smites || 0) + 1; A.played.push(c.name);
  log(`${h.name} casts ${c.name} on the hit${isOnce(id) ? ' (once per fight)' : ''}.`, 'play');
  const x = { h, A, t, card: c };
  for (const op of sp.do) { if (op[0] === 'hitDmg') await KW.run(E, x, op); else A.onHitOps.push([c, op]); }
  const w = A.weapon && weaponOf(A.weapon); if (sp.kind === 'smite' && w?.smiteDmg) A.extraDmg.push([`${CARD[A.weapon].name} (Smite)`, w.smiteDmg]);
  evalAttack(); renderTable();
}
// Paladin class card: Lay on Hands (free, heal 2 you or an adjacent hero)
async function layOnHands(h) {
  if (!(h.lohLeft > 0)) return;
  const t = await pickAlly(h, 'adj', 'Lay on Hands: heal which hero?'); if (!t) return;
  await previewPlay(h,h.classCard,'Lay on Hands',t);
  h.lohLeft--; log(`${h.name} uses Lay on Hands (${h.lohLeft} left this fight).`, 'play'); healBy(h, t, 2, `Lay on Hands (${h.name})`); renderTable();
}

// An Opening melee range: weapon reach if the game models it, otherwise adjacent (1).
function heroMeleeRange(h) {
  const reaches = (typeof weaponsOf === 'function' ? weaponsOf(h) : []).filter(id => {
    const w = weaponOf(id);
    return w && w.kind === 'melee' && (typeof usableW !== 'function' || usableW(h, id));
  }).map(id => weaponOf(id).reach || 1);
  if (reaches.length) return Math.max(...reaches);
  if (typeof noBasic === 'function' && noBasic(h)) return 0;
  return 1;
}
function anOpeningInRange(h, enemy) { return !!(h && enemy && heroMeleeRange(h) > 0 && adjacent(h, enemy)); }
// Filter for offerReaction. An Opening (anyHeroMissed) requires adjacency to the attacker, and can fire when any hero is missed.
function reactionApplies(h, id, ctx) {
  const fx = FX[id] || {};
  if (!ctx) return true;
  if (fx.meleeOnly && ctx.melee === false) return false;
  if (fx.anyHeroMissed) {
    if (ctx.melee === false) return false;
    if (ctx.attacker && !anOpeningInRange(h, ctx.attacker)) return false;
    return true;
  }
  if (fx.adjacentOnly && ctx.attacker && !adjacent(h, ctx.attacker)) return false;
  return true;
}
function discardPowerUp(h, id) {
  if (!h || !id) return false;
  const i = (h.hand || []).indexOf(id);
  if (i < 0) return false;
  h.hand.splice(i, 1);
  (h.discard = h.discard || []).push(id);
  return true;
}
function canUseReaction(h) {
  if (!h || h.comp || h.life <= 0) return false;
  return !h.reactionUsed;
}
function spendReaction(h, reason) {
  if (!h) return false;
  h.reactionUsed = reason || true;
  const b=reason ? `${h.name} reacts with ${reason}.` : `${h.name} uses a reaction.`;
  log(`${b} Available again at the start of the next turn.`, 'play', {k:'effect',b});
  if (typeof renderTable === 'function') try { renderTable(); } catch (e) {}
  return true;
}
function resetReaction(h) {
  if (!h) return;
  const was = h.reactionUsed;
  h.reactionUsed = null;
  if (was) log(`${h.name}'s reaction is available again (start of ${h.name}'s turn).`, 'muted');
}
function reactionBoxHtml(h) {
  if (!h || h.comp) return '';
  const used = !!h.reactionUsed;
  const why = used && h.reactionUsed !== true ? ` title="Used: ${esc(String(h.reactionUsed))}"` : '';
  return `<div class="react-box ${used ? 'used' : 'available'}" data-react="${h.id}"${why}>Reaction: ${used ? 'Used' : 'Available'}</div>`;
}
function reactionCardIds(h, when, ctx = {}) {
  const inHand = (h.hand || []).filter(id => {
    if (FX[id]?.when !== when) return false;
    if (when === 'reactMissed' && FX[id]?.anyHeroMissed && !ctx.forOpening) return false;
    if (when === 'reactMissed' && ctx.forOpening && !FX[id]?.anyHeroMissed) return false;
    if (reqCheck(h, id)) return false;
    return reactionApplies(h, id, ctx);
  });
  const gear = cardsOf(h).filter(id => {
    const fx = FX[id] || {};
    if (!(fx.usesReaction && (fx.when === when || fx.reactWhen === when))) return false;
    if (reqCheck(h, id)) return false;
    return reactionApplies(h, id, ctx);
  });
  return [...inHand, ...gear];
}
async function offerReaction(h, when, title, body, ctx = {}) {
  if (h.control === 'npc' && !AI_ACTOR) return asHero(h, () => offerReaction(h, when, title, body, ctx));
  if (h.life <= 0) return null;
  if (!canUseReaction(h)) return null;
  const ids = reactionCardIds(h, when, ctx);
  if (!ids.length) return null;
  const puIds = ids.filter(id => CARD[id]?.type === 'Power-up' || (h.hand || []).includes(id));
  const gearIds = ids.filter(id => !puIds.includes(id));
  if (puIds.length && !canPlay(h)) {
    // Gear can still react after all Power-up plays have been spent.
  } else {
    for (const id of puIds) {
      if (!canPlay(h)) break;
      const yes = await askAs(h, () => ask(title, `${cardImg(id, 'small')}<p>${body} Play <b>${esc(CARD[id].name)}</b>?</p>`, [{ label: `Play ${esc(CARD[id].name)}`, value: true, cls: 'primary' }, { label: 'No', value: false }]));
      if (yes) {
        await previewPlay(h,id);
        discardPowerUp(h, id); h.playsUsed++;
        spendReaction(h, CARD[id].name);
        log(`${h.name} plays ${CARD[id].name}.`, 'play');
        return id;
      }
    }
  }
  for (const id of gearIds) {
    const yes = await askAs(h, () => ask(title, `${cardImg(id, 'small')}<p>${body} Use <b>${esc(CARD[id].name)}</b>?</p>`, [{ label: `Use ${esc(CARD[id].name)}`, value: true, cls: 'primary' }, { label: 'No', value: false }]));
    if (yes) { await previewPlay(h,id); spendReaction(h, CARD[id].name); return id; }
  }
  return null;
}
// An Opening (ASN-PWR-04): resolve a normal melee attack against the attacker. Does not consume the hero's normal attack token or end the monster's turn.
async function resolveAnOpening(h, m, opt = {}) {
  if (!h || !m || h.life <= 0 || m.life <= 0) return null;
  if (!anOpeningInRange(h, m)) {
    log(`${h.name} can't use An Opening: ${m.name} is not adjacent.`, 'muted');
    return null;
  }
  const meleeIds = weaponsOf(h).filter(id => weaponOf(id)?.kind === 'melee' && usableW(h, id));
  const weapon = meleeIds.slice().sort((a, b) => ((weaponOf(b).atk || 0) + (weaponOf(b).dmg || 0)) - ((weaponOf(a).atk || 0) + (weaponOf(a).dmg || 0)))[0] || '';
  if (!weapon && typeof noBasic === 'function' && noBasic(h)) {
    log(`${h.name} has no melee attack to use with An Opening.`, 'muted');
    return null;
  }
  const prevTurn = G.turn, prevAtk = G.atk, prevBusy = G.busy;
  const idx = (G.order || []).indexOf(h.id);
  if (idx >= 0) G.turn = idx;
  G.atk = { tok: { uid: uid(), kind: 'special', label: 'An Opening', mode: { kind: 'melee', label: 'An Opening' } }, weapon, target: m.id, mods: {}, extraDmg: [], adjust: 0, critical: false, played: [], onHitOps: [], locked: false, kind: 'melee' };
  if (opt.d6 != null || opt.d6b != null || opt.d6s) {
    const A = G.atk, t = m;
    A.hiddenAtRoll = isHidden(h);
    rollAttackDice(A, t, opt); evalAttack();
    animateAttack(originOf(h, A), t, 'melee');
    heroRollEntry(h,A,'An Opening');
  } else {
    await rollHeroDice();
  }
  const A = G.atk;
  if(A&&!A.hit)missPuff(m);
  if (A && A.hit) {
    damage(m, Math.max(C.minHitDamage ?? 1, A.dmg || 0), { crit: !!A.crit, byHero: true, parts: A.dmgParts, adjust: A.adjust });
  }
  if (isHidden(h)) unconceal(h, 'attacked');
  const out = A ? { hit: !!A.hit, crit: !!A.crit, d6: A.d6, atkTotal: A.atkTotal, atkNote: formatAtkMathNote(A), dmg: A.dmg, dmgParts: A.dmgParts, weapon: A.weapon, line: G.log && G.log[0] && G.log[0].msg } : null;
  G.atk = prevAtk; G.turn = prevTurn; G.busy = prevBusy;
  if (typeof checkEnd === 'function') checkEnd();
  renderTable();
  return out;
}

// Offer An Opening to every eligible holder in seat order (G.heroes). More than one may react. Single-use / discarded on play.
async function offerAnOpeningReactions(attacker, missed, melee) {
  const played = [];
  if (!melee || !attacker || !missed || missed.comp) return played;
  for (const holder of (G.heroes || []).filter(x => x && !x.comp && x.life > 0)) {
    if (attacker.life <= 0) break;
    if (!(holder.hand || []).includes('ASN-PWR-04') || !canPlay(holder) || !anOpeningInRange(holder, attacker)) continue;
    const id = await offerReaction(holder, 'reactMissed', `${esc(attacker.name)} missed ${esc(missed.name)}.`, holder === missed ? '' : `${esc(holder.name)} is within melee range of ${esc(attacker.name)}.`, { melee: true, attacker, target: missed, forOpening: true });
    if (id) {
      for (const op of FX[id].do || []) await KW.run(E, { h: holder, t: attacker, card: CARD[id] }, op);
      played.push(holder.name);
    }
  }
  return played;
}
// ---- v1.5 reactions when an enemy moves next to a hero (Misty Step, Zephyr Step, Blink Reflex, Repulse, Vine Snare) ----
async function glaiveAttack(h, m) {
  if (!h || !m || h.life <= 0 || m.life <= 0) return null;
  const bw = cardsOf(h).filter(id => FX[id]?.weapon?.kind === 'melee').sort((a, b) => ((FX[b].weapon.reach || 1) - (FX[a].weapon.reach || 1)) || ((FX[b].weapon.atk || 0) - (FX[a].weapon.atk || 0)))[0] || 'WAR-EQP-14';
  const A = { tok: { mode: { kind: 'melee' } }, weapon: bw, kind: 'melee', mods: {}, played: [], target: m.id };
  A.parts=attackParts(h,A); const atk = A.parts.reduce((s, p) => s + p[1], 0); A.atkTotal = atk; rollAttackDice(A, m);
  const r = A.d6, mt = effTough(m), ok = r + atk >= mt, rc = ok && r >= (C.combat.critOn || 6);
  attackRollEntry(h,m,'Glaive',A,A.parts,mt,ok,rc);
  if (ok) { const n = C.combat.baseDamage + (rc ? C.combat.critBonusDamage || 0 : 0), parts = [['Glaive', C.combat.baseDamage]]; if (rc && C.combat.critBonusDamage) parts.push(['Critical', C.combat.critBonusDamage]); damage(m, n, { crit: rc, byHero: true, parts }); }
  else missPuff(m);
  return { hit: ok, crit: rc };
}
async function resolveMoveReactions(m, prev) {
  if (!m || m.life <= 0 || (G && G.noMoveReactions)) return;
  const path = (typeof WALK !== 'undefined' && WALK[m.id] && WALK[m.id].length >= 2) ? WALK[m.id] : [prev || { c: m.c, r: m.r }, { c: m.c, r: m.r }];
  let stoppedAt = null;
  for (let i = 1; i < path.length; i++) {
    const from = path[i - 1], to = path[i];
    m.c = to.c; m.r = to.r;
    for (const h of liveHeroes().filter(x => !x.comp && x.life > 0)) {
      if (m.life <= 0) return;
      const enteredAdj = adjacent(h, to) && hexDist(h, from) > 1;
      if(enteredAdj && h.style==='Warrior' && canUseReaction(h) &&
        await asHero(h,()=>ask('Hold the Line','Stop '+esc(m.name)+' here?',[{label:'Stop',value:true},{label:'Pass',value:false}]))){
        await previewPlay(h,h.classCard,'Hold the Line',m); spendReaction(h,'Hold the Line');stoppedAt=i;break;
      }
      if (enteredAdj && canUseReaction(h) && (h.hand || []).includes('FTR-PWR-11') && canPlay(h)) {
        const id = await offerReaction(h, 'reactEnterAdjacent', `${esc(m.name)} moves next to ${esc(h.name)}.`, 'Hold the Line:');
        if (id) {
          for (const op of FX[id].do || []) await KW.run(E, { h, m, t: m, card: CARD[id] }, op);
          stoppedAt = i;
          break;
        }
      }
    }
    if (stoppedAt != null) break;
    if (m.life <= 0) return;
  }
  if (stoppedAt != null) {
    if (typeof WALK !== 'undefined' && WALK[m.id]) WALK[m.id] = path.slice(0, stoppedAt + 1);
    const p2 = path[stoppedAt];
    m.c = p2.c; m.r = p2.r;
    m.moveLeft = 0;
  }
}
async function monsterMoved(m, prev) {
  if (m.life <= 0) return;
  await resolveMoveReactions(m, prev);
  if (m.life <= 0) return;
  for (const h of liveHeroes().filter(x => adjacent(x, m) && hexDist(x, prev) > 1)) {
    if (m.life <= 0 || !adjacent(h, m)) break;
    await asHero(h, async () => {
      // reaction spells (including v1.21 Misty Step which works on your turn OR as an adjacent Reaction)
      for (const id of (h.spells || []).filter(id => (FX[id]?.spell?.kind === 'reaction' || FX[id]?.spell?.kind === 'mistyStep') && FX[id].spell.on === 'adjacent' && !h.spellDown.has(id))) {
        const sp = FX[id].spell;
        if (sp.usesReaction !== false && !canUseReaction(h)) continue;
        if (await ask(`${esc(m.name)} moves next to ${esc(h.name)}`, `${cardImg(id, 'small')}<p>Cast <b>${esc(CARD[id].name)}</b> (reaction, ${sp.teleport ? 'Teleport' : 'move'} ${sp.move})?</p>`, [{ label: `Cast ${esc(CARD[id].name)}`, value: true, cls: 'primary' }, { label: 'No', value: false }])) {
          await previewPlay(h,id); flipDown(h, id); if (sp.usesReaction !== false) spendReaction(h, CARD[id].name); log(`${h.name} casts ${CARD[id].name} (reaction).`, 'play'); await reactMove(h, sp.move, sp.teleport, CARD[id].name); return;
        }
      }
      // ability (Blink Reflex)
      const ab = cardsOf(h).find(id => FX[id]?.reactAdjacent && !usedOnce(h, id + ':ra', FX[id].reactAdjacent.per));
      if (ab && await ask(CARD[ab].name, `${esc(m.name)} moved next to ${esc(h.name)}. Move up to ${FX[ab].reactAdjacent.move} spaces now?`, [{ label: 'Move away', value: true, cls: 'primary' }, { label: 'Stay', value: false }])) {
        markUsed(h, ab + ':ra', FX[ab].reactAdjacent.per); log(`${h.name}: ${CARD[ab].name}.`, 'play'); await reactMove(h, FX[ab].reactAdjacent.move, false, CARD[ab].name); return;
      }
      // power-ups
      const pu = await offerReaction(h, 'reactAdjacent', `${esc(m.name)} moves next to ${esc(h.name)}!`, '');
      if (pu) for (const op of FX[pu].do) await KW.run(E, { h, t: m, card: CARD[pu] }, op);
    });
  }
  renderTable();
}
// reaction move (Misty Step, Zephyr Step, Blink Reflex, Sidestep...). v1.9 USER: a human player picks the space from the
// highlighted reachable hexes (drag the token or click a hex; "Pick for me" = the old automatic choice). Computer-played heroes auto-place.
function reactCells(h, n, teleport) {
  if (teleport) return allHexes().filter(p => inMap(p.c,p.r) && hexDist(h,p)>0 && hexDist(h,p)<=n && fits(h,p.c,p.r))
    .map(p => ({...p,cost:hexDist(h,p)}));
  const save = { fm: h.freeMove, ml: h.moveLeft, tp: h.teleportMove };
  h.freeMove = 0; h.moveLeft = 0; h.teleportMove = !!teleport;
  const cells = cellsOf(reachable(h, n)).filter(p => p.cost > 0);
  h.freeMove = save.fm; h.moveLeft = save.ml; h.teleportMove = save.tp;
  return cells;
}
const humanPicks = h => h.control !== 'npc' && C.spells.reactionMoveAuto !== true && C.enforceMoveAndRange !== false;   // M2: a remote player's map picks use the automatic choice (M3: on their device)
function pickHex(kind, data) { if (MP.routePick) { const p = MP.routePick(kind, data); if (p) return p; }   // M3: a remote player's hero picks on that player's device
  return new Promise(res => { PICK[kind] = { ...data, res }; renderTable(); }); }
function endPick(kind, v) { const P = PICK[kind]; if (!P) return; PICK[kind] = null; P.res(v); }
// v1.19 (user 12/12): spells pick their enemy target by clicking it on the map (like a melee attack). Range is already applied to `list`.
// A remote player's hero keeps the name list, because that prompt is routed to the player's own device.
const mapPickOK = who => !!who && who.side === 'pc' && who.control !== 'npc' && !AI_ACTOR && C.spellClickTargeting !== false && !(MP.active && MP.isRemoteHero && MP.isRemoteHero(who));
function pickOnMap(title, list, max, who) {
  return new Promise(res => { PICK.unit = { title, ids: list.map(u => u.id), max, chosen: [], who: who && who.id, res }; renderTable(); });
}
function unitPickClick(u) {
  const P = PICK.unit; if (!P || !u) return false;
  if (!P.ids.includes(u.id)) { const h = byId(P.who); toast(`${u.name} isn't a legal target${h && enforce() ? ` (out of Range, or hidden from ${h.name})` : ''}: click a highlighted enemy.`); return true; }
  const i = P.chosen.indexOf(u.id);
  if (i >= 0) P.chosen.splice(i, 1); else P.chosen.push(u.id);
  if (P.chosen.length >= P.max) { PICK.unit = null; P.res(P.chosen.map(byId)); } else renderTable();
  return true;
}
function unitPickAuto() { const P = PICK.unit; if (!P) return; const h = byId(P.who), l = P.ids.map(byId).filter(Boolean).sort((a, b) => a.life - b.life || (h ? dist(h, a) - dist(h, b) : 0)); PICK.unit = null; P.res(l.slice(0, P.max)); }
function unitPickDone() { const P = PICK.unit; if (!P || !P.chosen.length) return; PICK.unit = null; P.res(P.chosen.map(byId)); }
async function reactMove(h, n, teleport, label = 'Reaction move') {
  const cells = reactCells(h, n, teleport);
  const auto = () => cells.slice().sort((a, b) => nearMon(b) - nearMon(a) || a.cost - b.cost)[0];
  if (!cells.length) { log(`${h.name} has nowhere to move.`, 'muted'); return; }
  let best;
  if (humanPicks(h)) {
    log(`${label}: ${h.name}'s player picks a space (highlighted, up to ${n}).`, 'muted');
    best = await withView(seatView(h), () => pickHex('react', { id: h.id, cells, label, n, teleport: !!teleport, auto: auto() }));
    if (!best) best = auto();
  } else best = auto();
  const d = hexDist(h, best); const from = { c: h.c, r: h.r }; h.c = best.c; h.r = best.r; afterMove(h, from);
  log(`${h.name} ${teleport ? 'Teleports' : 'moves'} ${d} space${d > 1 ? 's' : ''} away (counts as a Disengage).`, 'play');
}

// ---- NPC cards: attacks + abilities (David's NPC deck; readings in CONFIG.npc are OPEN) ----
// =====================================================================
// v1.8 NPC ENGINE. Attack options come from David's npc_deck.xlsx v0.4 (main attack + Attack 2: type, range, modifier,
// Damage, area, uses); keyword abilities are parsed from the Ability column ("Regenerate 2 (...)", "Multiattack 2",
// "Unbreakable 3"...); NPC_FX (effects.js) adds the per-card rules text (area shape, uses, crit riders, Legendary Actions).
// Rules: rules/npc_levels_v0.1.md + rulebook §15 (Malcom), all OPEN placeholders unless the user approved them.
// =====================================================================
function parseNpcAbility(s) {
  const raw = String(s), head = raw.split(/[:(]/)[0].trim(), mm = head.match(/^(.*?)\s+(\d+)$/);
  const name = mm ? mm[1] : head, n = mm ? +mm[2] : null, base = window.NPC_ABILITIES[name];
  if (!base) return { name: raw, def: { badge: raw, auto: false, note: 'Not automated (apply by hand).' } };
  const def = JSON.parse(JSON.stringify(base));
  if (n != null) ['regenerate', 'multiattack', 'menace', 'unbreakable', 'ownPool'].forEach(k => { if (def[k] != null) def[k] = n; });
  if (n != null && !/\d\)?$/.test(def.badge)) def.badge += ' ' + n;
  if (raw !== name) def.note = `${raw}. ${def.note || ''}`;
  return { name, def };
}
function npcAttackOptions(name, nc) {
  const fx = (nc && window.NPC_FX[nc.id]) || {}, out = [];
  const fin = (o, extra) => { o = { atk: 0, dmg: C.combat.baseDamage, ...o, ...(extra || {}) };
    o.melee = !!o.melee; o.ranged = !o.melee; o.range = o.melee ? 1 : (o.range || 1);
    if (!o.melee && RG().npcs && o.area !== 'cone' && o.area !== 'burst' && o.area !== 'engaged') o.range = capRange(RG().default);   // v1.10 user rule: NPC ranged/spell attacks Range 5 too
    if (o.noDamage) o.dmg = 0; if (o.dmg === 0) o.noDamage = true; return o; };
  if (nc) {
    const k = nc.attackKind || 'melee';
    out.push(fin({ key: 'main', name: nc.attackName || 'Attack', kind: k, melee: k === 'melee', spell: k === 'spell', range: k === 'melee' ? 1 : nc.range, dmg: nc.attackDamage ?? C.combat.baseDamage, type: nc.attackType || '', src: 'sheet' }, fx.main));
    const a2 = nc.attack2;
    if (a2 && !a2.none && !a2.primary) {
      const o = { key: 'alt', name: a2.name, kind: a2.kind, melee: !!a2.melee, spell: !!a2.spell, range: a2.range || 3, atk: a2.atk || 0, dmg: a2.dmg ?? C.combat.baseDamage, type: a2.type || '', poison: a2.poison, push: a2.push, src: 'sheet' };
      if (a2.area && !(fx.alt && fx.alt.area)) { o.area = a2.burst ? 'burst' : a2.melee ? 'engaged' : 'targetPlus'; o.radius = a2.burst || 1; }
      out.push(fin(o, fx.alt));
    }
  } else out.push(fin({ key: 'main', name: 'Attack', kind: 'melee', melee: true }));
  if (nc && nc.attack3 && !nc.attack3.none) { const a3 = nc.attack3, o = { key: 'alt2', name: a3.name, kind: a3.kind, melee: !!a3.melee, spell: !!a3.spell, range: a3.range || 3, atk: a3.atk || 0, dmg: a3.dmg ?? C.combat.baseDamage, type: a3.type || '', src: 'sheet' }; out.push(fin(o, fx.alt2)); }
  if (out.length < 2 && !(nc && nc.attack2)) { const D = C.npcRangedDraft || {}, d = D[name] || D[nc?.name];
    if (d) out.push(fin({ key: 'alt', name: d.name, kind: d.kind || 'ranged', spell: d.kind === 'spell', range: d.range || 3, atk: d.atk || 0, type: d.type || '', src: 'draft (OPEN)' })); }
  return out;
}
const npcModes = m => m.atks || [];
const modeRange = mo => mo.area === 'burst' ? mo.radius : mo.melee ? 1 : mo.range;
const modeOK = (mo, d) => mo.melee ? d === 1 : d <= modeRange(mo);
function modeReady(m, mo) {
  const u = mo.uses; if (!u) return true;
  if (u.flip) return m.flipLeft?.[mo.key] == null;
  if (u.perFight) return (m.usesLeft?.[mo.key] ?? u.perFight) > 0;
  if (u.recharge) return !m.recharging?.[mo.key];
  return true;
}
const modeUseText = (m, mo) => !mo.uses ? '' : mo.uses.flip ? (modeReady(m, mo) ? 'Flip ' + mo.uses.flip + ' · ready' : 'ready in ' + (m.flipLeft[mo.key] + 1) + ' turns') : mo.uses.perFight ? `${m.usesLeft?.[mo.key] ?? mo.uses.perFight}/${mo.uses.perFight} left` : m.recharging?.[mo.key] ? `recharging (${mo.uses.recharge.join('-')})` : 'ready';
function spendMode(m, mo) {
  const u = mo.uses; if (!u) return;
  m.usesLeft = m.usesLeft || {}; m.recharging = m.recharging || {};
  if (u.flip) {
    (m.flipLeft ||= {})[mo.key] = Math.max(0, u.flip + (C.spells?.flipCountdownOffset ?? 0));
    log(`${m.name}: ${mo.name} flips face down (Flip ${u.flip}).`, 'muted');
  }
  if (u.perFight) { m.usesLeft[mo.key] = (m.usesLeft[mo.key] ?? u.perFight) - 1; log(`${m.name}: ${mo.name} ${m.usesLeft[mo.key]} of ${u.perFight} left this fight.`, 'muted'); }
  if (u.recharge) { m.recharging[mo.key] = true; log(`${m.name}'s ${mo.name} is used — it recharges on a d6 of ${u.recharge.join('-')} at the start of its turn.`, 'muted'); }
}
// Facing is the selected hero. Centre-to-centre angle ≤30° on either side;
// range uses the nearest occupied hex, including the Giant dragon's footprint.
function coneContains(m, aim, x, range) {
  if (dist(m, x) < 1 || dist(m, x) > range) return false;
  const a = cube(m.c, m.r), b = cube(aim.c, aim.r), c = cube(x.c, x.r);
  const v = b.map((n,i) => n-a[i]), w = c.map((n,i) => n-a[i]);
  const dot = (u,v) => u.reduce((s,n,i) => s+n*v[i],0);
  const d = dot(v,w);
  return d > 0 && 4*d*d >= 3*dot(v,v)*dot(w,w);
}
function animateBreath(m, aim, mode) {
  const p = centerOf(m), q = centerOf(aim);
  if (!p || !q || !document.body.animate) return 0;
  const dx = q.x-p.x, dy = q.y-p.y;
  const a = hexPx(m.c,m.r), b = hexPx(aim.c,aim.r);
  const scale = Math.hypot(dx,dy) / Math.hypot(b.x-a.x,b.y-a.y);
  const len = scale * HW * (mode.range + (isGiant(m) ? 1 : 0));
  const flame = document.createElement('div'), ms = animMs()*1.8;
  flame.className = 'fx-breath';
  Object.assign(flame.style, {
    position:'absolute', left:p.x+'px', top:(p.y-len/Math.sqrt(3))+'px',
    width:len+'px', height:(2*len/Math.sqrt(3))+'px', transformOrigin:'0 50%',
    clipPath:'polygon(0 50%,100% 0,100% 100%)', pointerEvents:'none',
    background:'radial-gradient(ellipse 102% 82% at 0% 50%, #fffde0 6%, #ffd233 37%, #ff6c00ee 68%, #ea210078 90%, transparent)',
  });
  fxLayer().appendChild(flame);
  const angle = Math.atan2(dy,dx);
  const frames = [[.02,.3],[.82,1],[1,.95],[1.05,0]].map(([k,opacity]) => ({
    opacity, transform: `rotate(${angle}rad) scale(${k})`
  }));
  flame.animate(frames,{ duration:ms, easing:'ease-out' }).onfinish = () => flame.remove();
  setTimeout(() => flame.remove(),ms+400);
  return ms;
}
// heroes an area option hits (one roll per hero). Down heroes are skipped (CONFIG.npc.areaHitsDown, OPEN).
function areaTargets(m, mo, h) {
  const pool = legalMonsterTargets(m).filter(x => C.npc.areaHitsDown || x.life > 0);
  if (mo.area === 'burst') return pool.filter(x => dist(m, x) <= mo.radius);
  if (mo.area === 'engaged') return pool.filter(x => adjacent(m, x));
  if (!h || !pool.includes(h)) return [];
  if (mo.area === 'cone') return h.life>0 && coneContains(m,h,h,mo.range) ? pool.filter(x => x.life>0 && coneContains(m,h,x,mo.range)) : [];
  if (mo.area === 'targetPlus') return [h, ...pool.filter(x => x !== h && dist(x, h) <= mo.radius)];
  if (mo.area === 'chain') return [h, ...pool.filter(x => x !== h && dist(x, h) <= mo.radius).sort((a, b) => a.life - b.life).slice(0, mo.extra || 1)];
  return [h];
}
// Auto DM option choice: an area option that hits 2+ heroes (3+ when it deals no Damage), Brew Flask on an unpoisoned hero
// at range, then melee if adjacent, then the ranged option with the most Damage.
function npcModeFor(m, h, key) {
  const ms = npcModes(m); if (key) return ms.find(x => x.key === key) || ms[0];
  if (!h) return null;
  if (npcAbil(m, 'sequence')) { const mo = ms[(m.attacksMade || 0) % ms.length]; if (mo && modeReady(m, mo) && modeOK(mo, dist(m, h))) return mo; }   // v1.18 'AND' (Archmage): its attacks are used in card order
  const d = dist(m, h), ok = ms.filter(x => modeReady(m, x) && modeOK(x, d));
  if (h.life > 0) {
    const area = ok.filter(x => x.area && areaTargets(m, x, h).length >= (x.noDamage ? 3 : 2)).sort((a, b) => areaTargets(m, b, h).length - areaTargets(m, a, h).length)[0];
    if (area) return area;
    const flask = ok.find(x => x.noDamage && x.poison && !x.area && !(h.poison > 0) && d > 1);
    if (flask) return flask;
  }
  const plain = ok.filter(x => !x.noDamage && (!x.area || areaTargets(m, x, h).includes(h)));
  return plain.find(x => x.melee && !x.area) || plain.filter(x => !x.melee).sort((a, b) => b.dmg - a.dmg)[0] || plain[0] || null;
}
const npcMaxRange = m => Math.max(1, ...npcModes(m).filter(x => modeReady(m, x)).map(modeRange));
const npcAnyRanged = m => npcModes(m).some(x => !x.melee && modeReady(m, x));
const npcRanged = m => m.atkKind !== 'melee';
function npcAbil(m, key) { for (const a of Object.values(m.abil || {})) if (a[key] != null) return a[key]; return null; }
function npcHas(m, key) { return npcAbil(m, key) != null; }
function npcTurnStart(u) {
  entangleRecheck(u);
  dazeRecheck(u);
  u.moved = false; u.blinking = false; u.dashed = false; u.attacked = false; u.attacksMade = 0;
  u.attacksLeft = npcAbil(u, 'multiattack') || 1;
  // Same timing as tickSpellFlips: skip N owner turns, ready the following turn.
  for (const mo of npcModes(u)) if (mo.uses?.flip && u.flipLeft?.[mo.key] != null) {
    if (u.flipLeft[mo.key] <= 0) {
      delete u.flipLeft[mo.key];
      log(`${u.name}: ${mo.name} flips face up.`, 'play');
    } else u.flipLeft[mo.key]--;
  }
  for (const mo of npcModes(u)) if (mo.uses?.recharge && u.recharging?.[mo.key]) {
    const d = roll(6);
    const ready=mo.uses.recharge.includes(d);
    if(ready)u.recharging[mo.key]=false;
    rollEntry(u.name+' · '+mo.name,'d6 '+d+' · needs '+mo.uses.recharge.join(' or '),ready?'RECHARGED':'NO RECHARGE',ready?'play':'muted');
  }
  const rg = npcAbil(u, 'regenerate'); // after poison (CONFIG.npc.regenerateAfterPoison, OPEN); never revives
  if (rg && u.life >= 1 && u.life < u.maxLife) {
    if (u.regenStopAt === u.turnCount) log(`${u.name} can't Regenerate this turn (it took a Critical or Fire hit since its last turn).`, 'play');
    else gainLife(u, rg, `Regenerate ${rg} (${u.name}'s card ability, start of its turn)`);
  }
  const own = npcAbil(u, 'ownPool'); if (own) { u.laLeft = own; u.laTick = null; }
  if (u.la && !own && G.laRound !== G.round) { G.laRound = G.round; G.laPool = laPoolSize(); G.laDamaging = 0; log(`Legendary pool refreshed: ${G.laPool} (start of ${u.name}'s turn, the first Legendary NPC this round).`, 'muted'); }
}
// Menace N (L3 boss): at the start of its turn every standing hero within 1 takes N Damage (no roll)
function npcMenace(u) {
  const n = npcAbil(u, 'menace'); if (!n || u.life <= 0) return;
  const ts = liveHeroes().filter(x => adjacent(x, u)); if (!ts.length) return;
  log(`Menace ${n} (${u.name}): every hero within 1 takes ${n} Damage (not an attack, no roll).`, 'play');
  ts.forEach(x => dmgNoRoll(x, n, 'Menace'));
}
function canBlink(m) {
  const b = npcAbil(m, 'blink'); if (!b || m.life <= 0) return false;
  if (b.per === 'fight' && m.usedFight.has('blink')) return false;
  if (m.moved || m.attacked || m.attacksMade) return false;   // "at the start of its turn"
  return !C.npc.blinkOnlyIfEngaged || engaged(m);
}
function blinkHexes(m, n0) {
  const n = n0 || npcAbil(m, 'blink')?.teleport || 3, out = [];
  for (let r = 1; r <= GMAX.r; r++) for (let c = 0; c <= GMAX.c; c++) { const d = hexDist(m, { c, r }); if (d >= 1 && d <= n && inMap(c, r) && !occupied(c, r, m)) out.push({ c, r }); }
  return out;
}
function blinkTo(m, to) {
  const n = npcAbil(m, 'blink')?.teleport || 3;
  if (hexDist(m, to) > n) return `Blink: Teleport up to ${n} spaces.`;
  if (occupied(to.c, to.r, m) || !inMap(to.c, to.r)) return 'Blink: pick an empty space.';
  const d = hexDist(m, to);
  m.c = to.c; m.r = to.r; m.blinking = false; m.usedFight.add('blink');
  log(`${m.name} Blinks: Teleports ${d} space${d === 1 ? '' : 's'} (Teleport ${n}, once per fight; counts as a Disengage).`, 'play');
  if (!C.npc.blinkKeepsTurn) m.moveLeft = 0;
  return null;
}
// why m can't attack h right now (null = legal)
function monsterCanAttack(m, h) {
  if (!h) return 'No target.';
  if (h.dead) return 'Dead.';
  if (h.life <= 0 && !isDownHero(h)) return 'Down.';
  if (isHidden(h)) return 'Hidden';
  const d = dist(m, h);
  if (!enforce()) return null;
  if (npcModes(m).some(x => modeReady(m, x) && modeOK(x, d))) return null;
  const mr = npcMaxRange(m); return mr > 1 ? `${d} sp — out of Range ${mr}` : `${d} sp — not adjacent`;
}
function legalMonsterTargets(m) {
  return [...liveHeroes(), ...G.heroes.filter(isDownHero), ...(C.spells.companionsTargetable ? liveComps() : [])].filter(h => canSee(m, h));
}
// ---- Legendary Actions (Malcom, npc_levels §2 / rulebook §15, OPEN) ----
const standingTargetsFor = m => legalMonsterTargets(m).filter(x => x.life > 0);
const laPoolSize = () => G.heroes.length >= C.legendary.bigPartyMin ? C.legendary.bigParty : C.legendary.smallParty;
// v1.18: distance from a hero to where m WOULD stand on cell p (a Giant's footprint makes 'next to' two cells from its centre)
const cdist = (m, p, h) => hexDist({ c: p.c, r: p.r, size: m.size, side: m.side }, h);
function laMode(la) { return { key: 'la', name: la.name, melee: !!la.melee, ranged: !la.melee, spell: !!la.spell, range: la.melee ? 1 : RG().npcs ? capRange(RG().default) : (la.range || 1), atk: 0, dmg: la.dmg ?? 1, push: la.push, prone: la.prone, noDamage: la.dmg === 0, legendary: true }; }
// can m use its Legendary Action now, and how (Auto DM picks the first legal use)
function laPlan(m) {
  const la = m.la; if (!la || m.life <= 0) return null;
  const standing = legalMonsterTargets(m).filter(x => x.life > 0);
  if (la.kind === 'attack') { const mo = laMode(la), ts = standing.filter(x => modeOK(mo, dist(m, x)));
    return ts.length ? { targets: ts.sort((a, b) => (npcHas(m, 'predator') ? effTough(a) - effTough(b) : 0) || a.life - b.life) } : null; }
  if (la.kind === 'resCheckSkip') { const ts = standing.filter(x => !x.comp).sort((a, b) => a.life - b.life); return ts.length ? { targets: ts, t: ts[0] } : null; }
  if (la.kind === 'pushEngaged' || la.kind === 'brimstone') { const ts = liveHeroes().filter(x => adjacent(x, m)); return ts.length ? { targets: ts } : null; }
  if (la.kind === 'teleport' && !la.engage) { if (!engaged(m)) return null; const h = pickTarget(m) || standing[0]; const spot = h && rangedSpot(m, h, blinkHexes(m, la.n).map(p => ({ ...p, cost: 0 })), m.range);
    return spot && Math.min(...liveHeroes().map(x => hexDist(spot, x))) > 1 ? { spot } : null; }
  if (la.kind === 'teleport' && la.engage) { if (engaged(m)) return null;
    const cells = blinkHexes(m, la.n); const ts = standing.filter(x => !x.comp).sort((a, b) => (npcHas(m, 'predator') ? effTough(a) - effTough(b) : 0) || a.life - b.life);
    for (const h of ts) { const spot = cells.find(p => cdist(m, p, h) === 1); if (spot) return { spot, h }; } return null; }
  if (la.kind === 'move') { if (engaged(m)) return null; const reach = reachable(m, la.n), cells = cellsOf(reach).filter(p => p.cost > 0);
    const ts = standing.sort((a, b) => (npcHas(m, 'predator') ? effTough(a) - effTough(b) : 0) || a.life - b.life);
    for (const h of ts) { const spot = cells.filter(p => cdist(m, p, h) === 1).sort((a, b) => a.cost - b.cost)[0]; if (spot) return { spot, h, reach }; } return null; }
  if (la.kind === 'orders') {
    for (const a of liveMonsters().filter(x => x !== m && dist(x, m) <= (la.range || 4) && !engaged(x) && effSpeed(x) > 0)) {
      const reach = reachable(a, effSpeed(a)), cells = cellsOf(reach).filter(p => p.cost > 0);
      const spot = cells.filter(p => liveHeroes().some(h => hexDist(p, h) === 1)).sort((x, y) => x.cost - y.cost)[0];
      if (spot) return { ally: a, spot, reach };
    }
    return null;
  }
  return null;
}
function laAvailable(m) {
  if(m.fx.some(f=>f.silenced))return false;
  if (!m.la || m.life <= 0 || G.over) return false;
  if (npcAbil(m, 'ownPool')) return (m.laLeft ?? npcAbil(m, 'ownPool')) > 0 && m.laTick !== G.tick;
  if (!(G.laPool > 0)) return false;
  return !(m.la.damaging && (G.laDamaging || 0) >= C.legendary.maxDamagingPerRound);
}
// v1.10 FULL DM CONTROL: the human DM picks the Legendary Action target, and places Teleports / Swoops / Orders on highlighted hexes
async function laHumanChoice(m, plan, own, hero) {
  const la = m.la, opts = la.kind === 'attack' ? plan.targets.map(x => ({ label: `${esc(la.name)} → ${esc(x.name)}`, value: x.id, cls: 'primary' })) : [{ label: `Use ${esc(la.name)}`, value: 'use', cls: 'primary' }];
  const v = await ask(`⚡ Legendary Action: ${esc(m.name)}`, `${m.card && CARD[m.card] ? cardImg(m.card, 'small') : ''}<p>End of ${esc(hero.name)}'s turn. <b>${esc(la.name)}</b>: ${esc(la.text)}.</p>
    <p class="muted small">${own ? `Own pool (Legendary ${npcAbil(m, 'ownPool')}): ${m.laLeft ?? npcAbil(m, 'ownPool')} left this round.` : `Shared pool: ${G.laPool} of ${laPoolSize()} left (refreshes at the first Legendary NPC's turn); max ${C.legendary.maxDamagingPerRound} damaging per round.`} ${la.kind === 'teleport' || la.kind === 'move' || la.kind === 'orders' ? 'You place the move on the map next (highlighted hexes; "Pick for me" = the automatic choice).' : ''}</p>`,
    [...opts, { label: 'Skip', value: 'skip' }], 'la-modal');
  if (v === 'skip' || v == null) { log(`${m.name} doesn't use a Legendary Action (Human DM skipped).`, 'muted'); return null; }
  if (la.kind === 'attack') return { t: byId(v) };
  const nextTo = p => liveHeroes().filter(x => hexDist(p, x) === 1).sort((a, b) => a.life - b.life)[0] || null;
  if (la.kind === 'teleport') {
    const cells = blinkHexes(m, la.n).filter(p => la.engage ? liveHeroes().some(x => hexDist(p, x) === 1) : Math.min(...liveHeroes().map(x => hexDist(p, x))) > 1).map(p => ({ ...p, cost: hexDist(m, p) }));
    if (!cells.length) return { plan: {} };
    const spot = await pickHex('react', { id: m.id, cells, label: `${la.name} (Legendary Action)`, n: la.n, teleport: true, auto: plan.spot }) || plan.spot;
    return { plan: { spot, h: la.engage ? nextTo(spot) : null } };
  }
  if (la.kind === 'move') {
    const reach = reachable(m, la.n), cells = cellsOf(reach).filter(p => p.cost > 0);
    const spot = await pickHex('react', { id: m.id, cells, label: `${la.name} (Legendary Action)`, n: la.n, teleport: false, auto: plan.spot }) || plan.spot;
    return { plan: { spot: cells.find(p => p.c === spot.c && p.r === spot.r) || plan.spot, reach, h: nextTo(spot) } };
  }
  if (la.kind === 'orders') {
    const allies = liveMonsters().filter(x => x !== m && dist(x, m) <= (la.range || 4) && !engaged(x) && effSpeed(x) > 0);
    const aid = allies.length > 1 ? await ask(`⚡ ${esc(la.name)}: which NPC moves?`, `<p>Pick one NPC within ${la.range || 4} of ${esc(m.name)}.</p>`, allies.map(x => ({ label: esc(x.name), value: x.id, cls: x === plan.ally ? 'primary' : '' }))) : allies[0]?.id;
    const a = byId(aid) || plan.ally, reach = reachable(a, effSpeed(a)), cells = cellsOf(reach).filter(p => p.cost > 0);
    const spot = await pickHex('react', { id: a.id, cells, label: `${la.name}: move ${a.name}`, n: effSpeed(a), teleport: false, auto: a === plan.ally ? plan.spot : cells[0] }) || cells[0];
    return { plan: { ally: a, reach, spot: cells.find(p => p.c === spot.c && p.r === spot.r) || spot } };
  }
  return {};
}
async function doLegendary(m, plan, t) {
  const la = m.la, own = !!npcAbil(m, 'ownPool');
  await previewPlay(m,m.card,la.name,t);
  if (own) { m.laLeft = (m.laLeft ?? npcAbil(m, 'ownPool')) - 1; m.laTick = G.tick; }
  else { G.laPool--; if (la.damaging) G.laDamaging = (G.laDamaging || 0) + 1; }
  (G.laUsed = G.laUsed || []).push({ round: G.round, who: m.name, name: la.name, mode: G.dmMode });
  log(`⚡ Legendary Action — ${m.name}: ${la.name} (${la.text}). ${own ? `Own pool: ${m.laLeft} left` : `Pool: ${G.laPool} left`}.`, 'play');
  m.flashLA = Date.now(); narrate('legendary', { a: m, w: la.name });
  if (la.kind === 'attack') { const tg = t || plan.targets[0]; HOLD.n++; await resolveNpcAttack(m, tg, laMode(la), { legendary: true }); releaseHold(); }
  else if (la.kind === 'pushEngaged') plan.targets.forEach(x => pushUnit(m, x, la.push || 1, 1));
  else if (la.kind === 'brimstone') { plan.targets.forEach(x => dmgNoRoll(x, la.dmg || 1, 'Brimstone')); await flushAfterDamage(); }
  else if (la.kind === 'teleport') { const adjOrigin = la.adjDmg ? liveHeroes().filter(x => adjacent(x, m)) : []; const d = hexDist(m, plan.spot); m.c = plan.spot.c; m.r = plan.spot.r; log(`${m.name} Teleports ${d} space${d === 1 ? '' : 's'}${plan.h ? ` next to ${plan.h.name}` : ' away from melee'}${G.dmMode === 'human' ? ' (placed by the DM)' : ' (placed automatically, OPEN)'}.`, 'play');
    for (const x of adjOrigin) dmgNoRoll(x, la.adjDmg, la.name);   // Archmage: heroes adjacent when it teleports take 2 Damage (no roll)
    if (la.thenAttack) { const tg = standingTargetsFor(m).sort((a, b) => a.life - b.life)[0]; const mo = npcModes(m).find(x => x.key === 'main' && !x.melee) || npcModes(m).find(x => !x.melee) || npcModes(m)[0]; if (tg && mo && modeOK(mo, dist(m, tg))) { HOLD.n++; await resolveNpcAttack(m, tg, mo, { legendary: true }); releaseHold(); } }
    await flushAfterDamage(); }
  else if (la.kind === 'move') { const prev = { c: m.c, r: m.r }; walkNpc(m, pathTo(plan.reach, m, plan.spot)); log(`${m.name} Swoops ${plan.spot.cost} space${plan.spot.cost === 1 ? '' : 's'}${plan.h ? ` next to ${plan.h.name}` : ''}.`, 'play'); await monsterMoved(m, prev);
    if (la.check != null) { const tg = liveHeroes().filter(x => adjacent(x, m)).sort((a, b) => a.life - b.life)[0]; if (tg) { const r = await heroSave(null, tg, { name: la.name, dc: la.check, d6: la.forceD6 }); if (!r.ok) { addFx(tg, { speedZero: true, held: true, grabbedBy: m.id }, 'ownerNextTurn', m, `Grappled (${m.name})`); log(`${tg.name} is Grappled by ${m.name}: it can't move until the start of ${m.name}'s next turn (stand-in for the new Grappled rule, Malcom OPEN).`, 'play'); } } } }
  else if (la.kind === 'resCheckSkip') { const tg = (plan.t || plan.targets?.[0]); if (tg) { const r = await heroSave(null, tg, { name: la.name, dc: la.check, d6: la.forceD6 }); if (!r.ok) { KW.OPS.stunFull(E, { h: m, t: tg }); log(`${tg.name} loses its next turn (${la.name}).`, 'play'); } } }
  else if (la.kind === 'orders') { const a = plan.ally, prev = { c: a.c, r: a.r }; walkNpc(a, pathTo(plan.reach, a, plan.spot)); log(`Orders: ${a.name} moves ${plan.spot.cost} space${plan.spot.cost === 1 ? '' : 's'} (no attack).`, 'play'); await monsterMoved(a, prev); }
  renderTable();
}
// the Legendary window: at the end of each hero's turn, at most one shared-pool Legendary Action and one own-pool one
async function legendaryWindow(hero) {
  const users = liveMonsters().filter(m => m.la); if (!users.length) return;
  let shared = false;
  for (const m of users) {
    if (G.over || m.life <= 0) continue;
    const own = !!npcAbil(m, 'ownPool'); if (!own && shared) continue;
    if (!laAvailable(m)) continue;
    const plan = laPlan(m); if (!plan) continue;
    let t = null;
    if (G.dmMode === 'human') { const r = await askAs('dm', () => withView({ kind: 'dm' }, () => laHumanChoice(m, plan, own, hero))); if (!r) continue; t = r.t; Object.assign(plan, r.plan || {}); }
    await doLegendary(m, plan, t);
    if (!own) shared = true;
    if (checkEnd()) return;
  }
}
// ---- Fog Cloud (Swamp Witch, once per fight) ----
const fogCloudReady = m => !!npcAbil(m, 'fogCloud') && !m.usedFight.has('fogCloud') && m.life > 0;
function useFogCloud(m) {
  const f = npcAbil(m, 'fogCloud'); m.usedFight.add('fogCloud');
  addTerrain(m, m, 'fog', f.radius || 1, 'ownerNextTurn');
  log(`${m.name} casts Fog Cloud (once per fight): Fog in its space and every space within ${f.radius || 1} until its next turn (ranged attacks into or out of Fog get -2).`, 'play');
}
const fogWanted = m => fogCloudReady(m) && liveHeroes().some(x => { const r = heroReach(x); return r.ranged && r.n >= 3 && dist(x, m) <= r.n + effSpeed(x); });
// ---- Bloodied (Elder Treant) ----
function checkBloodied(t) {
  const b = npcAbil(t, 'bloodied'); if (!b || t.bloodiedDone || t.life <= 0 || t.life > Math.floor(t.maxLife / 2)) return;
  t.bloodiedDone = true; t.usesLeft = {}; t.recharging = {};
  log(`${t.name} is Bloodied (${t.life}/${t.maxLife}): its once-per-fight and recharge options are ready again.`, 'play');
  const call = b.call; if (!call) return;
  const T = MON[call.kind]; if (!T) return;
  const have = G.monsters.filter(x => x.kind === call.kind).length, n = call.n;
  const spots = hexesWithin(t, 2).filter(p => !occupied(p.c, p.r) && hexDist(p, t) >= 1).sort((a, b) => hexDist(a, t) - hexDist(b, t));
  let at = G.order.indexOf(t.id); const made = [];
  for (let i = 0; i < n && spots.length; i++) {
    const u = makeMonster(T, G.monsters.length, have + i + 1); const p = spots.shift();
    u.c = p.c; u.r = p.r; u.ep = 0; u.called = true; u.initRoll = t.initRoll; u.initDie = t.initDie;
    G.monsters.push(u); G.order.splice(++at, 0, u.id); made.push(u.name);
  }
  if(!made.length){log(`Bloodied: no room for reinforcements near ${t.name}.`, "muted");return;}
  log(`Bloodied: ${t.name} Calls ${made.join(' and ')} (within 2, acting right after it; no EP).`, 'play');
}
// reaction power-ups any hero may play for a hero within the card's range (Ironbark, Sacred Shield, Regrowth, Intercept, Counter-Shot)
async function offerAllyReaction(target, when, title, body, extra = {}) {
  for (const x of liveHeroes()) {
    if (!canUseReaction(x)) continue;
    const ids = x.hand.filter(id => FX[id]?.when === when && dist(x, target) <= (FX[id].range ?? 0) && !((extra.notSelf || FX[id].notSelf) && x === target) && !reqCheck(x, id));
    if (!ids.length || !canPlay(x)) continue;
    const id = await asHero(x, async () => {
      for (const id of ids) {
        const yes = await ask(title, `${cardImg(id, 'small')}<p>${body} ${esc(x.name)}: play <b>${esc(CARD[id].name)}</b>${x !== target ? ` for ${esc(target.name)}` : ''}?</p>`, [{ label: `Play ${esc(CARD[id].name)}`, value: true, cls: 'primary' }, { label: 'No', value: false }]);
        if (yes) { await previewPlay(x,id,'',target); discardPowerUp(x, id); x.playsUsed++; spendReaction(x, CARD[id].name); log(`${x.name} plays ${CARD[id].name}.`, 'play'); return id; }
      }
      return null;
    });
    if (id) return { x, id };
  }
  return null;
}
// a hero's quick ranged shot outside its own turn (Counter-Shot)
async function counterShot(h, m) {
  if (!m || m.life <= 0) return;
  const w = heroRangedWeapon(h); if (!w) return;
  const A = { tok: { mode: {} }, weapon: w, kind: 'ranged', mods: {}, played: [], extraDmg: [], target: m.id };
  const parts=attackParts(h,A), atk = parts.reduce((s, p) => s + p[1], 0), d = roll(6), t = effTough(m), ok = d + atk >= t;
  attackRollEntry(h,m,'Counter-Shot',{d6:d},parts,t,ok,false);
  if (ok) dmgNoRoll(m, C.combat.baseDamage + (weaponOf(w).dmg || 0), 'Counter-Shot');
}
// v1.10 USER RULE (CONFIG.npcScaling): Level 1 NPCs get a flat +1 to attack rolls when the party level is 2 or 3
const partyLevelG = () => Math.max(1, ...(G?.heroes || []).map(h => h.level || 1));
function npcScaleAtk(m) {
  const S = C.npcScaling; if (!S || !m || m.side === 'pc') return 0;
  return (m.level || 1) === S.npcLevel && S.partyLevels.includes(partyLevelG()) ? S.atkBonus : 0;
}
// one NPC attack roll against one target (area options call this once per hero; Legendary attacks too)
async function offerCuttingWords(m, parts, ctx = {}) {
  const range = (C.cuttingWords && C.cuttingWords.range) || 5;
  for (const holder of liveHeroes().filter(x => !x.comp && x.life > 0)) {
    if (!(holder.hand || []).includes('BRD-PWR-01') || !canPlay(holder) || !canUseReaction(holder)) continue;
    if (dist(holder, m) > range) continue;
    const id = await offerReaction(holder, 'reactAttackRoll', `Before ${esc(m.name)} rolls against ${esc(ctx.target?.name || 'a hero')}:`, `${esc(holder.name)} is within ${range}: impose -2?`, { attacker: m, target: ctx.target });
    if (id) {
      parts.push(['Cutting Words', -2]);
      // offerReaction already discarded and spent the reaction
      return id;
    }
  }
  return null;
}
// One passive penalty per enemy spell roll, even with several holders.
function offerManaCharm(m, parts) {
  if (!liveHeroes().some(x => hasFlag(x, 'manaCharm'))) return null;
  parts.push(['Mana Charm', -1]);
  return 'WIZ-EQP-11';
}
// v1.18 Pack Hunter (NPC-14, user-locked 12/6): another creature of the pack (npcAbil packKinds) is next to the target hero
function packOK(m, h) { const kinds = npcAbil(m, 'packKinds'); return liveMonsters().some(o => o !== m && adjacent(o, h) && (!kinds || kinds.includes(o.kind))); }
function applyLeatherArmor(h,mode,parts) {
  if (!mode.melee && !mode.spell && has(h,'D2-UNI-EQP-06')) parts.push(['Leather Armor',-1]);
}
function addChampionAura(attacker, parts) {
  for (const source of G.monsters) {
    if (source === attacker || source.life <= 0) continue;
    const aura = npcAbil(source, 'aura');
    if (aura?.atk && aura.kinds.includes(attacker.kind) && dist(source, attacker) <= aura.radius) {
      parts.push(['Champion aura', aura.atk]);
      return;
    }
  }
}
async function resolveNpcAttack(m, h, mode, opt = {}) {
  const ranged = !mode.melee, melee = !!mode.melee;
  const R = { hit: false, cancel: false, survive: false, reduce: 0 };
  // a Down hero: the attack roll is made as usual; a hit counts as 1 of the 3 hits that kill (no Damage, no reactions)
  if (isDownHero(h)) {
    const parts = [['Attack', m.stats.atk]]; if (npcScaleAtk(m)) parts.push([C.npcScaling.label, npcScaleAtk(m)]); for(const f of m.fx||[])if(typeof f.atk==='number'&&f.atk)parts.push([f.label||'Effect',f.atk]); if (mode.atk) parts.push([mode.name, mode.atk]);
    addChampionAura(m, parts);
    applyLeatherArmor(h,mode,parts);
    const rollA = { kind: melee ? 'melee' : 'ranged' }; rollAttackDice(rollA, h, opt); const d = rollA.d6;
    const tot = d + parts.reduce((a, p) => a + p[1], 0), tough = effTough(h), hit = tot >= tough;
    attackRollEntry(m,h,mode.name,rollA,parts,tough,hit,false,'','Down');
    renderTable(); const travel = mode.area === 'cone' ? 0 : animateAttack(m, h, mode.spell ? 'spell' : ranged ? 'ranged' : 'melee'); { const b0 = G.busy; G.busy = true; await sleep(Math.min(travel, animMs() * 1.6)); G.busy = b0; }
    if (hit) downHit(h, m); else missPuff(h);
    renderTable(); return { hit, crit: false };
  }
  // reaction: "when an enemy chooses you as the target, before it rolls" (Smoke Bomb)
  const sb = await offerReaction(h, 'reactTargeted', `${esc(m.name)} targets ${esc(h.name)}!`, 'Before it rolls:');
  if (sb) { for (const op of FX[sb].do) await KW.run(E, { h, R, card: CARD[sb] }, op); if (R.cancel) { log(`${m.name}'s attack is cancelled.`, 'play'); renderTable(); return { hit: false }; } }
  // ally reactions before the roll: Intercept (Paladin), Counter-Shot (Ranger)
  if (!h.comp) {
    const ar = await offerAllyReaction(h, 'reactAllyTargeted', `${esc(m.name)} attacks ${esc(h.name)}!`, 'Before it rolls:', { notSelf: true });
    if (ar) for (const op of FX[ar.id].do) await KW.run(E, { h: ar.x, m, R, card: CARD[ar.id] }, op);
    if (m.life <= 0) { log(`${m.name} is down before it can attack.`, 'play'); renderTable(); return { hit: false }; }
    if (R.intercept) { const p = R.intercept, spot = neighbors(h.c, h.r).filter(q => !occupied(q.c, q.r, p)).sort((a, b) => hexDist(a, m) - hexDist(b, m))[0];
      if (spot) { p.c = spot.c; p.r = spot.r; } log(`${p.name} Intercepts: moves next to ${h.name} and becomes the target.`, 'play'); h = p;
      if (enforce() && !mode.area && !modeOK(mode, dist(m, h))) { log(`${m.name} can no longer reach ${h.name}.`, 'muted'); renderTable(); return { hit: false }; } }
  }
  if (mode.save || mode.kind === 'save' || mode.vs === 'res') {
    const dc = mode.dc != null ? mode.dc : ((C.areaSpells && C.areaSpells.dcBase) || 3) + (m.stats.skill || 0);
    const sv = await heroSave(m, h, { name: mode.name, dc });
    renderTable();
    return { hit: !sv.ok, save: sv };
  }
  const rollA = { kind: melee ? 'melee' : 'ranged' }; let tough = effTough(h); const life0 = h.life; HOLD.n++;
  if (R.toughBonus) { tough += R.toughBonus; log(`${h.name} gets +${R.toughBonus} Toughness against this attack (${tough})${C.openQuestions?.reactionIgnoresToughCap ? ' (reaction, ignores the L1 cap)' : ''}.`, 'play'); }
  if (h.fx.some(f => f.toughVsTaunted) && dist(m, h) <= 3) { tough += 1; log(`Taunt: ${h.name} gets +1 Toughness against ${m.name} (${tough}).`, 'play'); }
  // v1.16: Kite Shield is always-on +1 Toughness to you and an adjacent hero (no once-per-round Block). Paladin Block is unchanged.
  if (ranged && G.heroes.some(p => p.life > 0 && hasFlag(p, 'auraRanged') && dist(p, h) <= 2)) tough += 1; // Aura of Protection
  const parts = [['Attack', m.stats.atk]];
  if (npcScaleAtk(m)) parts.push([C.npcScaling.label, npcScaleAtk(m)]);
  for(const f of m.fx||[])if(typeof f.atk==='number'&&f.atk)parts.push([f.label||'Effect',f.atk]);
  const ch = m.fx.find(f => f.challengedBy); if (ch && ch.challengedBy !== h.id) parts.push(['Challenged', C.spells.challengedAtkPenalty]);
  if (fxSum(h, 'atkVsMe')) parts.push([h.fx.filter(f => f.atkVsMe).map(f => f.label).join(', '), fxSum(h, 'atkVsMe')]);
  if (melee && modSum(h, 'meleeAtkVsMe')) parts.push(['Dodge / shield', modSum(h, 'meleeAtkVsMe')]);
  if (melee && fxSum(h, 'looseVsMe')) parts.push(['Loose It (open to melee)', fxSum(h, 'looseVsMe')]);
  if (mode.atk) parts.push([mode.name, mode.atk]);
  if (npcAbil(m, 'packHunter') && packOK(m, h)) parts.push(['Pack Hunter', npcAbil(m, 'packHunter')]);
  addChampionAura(m, parts);
  if (ranged && !mode.area && engaged(m)) parts.push(['Close Quarters', mode.spell ? C.npc.spellCloseQuarters : (C.npc.rangedCloseQuarters ?? -1)]);
  if (ranged && !engaged(h) && modSum(h, 'rangedAtkVsMeIfNotEngaged')) parts.push(["Ranger's Cloak", modSum(h, 'rangedAtkVsMeIfNotEngaged')]);
  if (ranged && modSum(h, 'rangedAtkVsMe')) parts.push(['Cloak / ring', modSum(h, 'rangedAtkVsMe')]);
  if (ranged && (terrainAt(m)?.type === 'fog' || terrainAt(h)?.type === 'fog')) parts.push(['Fog', -2]);
  const ot = terrainAt(m); if (ot && (ot.type === 'overgrowth' || ot.type === 'thorns') && hasMod(byId(ot.owner) || {}, 'overgrowthAtk')) parts.push(['Overgrowth Mastery', -1]);
  if(ranged && !mode.spell && has(h,'L1X-002'))tough++;
  applyLeatherArmor(h,mode,parts);
  if(dist(m,h)>=3 && has(h,'D2-RNG-EQP-03'))tough++;
  if(m.fx.some(f=>f.challenge && f.challenge!==h.id))parts.push(['Challenge',-2]);
  await offerCuttingWords(m, parts, { target: h, melee, ranged, spell: !!mode.spell });
  if (mode.spell) await offerManaCharm(m, parts);
  rollAttackDice(rollA, h, opt); const d = rollA.d6;
  const tot = () => d + parts.reduce((a, p) => a + p[1], 0);
  if (!opt.area) retainEffects(m,f => f.until !== 'nextAttack');
  const natCrit = d >= C.npc.critOn;
  R.hit = natCrit || tot() >= tough;
  const rolledHit=R.hit;
  const crit = R.hit && natCrit;
  const how=opt.legendary?'Legendary':mode.area?'Area':mode.spell?'Spell':'';
  const attackEntry=attackRollEntry(m,h,mode.name,rollA,parts,tough,R.hit,crit,'',how);
  renderTable(); const travel = mode.area === 'cone' ? 0 : animateAttack(m, h, mode.spell ? 'spell' : ranged ? 'ranged' : 'melee'); { const b0 = G.busy; G.busy = true; await sleep(Math.min(travel, animMs() * 1.6)); G.busy = b0; }
  // Shield (Wizard reaction spell): +2 Toughness against this attack
  if (R.hit && !h.comp && canUseReaction(h)) for (const id of h.spells.filter(id => FX[id]?.spell?.kind === 'reaction' && FX[id].spell.on === 'hit' && !h.spellDown.has(id))) {
    if (await asHero(h, () => ask(`${esc(h.name)} is hit!`, `${cardImg(id, 'small')}<p>Cast <b>${esc(CARD[id].name)}</b> (+${FX[id].spell.tough} Toughness against this attack)?</p>`, [{ label: `Cast ${esc(CARD[id].name)}`, value: true, cls: 'primary' }, { label: 'No', value: false }]))) {
      await previewPlay(h,id); flipDown(h, id); spendReaction(h, CARD[id].name); tough += FX[id].spell.tough; R.hit = tot() >= tough;
      log(`${h.name} casts ${CARD[id].name}: Toughness ${tough} → ${R.hit ? 'still a HIT' : 'the attack MISSES'}.`, 'play',{b:h.name+' · '+CARD[id].name+' · '+tot()+' vs Toughness '+tough+' → '+(R.hit?'HIT':'MISS')}); break; }
  }
  if (R.hit) { const ev = await offerReaction(h, 'reactHit', `${esc(h.name)} is hit!`, 'The attack hits.');
    if (ev) { const x = { h, R, card: CARD[ev] }; R.hit = true; let cancelled = false; for (const op of FX[ev].do) { if (op[0] === 'cancelHit') cancelled = true; else await KW.run(E, x, op); } if (cancelled) { R.hit = false; R.negated = true; R.stoppedBy=CARD[ev].name; log(`${CARD[ev].name}: the attack misses instead — ${h.name} takes no Damage.`, 'play'); } } }
  if (R.hit) { const ar = await offerAllyReaction(h, 'reactAllyHit', `${esc(h.name)} is hit!`, 'The attack hits.');
    if (ar) { if(["L1X-019","D2-UNI-PWR-08","DRU-PWR-08"].includes(ar.id))R.minDamage=0; const x = { h: ar.x, t: h, R, card: CARD[ar.id] }; for (const op of FX[ar.id].do) { if (op[0] === 'cancelHit') { R.hit = false; R.stoppedBy=CARD[ar.id].name; log(`${CARD[ar.id].name}: that hit deals no Damage.`, 'play'); } else await KW.run(E, x, op); } } }

  if (R.hit && !mode.noDamage && !h.comp) {
    const bd = await offerReaction(h, 'reactBeforeDamage', `${esc(h.name)} is hit!`, 'Before Damage:',{attacker:m,melee});
    if (bd) { if(bd==='FTR-PWR-06'){R.sidestepped=true;R.minDamage=0;} if(bd==='WAR-EQP-06')R.minDamage=0; const x = { h, m, R, card: CARD[bd] }; for (const op of FX[bd].do || []) await KW.run(E, x, op); }
  }
  if (R.hit && !mode.noDamage && !C.v114) {
    const blocker = [h, ...liveHeroes().filter(x => x !== h && adjacent(x, h))].find(x => cardsOf(x).some(id => FX[id]?.shield === 'kite') && !x.blockUsed);
    if (blocker) {
      blocker.blockUsed = true; const need = hasFlag(blocker, 'shieldExpert') ? 4 : 5, b = roll(6);
      rollEntry(blocker.name+' · Kite Shield','d6 '+b+' vs '+need+'+',b>=need?'BLOCKED':'FAILED',b>=need?'play':'miss');
      if(b>=need)R.hit=false;
    }
  }
  if (R.negated) R.hit = false;   // v1.19: a hit that a reaction negated (Arcane Shield) can never deal Damage later in the sequence
  if(rolledHit&&!R.hit){
    const note=h.name+' avoids '+m.name+'’s hit'+(R.stoppedBy?' with '+R.stoppedBy:'')+'.';
    attackEntry.dice.result+=' → BLOCKED';
    attackEntry.dice.note=[attackEntry.dice.note,note].filter(Boolean).join(' · ');
    attackEntry.b+=' '+note;
    attackEntry.msg+=' '+note;
    attackEntry.cls='miss';
  }
  if (R.hit) {
    let dmg = mode.noDamage ? 0 : (mode.dmg ?? C.combat.baseDamage);
    const cd = crit ? npcAbil(m, 'crit') : null;
    const dmgParts = dmg > 0 ? [[mode.name || 'Hit', mode.dmg ?? C.combat.baseDamage]] : [], dmgMit = [];
    if (dmg > 0) {
      if (crit && C.combat.critBonusDamage) { dmg += C.combat.critBonusDamage; dmgParts.push(['Critical', C.combat.critBonusDamage]); log(`Critical hit: +${C.combat.critBonusDamage} Damage (user rule).`, 'play'); }
      if (cd?.dmg && C.npc.brutalStacksWithCrit !== false) { dmg += cd.dmg; dmgParts.push(['Brutal', cd.dmg]); log(`Brutal: Critical hit, +${cd.dmg} Damage (stacks with the Critical +1 — OPEN).`, 'play'); }
      if (npcAbil(m, 'cheapShot') && !G.acted.has(h.id) && current() !== h && !h.comp) { const cs = npcAbil(m, 'cheapShot'); dmg += cs; dmgParts.push(['Cheap Shot', cs]); log(`Cheap Shot: ${h.name} is Off Guard (hasn't acted this round, OPEN) — +${cs} Damage.`, 'play'); }
      if (npcAbil(m, 'packDmg') && packOK(m, h)) { const pd = npcAbil(m, 'packDmg'); dmg += pd; dmgParts.push(['Pack Hunter', pd]); log(`Pack Hunter: ${h.name} is next to another ${m.kind} — +${pd} Damage.`, 'play'); }
      if (isRaging(h)) { dmg += 1; dmgParts.push(['Raging (vs you)', 1]); }
    }
    const minD = (R.minDamage != null) ? R.minDamage : (C.minHitDamage ?? 1);   // Brace (Q96): min 0; otherwise a hit deals at least 1
    if (dmg > minD && hasFlag(h, 'plate') && !h.plateUsed) { h.plateUsed = true; dmg = Math.max(minD, dmg - 1); dmgMit.push(['Plate Armor', -1]); log(`${h.name}'s Plate Armor reduces the Damage by 1 (to ${dmg}${minD ? `; a hit always deals at least ${minD}` : ''}).`, 'muted'); }
    if (melee && !h.comp) { const sd = await offerReaction(h, 'reactMeleeHitMe', `${esc(m.name)}'s melee attack hits ${esc(h.name)}.`, ''); if (sd) for (const op of FX[sd].do) await KW.run(E, { h, R, card: CARD[sd] }, op); }
    if (R.reduce && dmg > minD) { const d0 = dmg; dmg = Math.max(minD, dmg - R.reduce); dmgMit.push(['Reduced', dmg - d0]); log(`Damage reduced by ${d0 - dmg}${minD ? ` (a hit always deals at least ${minD})` : ' (minimum 0)' }.`, 'play'); }
    else if (R.reduce && dmg > 0 && dmg <= minD) log(`The reduction does nothing: a hit always deals at least ${minD} Damage (user rule).`, 'muted');
    if(dmg>0 && crit && await offerAllyReaction(h,'studioCrit','Reprieve','Prevent critical damage?'))dmg=0;
    if(dmg>0)for(const p of nearbyAllies(h).filter(p=>canUseReaction(p))){
      const guardian=has(p,'WAR-ABL-04');
      if(!guardian&&p.style!=='Paladin')continue;
      const name=guardian?'Guardian':'Intercede';
      if(await asHero(p,()=>ask(name,'Protect '+esc(h.name)+'? Take '+(guardian?dmg:1)+' damage.',[{label:'Protect',value:true},{label:'Pass',value:false}]))){
        await previewPlay(p,guardian?'WAR-ABL-04':p.classCard,name,h); spendReaction(p,name);damage(p,guardian?dmg:1,{why:name});dmg=guardian?0:dmg-1;break;
      }
    }
    if(dmg>0)for(const p of nearbyAllies(h)){
      const id='L1X-035';
      if(!p.spells.includes(id)||p.spellDown.has(id)||!canUseReaction(p))continue;
      if(await askAs(p,()=>ask('Sunward Guard','Take '+Math.max(0,dmg-1)+' damage in place of '+esc(h.name)+'?',[{label:'Guard',value:true},{label:'Pass',value:false}]))){
        await previewPlay(p,id,'',h); spendReaction(p,CARD[id].name);flipDown(p,id);damage(p,Math.max(0,dmg-1),{why:'Sunward Guard'});dmg=0;break;
      }
    }
    if (dmg > 0 && h.side==='pc') dmg=protectHero(h,dmg,crit,dmgMit);
    if (dmg > 0 && h.life - dmg <= 0 && !h.comp) {
      let saved = await offerReaction(h, 'reactDrop', `${esc(h.name)} would drop to 0 Life!`, '');
      if (!saved) { const ar = await offerAllyReaction(h, 'reactAllyDrop', `${esc(h.name)} would drop to 0 Life!`, '', { notSelf: true }); if (ar) saved = ar.id; }
      if (saved) { h.life = Math.min(h.life, 1); if (h.life < 1) gainLife(h, 1, CARD[saved].name); dmg = 0; unhide(h, 'took a hit'); log(`${h.name} stays at 1 Life (${CARD[saved].name}).`, 'play'); }
      else { const wt = liveHeroes().find(x => cardsOf(x).some(id => FX[id]?.worldTree) && dist(x, h) <= 3 && !x.usedFight.has('worldTree'));
        if (wt) { wt.usedFight.add('worldTree'); h.life = 1; if (G.lifeSeen) G.lifeSeen[h.id] = Math.max(G.lifeSeen[h.id] ?? 1, 1); dmg = 0; log(`World Tree Seed (${wt.name}): ${h.name} stays at 1 Life and heals 1.`, 'play'); gainLife(h, 1, `World Tree Seed (${wt.name})`); } }
    }
    if(!dmg&&!mode.noDamage&&mode.dmg!==0)damageCue(h,life0,crit,dmgMit);
    if (dmg > 0) { const dealt = damage(h, dmg, { protectionApplied:true, crit, fire: !!mode.fire, src: m, parts: dmgParts, mitigations: dmgMit }); m.hurtTick = G.tick;
      if(dealt && m.life && await offerAllyReaction(h,'studioJudgment','Judgment','Retaliate for 1 damage?',{notSelf:true}))dmgNoRoll(m,1,'Judgment');
      if(dealt && h.life>0 && studioRound(h,'D2-ASN-EQP-03'))await studioMove(h,1,'Smoke Cloak');
      await flushAfterDamage();
      // Healing Word (Druid reaction spell): a hero within 3 heals 1 afterwards
      if (h.life > 0 && !h.comp) for (const x of liveHeroes()) { const id = (x.spells || []).find(id => FX[id]?.spell?.on === 'allyDamaged' && !x.spellDown.has(id) && dist(x, h) <= FX[id].spell.range);
        if (id && canUseReaction(x) && await asHero(x, () => ask('Healing Word?', `${esc(h.name)} took Damage. ${esc(x.name)}: cast <b>${esc(CARD[id].name)}</b> (heal ${FX[id].spell.heal})?`, [{ label: `Cast ${esc(CARD[id].name)}`, value: true, cls: 'primary' }, { label: 'No', value: false }]))) { await previewPlay(x,id,'',h); flipDown(x, id); spendReaction(x, CARD[id].name); log(`${x.name} casts ${CARD[id].name} (reaction).`, 'play'); healBy(x, h, FX[id].spell.heal, `${CARD[id].name} (${x.name})`); break; } }
      if (mode.drain && m.life > 0) gainLife(m, mode.drain, `Drain (${m.name}'s ${mode.name} hit)`);
    }
    if (h.life > 0) {
      const pz = npcAbil(m, 'hit')?.atkDebuff;   // v1.7 Pounce (David v0.1.3, OPEN): a hit gives the target -1 Attack until the end of its next turn (no stacking)
      if (pz && !opt.legendary) { h.fx = h.fx.filter(f => !f.pounce); addFx(h, { atk: pz, pounce: true }, 'bearerEndNextTurn', m, `Pounced ${pz} Attack`); log(`Pounce: ${h.name} gets ${pz} Attack until the end of ${h.name}'s next turn (${m.name}).`, 'play'); narrate('cond', { t: h, cond: 'pounced', by: m }); }
      if (cd?.poison && mode.key === 'main') { log('Dirty Blade: Critical hit.', 'play'); poison(h, cd.poison, m); }
      if (crit && mode.critPoison) { log(`${mode.name}: Critical hit — Poisoned ${mode.critPoison}.`, 'play'); poison(h, mode.critPoison, m); }
      if (crit && cd?.weaken) weaken(h, m, `Takedown (${m.name})`);
      if (crit && cd?.prone) { log(`Takedown: Critical hit — ${h.name} is knocked Prone.`, 'play'); applyProne(h, m); }
      if (mode.poison) poison(h, mode.poison, m);
      if (mode.push) pushUnit(m, h, mode.push, 1);
      if (mode.prone && h.life > 0) { log(`${m.name}'s ${mode.name}: ${h.name} is knocked Prone.`, 'play'); applyProne(h, m); }
    }
  } else if (h.life > 0 && !h.comp) {
    await asHero(h, () => fireTriggers(h, 'enemyMissedMe', { t: m }));
    const ex = await offerReaction(h, 'reactMissed', `${esc(m.name)} missed ${esc(h.name)}.`, '', { melee, attacker: m });
    if (ex) for (const op of FX[ex].do || []) await KW.run(E, { h, t: m, card: CARD[ex] }, op);
    await offerAnOpeningReactions(m, h, melee);
  }
  if(R.sidestepped && h.life>0) await studioMove(h,1,'Sidestep');
  // after a melee attack against you resolves (Tumble)
  if (melee && !h.comp && h.life > 0) { const tb = await offerReaction(h, 'reactMeleeResolved', `${esc(m.name)}'s attack on ${esc(h.name)} resolved.`, '');
    if (tb) for (const op of FX[tb].do) await KW.run(E, { h, card: CARD[tb] }, op); }
  if (h.control === 'npc' && h.freeMove > 0 && h.life > 0 && !h.comp) { aiStepAway(h); h.freeMove = 0; }
  // v1.19 Shield of Protection (PAL-EQP-14): once per round, when an enemy misses you with a melee attack, an adjacent hero heals 1 Life
  if (!R.hit && !R.negated && melee && !h.comp && h.life > 0 && has(h,'PAL-EQP-14') && !h.usedRound.has('shieldProt')) {
    const ht = mostHurt(helpHeroes().filter(u => u !== h && adjacent(u, h) && u.life < u.maxLife));
    if (ht) { h.usedRound.add('shieldProt'); heal(ht, 1, `Shield of Protection (${h.name}'s shield, after ${m.name}'s melee attack missed)`); }
  }
  if(!R.hit){
    if(rolledHit)outcome(h,'block',0,crit);else missPuff(h);
  }
  narrate('attack', { a: m, t: h, hit: R.hit, dmg: Math.max(0, life0 - h.life), crit, w: mode.name, ranged });
  releaseHold();
  renderTable();
  return { hit: R.hit, crit };
}
// v1.18: an area option that is a Resilience check, not an attack roll (Flame Thrower, Fireball, Hellfire, Lightning Bolt): 1d6 + the hero's Resilience vs the DC; a fail takes the Damage
async function npcAreaCheck(m, t, mode) {
  const dc = mode.check === 'skill' ? 3 + (m.stats.skill || 0) : +mode.check;
  const r = await heroSave(null, t, { name: mode.name, dc, d6: mode.forceD6 });
  if (!r.ok && mode.dmg > 0) { dmgNoRoll(t, mode.dmg, mode.name, { fire: !!mode.fire }); await flushAfterDamage(); }
  return r;
}
// one NPC attack action (Multiattack N gives N of these per turn). key = 'main' / 'alt' / a mode object; no key = Auto DM choice.
function tauntTarget(m, candidates) {
  const id=m.fx.find(f=>f.taunter)?.taunter;
  return id && candidates.find(t=>t.id===id && t.life>0);
}
async function monsterAttack(m, h, key) {
  const forced=tauntTarget(m,legalMonsterTargets(m));
  if(forced && forced!==h && !monsterCanAttack(m,forced) && npcModeFor(m,forced)){
    log(esc(m.name)+' must attack '+esc(forced.name)+' (Taunt).','muted');
    return;
  }
  let mode = key && typeof key === 'object' ? key : npcModeFor(m, h, key);
  if (!mode || !modeReady(m, mode) || (mode.area === 'cone' && !areaTargets(m,mode,h).length)
      || (!mode.area && enforce() && (!h || !modeOK(mode,dist(m,h))))) {
    if (key) toast('Attack unavailable. Check the target, range and cooldown.');
    return false;
  }
  if (!m.skipNextAttack && !m.stunned) await previewPlay(m,m.card,mode.name,mode.area?null:h);
  if (!m.attacked && !(m.attacksLeft > 0)) m.attacksLeft = 1;
  m.attacksLeft = Math.max(0, m.attacksLeft - 1); m.attacked = m.attacksLeft <= 0; m.attacksMade = (m.attacksMade || 0) + 1;
  if(m.skipNextAttack){delete m.skipNextAttack;delete m.dazeSource;conditionMessage(m.name+' loses an attack. Daze ends.');renderTable();return;}
  if (m.stunned) { m.stunned = false; conditionMessage(m.name+' is no longer stunned.'); m.attacksLeft = 0; m.attacked = true; log(`${m.name} can't attack this turn (stunned).`, 'muted'); renderTable(); return; }
  m.lastMode = mode.key;
  if (mode.area) {
    const ts = areaTargets(m, mode, h);
    if (!ts.length) { log(`${m.name}'s ${mode.name} has no hero in its area.`, 'muted'); renderTable(); return; }
    spendMode(m, mode);
    if(mode.area==='cone'){
      const busy=G.busy;G.busy=true;
      try{await sleep(animateAttack(m,h,'dragonBreath'));}finally{G.busy=busy;}
    }
    log(`${m.name} uses ${mode.name} (${mode.area === 'cone' ? `${mode.range}-hex cone toward ${h.name}` : mode.area === 'burst' ? `every hero within ${mode.radius}` : mode.area === 'engaged' ? 'every hero Engaged with it' : mode.area === 'chain' ? `${ts[0].name} + ${mode.extra || 1} hero within ${mode.radius} of it` : `${ts[0].name} + every hero within ${mode.radius} of it`}): ${ts.map(x => x.name).join(', ')} — one roll per hero.`, 'play');
    retainEffects(m,f => f.until !== 'nextAttack');
    for (const t of ts) { if (m.life <= 0 || G.over) break;
      if (mode.check != null) { await npcAreaCheck(m, t, mode); continue; }
      await resolveNpcAttack(m, t, mode, { area: true }); }
    renderTable(); return;
  }
  if (isConcealed(h) && !canSee(m, h)) { log(`${h.name} is ${isInvisible(h) ? 'Invisible' : 'Hidden'} — ${m.name} can't target them.`, 'muted'); return; }
  spendMode(m, mode);
  await resolveNpcAttack(m, h, mode);
}

// ---- NPC heroes: the computer plays a hero's turn (simple, OPEN — CONFIG.heroAI) ----
const cellsOf = reach => [...reach].map(([k, cost]) => { const [c, r] = k.split(',').map(Number); return { c, r, cost }; });
const nearMon = p => Math.min(99, ...liveMonsters().map(m => hexDist(p, m)));
function heroRangedWeapon(h) { return weaponsOf(h).find(id => weaponOf(id).kind === 'ranged' && usableW(h, id)); }
const offensiveStudioSpells = new Set(['BRD-SPL-01','WIZ-SPL-09','L1X-032']);
function heroReach(h) { // Only plan around offensive spells that aren't on cooldown.
  const shots = weaponChoices(h,{kind:'normal'}).filter(o => o.v && !o.disabled && attackKind({},o.v) === 'ranged');
  const ranges = shots.map(o => attackRange(h,{tok:{},kind:'ranged',weapon:o.v,mods:{}}));
  if (h.type === 'Caster') for (const id of h.spells || []) {
    const sp = FX[id]?.spell;
    if (!sp || h.spellDown.has(id) || h.spellSpent.has(id) || (sp.weaponAttack && !shots.length)) continue;
    if (['attack','enemy','check'].includes(sp.kind) || offensiveStudioSpells.has(id)) ranges.push(spellRangeOf(h,id) || 0);
  }
  const n = Math.max(0,...ranges);
  if (n >= 2) return {ranged:true,n};
  return { ranged: false, n: Math.max(1, ...weaponsOf(h).filter(id => weaponOf(id).kind === 'melee' && usableW(h, id)).map(id => weaponOf(id).reach || 1)) };
}
// pick a target and a hex: melee heroes close in; ranged heroes stay in range but not Engaged (no Close Quarters)
function heroAIMove(h) {
  const R = heroReach(h), cells = cellsOf(reachable(h, moveBudget(h)));
  const foes = liveMonsters(); if (!foes.length) return null;
  const score = t => (t.life <= 1 ? -3 : 0) - (offGuard(t, h) ? 1 : 0) - (h.quarry === t.id ? 1 : 0) + t.life * 0.5;
  const canHit = (p, t) => hexDist(p, t) <= R.n;
  const reachable_ = foes.filter(t => cells.some(p => canHit(p, t)));
  const T = (reachable_.length ? reachable_ : foes).sort((a, b) => score(a) - score(b) || dist(h, a) - dist(h, b))[0];
  const lex = (a, b) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i]; return 0; };
  const key = p => { const inR = canHit(p, T), nm = nearMon(p);
    if (R.ranged) return [inR ? (nm > 1 ? 0 : 1) : 2, inR ? p.cost : hexDist(p, T), -nm];
    return [inR ? 0 : 1, inR ? p.cost : hexDist(p, T), -nm]; };
  let best = null; for (const p of cells) if (!best || lex(key(p), key(best)) < 0) best = p;
  return { T, to: best };
}
function heroTurnCardOK(h, id) {
  if (h.dashed && dashBlocksCard(id)) return false;
  const fx = FX[id] || {}; if (fx.when !== 'turn' || !fx.do) return false;
  const opt = playOptions(h, id)[0]; if (!opt || opt.disabled) return false;
  const ops = fx.do.map(o => o[0]);
  const hurt = h.maxLife - h.life;
  if (ops.includes('heal')) return hurt >= Math.min(2, h.maxLife - 1);
  if (ops.includes('rally')) return helpHeroes().some(x => x !== h && adjacent(x, h) && x.life < x.maxLife);
  if (ops.includes('hidden') && !ops.includes('freeMove')) return !engaged(h) && !liveMonsters().some(m => !targetCheck(h, newAttackFor(h), m));
  if (fx.do.some(o => o[0] === 'self' && o[1]?.taunt)) return engaged(h) && h.life >= 3;
  if (fx.do.some(o => o[0] === 'self' && o[1]?.speed && !ops.includes('attackMode'))) return false; // used only when needed (see autoHeroTurn)
  if (ops.includes('attackMode') || ops.includes('extraAttack')) { const A = newAttackFor(h); return !!A && liveMonsters().some(m => !targetCheck(h, A, m)); }
  return true;
}
const newAttackFor = h => h.attacks.length ? newAttack(h) : null;
// NPC hero spell choice (simple, OPEN): heal a hurt hero, else the strongest attack spell with a target, else a useful buff/control
function aiPickSpell(h) {
  let bestM = -1;
  let best = null; const per = h.type === 'Caster' ? 2 : 3.5; // must beat the weapon attacks the cast gives up
  for (const id of h.spells) {
    if (canCast(h, id)) continue;
    const lose = ACT_ON() ? Math.max(0, wLeft(h) - wLeft(h, ['S' + spellLevelOf(id)])) : 1, bs0 = Math.max(0.5, per * lose);
    const sp = FX[id].spell, ops = JSON.stringify(sp); let sc = 0;
    const R = r => spellRng(h, r);
    const healN = (ops.match(/"healT",(\d)/) || [])[1];
    if (healN) { const pool = sp.kind === 'allWithin' ? helpHeroes().filter(u => dist(u, h) <= R(sp.range)) : helpHeroes().filter(u => u === h || dist(u, h) <= (sp.range === 'adj' ? 1 : sp.range === 0 ? 0 : R(sp.range)));
      const miss = pool.reduce((a, u) => a + Math.min(+healN, u.maxLife - u.life), 0), worst = Math.max(0, ...pool.map(u => u.maxLife - u.life));
      sc = worst >= 2 || pool.some(u => u.life === 1) ? 3 + miss : 0; }
    else if (healingSpells.has(id)) {
      const patients = healingTargets(h,id).filter(t => t.life < t.maxLife);
      const fallen = patients.some(isDownHero);
      const strong = ['DRU-SPL-03','D2-CLR-SPL-04'].includes(id);
      sc = fallen ? (strong ? 110 : 100) : patients.some(t => t.life <= 2) ? 20 : 0;
    }
    else if (offensiveStudioSpells.has(id)) {
      if (nearbyFoes(h,R(sp.range)).length) sc = id === 'BRD-SPL-01' ? 3 : 2.6;
    }
    else if (sp.kind === 'attack') { const n = sp.area || sp.line ? Math.max(1, ...liveMonsters().filter(m => dist(m, h) <= R(sp.range)).map(c => liveMonsters().filter(m => hexDist(m, c) <= (sp.area || 1)).length)) : (sp.count || 1);
      sc = (sp.dmg || 1) * 1.6 * n + (sp.atk || 0) * 0.5 + (sp.onHit ? 0.6 : 0) + 1; }
    else if (sp.kind === 'check') { const n = sp.targets === 'adjacent' ? liveMonsters().filter(m => adjacent(m, h)).length : sp.targets === 'within' ? liveMonsters().filter(m => dist(m, h) <= sp.within).length : 1;
      sc = /pinTarget/.test(ops) && !/dmgT|stunFull|poisonTarget|pushT|pullT|challenge|heal|markT|hideT/.test(ops) ? 0 : /dmgT/.test(ops) ? 1.5 + n : /stunFull|poisonTarget|weakenT/.test(ops) ? 1 + n : /pushT/.test(ops) ? (engaged(h) ? 2.6 : 0) : /challenge/.test(ops) ? 1.5 : 1.2; }
    else if (sp.kind === 'enemy') sc = 2.5;
    else if (sp.kind === 'mark') sc = h.markId && byId(h.markId)?.life > 0 ? 0 : (liveMonsters().some(m => !targetCheck(h, newAttackFor(h) || { tok: {}, mods: {}, kind: 'melee' }, m)) ? 1 : 3.8);
    else if (sp.kind === 'ally' && /fxOnce/.test(ops)) sc = h.fx.some(f => f.label === 'Mage Armor') ? 0 : 2.1;
    else if (sp.kind === 'allWithin' && /Bless/.test(ops)) sc = 1 + liveHeroes().filter(u => dist(u, h) <= spellRangeOf(h,id)).length;
    else if (sp.kind === 'ally') sc = engaged(h) ? 2.2 : 1;
    else if (sp.kind === 'shape') sc = engaged(h) ? 3 : 0;
    else if (sp.kind === 'terrain') sc = 1.8;
    else if (sp.kind === 'snare') sc = 1.5;
    if (isAreaSave(id)) { const a = autoArea(h, id); sc = a ? 1 + a.score * 1.6 * Math.max(1, areaDmg(h, FX[id].spell) || 1) : 0; }
    if (isOnce(id)) sc -= 0.3;
    if (sc > bs0 && (!best || sc - bs0 > bestM)) { bestM = sc - bs0; best = id; }
  }
  return best;
}
// companions: the Wolf closes on the hero's target, the Hawk perches next to it
function aiCompanions(h) {
  for (const c of liveComps().filter(c => c.ownerId === h.id && c.moveLeft > 0)) {
    const foe = liveMonsters().sort((a, b) => dist(h, a) - dist(h, b))[0]; if (!foe) return;
    const cells = cellsOf(reachable(c, c.moveLeft)); if (!cells.length) continue;
    const best = cells.sort((a, b) => (hexDist(a, foe) === 1 ? 0 : 1) - (hexDist(b, foe) === 1 ? 0 : 1) || hexDist(a, foe) - hexDist(b, foe) || a.cost - b.cost)[0];
    if (best.cost > 0) { tryMove(c, best); }
  }
}
// Recheck follow-ups after the triggering roll, including the target exclusion.
function aiFollowUp(h,id,A) {
  const ranged = id === 'ARC-PWR-01';
  if (!ranged && id !== 'FTR-PWR-10') return false;
  if (ranged ? !rangedWeaponAttack(A) : A.kind !== 'melee') return false;
  if (playOptions(h,id)[0]?.disabled) return false;
  const tok = {kind:'special',mode:{kind:A.kind},exclude:ranged ? [A.target] : []};
  return weaponChoices(h,tok).some(o => !o.disabled && liveMonsters().some(t =>
    !targetCheck(h,{tok,kind:A.kind,weapon:o.v,mods:{}},t)));
}
async function autoFreeCards(h) {
  for (const id of activations(h, 'turn')) {
    const a = FX[id].activate;
    if (a.usesAction || a.do.some(o => o[0] === 'attackMode')) continue;
    if (id==='D2-UNI-ABL-03' ||
        (id==='D2-UNI-EQP-12' && flaskPatients(h).some(t=>t.life<=2)) ||
        (a.do.some(o => /heal/i.test(o[0]) || o[0] === 'pickAlly') && h.maxLife-h.life>=2))
      await useActivation(h,id);
  }
}
async function autoHeroTurn(h) {
  G.aiTurn = h.id; renderTable();
  // a stale AI turn (battle over, rematch started, or the turn moved on) stops at the next pause
  const g0 = G, STOP = {};
  const pause = async () => { await beat(1, heroPaceMs()); if (G !== g0 || !G || G.over || current() !== h) throw STOP; };
  await asHero(h, async () => {
    await pause();
    // 0) free heals: Lay on Hands, potions / poultices when hurt
    if (h.style === 'Paladin' && h.lohLeft > 0) { const t = mostHurt([h, ...helpHeroes().filter(u => adjacent(u, h))]); if (t && t.maxLife - t.life >= 2) await layOnHands(h); }
    await autoFreeCards(h);
    // Resolve urgent aid before combat movement can take the healer out of range.
    const aid = h.spells.length && aiPickSpell(h);
    if (healingSpells.has(aid) && await castSpell(h,aid)) await pause();
    if (G.over) return;
    let plan = heroAIMove(h);
    if (plan && !liveMonsters().some(m => cellsOf(reachable(h, moveBudget(h))).some(p => hexDist(p, m) <= heroReach(h).n)))
      for (const id of [...h.hand]) { const fx = FX[id]; if (fx?.when === 'turn' && fx.do?.some(o => o[0] === 'self' && o[1]?.speed) && !playOptions(h, id)[0]?.disabled && !(fx.do || []).some(o => o[0] === 'attackMode')) { await playCard(h, id); break; } }
    // 1b) Dash (USER-APPROVED): nothing reachable to attack and no useful spell -> double move toward the enemy
    if (!dashBlock(h) && !liveMonsters().some(m => cellsOf(reachable(h, moveBudget(h))).some(p => hexDist(p, m) <= heroReach(h).n)) && !(h.spells.length && aiPickSpell(h))) doDash(h);
    // 2) move (and companions)
    plan = heroAIMove(h);
    if (plan?.to && plan.to.cost > 0) { const e = tryMove(h, plan.to); if (!e) { renderTable(); await pause(); } }
    aiCompanions(h);
    // 2b) spells: casting is the action (OPEN); extra casts from Mana Potion / Mana Surge
    for (let g = 0; g < 3 && h.spells.length && !G.over; g++) { const sid = aiPickSpell(h); if (!sid) break; const before = h.attacks.length; const ok = await castSpell(h, sid); await pause(); if (!ok) break;
      if (!ACT_ON()) { if (!(h.extraCasts > 0) && h.attacks.length <= before) break; if (h.attacks.some(t => t.mode?.spell)) break; } }
    if (G.over) return;
    // 3) power-ups for this turn (buffs, attack cards) while plays remain
    for (let g = 0; g < 4 && canPlay(h); g++) { const id = h.hand.find(x => heroTurnCardOK(h, x)); if (!id) break; await playCard(h, id); await pause(); if (G.over) return; }
    // 4) attacks: every attack token, best legal target
    for (let g = 0; g < 8 && h.attacks.length && !G.over; g++) {
      G.atk = newAttack(h); const A = G.atk;
      const legal = liveMonsters().filter(m => !targetCheck(h, A, m));
      if (!legal.length) { G.atk = null; break; }
      A.target = legal.sort((a, b) => (a.life <= 1 ? -1 : 0) - (b.life <= 1 ? -1 : 0) || a.life - b.life || (offGuard(b, h) ? 1 : 0) - (offGuard(a, h) ? 1 : 0) || dist(h, a) - dist(h, b))[0].id;
      for (const id of [...h.hand]) if (FX[id]?.when === 'beforeRoll' && canPlay(h) && !playOptions(h, id)[0]?.disabled) await playCard(h, id);
      if (A.weapon && !A.spell) await previewPlay(h,A.weapon.split('|')[0],'',byId(A.target));
      await rollHeroDice(); if (A.d6 == null) { G.atk = null; break; } await pause();
      if (!A.hit) {
        const act = activations(h, 'afterRoll')[0]; if (act && !A.locked) { await useActivation(h, act); evalAttack(); }
        if (!A.hit) for (const id of [...h.hand]) if (FX[id]?.when === 'afterRoll' && canPlay(h) && !playOptions(h, id)[0]?.disabled) { await playCard(h, id); evalAttack(); break; }
      }
      if (A.hit) { const sm = smiteOptions(h, A).sort((a, b) => (isOnce(a) ? 1 : 0) - (isOnce(b) ? 1 : 0))[0]; if (sm && byId(A.target).life > A.dmg - (isOnce(sm) ? 2 : 0)) await castSmite(h, sm); }
      if (A.hit) for (const id of [...h.hand]) if ((FX[id]?.when === 'onHit' || (FX[id]?.when === 'onCrit' && A.crit)) && canPlay(h) && !playOptions(h, id)[0]?.disabled) { await playCard(h, id); break; }
      await finishAttack(A.hit); if (G.over) return; await pause();
      const follow = canPlay(h) && h.hand.find(id => aiFollowUp(h,id,A));
      if (follow) { await playCard(h,follow); await pause(); }
      if (moveBudget(h) > 0 && h.attacks.length && !liveMonsters().some(m => !targetCheck(h, newAttack(h), m))) { const p2 = heroAIMove(h); if (p2?.to?.cost > 0) tryMove(h, p2.to); }
    }
    // 5) after attacking: e.g. Vanish (Hidden + free move); then step out of melee if ranged
    for (let g = 0; g < 2 && canPlay(h); g++) { const id = h.hand.find(x => FX[x]?.when === 'turn' && (FX[x].req || []).includes('attackedThisTurn') && !playOptions(h, x)[0]?.disabled); if (!id) break; await playCard(h, id); }
    if ((h.freeMove > 0 || moveBudget(h) > 0) && heroReach(h).ranged && engaged(h)) aiStepAway(h);
    else if (h.freeMove > 0) aiStepAway(h);
  }).catch(e => { if (e !== STOP) throw e; });
  if (G !== g0) return;
  G.aiTurn = null; G.atk = null;
  if (!G || G.over) { renderTable(); return; }
  renderTable(); await beat(0.5, heroPaceMs());
  if (current() === h && h.control === 'npc') await endTurn();
}
// move to the reachable hex farthest from monsters (used for free moves and ranged heroes)
function aiStepAway(h) {
  const cells = cellsOf(reachable(h, moveBudget(h))); if (!cells.length) return;
  const reach = heroReach(h);
  const inRange = reach.ranged ? cells.filter(p => nearMon(p) <= reach.n) : [];
  const best = (inRange.length ? inRange : cells).sort((a, b) => nearMon(b) - nearMon(a) || a.cost - b.cost)[0];
  if (best.cost > 0 && nearMon(best) > nearMon(h)) tryMove(h, best);
}

// ---- Auto DM ----
// Targeting (Malcom placeholder, OPEN): nearest hero it can reach this turn; ties lowest Life, then lowest Toughness, then random.
// Taunt / Challenge still win; Predator = lowest Toughness it can reach. Downed heroes only when no standing hero remains.
function canReachToAttack(m, h, reach) {
  const ms = npcModes(m).filter(x => modeReady(m, x) && !(x.noDamage && !x.poison));
  for (const k of reach.keys()) { const [c, r] = k.split(',').map(Number); const d = Math.max(isGiant(m) ? 1 : 0, hexDist({ c, r }, h) - (isGiant(m) ? 1 : 0)); if (ms.some(x => modeOK(x, d))) return true; }
  return false;
}
// Last resort means no living threat remains, even beyond this turn's reach.
function autoTargets(m) {
  const legal = legalMonsterTargets(m);
  if (liveHeroes().length || legal.some(t => t.life > 0)) return legal.filter(t => t.life > 0);
  return C.dying.autoDmTargetsDown === 'lastResort' ? legal : [];
}
function pickTarget(m) {
  const standing = autoTargets(m);
  const taunters = standing.filter(h => h.fx.some(f => f.taunt) && dist(m, h) <= 3);
  const ch = m.fx.find(f => f.challengedBy), chal = ch && standing.find(h => h.id === ch.challengedBy);
  let list = chal ? [chal] : taunters.length ? taunters : standing;
  const reach = reachable(m, moveBudget(m));
  const forced=tauntTarget(m,standing);
  if(forced && canReachToAttack(m,forced,reach))return forced;
  const can = list.filter(h => canReachToAttack(m, h, reach));
  if (can.length) list = can;
  const pred = npcHas(m, 'predator');
  return list.map(h => ({ h, k: rnd() })).sort((a, b) => (pred ? effTough(a.h) - effTough(b.h) || a.h.life - b.h.life : 0) || dist(m, a.h) - dist(m, b.h) || a.h.life - b.h.life || effTough(a.h) - effTough(b.h) || a.k - b.k)[0]?.h;
}
// the best target it can attack right now (standing heroes first)
function attackableNow(m, prefer) {
  const pool = autoTargets(m).filter(x => !monsterCanAttack(m, x) && npcModeFor(m, x));
  const forced=tauntTarget(m,pool);
  if(forced)return forced;
  if (prefer && pool.includes(prefer)) return prefer;
  const pred = npcHas(m, 'predator');
  return pool.sort((a, b) => (pred ? effTough(a) - effTough(b) : 0) || a.life - b.life)[0] || null;
}
// best end hex for a ranged NPC: in Range of h, not adjacent to any hero (no Close Quarters), as far from the heroes as possible
function rangedSpot(m, h, cells, range) {
  const heroes = liveHeroes(), rg = range || m.range;
  const score = ({ c, r, cost }) => { const p = { c, r }, dT = hexDist(p, h), near = Math.min(...heroes.map(x => hexDist(p, x)));
    const inR = dT <= rg, safe = near > 1;
    return [inR && safe ? 0 : inR ? 1 : 2, inR ? -near : dT, safe ? 0 : 1, cost]; };
  const lex = (a, b) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i]; return 0; };
  let best = null, bs = null;
  for (const x of cells) { const sc = score(x); if (!bs || lex(sc, bs) < 0) { best = x; bs = sc; } }
  return best;
}
// Tactic (npc deck "Tactic" column, Malcom npc_levels §4, OPEN):
//  Charger: moves to melee its target if it can reach it this turn, else moves toward it and uses a ranged option if in range.
//  Skirmisher: ends in the best spot in Range of its ranged option, not adjacent to a hero; it can't step away from an adjacent
//  hero two turns in a row (then it stays and fights). With no ranged option ready it acts as a Charger.
function tacticPlan(m, h) {
  const ready = npcModes(m).filter(x => modeReady(m, x));
  const rangedOpt = ready.filter(x => !x.melee && !x.noDamage && !x.area).sort((a, b) => modeRange(b) - modeRange(a))[0];
  const meleeOpt = ready.find(x => x.melee && !x.area);
  // v1.21: Auto DM melee stickiness — once an NPC is engaged in melee (adjacent to a hero) and has a melee attack,
  // keep it fighting in melee instead of backing away to use a ranged attack.
  if (engaged(m) && meleeOpt) return { move: false, why: 'stays in melee (engaged)' };
  if (meleeOpt && cellsOf(reachable(m,moveBudget(m))).some(p => cdist(m,p,h) === 1))
    return {move:true};
  if (/skirm/i.test(m.tactic || '') && rangedOpt) {
    if (engaged(m) && C.npc.skirmisherNoStepTwice && m.steppedAway === m.turnCount - 1) return { move: false, why: "stays: a Skirmisher can't step away two turns in a row" };
    const near = Math.min(99, ...liveHeroes().map(x => dist(m, x)));
    if (dist(m, h) <= modeRange(rangedOpt) && near > 1) return { move: false };
    return { move: true, ranged: true, range: modeRange(rangedOpt) };
  }
  if (meleeOpt) return adjacent(m, h) ? { move: false } : { move: true };
  if (!rangedOpt) return { move: !ready.some(x => modeOK(x, dist(m, h))) };
  return { move: !(dist(m, h) <= modeRange(rangedOpt) && !engaged(m)), ranged: true, range: modeRange(rangedOpt) };
}
function autoMove(m, h, plan = {}) {
  const reach = reachable(m, moveBudget(m)); let best = null;
  if (plan.ranged) best = rangedSpot(m, h, cellsOf(reach), plan.range);
  else for (const [k, cost] of reach) {
    const [c, r] = k.split(',').map(Number); const d = Math.max(isGiant(m) ? 1 : 0, hexDist({ c, r }, h) - (isGiant(m) ? 1 : 0));
    if (!best || d < best.d || (d === best.d && cost < best.cost)) best = { c, r, d, cost };
  }
  if (best && best.cost > 0) { m.moveLeft -= best.cost; m.moved = true; walkNpc(m, pathTo(reach, m, best)); return best.cost; }
  return 0;
}
// USER RULE (2026-10-18): NPC Dash. No hero in range of any of its attacks from anywhere it can reach -> it moves up to 2 x Speed, no attack.
function npcDash(m, why) {
  const spent = Math.max(0, effSpeed(m) - (m.moveLeft || 0));
  m.dashed = true; m.attacksLeft = 0; m.attacked = true;
  m.moveLeft = Math.max(0, effSpeed(m) - spent);
  log(`${m.name} Dashes (${effSpeed(m)} spaces this turn)${why ? ': ' + why : ''} — no attack this turn.`, 'play');
}
async function autoMonsterTurn(m) {
  const g0 = G;
  G.busy = true; renderTable();
  await beat();
  if (G !== g0 || G.over) return;   // stale: a rematch started or the fight ended
  // Blink (Mage): escape melee at the start of its turn
  if (canBlink(m)) {
    const h0 = pickTarget(m) || liveHeroes()[0];
    const spot = h0 && rangedSpot(m, h0, blinkHexes(m).map(p => ({ ...p, cost: 0 })));
    if (spot && Math.min(...liveHeroes().map(x => hexDist(spot, x))) > 1) { await previewPlay(m,m.card,'Blink'); blinkTo(m, spot); renderTable(); await beat(); }
  }
  let h = pickTarget(m);
  if (!h) log(`${m.name} has no target — every hero is Hidden (it makes no attack — OPEN).`, 'muted');
  else {
    const reach0 = reachable(m, moveBudget(m));
    const anyReach = autoTargets(m).some(x => canReachToAttack(m, x, reach0));
    const prev = { c: m.c, r: m.r };
    if (!anyReach && C.npc.dash?.enabled && effSpeed(m) > 0 && !m.stunned) {
      npcDash(m, 'no hero is in range of any of its attacks');
      const mv = autoMove(m, h); await playWalk(m);
      if (mv > 0 && m.life > 0) await monsterMoved(m, prev);
      if (m.life <= 0) { if (checkEnd()) return; }
      if (mv > 0) { log(`${m.name} moves ${mv} space${mv === 1 ? '' : 's'} toward ${h.name}.`, 'muted'); renderTable(); await beat(); }
    } else {
      const plan = tacticPlan(m, h), eng0 = engaged(m);
      if (plan.why) log(`${m.name} ${plan.why}.`, 'muted');
      if (plan.move) {
        const mv = autoMove(m, h, plan); await playWalk(m);
        if (mv > 0 && m.life > 0) await monsterMoved(m, prev);
        if (m.life <= 0) { if (checkEnd()) return; }
        if (mv > 0) { if (eng0 && !engaged(m)) m.steppedAway = m.turnCount;
          log(`${m.name} moves ${mv} space${mv === 1 ? '' : 's'}${plan.ranged ? ` (${m.tactic || 'keeps distance'}: keeps ${Math.min(...liveHeroes().map(x => dist(m, x)))} sp from the nearest hero)` : ` toward ${h.name}`}.`, 'muted'); renderTable(); await beat(); }
        else if (effSpeed(m) === 0) log(`${m.name} can't move (Speed 0).`, 'muted');
      }
      for (let i = 0; i < 6 && m.life > 0 && !G.over && !m.attacked; i++) {
        const tgt = attackableNow(m, h);
        if (!tgt) { if (i === 0) log(`${m.name} can't reach anyone this turn.`, 'muted'); break; }
        await monsterAttack(m, tgt);
        if (checkEnd()) return;
        if (G !== g0) return;
      }
    }
    if (m.life > 0 && fogWanted(m)) { await previewPlay(m,m.card,'Fog Cloud'); useFogCloud(m); }
  }
  await beat(0.5);
  if (G !== g0) return;
  G.busy = false;
  if (!G || G.over) { renderTable(); return; }
  if (current() === m && G.dmMode === 'auto') await endTurn();
}

// =====================================================================
// TABLE RENDERING
// =====================================================================
// =====================================================================
// v1.6 UNDO: a full-state snapshot before every user action (Ctrl+Z / Cmd+Z or the Undo button).
// Dice rolls are undone too (the snapshot is from before the roll). Never goes past the start of the battle.
// Undoing after Auto DM / NPC-hero turns rewinds to the last thing a person did.
// =====================================================================
const UNDO = { stack: [] };
const UI = { open: new Set(), dmTarget: null };   // hero panels the user expanded, the DM's chosen target (not part of the game state)
// =====================================================================
// v1.10 POINT OF VIEW. The screen is drawn for ONE viewer: the DM, or one hero. This is local to the device (never in G or the
// undo stack), so it carries over to per-device play (PLAN_multiplayer.md): each device will simply have a fixed viewer, and the
// same viewer() / VISIBLE rules decide what that device shows.
//   Hot-seat: "Follow the turn" (default) shows the hero whose turn it is; a Human-DM NPC turn shows the DM view; Auto DM and
//   computer-run hero turns keep the last hero's view. A manual selector pins the DM or any hero.
// USER DECISION (2026-10-21), hero view: VISIBLE = monster Life numbers, other heroes' Life; HIDDEN = monster stat cards and
// abilities, the DM's Legendary Action options, other heroes' cards and hands. CONFIG.view lists the same.
// =====================================================================
const VIEW = { pin: null, temp: null, last: null };
const viewMode = () => ((SET().view || window.__TEST_VIEW || C.view?.default || 'follow') === 'dm' ? 'dm' : 'follow');   // __TEST_VIEW: the older e2e checks run in the DM view
function viewer() {
  if (!G) return { kind: 'dm' };
  if (MP.viewer) { const v = MP.viewer(); if (v) return v; }   // M2: a joined player always sees their own hero
  if (VIEW.temp) return VIEW.temp;
  const heroV = id => { const h = byId(id); return h && h.side === 'pc' && !h.comp ? { kind: 'hero', id } : null; };
  if (VIEW.pin) return VIEW.pin === 'dm' ? { kind: 'dm' } : (heroV(VIEW.pin) || { kind: 'dm' });
  if (viewMode() === 'dm' || G.phase !== 'battle') return { kind: 'dm' };
  const cu = current();
  if (cu && cu.side === 'pc' && cu.control !== 'npc') { VIEW.last = cu.id; return { kind: 'hero', id: cu.id }; }
  if (cu && cu.side === 'npc' && G.dmMode === 'human' && !G.over) return { kind: 'dm' };
  return (VIEW.last && heroV(VIEW.last)) || { kind: 'dm' };
}
const heroViewOf = () => { const v = viewer(); return v.kind === 'hero' ? byId(v.id) : null; };
// the viewer's own characters (bold in the initiative tracker): DM = every NPC; hero = the heroes that player runs (same player, not computer-run)
function isMine(v, u) {
  if (!u) return false;
  if (v.kind === 'dm') return u.side === 'npc';
  const me = byId(v.id), o = u.comp ? compOwner(u) : u;
  return !!(me && o && o.side === 'pc' && (o.id === me.id || (o.owner && o.owner === me.owner && o.control !== 'npc')));
}
function setView(v) { if (v === 'follow') { VIEW.pin = null; SET().view = 'follow'; save(); } else if (v === 'dm-follow') { VIEW.pin = null; SET().view = 'dm'; save(); } else VIEW.pin = v; renderTable(); }
function trackerHtml(v) {
  if (!G.order.length) return '<div class="order tracker muted" id="initTracker">Initiative not rolled yet</div>';
  return `<div class="order tracker" id="initTracker" title="Initiative tracker (turn order). Blue = whose turn it is; bold = your characters">${G.order.map((id, i) => { const u = byId(id); if (!u) return '';
    const now = i === G.turn && G.phase === 'battle' && !G.over, mine = isMine(v, u);
    return `<span data-unit="${u.id}" class="${now ? 'now' : ''} ${mine ? 'mine' : ''} ${u.side} ${u.life <= 0 ? 'down' : ''} ${u.dead ? 'dead' : ''}" title="${esc(u.name)} · Initiative ${u.initRoll ?? '?'}${u.dead ? ' · dead' : isDownHero(u) ? ' · ' + downBadge(u) : ''}${u.control === 'npc' ? ' · NPC hero' : ''}${now ? ' · acting now' : ''}">${esc(u.name)}</span>`; }).join('')}</div>`;
}
function viewSelHtml(v) {
  const pinned = VIEW.pin, mode = viewMode();
  const sel = pinned ? pinned : mode === 'dm' ? 'dm-follow' : 'follow';
  return `<label class="viewsel small" title="Point of view: whose screen this is. Follow the turn = the hero whose turn it is (hot-seat); the DM view shows everything.">👁 <select id="viewSel">
    <option value="follow" ${sel === 'follow' ? 'selected' : ''}>Follow the turn${sel === 'follow' ? ` (${esc(v.kind === 'dm' ? 'DM' : byId(v.id)?.name || '')})` : ''}</option>
    <option value="dm-follow" ${sel === 'dm-follow' ? 'selected' : ''}>DM view (always)</option>
    ${G.heroes.map(h => `<option value="${h.id}" ${sel === h.id ? 'selected' : ''}>Hero: ${esc(h.name)}</option>`).join('')}</select></label>`;
}
// public badges for the hero view: conditions anyone at the table can see; no abilities, attack options or Legendary Actions
function publicBadges(u, viewerHero) {
  const b = [];
  if (u.life <= 0) b.push('<span class="st dead">Down</span>');
  if (isHidden(u)) b.push('<span class="st hidden">Hidden</span>');
  if (u.poison > 0) b.push(`<span class="st poison">Poisoned ${u.poison}</span>`);
  if (u.fx.some(f => f.speed < 0)) b.push(`<span class="st pin">Slowed · Speed ${effSpeed(u)}</span>`);
  if (u.fx.some(f => f.prone)) b.push('<span class="st pin">Prone</span>');
  if (u.fx.some(f => f.speedZero && !f.prone)) b.push('<span class="st pin">Speed 0</span>');
  if (u.stunned) b.push('<span class="st stun">Stunned</span>');
  if (G.phase === 'battle' && offGuard(u, viewerHero)) b.push('<span class="st og">Off Guard</span>');
  if (G.heroes.some(h => h.quarry === u.id)) b.push('<span class="st mark">Quarry</span>');
  if (engaged(u) && G.phase === 'battle') b.push('<span class="st eng">Engaged</span>');
  if (u.bloodiedDone) b.push('<span class="st downb">Bloodied</span>');
  return b.join('');
}
function publicDock(hv) {
  const u = current(); if (!u) return '';
  const who = u.side === 'npc' ? `🐉 ${esc(u.name)} (the DM's turn${G.dmMode === 'auto' ? ', Auto DM' : ''})` : u.control === 'npc' ? `🤖 ${esc(u.name)} (computer-run hero)` : `🎮 ${esc(u.name)}'s turn (${esc(u.owner || '')})`;
  return `<div class="dock-msg"><h3>${who}</h3><p class="muted">You are looking at the table as <b>${esc(hv.name)}</b>. ${u.side === 'pc' && u.control !== 'npc' ? `Switch the 👁 view to ${esc(u.name)} (or "Follow the turn") to play that turn.` : u.side === 'npc' && G.dmMode === 'human' ? 'The DM plays this turn from the DM view (👁 at the top).' : 'Wait for it to finish.'}</p></div>`;
}
// ---- v1.10 card overlay: one category of cards, big, with arrow keys / ‹ › / thumbnails / Esc ----
function openGallery(title, items, start = 0, inspect = false) {   // items: [{img, name, sub, html, actions:[{label, fn, disabled, why}]}]
  if (!items.length) { toast('Nothing here.'); return null; }
  document.querySelector('.gallery')?.closest('.modal-back')?.remove();
  const n = items.length; let i = Math.max(0, Math.min(n - 1, start));
  const m = modal(`<div class="gal-head"><h3>${esc(title)}</h3><span class="muted small" id="galPos"></span><span class="muted small">← → or ‹ › to browse · Esc to close</span><button data-close id="galClose">✕ Close</button></div>
    <div class="gal-main"><button class="gal-nav" id="galPrev" title="Previous (←)">‹</button><div class="gal-stage" id="galStage"></div><button class="gal-nav" id="galNext" title="Next (→)">›</button></div>
    <div class="gal-thumbs" id="galThumbs">${items.map((it, k) => `<button class="gal-th ${it.dim ? 'dim' : ''} ty-${it.ty || 'other'}" data-gi="${k}" title="${esc(it.name)}">${it.img ? `<img src="${it.thumb || it.img}" alt="">` : ''}<span>${esc(it.name)}</span></button>`).join('')}</div>`, inspect ? 'gallery inspect' : 'gallery');
  const stage = $('#galStage', m);
  const show = k => { i = (k + n) % n; const it = items[i];
    stage.classList.toggle('dim', !!it.dim); stage.dataset.ty = it.ty || '';
    stage.innerHTML = `${it.img ? `<img class="gal-card ${it.dim ? 'dim' : ''}" src="${it.img}" alt="${esc(it.name)}">` : ''}<div class="gal-info">${it.timing ? `<span class="putime pt-${it.timing}" title="Power-up timing (from its text)">⏱ ${PUT_LBL[it.timing]}</span>` : ''}<h2>${esc(it.name)}</h2>${it.sub ? `<div class="muted">${esc(it.sub)}</div>` : ''}${it.dim ? '<div class="gal-dimnote small">Greyed: can\'t be activated right now</div>' : ''}${it.text ? `<p class="gal-text">${esc(it.text)}</p>` : ''}${it.html || ''}
      ${(it.actions || []).map((a, j) => `<button class="primary" data-ga="${j}" ${a.disabled ? 'disabled' : ''}>${esc(a.label)}</button>${a.disabled && a.why ? `<div class="muted small">${esc(a.why)}</div>` : ''}`).join('')}</div>`;
    $$('[data-ga]', stage).forEach(b => b.onclick = async () => { const a = it.actions[+b.dataset.ga]; close(); await a.fn(); if (G) renderTable(); });
    $$('.gal-th', m).forEach((t, k) => t.classList.toggle('on', k === i)); $(`.gal-th[data-gi="${i}"]`, m)?.scrollIntoView({ inline: 'center', block: 'nearest' });
    $('#galPos', m).textContent = `${i + 1} / ${n}`; m.dataset.index = i; };
  const close = () => { m.remove(); document.removeEventListener('keydown', key); };
  const key = e => { if (!document.body.contains(m)) return document.removeEventListener('keydown', key);
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); show(i + 1); } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); show(i - 1); }
    else if (e.key === 'Home') show(0); else if (e.key === 'End') show(n - 1); else if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', key);
  $('#galPrev', m).onclick = () => show(i - 1); $('#galNext', m).onclick = () => show(i + 1);
  $$('.gal-th', m).forEach(t => t.onclick = () => show(+t.dataset.gi));
  $('#galClose', m).onclick = close; m.onclick = e => { if (e.target === m) close(); };
  show(i); return m;
}
const CATS = { equip: 'Equipment', abil: 'Abilities', spells: 'Spells', hand: 'Power-ups in hand', deck: 'Power-up draw deck', discard: 'Discard pile' };
function heroCatIds(h, cat) {
  if (cat === 'equip') return [h.classCard, ...h.cards.equipment].filter(id => CARD[id]);
  if (cat === 'abil') return h.cards.abilities; if (cat === 'spells') return h.spells; if (cat === 'hand') return h.hand;
  if (cat === 'deck') return [...h.deck].sort((a, b) => CARD[a].name.localeCompare(CARD[b].name));   // order stays secret
  if (cat === 'discard') return [...h.discard].reverse();
  return [];
}
function openHeroCategory(hid, cat, startId) {
  const h = byId(hid); if (!h || !CATS[cat]) return;
  const hv = heroViewOf(); if (hv && hv.id !== h.id) { toast(`Hidden: ${h.name}'s cards are private in your hero view.`); return; }
  const canAct = current() === h && h.control !== 'npc' && G.phase === 'battle' && !G.over;
  const ids = heroCatIds(h, cat), ACT = activeCards(h);
  const items = ids.map(id => { const c = CARD[id], it = { id, img: faceOf(id, h, true), thumb: faceOf(id, h), name: c.name, sub: `${c.type || ''}${c.level ? ' · L' + c.level : ''}`, text: c.text };
    if (cat === 'equip' && h.thrown[id] && !usableW(h, id)) it.sub += ' · thrown (pick it up first)';
    if (cat === 'spells') { it.sub += h.spellSpent.has(id) ? ' · cast (once per fight)' : h.spellDown.has(id) ? ` · ${flipCountdownText(h, id)}` : ` · face up · Flip ${spellFlipValue(id)}`;
      const sp = FX[id]?.spell; if (canAct && !['reaction', 'smite', 'strike'].includes(sp?.kind)) { const why = canCast(h, id); it.actions = [{ label: sp?.kind === 'mistyStep' ? 'Teleport now • action' : 'Cast', disabled: !!why, why, fn: () => { pushUndo(`cast ${c.name}`); return castSpell(h, id); } }]; } }
    if (cat === 'hand') { const os = playOptions(h, id); if (os.length) it.actions = os.map(o => ({ label: o.label, disabled: o.disabled, why: o.why, fn: () => o.fn() })); }
    // v1.11: cards that can't be activated now are greyed; Abilities (and Equipment) with a turn activation can be used from here; weapons/spells can be selected for Attack
    it.dim = (cat === 'spells' || cat === 'hand') && !ACT.has(id);   // v1.11.1: Equipment & Abilities never grey
    it.ty = tyOf(id); if (c.type === 'Power-up') { it.timing = puTiming(id); it.sub += ` · ${PUT_LBL[it.timing]}`; }
    if (canAct && cat === 'spells' && ['smite', 'strike'].includes(FX[id]?.spell?.kind) && G.atk && G.atk.d6 != null && smiteOptions(h, G.atk).includes(id))
      it.actions = [{ label: `⚡ Cast ${c.name} on this hit`, fn: () => { pushUndo(`cast ${c.name}`); return castSmite(h, id); } }];
    if (canAct && (cat === 'abil' || cat === 'equip') && FX[id]?.activate) {
      if (id === FLUTE_ID) {
        const why = fluteWhy(h);
        (it.actions = it.actions || []).push({ label: 'Activate', disabled: !!why, why: why || '', fn: () => { pushUndo(`use ${c.name}`); return useActivation(h, id); } });
      } else if (activations(h, 'turn').includes(id)) (it.actions = it.actions || []).push({ label: FX[id].activate.label, fn: () => { pushUndo(`use ${c.name}`); return useActivation(h, id); } });
    }
    if (canAct && !AUTOARM() && ((cat === 'equip' && (FX[id]?.weapon || (id === h.classCard && !noBasic(h)))) || (cat === 'spells' && FX[id]?.spell?.kind !== 'mistyStep' && selectableSpell(h, id))) && ACT.has(id))
      (it.actions = it.actions || []).unshift({ label: '☝ Select for Attack', fn: () => selectFor(h, { kind: cat === 'spells' ? 'spell' : 'weapon', id: id === h.classCard ? 'basic' : id }) });
    return it; });
  const title = `${h.name} — ${CATS[cat]} (${ids.length})${cat === 'deck' ? ' · shown A–Z, the draw order stays hidden' : ''}`;
  return openGallery(title, items, Math.max(0, ids.indexOf(startId)));
}
function npcStatHtml(m) {
  const md = npcModes(m), ab = Object.entries(m.abil || {});
  return `<div class="npcstat"><div class="chips"><span>❤ ${m.life}/${m.maxLife}</span><span>🏃 ${effSpeed(m)}</span><span>🛡 ${effTough(m)}</span><span>⚔ ${m.stats.atk}</span>${npcScaleAtk(m) ? `<span class="scaled" title="Level 1 NPC vs a Level ${partyLevelG()} party (user rule)">+${npcScaleAtk(m)} scaled</span>` : ''}<span>✦ ${m.stats.res}</span><span>★ ${m.stats.skill}</span></div>
    <div class="muted small">L${m.level || 1} · ${m.ep} EP · Tactic ${esc(m.tactic || 'Charger')}${m.role ? ' · ' + esc(m.role) : ''}${m.initRoll != null ? ' · Init ' + m.initRoll : ''}</div>
    <h4>Attacks</h4><ul>${md.map(mo => `<li><b>${esc(mo.name)}</b> — ${mo.melee ? 'melee (adjacent)' : `Range ${modeRange(mo)}`}${mo.area ? `, area (${esc(mo.area)} ${mo.radius || ''})` : ''}; ${mo.noDamage ? 'no Damage' : mo.dmg + ' Damage'}${mo.atk ? `, ${mo.atk > 0 ? '+' : ''}${mo.atk} Attack` : ''}${mo.poison ? `, Poisoned ${mo.poison}` : ''}${mo.push ? `, Push ${mo.push}` : ''}${mo.uses ? ' · ' + esc(modeUseText(m, mo)) : ''}</li>`).join('')}</ul>
    ${ab.length ? `<h4>Abilities</h4><ul>${ab.map(([k, a]) => `<li><b>${esc(a.badge || k)}</b>${a.note ? ' — ' + esc(a.note) : ''}</li>`).join('')}</ul>` : ''}
    ${m.la ? `<h4>⚡ Legendary Action</h4><p><b>${esc(m.la.name)}</b>: ${esc(m.la.text)}${m.la.damaging ? ' (damaging)' : ''}</p>` : ''}</div>`;
}
// Public unit information only. Never put a character's hand in this viewer.
function inspectParty(unit) {
  const party=units().filter(u=>u.side==='pc' && !u.dead);
  const items=party.map(u=>{
    const owner=u.comp && compOwner(u);
    const id=!owner ? u.classCard : u.comp==='stag' ? STAG_CARD :
      cardsOf(owner).find(k=>FX[k]?.companion===u.comp);
    const card=CARD[id];
    const base=owner ? u.stats : levelBase(u.type,u.level,u.style);
    const rows=[['Life','life'],['Speed','speed'],['Toughness','tough'],['Attack','atk'],['Resilience','res'],['Skill','skill']];
    return {id:u.id,name:u.name,img:card?.imgFull || card?.img,
      sub:owner ? 'Companion of '+owner.name : 'Level '+u.level+' · '+u.style,
      html:`<h4>Base stats</h4><dl class="base-stats">${rows.map(([label,k])=>`<div><dt>${label}</dt><dd>${base[k]??0}</dd></div>`).join('')}</dl>
      <p>Current Life · ${u.life} / ${u.maxLife}</p>${owner ? '<p>'+esc(card?.text || COMPANIONS[u.comp]?.name || '')+'</p>':''}`};
  });
  if (items.length) openGallery('Adventure Party',items,Math.max(0,party.indexOf(unit)),true);
}
function openNpcCategory(startId) {
  if (heroViewOf()) { toast('Hidden: NPC stat blocks are the DM\'s information.'); return; }
  const ms = G.monsters.filter(m => !m.dead);
  const items = ms.map(m => ({ id: m.id, img: m.card && CARD[m.card] ? (CARD[m.card].imgFull || CARD[m.card].img) : '', thumb: m.card && CARD[m.card] ? CARD[m.card].img : '', name: m.name, sub: `${m.kindLabel || m.kind}${m.life <= 0 ? ' · down' : ''}`, html: npcStatHtml(m) }));
  return openGallery(`NPC stat blocks & abilities (${ms.length})`, items, Math.max(0, ms.findIndex(m => m.id === startId)), true);
}

function userTurn() { const u = current(); return !!u && G.phase === 'battle' && !G.over && (u.side === 'pc' ? u.control !== 'npc' : G.dmMode === 'human'); }
function pushUndo(label, force) {
  if (!G || G.phase !== 'battle' || G.over || G.busy || G.aiTurn) return false;
  if (!force && !userTurn()) return false;
  let snap; try { snap = structuredClone(G); } catch (e) { console.warn('undo snapshot failed', e); return false; }
  UNDO.stack.push({ snap, label }); if (UNDO.stack.length > (C.undoLimit || 150)) UNDO.stack.shift();
  return true;
}
function undoBlock() {
  if (!G || G.phase !== 'battle') return 'Nothing to undo.';
  if (!UNDO.stack.length) return 'Nothing to undo (it never goes back past the start of the battle).';
  if ((G.busy && !PICK.react?.stag) || G.aiTurn) return 'Wait until the computer finishes acting.';
  if (document.querySelector('.modal-back')) return 'Close the open window first.';
  return null;
}
function doUndo() {
  const why = undoBlock(); if (why) { toast(why); return false; }
  if (PICK.react?.stag) endPick('react',null);
  const { snap, label } = UNDO.stack.pop();
  G = snap; G.busy = false; G.aiTurn = null; syncLife();
  window.NARR?.stop(); HOLD.n = 0; HOLD.downs.length = 0; Object.keys(HURT).forEach(k => delete HURT[k]); document.getElementById('fxLayer')?.replaceChildren();
  if (G.atk && !Object.getOwnPropertyDescriptor(G.atk, 'spell')) { const A = G.atk; Object.defineProperty(A, 'spell', { get: () => isSpellA(A), enumerable: false }); }
  log(`↶ Undo: ${label}.`, 'sys');
  renderTable();
  // safety net: if the restored turn belongs to the computer, let it act
  const u = current();
  if (u && G.phase === 'battle' && !G.over) { if (u.side === 'pc' && u.control === 'npc') autoHeroTurn(u); else if (u.side === 'npc' && G.dmMode === 'auto') autoMonsterTurn(u); }
  return true;
}
document.addEventListener('keydown', e => {
  if (!(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey || e.key.toLowerCase() !== 'z') return;
  if (!G || G.phase !== 'battle' || !document.body.classList.contains('table')) return;
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) return;
  e.preventDefault(); doUndo();
});
// v1.6 card browser: the active hero's power-ups and spells as a scrollable strip of larger cards.
// Click a card for a full-size close-up; Play / Cast work right here.
function cardBrowserItems(h) {
  const items = h.hand.map(id => { const o = playOptions(h, id)[0] || { label: 'Play', disabled: true, why: 'Not now.' };
    return { id, kind: 'Power-up', label: o.label, ok: !o.disabled, why: o.why, run: () => o.fn() }; });
  h.spells.forEach(id => { const why = canCast(h, id), sp = FX[id]?.spell;
    items.push({ id, kind: `Spell${h.spellDown.has(id) ? ' · ' + flipCountdownText(h, id) : ' · Flip ' + spellFlipValue(id)}`, label: ['reaction', 'smite', 'strike'].includes(sp?.kind) ? 'Automatic' : 'Cast', ok: !why, why: why || '',
      run: () => { pushUndo(`cast ${CARD[id].name}`); return castSpell(h, id); } }); });
  return items;
}
function openCardBrowser(h, start = 0) {
  if (!h || h.side !== 'pc') return;
  const items = cardBrowserItems(h); if (!items.length) { toast('No cards to browse.'); return; }
  const m = modal(`<div class="cb-head"><h3>${esc(h.name)}'s cards <span class="muted small">${h.hand.length} power-up${h.hand.length === 1 ? '' : 's'} in hand · ${h.spells.length} spell${h.spells.length === 1 ? '' : 's'} · plays ${h.playsUsed}/${h.picks.play}</span></h3><button data-close>✕ Close</button></div>
    <div class="cb-wrap"><button class="cb-nav" id="cbPrev" title="Previous">‹</button><div class="cb-strip" id="cbStrip">
    ${items.map((it, i) => `<div class="cb-item ${it.ok ? 'playable' : ''}" data-cbi="${i}">
      <img src="${faceOf(it.id, h, true)}" data-cbzoom="${i}" alt="${esc(CARD[it.id].name)}" title="Click for a full-size close-up">
      <div class="cb-name"><b>${esc(CARD[it.id].name)}</b><div class="muted small">${esc(it.kind)}</div></div>
      <button class="primary" data-cbplay="${i}" ${it.ok ? '' : 'disabled'}>${esc(it.label)}</button>${it.ok ? '' : `<div class="muted small cb-why">${esc(it.why)}</div>`}
    </div>`).join('')}</div><button class="cb-nav" id="cbNext" title="Next">›</button></div>
    <div class="muted small cb-foot">Scroll sideways (or use ‹ ›, arrow keys). Click a card for a full-size close-up. Gold-edged cards can be played now.</div>`, 'card-browser');
  const strip = $('#cbStrip', m), close = () => { m.remove(); document.removeEventListener('keydown', key); };
  const step = d => { const w = strip.querySelector('.cb-item')?.offsetWidth || 380; strip.scrollBy({ left: d * (w + 14), behavior: 'smooth' }); };
  const key = e => { if (!document.body.contains(m)) return document.removeEventListener('keydown', key); if (e.key === 'ArrowRight') step(1); if (e.key === 'ArrowLeft') step(-1); if (e.key === 'Escape' && !document.querySelector('.zoom-modal')) close(); };
  document.addEventListener('keydown', key);
  $('#cbPrev', m).onclick = () => step(-1); $('#cbNext', m).onclick = () => step(1);
  $('[data-close]', m).onclick = close; m.onclick = e => { if (e.target === m) close(); };
  $$('[data-cbplay]', m).forEach(b => b.onclick = async () => { const it = items[+b.dataset.cbplay]; close(); await it.run(); renderTable(); });
  $$('[data-cbzoom]', m).forEach(img => img.onclick = () => { const it = items[+img.dataset.cbzoom];
    zoomCard(it.id, it.label === 'Automatic' ? [] : [{ label: it.label, disabled: !it.ok, why: it.why, fn: async () => { close(); await it.run(); renderTable(); } }], true); });
  if (start) strip.querySelector(`[data-cbi="${start}"]`)?.scrollIntoView({ inline: 'center' });
  return m;
}
function toast(msg) { document.querySelectorAll('.toast').forEach(o => o.remove()); const t = document.createElement('div'); t.className = 'toast'; t.textContent = msg; document.body.appendChild(t); setTimeout(() => t.remove(), 2600); }
function statChips(u) {
  return `<div class="chips"><span title="Life">❤ ${u.life}/${u.maxLife}</span><span title="Speed">🏃 ${effSpeed(u)}</span><span title="Toughness">🛡 ${effTough(u)}</span>${u.side === 'pc' && !u.comp ? (() => { const sm = atkSummary(u.stats.atk, cardsOf(u), u.type); const best = sm.sort((a, b) => b.v - a.v)[0]; return `<span title="Attack — ${esc(sm.map(x => `${x.k} +${x.v} (${x.parts.map(p => `${p[0]} ${p[1] >= 0 ? '+' : ''}${p[1]}`).join(', ')})`).join('; '))}" class="atkchip" data-atk="${best ? best.v : u.stats.atk}">⚔ ${best ? `${best.k[0]}+${best.v}` : u.stats.atk}</span>`; })() : `<span title="Attack">⚔ ${u.stats.atk}</span>${npcScaleAtk(u) ? `<span class="scaled" title="Level 1 NPC vs a Level ${partyLevelG()} party: +${npcScaleAtk(u)} to attack rolls (user rule, CONFIG.npcScaling)">+${npcScaleAtk(u)} scaled</span>` : ''}`}<span title="Resilience">✦ ${u.stats.res}</span><span title="Skill">★ ${u.stats.skill}</span></div>`;
}
const lifeBar = u => { const p = 100 * u.life / u.maxLife; return `<div class="bar"><i style="width:${p}%;background:${p > 50 ? '#5d7b3a' : p > 25 ? '#c49a2c' : '#9b2222'}"></i></div>`; };
const lifeBtns = u => `<span class="lifeadj"><button data-life="${u.id}" data-d="-1" title="Remove 1 Life (manual)">−</button><button data-life="${u.id}" data-d="1" title="Add 1 Life (manual)">+</button></span>`;
function statusBadges(u, viewer) {
  const b = [];
  if (u.dead) return '<span class="st dead">☠ Dead</span>';
  if (isDownHero(u)) b.push(`<span class="st downb" title="Any heal brings them back up. ${C.dying.hitsToDie} enemy hits or ${C.dying.roundsToHeal} rounds without a heal kill them.">${downBadge(u)}</span>`);
  if (u.side === 'npc') b.push(`<span class="st lvl" title="NPC Level">L${u.level || 1}</span><span class="st tac" title="Tactic (Auto DM): ${/skirm/i.test(u.tactic) ? 'keeps at range, not adjacent' : 'charges into melee'}">${esc(u.tactic || 'Charger')}</span>${u.role && !/^L\d$/.test(u.role) ? `<span class="st role" title="Role">${esc(u.role.replace(/\s*\(.*\)$/, ''))}</span>` : ''}`);
  if (u.side === 'npc' && G.phase === 'battle' && offGuard(u, viewer)) b.push('<span class="st og">Off Guard</span>');
  if (u.side === 'pc' && engaged(u) && G.phase === 'battle') b.push('<span class="st eng">Engaged</span>');
  if (u.side === 'npc') {
    if (u.atkKind === 'ranged') b.push(`<span class="st ranged" title="${esc(u.atkName)}: Range ${u.range}, ${npcModes(u)[0].dmg} Damage">Ranged R${u.range}</span>`);
    else if (npcRanged(u)) b.push(`<span class="st spell" title="${esc(u.atkName)}: Spell Attack, Range ${u.range}, ${npcModes(u)[0].dmg} Damage">Spell R${u.range}</span>`);
    npcModes(u).filter(x => x.key !== 'main').forEach(x => b.push(`<span class="st ${x.spell ? 'spell' : 'ranged'} ${modeReady(u, x) ? '' : 'used'}" title="Second attack: ${esc(x.name)}${x.type ? ' — ' + esc(x.type) : ''}${x.melee ? ', melee' : `, Range ${x.range}`}${x.atk ? `, ${x.atk} Attack` : ''}, ${x.noDamage ? 'no Damage' : x.dmg + ' Damage'}${x.poison ? `, Poisoned ${x.poison}` : ''}${x.push ? `, Push ${x.push}` : ''}${x.area ? ', area' : ''}${x.uses ? ' · ' + modeUseText(u, x) : ''}. Source: ${esc(x.src || 'sheet')}">${x.melee ? '✋' : x.spell ? '🔥' : '🏹'} ${esc(x.name)}${x.melee ? '' : ' R' + modeRange(x)}${x.uses ? ` (${modeUseText(u, x)})` : ''}</span>`));
    if (u.la) b.push(`<span class="st la" title="Legendary Action: ${esc(u.la.text)}${u.la.damaging ? ' (damaging)' : ''}">⚡ ${esc(u.la.name)}${npcAbil(u, 'ownPool') ? ` ${u.laLeft ?? npcAbil(u, 'ownPool')}/${npcAbil(u, 'ownPool')}` : ''}</span>`);
    if (u.dashed) b.push('<span class="st eng">Dashed</span>');
    Object.entries(u.abil || {}).forEach(([k, a]) => { if (a.blink && a.blink.per === 'fight' && u.usedFight.has('blink')) return b.push('<span class="st used" title="Blink used (once per fight)">Blink used</span>');
      if (a.unbreakable && u.ubUsed) return b.push(`<span class="st ab" title="${esc(a.note || '')}">Unbreakable ${a.unbreakable - u.ubUsed}/${a.unbreakable}</span>`);
      if ((a.fogCloud && u.usedFight.has('fogCloud')) || (a.unyielding && u.usedFight.has('unyielding'))) return b.push(`<span class="st used">${esc(a.badge)} used</span>`);
      b.push(`<span class="st ab ${a.regenerate ? 'regen' : ''} ${a.auto === 'partial' ? 'partial' : ''}" title="${esc(a.note || '')}">${esc(a.badge || k)}</span>`); });
    if (engaged(u) && G.phase === 'battle') b.push('<span class="st eng">Engaged</span>');
  }
  return b.join('');
}

function heroPanel(h, extra = '') {
  const cur = current() === h, open = cur || UI.open.has(h.id) || extra.includes('solo'), mine = isMine(viewer(), h);
  return `<div class="hero-panel parchment ${extra} ${cur ? 'active' : ''} ${mine ? 'mine' : ''} ${isOwnedByMe(h) ? 'owned' : ''} ${open ? 'expanded' : 'collapsed'} ${h.life <= 0 ? 'down' : ''} ${h.dead ? 'dead' : isDownHero(h) ? 'dying' : ''}" data-unit="${h.id}">
    <div class="hp-head">
      <img class="party-face" data-inspect="${h.id}" src="${esc(heroPortrait(h.classCard))}" alt="${esc(h.style)}" title="View hero card">
      <div class="party-title">
        <b>${esc(h.name)}</b>
        <div>Lv. ${h.level} · ${esc(h.style)}${h.initRoll == null ? '' : ' · Init ' + h.initRoll}</div>
      </div>
      <span class="party-chevron">${cur ? '◆' : open ? '▾' : '▸'}</span>
      <div class="party-life"><strong>♥ ${h.life}/${h.maxLife}</strong>${lifeBar(h)}${lifeBtns(h)}</div>
      <div class="party-meta">
        <span class="fixed-controller">${h.control === 'npc' ? 'NPC' : 'Player'}</span>
        <span title="${esc(h.owner)}">${esc(h.owner)}</span>${reactionBoxHtml(h)}
      </div>
    </div>
    ${panelConditions(h)}<div class="badges hp-status">${statusBadges(h)}</div>
    <div class="hp-body">
    ${statChips(h)}
    ${compOf(h,'stag') ? `<div class="hp-row"><span class="lbl">Companion</span>${cardImg(STAG_CARD,'tiny')} Stag</div>` : ''}
    <div class="hp-row" data-cat="equip" data-h="${h.id}" title="Click to see all Equipment cards large"><span class="lbl">Equipment</span>${h.cards.equipment.map(id => cardImg(id, 'tiny' + (h.thrown[id] && !usableW(h, id) ? ' thrown' : ''))).join('')}</div>
    <div class="hp-row" data-cat="abil" data-h="${h.id}" title="Click to see all Ability cards large"><span class="lbl">Abilities</span>${h.cards.abilities.map(id => cardImg(id, 'tiny', h)).join('')}</div>
    ${h.spells.length ? `<div class="hp-row spellrow" data-cat="spells" data-h="${h.id}" title="Click to see all Spell cards large"><span class="lbl">Spells</span>${h.spells.map(id => `<span class="spellwrap ${h.spellDown.has(id) ? 'down' : ''}" title="${esc(spellStatusTitle(h, id))}">${cardImg(id, 'tiny spell', h)}${h.spellDown.has(id) ? `<span class="flip-cd">${esc(flipCountdownText(h, id))}</span>` : `<span class="flip-badge">Flip ${spellFlipValue(id)}</span>`}</span>`).join('')}</div>` : ''}
    ${h.lohLeft > 0 && h.style === 'Paladin' ? `<div class="muted small">🙏 Lay on Hands: ${h.lohLeft} left</div>` : ''}${h.markId && byId(h.markId)?.life > 0 ? `<div class="muted small">🎯 Marked: ${esc(byId(h.markId).name)}</div>` : ''}
    <div class="hp-row deckrow"><span class="pile" data-cat="deck" data-h="${h.id}" title="Power-up draw deck (click: see the cards, order hidden)">Deck ${h.deck.length}</span><span class="pile" data-cat="discard" data-h="${h.id}" title="Discard (click to see)">Discard ${h.discard.length}</span>
      <span class="hand-mini" data-cat="hand" data-h="${h.id}" title="Click to see your power-ups large">Hand ${h.hand.length}/${h.picks.slots}: ${h.hand.map(id => `<img class="cardimg tiny" src="${faceOf(id, h)}" data-hand="${h.id}|${id}" title="${esc(CARD[id].name)}">`).join('')}</span></div>
    ${h.freeMove > 0 && current() !== h ? `<div class="note small">May move ${h.freeMove} space${h.freeMove > 1 ? 's' : ''} now — drag the token.</div>` : ''}
  </div></div>`;
}
function monsterRow(m, mode = '') {
  const cur = current() === m, human = G.dmMode === 'human' && cur && G.phase === 'battle' && !G.over && mode !== 'noact';
  const monMine = isMine(viewer(), m);
  const viewHero = current()?.side === 'pc' ? current() : null;
  let act = '';
  if (human) {
    const tg = [...liveHeroes(), ...G.heroes.filter(isDownHero)].map(h => ({ h, why: monsterCanAttack(m, h) }));
    const legal = tg.filter(x => !x.why);
    const md = npcModes(m), left = m.attacked ? 0 : (m.attacksLeft > 0 ? m.attacksLeft : 1);
    const okM = mo => !modeReady(m, mo) ? false : mo.area === 'cone' ? legal.some(x => areaTargets(m,mo,x.h).length) : !enforce() ? true : mo.area === 'burst' || mo.area === 'engaged' ? areaTargets(m, mo).length > 0 : legal.some(x => modeOK(mo, dist(m, x.h)));
    const chosen = UI.dmTarget && UI.dmTarget.m === m.id && legal.some(x => x.h.id === UI.dmTarget.h) ? UI.dmTarget.h : null;   // v1.10: the DM's pick (dropdown or click a hero token) sticks
    const pre = chosen || (legal.find(x => x.h.life > 0 && modeOK(md[0], dist(m, x.h))) || legal.find(x => x.h.life > 0 && md.some(mo => modeOK(mo, dist(m, x.h)))) || legal[0])?.h.id;
    const cq = npcAnyRanged(m) && engaged(m) ? ` <span class="warn" style="display:inline">Close Quarters ${C.npc.spellCloseQuarters}</span>` : '';
    const btn = (mo, i) => { const off = left <= 0 || !okM(mo), id = i === 0 ? 'dmAttack' : i === 1 ? 'dmAttack2' : 'dmAttack' + (i + 1);
      const icon = mo.melee ? (mo.spell ? '✋' : '⚔') : mo.spell ? '🔥' : '🏹';
      const what = mo.area ? (mo.area === 'cone' ? `${mo.range}-hex cone toward selected hero` : mo.area === 'burst' ? `area: every hero within ${mo.radius}` : mo.area === 'engaged' ? 'area: every Engaged hero' : mo.area === 'chain' ? `target + ${mo.extra || 1} within ${mo.radius}` : `target + every hero within ${mo.radius}`) : '';
      const ttl = `${mo.type || (mo.melee ? 'Melee' : mo.spell ? 'Spell Attack' : 'Ranged')}${mo.melee ? ': an adjacent hero' : `, Range ${mo.range}`}; ${mo.noDamage ? 'no Damage' : mo.dmg + ' Damage'}${mo.atk ? `, ${mo.atk} Attack` : ''}${mo.poison ? `, Poisoned ${mo.poison}` : ''}${mo.push ? `, Push ${mo.push}` : ''}${mo.uses ? ' · ' + modeUseText(m, mo) : ''}${!mo.melee && !mo.area ? '; Close Quarters while Engaged' : ''}${left > 0 && off ? (modeReady(m, mo) ? ' (no hero in reach)' : ' (not ready)') : ''}`;
      return `<button id="${id}" data-dmatk="${mo.key}" class="primary" ${off ? 'disabled' : ''} title="${esc(ttl)}">${icon} ${esc(mo.name)}${mo.melee ? ' (melee)' : ` (Range ${mo.range})`}${what ? ` <small>${esc(what)}</small>` : ''}${mo.uses ? ` <small>${esc(modeUseText(m, mo))}</small>` : ''}</button>`; };
    act = `<div class="dm-act">${m.blinking ? `<div class="note">Blink: drag ${esc(m.tag)} to an empty space within ${npcAbil(m, 'blink').teleport} (purple hexes).</div><button id="dmBlinkCancel">Cancel Blink</button>`
      : canBlink(m) ? `<button id="dmBlink" class="primary" title="${esc(window.NPC_ABILITIES.Blink.note)}">✨ Blink (Teleport ${npcAbil(m, 'blink').teleport})</button>` : ''}
      ${legal.length || md.some(mo => mo.area === 'burst' && okM(mo)) ? `<select id="dmTarget" data-pre="${chosen ? '' : pre || ''}" title="Target (or click a hero token on the map)">${tg.map(x => `<option value="${x.h.id}" ${x.why ? 'disabled' : ''}${x.h.id === pre ? ' selected' : ''}>${esc(x.h.name)}${isDownHero(x.h) ? ' [Down]' : ''} (${x.why || dist(m, x.h) + ' sp' + (npcRanged(m) ? '' : dist(m, x.h) === 1 ? ', adjacent' : '')})</option>`).join('')}</select>
      ${md.map(btn).join('')}${cq}` : `<span class="muted small">${tg.length && tg.every(x => x.why === 'Hidden') ? 'Every hero is Hidden: no attack (OPEN).' : npcAnyRanged(m) ? `No hero within Range ${npcMaxRange(m)} — move first, or Dash.` : 'No hero adjacent — move first, or Dash.'}</span>`}
      ${npcAbil(m, 'multiattack') ? `<span class="muted small" id="dmLeft">Multiattack: ${left} of ${npcAbil(m, 'multiattack')} attacks left</span>` : ''}
      <button id="dmDash" ${m.dashed || m.attacksMade || effSpeed(m) === 0 ? 'disabled' : ''} title="Dash: move up to ${C.npc.dash.multiplier} × Speed (${effSpeed(m) * C.npc.dash.multiplier}) this turn instead of attacking (user rule)">🏃 Dash</button>
      ${fogCloudReady(m) ? `<button id="dmFog" title="${esc(window.NPC_ABILITIES['Fog Cloud'].note)}">🌫 Fog Cloud</button>` : ''}
      <button id="dmEnd">End turn</button>
      <div class="muted small">Drag ${esc(m.tag)}: ${moveBudget(m)} space${moveBudget(m) === 1 ? '' : 's'} left (green hexes)${npcHas(m, 'flies') ? ', Flies over creatures' : ''}. ${npcRanged(m) ? `${esc(m.atkName)}: Range ${m.range} (red hexes).` : m.alt ? `Melee = adjacent; ${esc(m.alt.name)}: ${m.alt.melee ? 'adjacent' : 'Range ' + modeRange(m.alt)} (red hexes).` : 'Melee = adjacent.'}${m.la ? ` Legendary Action ${esc(m.la.name)}: offered at the end of each hero's turn.` : ''}</div></div>`;
  }
  if (mode === 'pop') return act || '<p class="muted">Nothing to do right now.</p>';
  const open = cur || UI.open.has(m.id);
  const attacks = npcModes(m).map(a => a.melee ? 'Melee' : (a.spell ? 'Spell' : 'Ranged') + ' R' + modeRange(a));
  const range = [...new Set(attacks)].join(' · ').replace(/(Spell R\d+) · Spell R/, '$1 / R');
  return `<div class="mon ${open ? 'expanded' : 'collapsed'} ${cur ? 'active' : ''} ${monMine ? 'mine' : ''} ${m.life <= 0 ? 'down' : ''}" data-unit="${m.id}">
    <div class="hp-head mon-head">
      <span class="party-face npcthumb" style="${portraitStyle(m.card)}" data-ncat="${m.id}" title="View ${esc(m.kindLabel || m.name)} card"></span>
      <div class="foe-title">
        <b title="${esc(m.kindLabel || '')}">${esc(m.name)}</b>
        <div>Lv. ${m.level || 1} · ${m.ep} EP${m.initRoll == null ? '' : ' · Init ' + m.initRoll}</div>
      </div>
      <span class="party-chevron">${cur ? '◆' : open ? '▾' : '▸'}</span>
      <div class="party-life"><strong>♥ ${m.life}/${m.maxLife}</strong>${lifeBar(m)}${lifeBtns(m)}</div>
      <div class="party-meta"><span>${esc(m.tactic || 'Charger')}</span><strong>${esc(range)}</strong></div>
    </div>
    ${panelConditions(m)}<div class="badges" data-ncat="${m.id}" title="View stat block and abilities">${statusBadges(m, viewHero)}</div>
    <div class="hp-body">${statChips(m)}${act}</div>
  </div>`;
}
function actionDock() {
  const u = current();
  if (G.over) return `<div class="dock-msg"><h2>${G.over === 'stopped' ? 'Encounter stopped' : G.over === 'win' ? '🏆 Victory!' : '💀 Defeat'}</h2><p>Battle ended in round ${G.round}.</p>
    <button id="rematch" class="primary">${G.enc?.custom ? 'Rematch (same encounter)' : 'Rematch (new monsters)'}</button> <button id="toDmSetup">DM setup</button> <button id="toLobby">Return to the Tavern</button></div>`;
  if (G.phase === 'setup') return `<div class="dock-msg"><h3>Set up the battle</h3><p>Drag hero and monster tokens where you want them (they snap to the hexes). Anyone can move any token now.</p>
    <p class="muted small">${G.enc?.custom ? `DM's encounter: ${G.enc.ep}/${G.enc.budget} EP${G.enc.ep > G.enc.budget ? ' <span class="warn" style="display:inline">(over budget, harder fight)</span>' : ''}.` : `Random encounter: ${G.enc.ep}/${G.enc.budget} EP.`}</p>
    <button id="startBattle" class="primary big">⚔ Start Battle (roll initiative)</button> <button id="toDmSetup">← DM setup</button></div>`;
  if (!u) return '';
  if (u.side === 'npc') return `<div class="dock-msg"><h3>${esc(u.name)}'s turn</h3><p>${G.dmMode === 'auto' ? 'Auto DM is moving and attacking…' : 'Human DM: click a green hex (or drag the token) to move the NPC; click a hero token to pick its target; then use the DM area below to attack, Dash, Blink and End turn. Undo works for every step.'}</p></div>`;
  const h = u;
  if (h.control === 'npc') return '';
  if (!G.atk && h.attacks.length) G.atk = newAttack(h);
  const A = G.atk; const t = A && byId(A.target);
  const mvWhy = moveBlockReason(h);
  let atkHtml = '';
  if (!A) atkHtml = h.dashed ? '<p class="turn-alert"><strong>Dashing</strong>Only non-attack power-ups are available.</p>'
    : `<p class="turn-alert"><strong>${h.attackedThisTurn ? 'No attacks left' : 'No attack available'}</strong>${[!mvWhy&&moveBudget(h)>0?'Move':'',h.hand.some(id=>playOptions(h,id).some(o=>!o.disabled))?'Play a power-up':'','End turn'].filter(Boolean).join(' · ')}</p>`;
  else if (A.d6 == null && !isArmed(h, A)) atkHtml = `<p class="selhint" id="selHint">Choose a weapon${h.spells.length?' or spell':''}, then press <b>Attack</b>.${UI.sel[h.id] ? ` Selected: <b>${esc(selName(UI.sel[h.id]))}</b>.` : ''}</p>`;
  else if (A.d6 == null) {
    A.kind = attackKind(A.tok, A.weapon); pickBestTarget(h, A);
    const parts = attackParts(h, A); const tt = A.target && byId(A.target);
    const why = tt ? targetCheck(h, A, tt) : 'No target.';
    atkHtml = `<div class="atk-tag">${esc(A.tok.label)}${A.tok.kind === 'special' ? ` <span class="muted small">(${h.attacks.filter(x => x.group === A.tok.group).length} left)</span>` : ''}${ACT_ON() && h.level > 1 ? ` <span class="atkleft" id="atkLeft" title="Actions this turn (Level ${h.level} ${h.type})">· this turn you can still make: ${esc(actText(h))}</span>` : ''} · ${A.kind} · range ${attackRange(h, A)}</div>
      <div class="aim"><div><label>Target</label><select id="atkTarget">${liveMonsters().map(mm => { const w = targetCheck(h, A, mm); return `<option value="${mm.id}" ${mm.id === A.target ? 'selected' : ''} ${w && enforce() ? 'disabled' : ''}>${esc(mm.name)} — Tough ${effTough(mm)}, ${dist(h, mm)} sp${offGuard(mm, h) ? ', Off Guard' : ''}${w ? ' ✗' : ''}</option>`; }).join('')}</select></div>
      <div><label>Weapon</label><select id="atkWeapon">${weaponChoices(h, A.tok).map(o => `<option value="${o.v}" ${o.v === A.weapon ? 'selected' : ''} ${o.disabled ? 'disabled' : ''}>${esc(o.label)}</option>`).join('')}</select></div>
      <button id="rollAtk" class="primary big" ${why && enforce() ? 'disabled' : ''}>${tt && advantageReason(A.kind, tt) ? `Roll 2d6 Advantage (${esc(advantageReason(A.kind, tt))}), keep higher` : 'Roll 1d6'} + ${parts.reduce((s, p) => s + p[1], 0)}</button></div>
      <div class="muted small">${parts.map(p => `${esc(p[0])} ${p[1] >= 0 ? '+' : ''}${p[1]}`).join(' · ')} — need ${tt ? effTough(tt) : '?'}+${tt ? `; Critical on ${critMin(h, A, tt)}+` : ''}.${isHidden(h) ? ' <b>You are Hidden.</b>' : ''}
      ${why ? `<span class="warn">${esc(why)}${enforce() ? ' Choose another target.' : ' (Free move is on: rules not enforced.)'}</span>` : ''}</div>`;
  } else if (G.dmMode==='auto' && G.busy) {
    atkHtml='<p>Resolving the attack…</p>';
  } else {
    atkHtml = `<div class="result ${A.hit ? 'hit' : 'miss'}"><span class="die">${A.face}</span>${A.critical ? '<small>(as 6)</small>' : ''}${A.advantage && A.d6s ? `<small> (${A.d6s[0]}, ${A.d6s[1]} keep ${A.d6}, Advantage (${esc(A.advantage)}))</small>` : ''} + ${A.atkTotal} = <b>${A.face + A.atkTotal}</b> vs Toughness ${A.tough} → <b>${A.hit ? (A.crit ? 'CRITICAL HIT' : 'HIT') : 'MISS'}</b>${A.deadeye ? ' <span class="badge">Deadeye</span>' : ''}${A.offGuard ? ' <span class="st og">Off Guard</span>' : ''}${A.hiddenAtRoll ? ' <span class="st hidden">from Hidden</span>' : ''}</div>
      ${A.hit ? `<div class="dmg">Damage: ${A.dmgParts.map(p => `${esc(p[0])} ${p[1]}`).join(' + ')}${A.adjust ? ` ${A.adjust > 0 ? '+' : '−'} ${Math.abs(A.adjust)} (manual)` : ''} = <b>${A.dmg}</b>${(A.mitigations || []).length ? ` <span class="warn">${A.mitigations.map(p => `${esc(p[0])} ${p[1]}`).join(', ')} → <b>${A.dmgDealt}</b> dealt</span>` : ''}
        <span class="lifeadj"><button id="dmgMinus" title="Manual damage adjust">−</button><button id="dmgPlus" title="Manual damage adjust">+</button></span>${A.onHitOps.length ? ` <span class="badge">${esc([...new Set(A.onHitOps.map(o => o[0].name))].join(', '))}</span>` : ''}</div>
        <button id="applyDmg" class="primary big">Apply ${A.dmgDealt ?? A.dmg} Damage to ${esc(t.name)}</button>` : `<button id="missOk" class="big">OK (miss)</button>`}
      ${smiteBtns(h, A)}${activations(h, 'afterRoll').filter(() => !A.locked).map(id => `<button data-act="${id}">${esc(FX[id].activate.label)}</button>`).join('')}
      <div class="muted small">You can still play a power-up that triggers now (cards with a gold edge).</div>`;
  }
  let acts = activations(h, 'turn').map(id => `<button data-act="${id}" ${A && A.d6 != null ? 'disabled' : ''}>${esc(FX[id].activate.label)} (${esc(CARD[id].name)})</button>`).join('');
  if (hasSilverFlute(h) && !activations(h, 'turn').includes(FLUTE_ID)) acts += fluteActHtml(h, A && A.d6 != null);
  if (h.attacks.some(t => t.kind === 'wolf') && (!A || A.tok.kind !== 'wolf')) acts += `<button type="button" id="wolfAtkBtn" ${(A && A.d6 != null) ? 'disabled' : ''} title="Wolf makes its own melee attack (1d6+1, 1 Damage) even if you attack">Wolf Attack</button>`;
  if (h.style === 'Paladin' && h.lohLeft > 0) acts += `<button id="loh" ${(A && A.d6 != null) ? 'disabled' : ''} title="Free: you or an adjacent hero heals 2">Lay on Hands (${h.lohLeft})</button>`;
  if (h.fx.some(f => f.bear)) acts += '<button id="endBear" title="Free: end Bear form">End Bear form</button>';
  const smites = A && A.d6 != null ? smiteOptions(h, A) : [];
  const spellBar = h.spells.length && (AUTOARM() || !CMD.on) ? `<div class="spellbar"><span class="lbl">Spells${h.extraCasts ? ` (+${h.extraCasts} extra cast)` : ''}:</span>${h.spells.map(id => { const why = canCast(h, id); const sp = FX[id]?.spell;
      const passive = ['reaction', 'smite', 'strike'].includes(sp?.kind);
      return `<button class="small spellbtn ${h.spellDown.has(id) ? 'down' : ''} ${passive ? 'passive' : ''}" data-cast="${id}" ${why ? 'disabled' : ''} title="${esc(CARD[id].text)}${why ? ' — ' + esc(why) : ''}">${h.spellDown.has(id) ? '⤓ ' : ''}${esc(CARD[id].name)}${h.spellDown.has(id) ? `<span class="flip-cd">${esc(flipCountdownText(h, id))}</span>` : `<span class="flip-badge">Flip ${spellFlipValue(id)}</span>`}</button>`; }).join('')}
</div>` : '';
  const moveInfo = `<div class="moveinfo ${mvWhy ? 'blocked' : ''}" id="moveInfo">${mvWhy ? `<b>Can't move:</b> ${esc(mvWhy)}` : `<b>Move:</b> ${moveBudget(h)} space${moveBudget(h) === 1 ? '' : 's'}`}</div>`;
  const dWhy = dashBlock(h);
  const dashBtn = C.dash?.enabled && !h.dashed ? `<button id="dash" ${dWhy ? `disabled title="${esc(dWhy)}"` : `title="Give up your attack this turn to move up to ${C.dash.multiplier} × Speed (${effSpeed(h) * C.dash.multiplier}). After a Dash: no attack, spell or attack power-up."`}>Double move (Dash)</button>` : '';
  return `<div class="dock-hero">
    <div class="dock-left"><h3 ${CMD.on && !liveComps().some(c => c.ownerId === h.id) ? 'hidden' : ''}>${esc(h.name)}'s turn <span class="muted small">(${esc(h.owner)}) · Move ${moveBudget(h)} left · Attacks ${h.attacks.length} · Plays ${h.playsUsed}/${h.picks.play}${liveComps().filter(c => c.ownerId === h.id).map(c => ` · ${esc(c.name)} ${c.moveLeft} move`).join('')}</span></h3>
      <div class="btnrow toprow">${moveInfo}${CMD.on ? '' : dashBtn}${acts}${CMD.on ? '' : `<button id="endTurn" ${A && A.d6 != null ? 'disabled title="Finish the current attack first"' : ''}>End turn ➜</button>`}</div>
      ${dashBtn && dWhy && !h.attackedThisTurn && !h.castThisTurn ? `<div class="muted small" id="dashWhy">Dash unavailable: ${esc(dWhy)}</div>` : ''}${atkHtml}${spellBar}</div>
    ${CMD.on ? '' : `<div class="dock-hand"><div class="lbl">Power-up hand (${h.hand.length}/${h.picks.slots}) · Deck ${h.deck.length} · Discard ${h.discard.length} <button id="browseCards" class="small" ${h.hand.length + h.spells.length ? '' : 'disabled'} title="Scroll through your power-ups and spells as larger cards; click one for a full-size close-up">Browse cards</button></div>
      <div class="hand">${h.hand.map(id => `<img class="cardimg hand-card ${playOptions(h, id).some(o => !o.disabled) ? 'playable' : ''}" src="${faceOf(id, h)}" data-hand="${h.id}|${id}" data-card="${id}" title="${esc(CARD[id].name)}: ${esc(CARD[id].text)}">`).join('') || '<span class="muted">No power-ups in hand.</span>'}</div></div>`}
  </div>`;
}
// =====================================================================
// v1.13.2 / v1.15.2 GAME SCREEN: map top-left, Character area + Game Log on the right (Initiative list removed), card tray at the bottom
// =====================================================================
const AUTOARM = () => { try { return localStorage.getItem('adventuresInc.autoArm') === '1'; } catch (_) { return false; } };   // test-only: skip "select a card, then Attack"
const CMD = { on: false };
UI.sel = {}; UI.armed = {}; UI.dmPop = null; UI.fullLog = false;
const turnKey = () => `${G.round}:${G.turn}`;
const layOf = h => h.type === 'Caster' ? 'caster' : h.type === 'Hybrid' ? 'hybrid' : 'fighter';
const selName = s => s.id === 'basic' ? 'Basic Attack' : CARD[s.id]?.name || s.id;
function isArmed(h, A) { return AUTOARM() || !CMD.on || UI.armed[h.id] === turnKey() || (A && A.tok && (A.tok.kind === 'special' || A.tok.kind === 'extra' || A.tok.kind === 'wolf')) || h.control === 'npc'; }
const ownTurn = h => !!h && current() === h && h.control !== 'npc' && G.phase === 'battle' && !G.over;
const selectableSpell = (h, id) => !['reaction', 'smite', 'strike'].includes(FX[id]?.spell?.kind);
function attackState(h) {
  const s = UI.sel[h.id], label = s ? (s.kind === 'spell' ? `Cast ${CARD[s.id].name}` : `Attack · ${selName(s)}`) : 'Attack';
  if (!ownTurn(h)) return { off: true, label, why: 'Not your turn.' };
  if (G.atk && G.atk.d6 != null) return { off: true, label, why: 'Finish the current attack first.' };
  if (!s) return { off: true, label, why: 'Select a weapon (Equipment) or a Spell in your tray first.' };
  if (s.kind === 'spell') { const why = canCast(h, s.id); return { off: !!why, label, why }; }
  if (h.dashed) return { off: true, label, why: 'Dashing: no attack this turn.' };
  if (!h.attacks.length) return { off: true, label, why: 'No attacks left this turn.' };
  if (UI.armed[h.id] === turnKey()) return { off: true, label, why: 'Attack ready: pick the target and roll (turn panel on the right).' };
  return { off: false, label };
}
async function pressAttack(h) {
  const st = attackState(h), s = UI.sel[h.id]; if (st.off || !s) { if (st.why) toast(st.why); return; }
  if (s.kind === 'spell') { pushUndo(`cast ${CARD[s.id].name}`); delete UI.sel[h.id]; await castSpell(h, s.id); if (G) { UI.armed[h.id] = turnKey(); renderTable(); } return; }
  pushUndo(`attack with ${selName(s)}`);
  if (!G.atk) G.atk = newAttack(h); const A = G.atk;
  if (A) { const opts = weaponChoices(h, A.tok).filter(o => !o.disabled);
    const want = s.id === 'basic' ? opts.find(o => o.v === '') : opts.find(o => o.v === s.id || String(o.v).split('|')[0] === s.id);
    if (want) { A.weapon = want.v; A.kind = attackKind(A.tok, A.weapon); } else if (s.id !== 'basic') toast(`${selName(s)} can't be used for this attack; using ${opts[0]?.label || 'the default'}.`); }
  UI.armed[h.id] = turnKey(); renderTable();
}
// ---- M1: player actions that used to edit G inside click handlers, as named functions (so they can be sent to the DM's device) ----
function selectFor(h, s) { if (!h) return; if (s) UI.sel[h.id] = s; else delete UI.sel[h.id]; syncSel(h); renderTable(); }
function setAtkTarget(tid) { if (!G.atk || G.atk.d6 != null) return; G.atk.target = tid; renderTable(); }
function setAtkWeapon(v) { if (!G.atk || G.atk.d6 != null) return; G.atk.weapon = v; G.atk.kind = attackKind(G.atk.tok, G.atk.weapon); const hh = current(); if (hh && hh.side === 'pc') UI.sel[hh.id] = { kind: 'weapon', id: !v ? 'basic' : v.split('|')[0] }; renderTable(); }
function adjDmg(d) { if (!G.atk) return; G.atk.adjust += d < 0 ? -1 : 1; evalAttack(); renderTable(); }
function endBearForm(h) { retainEffects(h,f => !f.bear); log(`${h.name} ends Bear form.`, 'play'); renderTable(); }
function renameHero(h, v) { v = String(v || '').trim().slice(0, 50); if (!h || !v) { renderTable(); return; }
  const ch = store.characters.find(c => c.id === h.charId); log(`${h.name} is now called ${v}.`, 'sys'); h.name = v; if (ch && !MP.active) { ch.name = v; delete ch.baseName; delete ch.nameTitle; save(); } renderTable(); }
function playFromHand(h, id) { const fx = FX[id] || {}; if (fx.when === 'beforeRoll' && !G.atk) G.atk = newAttack(h); return playCard(h, id); }
function dashNow(h) { doDash(h); renderTable(); }
// v1.13 (notes 2, 6, 7): the selected weapon or spell drives the range highlight. Selecting a weapon card also switches the
// pending attack to that weapon (and the Weapon dropdown follows); selecting a spell shows that spell's range.
function syncSel(h) {
  const s = UI.sel[h.id], A = G.atk;
  if (!s || s.kind !== 'weapon' || !A || A.d6 != null || current() !== h) return;
  const opts = weaponChoices(h, A.tok).filter(o => !o.disabled);
  const want = s.id === 'basic' ? opts.find(o => o.v === '') : opts.find(o => o.v === s.id || String(o.v).split('|')[0] === s.id);
  if (want) { A.weapon = want.v; A.kind = attackKind(A.tok, A.weapon); A.target = null; }
}
function spellRangeOf(h, id) {   // hexes a spell reaches (0 = self / no map range); null = it rides on a weapon attack
  const sp = FX[id]?.spell; if (!sp) return null;
  if (healingSpells.has(id)) return healingRange(h,id);
  if (id === 'PAL-SPL-03') return 2 + Number(h.widen === 'radius');
  if (sp.kind === 'mistyStep') return sp.move;
  if (sp.melee) return 1;
  if (sp.range != null) return sp.range ? capRange(spellRng(h, sp.range)) : 0;
  const m = /Range (\d+)/.exec(CARD[id]?.text || '');   // hand-resolved spells: the Range printed on the card
  return m ? capRange(spellRng(h, +m[1])) : null;
}
function highlightRange(u) {
  const s = UI.sel[u.id];
  if (s && s.kind === 'spell') { const r = spellRangeOf(u, s.id); if (r != null) return { n: r, spell: true }; }
  return G.atk ? { n: attackRange(u, G.atk), spell: false } : null;
}
// v1.11.1 (note 5): cards in a group always overlap slightly like the mockup (replaces "spread when few"); bigger groups overlap more
function fanStyle(n) { const ov = n <= 1 ? '0px' : `calc(var(--cw) * -${n <= 4 ? 0.55 : n <= 6 ? 0.64 : n <= 8 ? 0.72 : 0.78})`; return `--n:${n};--ov:${ov}`; }
function trayCard(id, cls = '', attrs = '') { const c = CARD[id]; return c ? `<img class="cardimg fcard ty-${tyOf(id)} ${cls}" src="${c.img}" alt="${esc(c.name)}" title="${esc(c.name)}: ${esc(c.text || '')}" ${attrs}>` : ''; }
// which of a hero's cards can be activated right now (popup greys the rest; a pile with none is greyed in the tray)
// v1.11.1 (note 6): Equipment & Abilities are never greyed (callers only grey Spells and Power-ups). Reaction power-ups stay solid while you
// still have a play left (the site offers them when their trigger happens). Spells show usable on your turn unless spent / face down / blocked;
// Smites & Strikes count as usable (they play after a hit).
function spellReady(h, id) {
  const sp = FX[id]?.spell; if (!sp || h.spellSpent.has(id) || h.spellDown.has(id)) return false;
  if (sp.kind === 'reaction') return true;
  if (!ownTurn(h) || h.dashed || h.fx.some(f => f.bear)) return false;
  if (sp.kind === 'smite' || sp.kind === 'strike') { const A = G.atk; return A && A.d6 != null ? smiteOptions(h, A).includes(id) : h.attacks.length > 0; }
  return !canCast(h, id);
}
function activeCards(h) {
  const own = ownTurn(h), out = new Set();
  if (G.phase === 'battle' && !G.over && canPlay(h)) h.hand.forEach(id => { if (isReactPU(id)) out.add(id); });
  h.spells.forEach(id => { if (spellReady(h, id)) out.add(id); });
  if (!own) return out;
  const acts = activations(h, 'turn'); acts.forEach(id => out.add(id));
  if (h.attacks.length && !h.dashed && !(G.atk && G.atk.d6 != null)) { weaponsOf(h).filter(id => usableW(h, id)).forEach(id => out.add(id)); out.add(h.classCard); }
  h.hand.forEach(id => { if (playOptions(h, id).some(o => !o.disabled)) out.add(id); });
  return out;
}
function heroSheet(h, heroView) {
  const ch = store.characters.find(c => c.id === h.charId);
  const stats = atkSummary(h.stats.atk, cardsOf(h), h.type);
  const best = stats.length ? Math.max(...stats.map(x => x.v)) : h.stats.atk;
  const basic = ownTurn(h) && !noBasic(h);
  const selected = UI.sel[h.id]?.id === 'basic';
  const pair = (name, value) => `<div><dt>${name}</dt><dd>${value}</dd></div>`;
  return `<section class="sheet" id="cmdPanel" data-h="${h.id}">
    <div class="sheet-line"><strong>Character sheet</strong><button id="notesBtn" class="small">Notes${ch?.notes ? ' •' : ''}</button></div>
    <div class="identity">
      <div class="charcard" data-tcat="equip" data-h="${h.id}">${trayCard(h.classCard, selected ? 'raised' : '', `data-tcard="${h.classCard}" ${basic ? 'data-sel="weapon|basic"' : ''}`)}</div>
      <div><input id="heroName" class="${h.name.length > 16 ? 'long-name' : ''}" aria-label="Character name" maxlength="50" value="${esc(h.name)}" title="Edit name">
        <div>Level ${h.level} · ${esc(h.style)}</div>
        <small>${esc(h.owner || '')}</small>
        ${heroView ? `<span class="fixed-controller">${h.control === 'npc' ? 'NPC' : 'Player'}</span>` : ''}
      </div>
    </div>
    <div class="sheet-line"><b>Life &nbsp; ${h.life} / ${h.maxLife}</b>${heroView ? lifeBtns(h) : ''}</div>${lifeBar(h)}
    <dl class="attributes">
      ${pair('Speed',effSpeed(h))}${pair('Toughness',effTough(h))}
      <div title="${esc(stats.map(x => x.k + ' +' + x.v).join(', '))}"><dt>Attack</dt><dd>${best}</dd></div>
      ${pair('Resilience',h.stats.res)}${pair('Skill',h.stats.skill)}${pair('Initiative',h.initRoll ?? '—')}
    </dl>
    <div class="badges">${statusBadges(h)}</div>${panelConditions(h)}
    ${h.lohLeft > 0 && h.style === 'Paladin' ? `<small>Lay on Hands · ${h.lohLeft} left</small>` : ''}
    ${h.markId && byId(h.markId)?.life > 0 ? `<small>Marked · ${esc(byId(h.markId).name)}</small>` : ''}
    ${h.freeMove > 0 && current() !== h ? `<small>Free move · ${h.freeMove} spaces</small>` : ''}
    <div class="sheet-line"><strong>${ownTurn(h) ? 'Your turn' : 'Actions'}</strong>${reactionBoxHtml(h)}</div>
    <dl class="budget">${pair('Move',moveBudget(h))}${pair('Attacks',h.attacks.length)}${pair('Plays left',Math.max(0,h.picks.play-h.playsUsed))}</dl>
    <div class="sheet-cards">${[['equip','Equipment'],['abil','Abilities'],['hand','Hand'],...(h.spells.length ? [['spells','Spells']] : [])].map(([key,label]) => `<button class="small" data-cat="${key}" data-h="${h.id}">${label}</button>`).join('')}</div>
  </section>`;
}
function cmdPanel(h) {
  const st = attackState(h), own = ownTurn(h), A = G.atk, dWhy = dashBlock(h);
  return `<div class="sheet-actions">
    <div class="cmd-btns"><button id="attackBtn" class="primary ${st.off ? '' : 'ready'}" ${st.off ? 'disabled' : ''} title="${esc(st.why || 'Roll with the selected card')}">${esc(st.label)}</button>
    ${C.dash?.enabled && !h.dashed ? `<button id="dash" ${!own || dWhy ? `disabled title="${esc(dWhy || 'Not your turn.')}"` : `title="Give up your attack this turn to move up to ${C.dash.multiplier} × Speed (${effSpeed(h) * C.dash.multiplier}). After a Dash: no attack, spell or attack power-up."`}>Dash</button>` : h.dashed ? '<span class="muted small">Dashing</span>' : ''}
    <button id="endTurn" ${!own || (A && A.d6 != null) ? `disabled title="${!own ? 'Not your turn.' : 'Finish the current attack first'}"` : ''}>${compOf(h,'stag') && own ? 'End turn · Stag next' : 'End turn'} ➜</button></div>
  </div>`;
}
const tyOf = id => ({ Equipment: 'equip', Ability: 'abil', Spell: 'spell', 'Power-up': 'pu', Class: 'cls' })[CARD[id]?.type] || 'other';
function pileHtml(h, cat, label, ids, act, selOk) {
  const sel = UI.sel[h.id], grey = cat === 'spells', dim = grey && !ids.some(id => act.has(id));   // v1.11.1: only Spells (and Power-ups) grey
  return `<div class="pgroup ${dim ? 'dim' : ''}" data-tcat="${cat}" data-h="${h.id}" title="Click to see the ${esc(label)} cards large">
    <div class="plbl">${esc(label)} <span>${ids.length}</span></div>
    <div class="fan" style="${fanStyle(ids.length)}">${ids.map(id => {
      const isSel = sel && sel.id === id, can = selOk(id), down = cat === 'spells' && h.spellDown.has(id);
      const face = trayCard(id, `${isSel ? 'raised' : ''} ${act.has(id) ? 'act' : grey ? 'off' : ''} ${down ? 'facedown' : ''} ${can ? 'selectable' : ''}`, `data-tcard="${id}" ${can ? `data-sel="${cat === 'spells' ? 'spell' : 'weapon'}|${id}"` : ''}`);
      if (id === FLUTE_ID && cat === 'equip' && ownTurn(h)) return `<span class="tray-card-wrap" data-flute-card="${FLUTE_ID}">${face}${fluteActHtml(h)}</span>`;
      if (cat === 'spells') return `<span class="tray-card-wrap" data-spell="${id}">${face}<button class="spell-preview" data-preview="${id}" title="Enlarge ${esc(CARD[id].name)}">View · ${down ? esc(flipCountdownText(h,id)) : 'Flip '+spellFlipValue(id)}</button></span>`;
      return face; }).join('') || '<span class="muted small empty">none</span>'}</div></div>`;
}
function heroTray(h) {
  const act = activeCards(h), own = ownTurn(h), lay = layOf(h);
  const wOk = id => own && !!FX[id]?.weapon && usableW(h, id);
  const sOk = id => own && selectableSpell(h, id) && !h.spellSpent.has(id) && !h.spellDown.has(id);
  const hand = h.hand.map(id => `<img class="cardimg fcard hand-card ty-pu ${act.has(id) ? 'playable act' : 'off'}" data-timing="${puTiming(id)}" src="${faceOf(id, h)}" data-hand="${h.id}|${id}" data-card="${id}" title="${esc(CARD[id].name)}: ${esc(CARD[id].text)}">`).join('');
  return `<div class="tray-in hero lay-${lay}" data-h="${h.id}">
    ${pileHtml(h, 'equip', 'Equipment', h.cards.equipment, act, wOk)}
    ${pileHtml(h, 'abil', 'Abilities', h.cards.abilities, act, () => false)}
    <div class="pgroup pu ${h.hand.some(id => act.has(id)) ? '' : 'dim'}" data-tcat="hand" data-h="${h.id}"><div class="plbl">Power-ups <span>${h.hand.length}/${h.picks.slots}</span> <button id="browseCards" class="small" ${h.hand.length + h.spells.length ? '' : 'disabled'} title="Browse your power-ups and spells as large cards">View</button></div>
      <div class="pu-row"><div class="pdeck" data-tcat="deck" data-h="${h.id}" ${C.deckBacks?.[h.type] ? `style="background:url(${IMGV(C.deckBacks[h.type])}) center/100% 100% no-repeat"` : ''} title="Draw deck: ${h.deck.length} cards face down (click: see them A–Z, order hidden)"><span>${h.deck.length}</span></div>
      <div class="fan" style="${fanStyle(h.hand.length)}">${hand || '<span class="muted small empty">no power-ups drawn</span>'}</div>
      <span class="pdisc small" data-tcat="discard" data-h="${h.id}" title="Discard pile">Discard ${h.discard.length}</span></div></div>
    ${h.spells.length ? pileHtml(h, 'spells', 'Spells', h.spells, act, sOk) : ''}
  </div>`;
}
function dmTray() {
  const cu = current(), human = G.dmMode === 'human';
  const enemies=G.monsters.filter(m=>!m.dead);
  return `<div class="tray-in dmtray"><div class="plbl dmlbl">🐉 DM · NPCs <span>${liveMonsters().length} standing · ${human ? 'Human DM: click the glowing NPC to act' : 'Auto DM'}</span></div>
    <div class="npcfan">${enemies.map(m => `<div class="npccard ${cu === m ? 'now' : ''} ${m.life <= 0 ? 'down' : ''}" data-npc="${m.id}" title="${esc(m.name)} · ${cu === m && human ? 'click to Attack / cast / use an ability' : 'click for its stat block'}">
      ${m.card && CARD[m.card] ? `<img class="cardimg fcard" src="${CARD[m.card].img}" alt="${esc(m.name)}">` : `<div class="fcard nocard">${esc(m.name)}</div>`}
      <div class="nc-cap"><span>${esc(m.name===m.kindLabel+' '+m.num ? m.tag : m.name)}</span><b>♥ ${m.life}/${m.maxLife}</b></div></div>`).join('')}</div></div>`;
}
function dmPopHtml() {
  const m = byId(UI.dmPop); if (!m || current() !== m || G.dmMode !== 'human' || G.phase !== 'battle' || G.over) { UI.dmPop = null; return ''; }
  return `<div class="dmpop parchment" id="dmPop"><div class="dmpop-head">${m.card && CARD[m.card] ? `<img class="cardimg" src="${CARD[m.card].img}" alt="${esc(m.name)}">` : ''}<div><h3>${esc(m.name)}'s turn</h3><div class="muted small">❤ ${m.life}/${m.maxLife} · move ${moveBudget(m)} left — drag the token or click a green hex</div></div><button id="dmPopClose" class="small">✕</button></div>${monsterRow(m, 'pop')}</div>`;
}
// shrink the tray cards a little when everything doesn't fit across the screen (piles keep their spread rule)
function fitTray() {
  const tr = $('.table-grid.v111>.tray'); if (!tr) return; tr.style.removeProperty('--ch'); tr.style.removeProperty('--cw');
  const row=tr.querySelector('.npcfan');
  if (row) {
    const active=row.querySelector('.now');
    if (active && row.scrollWidth>row.clientWidth) row.scrollLeft=active.offsetLeft-(row.clientWidth-active.offsetWidth)/2;
    return;
  }
  for (let i = 0; i < 8; i++) { const over = (tr.scrollWidth + 14) / Math.max(1, tr.clientWidth); if (tr.scrollWidth <= tr.clientWidth + 1) break;
    const c = tr.querySelector('.fcard, .pdeck'); if (!c) break; const h = c.getBoundingClientRect().height, nh = Math.max(96, h / over - 3);
    if (nh >= h - 0.5) break; tr.style.setProperty('--ch', nh + 'px'); tr.style.setProperty('--cw', nh * 0.714 + 'px'); }
}
window.addEventListener('resize', () => { if (G && document.body.classList.contains('table')) { fitTray(); camera.paint?.(); } });
function openNotes(h) {
  const ch = store.characters.find(c => c.id === h.charId);
  const m = modal(`<h3>📝 ${esc(h.name)} — notes</h3><textarea id="notesTxt" rows="12" placeholder="Anything you want to remember…">${esc(ch?.notes || h.notes || '')}</textarea><div class="btnrow"><button id="notesClose" class="primary">Save & close</button></div>`, 'notes');
  const ta = $('#notesTxt', m); ta.focus();
  const done = () => { const v = ta.value; h.notes = v; if (ch) { ch.notes = v; save(); } m.remove(); renderTable(); };
  $('#notesClose', m).onclick = done; m.onclick = e => { if (e.target === m) done(); };
}
function logHtml() {
  const L = UI.fullLog ? G.log : G.log.filter(l => l.b || l.k === 'roll' || l.cls === 'round');
  return L.map(l => !UI.fullLog && l.dice ? rollHtml(l) : UI.fullLog ? `<div class="${l.cls} ${l.k === 'roll' ? 'roll' : ''}">${esc(l.msg)}</div>`
    : l.cls === 'round' ? `<div class="round">${esc(l.msg)}</div>` : `<div class="${l.k === 'roll' ? 'roll' : 'brief ' + (l.k || '')}">${esc(l.b ? briefText(l) : l.msg)}</div>`).join('');
}
function stagPanel(R) {
  const moving=R.stag==='move', pet=byId(R.id);
  const buttons=moving
    ? '<button id="stagStay">Stay here</button>'
    : R.cells.map((p,i)=>`<button class="primary" data-stag-hit="${i}">Attack ${esc(byId(p.target)?.name)}</button>`).join('');
  const instruction=moving
    ? R.cells.length ? `Click a highlighted hex or drag the Stag up to ${R.n} hexes. Stay here to attack without moving.` : 'Movement blocked. Stay here to check for adjacent enemies.'
    : 'Choose an adjacent enemy on the map or below. One melee attack, +1 to hit, 1 damage.';
  return `<section class="sheet-actions stag-step" id="stagStep" aria-live="polite">
    <img class="party-face" data-zoom="${STAG_CARD}" src="${IMGV('img/tokens/bestiary/stag.webp')}" alt="Stag">
    <strong>${R.n===2?'Sic ’Em':'Stag turn'} · ${moving?'Move':'Attack'}</strong>
    <div>♥ ${pet.life}/${pet.maxLife}</div><p>${instruction}</p>
    ${buttons}<button id="stagSkip">${moving?'Skip Stag':'Skip attack'}</button>
  </section>`;
}
function pickBar() {
  if (PICK.react?.stag) return '';
  if (PICK.unit) { const P = PICK.unit;
    return `<div class="pickbar unit" id="unitBar">🎯 <b>${esc(P.title)}</b>: click ${P.max > 1 ? `up to ${P.max} highlighted enemies (${P.chosen.length}/${P.max} chosen)` : 'a highlighted enemy'} on the map. <button id="unitAuto" class="small">Pick for me</button>${P.max > 1 ? ` <button id="unitDone" class="small primary" ${P.chosen.length ? '' : 'disabled'}>Done</button>` : ''}</div>`; }
  if (PICK.react) { const R = PICK.react, h = byId(R.id);
    const autoBtn = R.noAuto ? '' : `<button id="reactAuto" class="small">Pick for me</button>`;
    const cancelBtn = R.cancelable ? `<button id="reactCancel" class="small">Cancel</button>` : '';
    return `<div class="pickbar react" id="reactBar">✨ <b>${esc(R.label)}</b>: drag ${esc(h?.name || '')} to a highlighted space (up to ${R.n}${R.teleport ? ', Teleport' : ''}) or click one. ${autoBtn}${cancelBtn}</div>`; }
  if (PICK.area) { const A = PICK.area, h = byId(A.h), cr = A.at ? areaCreatures(h, areaCellsAt(h, A.shape, A.at), A.shape) : null;
    const how = A.shape.kind === 'self' ? `every ${A.shape.enemiesOnly ? 'enemy' : 'creature'} within ${A.shape.radius} of ${esc(h.name)}` : A.shape.kind === 'chain'
      ? `click an enemy within Range ${A.shape.range} (yellow), then up to ${A.shape.jumps} more, each within ${A.shape.within} of the last (${(A.chain || []).length}/${1 + A.shape.jumps} chosen; click a chosen enemy to undo back to it)` : A.shape.kind === 'line' ? `click a space to aim the ${A.shape.len}-space line` : `click a space within Range ${A.shape.range} (yellow) to place the area (radius ${A.shape.radius})`;
    return `<div class="pickbar area" id="areaBar">🔥 <b>${esc(CARD[A.id].name)}</b>: ${how}. ${cr ? `In the area: <b id="areaWho">${cr.all.length ? cr.all.map(u => esc(u.name) + (u.side === 'pc' ? ' (ally!)' : '')).join(', ') : 'nobody'}</b>. ` : ''}Saves: 1d6 + Resilience vs DC ${(C.areaSpells.dcBase ?? 3) + (h.stats.skill || 0)}.
      <button id="areaOk" class="small primary" ${A.at ? '' : 'disabled'}>Confirm</button>${A.shape.kind === 'self' ? '' : ' <button id="areaAuto" class="small">Place for me</button>'} <button id="areaCancel" class="small">Cancel</button></div>`; }
  return '';
}
// v1.11: maps with a finer grid than the one printed on the art draw their own grid lines (one cached path)
// Render from the same centers as token placement and targeting. Each hex
// contributes its east and two lower edges, so shared lines have uniform weight.
let gridCache;
function battleGrid(){
  const radius=GR.hexRadius, key=[radius,GR.imgW,GR.imgH].join(':');
  if(gridCache?.key!==key){
    const lines=[];
    for(let r=-1;r<=GMAX.r;r++)for(let c=-1;c<=GMAX.c;c++){
      const {x,y}=hexPx(c,r);
      lines.push(`M${(x+HW/2).toFixed(3)} ${y-radius/2}v${radius}l${(-HW/2).toFixed(3)} ${radius/2}l${(-HW/2).toFixed(3)} ${-radius/2}`);
    }
    const d=lines.join('');
    gridCache={key,html:`<g class="battle-grid${GK>1?' finegrid':''}" fill="none" aria-hidden="true">
      <path id="hex-mesh" d="${d}" stroke="#21180f" stroke-opacity=".5" stroke-width="1.65"/>
      <use href="#hex-mesh" transform="translate(0 1.35)" stroke="#fff1c4" stroke-opacity=".27" stroke-width="1"/>
    </g>`};
  }
  return gridCache.html;
}
function overlaySvg() {
  const u = current(); const polys = [battleGrid()];
  if (G.phase === 'battle' && !G.over && u && enforce() && !PICK.react?.stag) {
    const hvw = heroViewOf();
    const mover = u.side === 'pc' ? (hvw && hvw !== u ? null : u) : G.dmMode === 'human' && !hvw ? u : null;
    if (mover && moveBudget(mover) > 0 && !G.busy) for (const [k, cost] of reachable(mover, moveBudget(mover))) { if (!cost) continue; const [c, r] = k.split(',').map(Number); polys.push(`<polygon class="mv" points="${hexPoly(c, r)}"></polygon>`); }
    if (u.side === 'pc' && !G.atk && u.attacks.length) G.atk = newAttack(u);
    if (u.side === 'pc' && !(G.atk && G.atk.d6 != null) && !(hvw && hvw !== u)) {
      const HR = highlightRange(u), rng = HR ? HR.n : 0; G.hlRange = HR ? { n: rng, spell: HR.spell, by: u.id } : null;
      for (let r = 0; r <= GMAX.r; r++) for (let c = 0; c <= GMAX.c; c++) { if (!inBounds(c, r)) continue; const d = hexDist(u, { c, r }); if (d >= 1 && d <= rng) polys.push(`<polygon class="rg${HR.spell ? ' sp' : ''}${d === rng ? ' edge' : ''}" points="${hexPoly(c, r)}"/>`); }
    }
    if (u.side === 'npc' && G.dmMode === 'human' && !G.busy && !hvw) {
      if (u.blinking) blinkHexes(u).forEach(p => polys.push(`<polygon class="blink" points="${hexPoly(p.c, p.r)}"/>`));
      else if (npcAnyRanged(u) && !u.attacked && !u.dashed) for (let r = 0; r <= GMAX.r; r++) for (let c = 0; c <= GMAX.c; c++) { if (!inBounds(c, r)) continue; const d = hexDist(u, { c, r }); if (d >= 1 && d <= npcMaxRange(u)) polys.push(`<polygon class="rg${d === npcMaxRange(u) ? ' edge' : ''}" points="${hexPoly(c, r)}"/>`); }
    }
  }
  for (const [k, t] of G.terrain || []) { const [c, r] = k.split(',').map(Number); polys.push(`<polygon class="terr ${t.type}" points="${hexPoly(c, r)}"></polygon>`); }
  Object.entries(G.snares || {}).forEach(([hid, p]) => polys.push(`<polygon class="snare" points="${hexPoly(p.c, p.r)}"></polygon>`));
  if (G.phase === 'battle' && !G.over && u && u.side === 'pc' && u.control !== 'npc' && !G.busy) liveComps().filter(c => c.ownerId === u.id && c.moveLeft > 0).forEach(c => { for (const [k, cost] of reachable(c, c.moveLeft)) { if (!cost) continue; const [cc, r] = k.split(',').map(Number); polys.push(`<polygon class="mv comp" points="${hexPoly(cc, r)}"/>`); } });
  heroesThrown().forEach(({ h, w, pos }) => polys.push(`<polygon class="thrown" points="${hexPoly(pos.c, pos.r)}"></polygon>`));
  if (PICK.react && PICK.react.stag!=='attack') PICK.react.cells.forEach(p => polys.push(`<polygon class="react" points="${hexPoly(p.c, p.r)}"></polygon>`));
  if (PICK.area) { const A = PICK.area, h = byId(A.h);
    if (A.shape.kind !== 'self') (A.shape.kind === 'chain' ? chainNext(h, A.shape, A.chain || []) : A.centres).forEach(p => polys.push(`<polygon class="area-c" points="${hexPoly(p.c, p.r)}"/>`));
    if (A.at && h) areaCellsAt(h, A.shape, A.at).forEach(p => polys.push(`<polygon class="area" points="${hexPoly(p.c, p.r)}"/>`)); }
  return `<svg class="overlay" viewBox="0 0 ${GR.imgW} ${GR.imgH}" preserveAspectRatio="none">${polys.join('')}</svg>`;
}
const heroesThrown = () => G.heroes.flatMap(h => Object.keys(h.thrown).flatMap(w => thrownAt(h, w).map(pos => ({ h, w, pos }))));
function tokensHtml() {
  const W0 = HW / GR.imgW * 100;
  return units().filter(u => !u.dead && !(u.comp && u.life <= 0 && compOwner(u)?.dead)).map(u => { const p = hexPx(u.c, u.r);
    const W = W0 * (u.side !== 'npc' ? 1 : u.size === 'Giant' ? 2.9 : u.size === 'Large' ? 1.25 : 1), sz = u.side === 'npc' ? 'sz-' + (u.size || 'Medium').toLowerCase() : '';
    return `<div class="token ${u.side} ${sz} ${u.comp ? 'comp' : ''} ${u.life <= 0 ? 'down' : ''} ${isDownHero(u) ? 'dying' : ''} ${u.flashLA > Date.now() - 1500 ? 'la-flash' : ''} ${current() === u ? 'active' : ''} ${HURT[u.id] > Date.now() ? 'hurt' : ''} ${G.atk && G.atk.target === u.id ? 'targeted' : ''} ${(PICK.unit?.ids.includes(u.id) || PICK.react?.cells.some(p=>p.target===u.id)) ? 'pickable' : ''} ${PICK.unit && PICK.unit.chosen.includes(u.id) ? 'picked' : ''} ${isHidden(u) ? 'is-hidden' : ''} ${canDrag(u) ? 'draggable' : ''}" data-tok="${u.id}" style="left:${p.x / GR.imgW * 100}%;top:${p.y / GR.imgH * 100}%;width:${W}%${u.color ? ';--tc:' + u.color : ''}"
     aria-label="${esc(u.name)} · ${u.life}/${u.maxLife} Life">
      ${u.comp==='stag'?`<span class="portrait stag" style="${portraitStyle(STAG_CARD)}"></span>`:
        u.comp?`<span class="mlabel comp">${u.icon}</span>`:
        u.side==='pc'?`<span class="portrait" style="background-image:url(${heroPortrait(u.classCard)})"></span>`:
        u.card?`<span class="portrait npcp" style="${portraitStyle(u.card)}"></span><span class="mbadge">${u.num??''}</span>`:
        `<span class="mlabel">${esc(u.tag)}</span>`}
      <i class="tlife">${u.life}</i>${tokenConditions(u)}</div>`;
  }).join('');
}
// Per-device view only. Reapply after table renders without changing G or the multiplayer snapshot.
const camera = { x: 0, y: 0, zoom: 1, log: true };
function wireCamera() {
  const map = $('#map'), area = map.parentElement;
  const clamp = (v, limit) => Math.max(-limit, Math.min(limit, v));
  function paint() {
    const w = map.offsetWidth * camera.zoom, h = map.offsetHeight * camera.zoom;
    camera.x = clamp(camera.x, Math.max(area.clientWidth, w) / 2);
    camera.y = clamp(camera.y, Math.max(area.clientHeight, h) / 2);
    map.style.transform = `translate(${camera.x}px,${camera.y}px) scale(${camera.zoom})`;
  }
  function zoom(factor, x = 0, y = 0) {
    if (map.querySelector('.dragging')) return;
    const floor = Math.min(0.6, area.clientWidth / map.offsetWidth, area.clientHeight / map.offsetHeight);
    const next = Math.max(floor, Math.min(4, camera.zoom * factor));
    const ratio = next / camera.zoom;
    camera.x = x + (camera.x - x) * ratio;
    camera.y = y + (camera.y - y) * ratio;
    camera.zoom = next;
    paint();
  }
  map.oncontextmenu = e => e.preventDefault();
  let drag;
  map.addEventListener('pointerdown', e => {
    if (e.button !== 2) return;
    e.preventDefault();
    e.stopPropagation();
    map.setPointerCapture(e.pointerId);
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY };
    map.classList.add('panning');
  }, true);
  map.onpointermove = e => {
    if (!drag || drag.id !== e.pointerId || !(e.buttons & 2)) return;
    camera.x += e.clientX - drag.x;
    camera.y += e.clientY - drag.y;
    drag.x = e.clientX;
    drag.y = e.clientY;
    paint();
  };
  map.onlostpointercapture = map.onpointercancel = map.onpointerup = e => {
    if (drag && drag.id === e.pointerId) {
      drag = null;
      map.classList.remove('panning');
    }
  };
  map.addEventListener('wheel', e => {
    if (e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    const r = area.getBoundingClientRect();
    zoom(Math.pow(1.12, -Math.sign(e.deltaY)), e.clientX - r.left - r.width / 2, e.clientY - r.top - r.height / 2);
  }, { passive: false });
  $('#zoomIn').onclick = () => zoom(1.2);
  $('#zoomOut').onclick = () => zoom(1 / 1.2);
  $('#fitMap').onclick = () => {
    camera.x = camera.y = 0;
    camera.zoom = Math.min(1, area.clientHeight / map.offsetHeight, area.clientWidth / map.offsetWidth);
    paint();
  };
  $$('#initTracker [data-unit]').forEach(item => {
    const unit = byId(item.dataset.unit), token = tokEl(unit);
    if (!token) return;
    const icon = document.createElement('i');
    icon.style.backgroundImage = token.querySelector('.portrait')?.style.backgroundImage || 'none';
    if (unit.side === 'npc' && unit.card) icon.style.cssText = portraitStyle(unit.card);
    icon.textContent = unit.comp ? unit.icon : '';
    item.prepend(icon);
    const hp = document.createElement('small');
    hp.textContent = unit.life + '/' + unit.maxLife;
    if (unit.initRoll != null) {
      const score = document.createElement('b');
      score.className = 'init-score';
      const mod = unit.initRoll - unit.initDie;
      score.textContent = String(unit.initRoll);
      score.title = unit.initDie == null ? 'Initiative ' + unit.initRoll
        : `Initiative: ${unit.initDie} (die) ${mod < 0 ? '−' : '+'} ${Math.abs(mod)} (bonus) = ${unit.initRoll}`;
      score.setAttribute('aria-label',score.title);
      score.tabIndex = 0;
      hp.append('  ·  ', score);
    }
    item.append(hp);
    item.onmouseenter = () => token.classList.add('located');
    item.onmouseleave = () => token.classList.remove('located');
    item.ondblclick = () => {
      camera.x = (0.5 - parseFloat(token.style.left) / 100) * map.offsetWidth * camera.zoom;
      camera.y = (0.5 - parseFloat(token.style.top) / 100) * map.offsetHeight * camera.zoom;
      paint();
    };
    if (item.classList.contains('now')) item.scrollIntoView({block:'nearest', inline:'center'});
  });
  const log = $('.journal>.log');
  function showLog() {
    log.classList.toggle('folded', !camera.log);
    $('#foldLog').textContent = camera.log ? '−' : '+';
    $('#foldLog').setAttribute('aria-expanded', String(camera.log));
  }
  $('#foldLog').onclick = () => { camera.log = !camera.log; showLog(); };
  $('#logFull').addEventListener('click', () => { camera.log = true; }, true);
  showLog();
  paint();
  camera.paint = paint;
  const preview = $('.journal .cardPreview');
  $$('.tray img.fcard, .sheet img.fcard').forEach(card => {
    card.onmouseenter = () => {
      if (G.aiPlay?.pending) return;
      preview.src = card.src;
      preview.hidden = false;
    };
    card.onmouseleave = card.onmousedown = () => { preview.hidden = true; };
  });
}

// Only the chosen card is public. The room's normal snapshots still mask hands and decks.
async function previewPlay(actor,id,label='',target=null) {
  if (!G || G.phase!=='battle' || G.over || !CARD[id] || MP.remote) return;
  if (actor.side==='npc' ? G.dmMode!=='auto' : actor.control!=='npc') return;
  const play={actor:actor.id,id,label,target:target?.id || null,pending:true};
  G.aiPlay=play;
  paintPlay();
  MP.onRender?.();
  // Use battle waits so pause, stop and leaving work even before a card is spent.
  const delay=paceKey()==='test' ? paceMs() : Math.max(950,Math.round(paceMs()*1.45));
  await sleep(delay);
  if (G?.aiPlay===play) {
    play.pending=false;
    paintPlay();
    MP.onRender?.();
  }
}
function paintPlay() {
  const slot=$('#aiPlay');
  if (!slot) return;
  const play=G.aiPlay, actor=play && byId(play.actor), card=play && CARD[play.id];
  slot.hidden=!actor || !card || !!G.over;
  if (slot.hidden) { slot.replaceChildren(); return; }
  const target=play.target && byId(play.target);
  const title=play.label || card.name;
  const hover=$('.journal .cardPreview');
  if (hover) hover.hidden=true;
  slot.dataset.pending=String(play.pending);
  slot.dataset.kind=actor.side==='npc'?'enemy':tyOf(play.id);
  slot.innerHTML=`<div class="play-state">${play.pending?'Up next':'Last played'} · ${esc(actor.name)}</div>
    <img class="play-face" alt="${esc(card.name)}" src="${esc(cardSrc(play.id,actor))}" tabindex="0" role="button" title="Enlarge ${esc(card.name)}">
    <strong>${esc(title)}</strong>${target ? `<small>Target · ${esc(target.name)}</small>` : ''}`;
  const face=$('.play-face',slot);
  face.onclick=()=>zoomCard(play.id);
  face.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();face.click();}};
}

// Counters survive network snapshots without revealing the identities of drawn cards.
const seenDraws=new Map();
function animateDraws(owner) {
  if (G.phase==='setup') seenDraws.clear();
  const previous=owner && seenDraws.get(owner.id);
  for (const hero of G.heroes) seenDraws.set(hero.id,hero.drawCount||0);
  if (previous==null || G.over) return;
  const n=(owner.drawCount||0)-previous;
  if (n<=0 || !combatMotion()) return;
  const deck=$('.tray .pdeck')?.getBoundingClientRect();
  if (!deck) return;
  $$('.tray .hand-card').slice(-n).forEach((card,i)=>{
    const box=card.getBoundingClientRect();
    card.animate([
      {transform:`translate(${deck.left-box.left}px,${deck.top-box.top}px) scale(.92) rotate(-6deg)`,opacity:.3},
      {transform:'none',opacity:1}
    ],{duration:220,delay:i*45,fill:'backwards',easing:'ease-out'});
  });
}
function renderTable() {
  if (!G) return;
  if (MP.onRender) queueMicrotask(() => MP.onRender());   // M2: the DM's device sends the new state to the room
  auditLife();
  const offsets = new Map(['#heroList','#foeList','.sheet','.turn-info'].map(sel=>[sel,$(sel)?.scrollTop || 0]));
  const previous = $('.side')?.dataset.actor;
  const v = viewer(), hv = v.kind === 'hero' ? byId(v.id) : null;
  document.body.className = 'table ' + (hv ? 'view-hero' : 'view-dm');
  
  // v1.11 tray owner: the hero whose view this is; in the DM view a Run-by-me hero's own turn shows that hero's tray, otherwise the DM tray
  const cu0 = G.phase === 'battle' && !G.over ? current() : null;
  const trayH = hv || (cu0 && cu0.side === 'pc' && !cu0.comp && cu0.control !== 'npc' ? cu0 : null);
  const lay = trayH ? layOf(trayH) : 'dm';
  CMD.on = !!(trayH && cu0 === trayH);
  if (UI.dmPop && (!cu0 || cu0.id !== UI.dmPop)) UI.dmPop = null;
  const dmPopOk = !hv && !!UI.dmPop;
  const stag = PICK.react?.stag && PICK.react;
  const actions = stag ? stagPanel(stag) : trayH ? cmdPanel(trayH) : '';

  const cu = G.phase === 'battle' && !G.over ? current() : null;
  const whose = !cu ? '' : stag ? `<span class="whose me" id="whose">Stag · ${stag.stag==='move'?'Move':'Attack'}</span>` : cu.side === 'npc' ? `<span class="whose dm" id="whose">${esc(cu.name)} · ${G.dmMode === 'auto' ? 'Auto DM' : 'Human DM'}</span>`
    : cu.control === 'npc' ? `<span class="whose npc" id="whose">${esc(cu.name)} (NPC hero) is acting</span>` : `<span class="whose me" id="whose">${esc(cu.name)}'s turn — your move</span>`;
  app.innerHTML = `<header class="topbar"><b>Adventures Inc</b><span class="round">${G.phase === 'battle' ? 'Round ' + G.round : 'Setup'}</span>${!MP.remote && G.phase==='battle' && !G.over ? '<span class="battle-controls"><button id="pauseBattle" title="Pause battle (Esc)">Pause</button><button id="stopBattle" title="Stop all current and queued actions. Keep the board open for review." class="danger">Stop</button></span>' : ''}${whose}${viewSelHtml(v)}<span class="tb-gap"></span>
    <button id="undo" class="small" ${!UNDO.stack.length || (G.busy && !PICK.react?.stag) || G.aiTurn || G.phase !== 'battle' ? 'disabled' : ''} title="Undo the last action (Ctrl+Z / Cmd+Z). ${UNDO.stack.length ? 'Last: ' + esc(UNDO.stack[UNDO.stack.length - 1].label) : 'Nothing to undo yet'}">↶ Undo${UNDO.stack.length ? ` (${UNDO.stack.length})` : ''}</button>
    <button id="settingsBtn" class="small" title="Table settings: action speed, combat animations, narrator, voice, volume">Settings</button>
    <button id="freeMove" class="small ${G.freeMove ? 'on-warn' : ''}" title="Override: drag any token anywhere and ignore range limits">${G.freeMove ? '🔓 Free move ON' : 'Rules: move & range'}</button>
    <div class="toggle small" id="dmToggle"><button data-dm="auto" class="${G.dmMode === 'auto' ? 'on' : ''}">Auto DM</button><button data-dm="human" class="${G.dmMode === 'human' ? 'on' : ''}">Human DM</button></div>
    <button id="leave">Leave Encounter</button></header>
    <div class="table-grid v111 lay-${lay} ${hv ? 'heroview' : 'herolist'}" data-view="${hv ? 'hero:' + hv.id : 'dm'}">
      <aside class="journal">
      <section class="log parchment"><h3>Battle Log <button id="foldLog" aria-label="Toggle battle log" class="small"></button><button id="logFull" class="small" title="Show every rules line, or just the short version">${UI.fullLog ? 'Short log' : 'Full log'}</button></h3><div class="loglines">${logHtml()}</div></section>
        <section id="aiPlay" aria-live="polite" aria-atomic="true" hidden></section>
        <img class="cardPreview" alt="" hidden>
      </aside>
      <aside class="side" data-actor="${cu?.id || G.phase}">
        <div class="sheet-scroll" ${stag && hv ? 'inert' : ''}>
        ${hv ? heroSheet(hv, true) : ''}
        <div class="turn-info">${!hv && stag ? actions : pickBar()}
      <section class="dock ${cu?.side==='pc'&&!stag&&(!hv||cu===hv)?'hero-turn':'parchment'}" ${stag ? 'inert' : ''}>${hv && current() && current() !== hv && G.phase === 'battle' && !G.over ? publicDock(hv) : actionDock()}</section>${!hv && !stag ? actions : ''}</div>
      <div class="details" ${stag ? 'inert' : ''}>
      ${hv ? ''
      : `<aside class="heroes" id="heroList"><div class="hl-head muted small">Adventure Party · ${G.heroes.length}</div>${G.heroes.map(h => heroPanel(h)).join('')}</aside>`}

      ${hv ? '' : `<aside class="dm" id="foeList"><h3 class="hl-head">Enemies · ${G.monsters.length} <span>${G.dmMode === 'auto' ? 'Auto DM' : 'Human DM'}</span></h3>${G.monsters.some(m => m.la && m.life > 0) ? `<div class="la-pool small" id="laPool" title="Legendary Actions: used at the end of a hero's turn. Shared pool ${laPoolSize()} per round (1 with 1-2 heroes, 2 with 3+), max ${C.legendary.maxDamagingPerRound} damaging per round. Legendary N NPCs have their own pool.">⚡ Legendary pool: <b>${G.laPool ?? laPoolSize()}</b>/${laPoolSize()}${G.laDamaging ? ' · damaging used' : ''}</div>` : ''}<div class="mons">${G.monsters.map(m => monsterRow(m, UI.dmPop === m.id && dmPopOk ? 'noact' : '')).join('')}</div></aside>`}
      </div></div>
      ${hv ? actions : ''}</aside>
      <main class="center"><div class="map ${GK > 1 ? 'fine' : ''}" id="map" data-grid="${GMAX.c}x${GMAX.r}" style="background-image:url(${IMGV(G.map.img)})">${overlaySvg()}${tokensHtml()}</div>
        ${G.phase === 'battle' ? trackerHtml(v) : ''}
        <div class="mapTools" title="Right-drag the map to pan · Wheel to zoom">
          <button id="zoomIn" aria-label="Zoom in">+</button>
          <button id="fitMap" aria-label="Fit map">◎</button>
          <button id="zoomOut" aria-label="Zoom out">−</button>
        </div></main>
      <footer class="tray parchment" ${stag ? 'inert' : ''}>${trayH ? heroTray(trayH) : dmTray()}</footer>
    </div>${dmPopOk ? dmPopHtml() : ''}`;
  G.flash = null;
  wire();
  wireCamera();
  wireConditions();
  const auto=cu && (cu.side==='npc'?G.dmMode==='auto':cu.control==='npc');
  if(auto&&!stag&&!PICK.react&&!PICK.area&&!PICK.unit){
    $('.sheet-scroll').classList.add('watching');
  }
  const changed = previous !== $('.side').dataset.actor;
  for (const [sel,top] of offsets) {
    const panel=$(sel);
    if (panel) panel.scrollTop=changed && (sel==='.turn-info'||sel==='.sheet') ? 0 : top;
  }
  // Move only the relevant list and only on a turn transition.
  if (changed) for (const list of $$('#foeList,#heroList')) {
    const row=list.querySelector('.mon.active,.hero-panel.active');
    if (!row) continue;
    const rect=row.getBoundingClientRect(), bounds=list.getBoundingClientRect();
    if (rect.top<bounds.top+32 || rect.bottom>bounds.bottom) list.scrollTop+=rect.top-bounds.top-32;
  }
  const info=$('.turn-info');
  const prompt=info.querySelector('#stagStep,.pickbar,.areabar,#smiteRow,.result,.aim');
  if (prompt) info.scrollTop+=prompt.getBoundingClientRect().top-info.getBoundingClientRect().top;
  fitTray();
  paintPlay();
  animateDraws(trayH);
}
function wire() {
  wireZoom(app);
  { const rb = $('#reactAuto'); if (rb) rb.onclick = () => endPick('react', PICK.react?.auto);
    const rcan = $('#reactCancel'); if (rcan) rcan.onclick = () => endPick('react', null);
    const ok = $('#areaOk'); if (ok) ok.onclick = () => { if (PICK.area?.at) endPick('area', PICK.area.at); };
    const cc = $('#areaCancel'); if (cc) cc.onclick = () => endPick('area', null);
    { const ua = $('#unitAuto'); if (ua) ua.onclick = () => unitPickAuto(); const ud = $('#unitDone'); if (ud) ud.onclick = () => unitPickDone(); }
    const aa = $('#areaAuto'); if (aa) aa.onclick = () => { const P = PICK.area; if (!P) return; const a = autoArea(byId(P.h), P.id); if (a) { P.at = a.at; if (a.at.ids) P.chain = [...a.at.ids]; renderTable(); } else toast(`${CARD[P.id].name}: no good place (no enemy, or more allies than enemies). Pick a space or Cancel.`); };
    const mp = $('#map');
    if (mp && !(PICK.react || PICK.area || PICK.unit)) mp.addEventListener('click', ev => clickMove(ev, mp));   // v1.10: click a green hex to move (heroes and Human-DM NPCs)
    if (mp && (PICK.react || PICK.area)) mp.addEventListener('click', ev => {
      const m2 = $('#map') || mp, r = m2.getBoundingClientRect(); if (!r.width) return; const hx = pxToHex((ev.clientX - r.left) / r.width * GR.imgW, (ev.clientY - r.top) / r.height * GR.imgH);
      if (PICK.react?.stag==='attack') {
        const id=ev.target.closest('[data-tok]')?.dataset.tok;
        const target=PICK.react.cells.find(x=>x.target===id || footprint(byId(x.target)).some(p=>p.c===hx.c && p.r===hx.r));
        if (target) endPick('react',target); else toast('Choose a highlighted enemy or skip the attack.');
        return;
      }
      if (PICK.react) { const p = PICK.react.cells.find(x => x.c === hx.c && x.r === hx.r); if (p) endPick('react', p); else toast(`${PICK.react.label}: pick a highlighted space.`); return; }
      if (PICK.area && PICK.area.shape.kind === 'chain') { const P = PICK.area, h = byId(P.h), ch = P.chain = P.chain || [];   // v1.10.2 Chain Lightning II: click the links one by one
        const m = liveMonsters().find(u => footprint(u).some(q => q.c === hx.c && q.r === hx.r));   // v1.11: any of a Giant's 7 hexes
        if (m && ch.includes(m.id)) ch.splice(ch.indexOf(m.id));
        else if (m && chainNext(h, P.shape, ch).includes(m)) ch.push(m.id);
        else { toast(`${CARD[P.id].name}: ${ch.length >= 1 + P.shape.jumps ? 'the chain is full (Confirm, or click a chosen enemy to undo)' : ch.length ? `pick an enemy within ${P.shape.within} of ${byId(ch[ch.length - 1]).name}` : `pick an enemy within Range ${P.shape.range}`}.`); return; }
        P.at = ch.length ? { ids: [...ch] } : null; renderTable(); return; }
      if (PICK.area && PICK.area.shape.kind !== 'self') { if (PICK.area.centres.some(x => x.c === hx.c && x.r === hx.r)) { PICK.area.at = { c: hx.c, r: hx.r }; renderTable(); } else toast(`${CARD[PICK.area.id].name}: out of range.`); }
    }); }
  const on = (sel, fn) => { const el = $(sel); if (el) el.onclick = fn; };
  const U = (label, fn) => (...a) => { pushUndo(typeof label === 'function' ? label(...a) : label); return fn(...a); };   // snapshot, then act
  $$('[data-inspect]').forEach(el=>el.onclick=e=>{e.stopPropagation();inspectParty(byId(el.dataset.inspect));});
  on('#pauseBattle',()=>pauseBattle());
  on('#stopBattle',()=>pauseBattle('stop'));
  on('#undo', () => doUndo());
  on('#stagStay', () => endPick('react',{stay:true}));
  on('#stagSkip', () => endPick('react',null));
  $$('[data-stag-hit]').forEach(b=>b.onclick=()=>endPick('react',PICK.react.cells[+b.dataset.stagHit]));
  // v1.11 tray + command panel
  on('#attackBtn', () => pressAttack(current()));
  on('#logFull', () => { UI.fullLog = !UI.fullLog; renderTable(); });
  on('#notesBtn', () => { const h = byId($('#cmdPanel')?.dataset.h); if (h) openNotes(h); });
  { const hn = $('#heroName'); if (hn) hn.onchange = () => renameHero(byId($('#cmdPanel').dataset.h), hn.value); }
  $$('[data-sel]').forEach(el => el.addEventListener('click', e => { e.stopPropagation(); const h = byId(el.closest('[data-h]').dataset.h); if (!h || !ownTurn(h)) return;
    const [kind, id] = el.dataset.sel.split('|'); const s = UI.sel[h.id];
    selectFor(h, s && s.id === id ? null : { kind, id }); }));
  $$('.spell-preview').forEach(el => el.onclick = () =>
    openHeroCategory(el.closest('[data-h]').dataset.h, 'spells', el.dataset.preview));
  $$('[data-tcat]').forEach(el => el.addEventListener('click', e => { if (e.target.closest('[data-sel], [data-hand], button')) return; e.stopPropagation();
    const inner = e.target.closest('[data-tcat]'); if (inner !== el) return;
    const card = e.target.closest('[data-tcard]'); openHeroCategory(el.dataset.h, el.dataset.tcat, card ? card.dataset.tcard : null); }));
  $$('[data-npc]').forEach(el => el.onclick = () => { const m = byId(el.dataset.npc); if (!m) return;
    if (m === current() && G.dmMode === 'human' && G.phase === 'battle' && !G.over && !heroViewOf()) { UI.dmPop = UI.dmPop === m.id ? null : m.id; renderTable(); }
    else openNpcCategory(m.id); });
  on('#dmPopClose', () => { UI.dmPop = null; renderTable(); });
  on('#settingsBtn', () => openSettings());
  on('#dash', U('Dash', () => dashNow(current())));
  on('#browseCards', () => openCardBrowser(current()));
  { const vs = $('#viewSel'); if (vs) vs.onchange = e => setView(e.target.value); }
  $$('[data-cat]').forEach(el => el.addEventListener('click', e => { e.stopPropagation(); e.preventDefault();
    const card = e.target.closest('[data-zoom], [data-card], [data-hand]'); const sid = card ? (card.dataset.zoom || card.dataset.card || (card.dataset.hand || '').split('|')[1]) : null;
    openHeroCategory(el.dataset.h, el.dataset.cat, sid); }, true));
  $$('[data-ncat]').forEach(el => el.addEventListener('click', e => { e.stopPropagation(); e.preventDefault(); openNpcCategory(el.dataset.ncat); }, true));
  $$('.token.pc').forEach(t => t.addEventListener('click', () => { if (t.dataset.dragged || PICK.react || PICK.area || PICK.unit || Date.now() - LAST_DRAG < 350) return;
    const m = current();
    if (!m || m.side !== 'npc' || G.dmMode !== 'human' || heroViewOf() || G.busy) {
      inspectParty(byId(t.dataset.tok)); return;
    }
    const h = byId(t.dataset.tok); if (!h || monsterCanAttack(m, h)) { toast(`${m.name} can't target ${h ? h.name : 'that'}: ${h ? monsterCanAttack(m, h) : ''}`); return; }
    UI.dmTarget = { m: m.id, h: h.id }; renderTable(); }));
  { const dt = $('#dmTarget'); if (dt) dt.onchange = e => { UI.dmTarget = { m: current()?.id, h: e.target.value }; }; }
  $$('.hero-panel .hp-head, #foeList .hp-head').forEach(el => el.addEventListener('click', e => { if (e.target.closest('button, [data-zoom], [data-ncat]')) return;
    const id = el.closest('[data-unit]').dataset.unit; if (current()?.id === id) return; UI.open.has(id) ? UI.open.delete(id) : UI.open.add(id); renderTable(); }));
  on('#leave', () => G.phase==='setup' || G.over ? stopBattle() : pauseBattle('leave'));
  on('#freeMove', () => { G.freeMove = !G.freeMove; log(G.freeMove ? 'Free move ON: any token can be dragged anywhere and range is not enforced.' : 'Free move OFF: movement and range rules enforced.', 'sys'); renderTable(); });
  $$('#dmToggle [data-dm]').forEach(b => b.onclick = async () => {
    G.dmMode = store.dmMode = b.dataset.dm; save(); log(`DM mode: ${G.dmMode === 'auto' ? 'Auto DM' : 'Human DM'}.`, 'sys'); renderTable();
    const u = current(); if (G.dmMode === 'auto' && u && u.side === 'npc' && !G.busy && G.phase === 'battle' && !G.over) await autoMonsterTurn(u);
  });
  $$('[data-life]').forEach(b => b.onclick = e => { e.stopPropagation(); const u = byId(b.dataset.life); const d = +b.dataset.d; pushUndo(`manual Life change on ${u.name}`);
    if (d < 0) { damage(u, 1, { byHero: false }); log(`Manual: ${u.name} −1 Life (${u.life}/${u.maxLife}).`, 'muted'); }
    else gainLife(u, 1, 'Manual + button (a person at the table)'); if (!checkEnd()) renderTable(); });
  $$('[data-hand]').forEach(el => el.onclick = e => { e.stopPropagation(); const [hid, id] = el.dataset.hand.split('|'); const h = byId(hid); zoomCard(id, playOptions(h, id)); });
  $$('[data-act]').forEach(b => b.onclick = U(() => `use ${CARD[b.dataset.act].name}`, () => useActivation(current(), b.dataset.act)));
  on('#startBattle', () => startBattle());
  on('#rematch', () => startTable());
  on('#toLobby', () => { G = null; showLobby(); });
  on('#toDmSetup', () => { G = null; showDmSetup(); });
  const at = $('#atkTarget'); if (at) at.onchange = e => setAtkTarget(e.target.value);
  const aw = $('#atkWeapon'); if (aw) aw.onchange = e => setAtkWeapon(e.target.value);
  on('#rollAtk', U('attack roll', rollHeroAttack));
  on('#applyDmg', U('apply Damage', () => finishAttack(true)));
  on('#missOk', U('miss', () => finishAttack(false)));
  on('#dmgMinus', U('Damage adjust', () => adjDmg(-1)));
  on('#dmgPlus', U('Damage adjust', () => adjDmg(1)));
  on('#endTurn', U(() => `end ${current()?.name}'s turn`, () => endTurn()));
  $$('[data-cast]').forEach(b => b.onclick = U(() => `cast ${CARD[b.dataset.cast].name}`, async () => { const h = current(); await castSpell(h, b.dataset.cast); }));
  $$('[data-smite]').forEach(b => b.onclick = U(() => `cast ${CARD[b.dataset.smite].name}`, async () => { await castSmite(current(), b.dataset.smite); }));
  on('#loh', U('Lay on Hands', () => layOnHands(current())));
  on('#wolfAtkBtn', () => selectWolfAttack(current()));
  on('#endBear', U('end Bear form', () => endBearForm(current())));
  const dmAtk = key => async () => { const m = current(); let h = byId($('#dmTarget')?.value); const mo = npcModeFor(m, h, key);
    if (mo.area === 'burst' || mo.area === 'engaged') { if (!areaTargets(m, mo).length) { UNDO.stack.pop(); renderTable(); toast(`${mo.name}: no hero in its area.`); return; } }
    else if (!h) { UNDO.stack.pop(); renderTable(); toast('Pick a target first.'); return; }
    if (h && mo.area !== 'burst' && mo.area !== 'engaged' && enforce() && !modeOK(mo, dist(m, h)) && $('#dmTarget')?.value === $('#dmTarget')?.dataset.pre) {   // the DM kept the suggested target: use the nearest one this attack can reach
      const legal = legalMonsterTargets(m).filter(x => modeOK(mo, dist(m, x)) && !monsterCanAttack(m, x)).sort((a, b) => (isDownHero(a) - isDownHero(b)) || dist(m, a) - dist(m, b));
      if (legal[0]) h = legal[0];
    }
    if (mo.area === 'burst' || mo.area === 'engaged') {}
    else if (enforce() && !modeOK(mo, dist(m, h))) { UNDO.stack.pop(); renderTable(); toast(`${mo.name}: ${mo.ranged ? `Range ${mo.range}` : 'melee needs an adjacent target'} — ${h.name} is ${dist(m, h)} sp away.`); return; }
    if (mo.area === 'cone' && !areaTargets(m,mo,h).length) { UNDO.stack.pop(); renderTable(); toast('Choose a standing hero within the cone range.'); return; }
    await monsterAttack(m, h, key); checkEnd(); };
  $$('[data-dmatk]').forEach(b => b.onclick = U(() => `${current()?.name} ${npcModeFor(current(), null, b.dataset.dmatk)?.name || 'attack'}`, dmAtk(b.dataset.dmatk)));
  on('#dmDash', U(() => `${current()?.name} Dash`, () => { const m = current(); if (m.dashed || m.attacksMade) return; npcDash(m, 'Human DM'); renderTable(); }));
  on('#dmFog', U(() => `${current()?.name} Fog Cloud`, () => { const m = current(); if (fogCloudReady(m)) { useFogCloud(m); renderTable(); } }));
  on('#dmEnd', U(() => `end ${current()?.name}'s turn`, () => endTurn()));
  on('#dmBlink', () => { pushUndo('Blink'); const m = current(); if (canBlink(m)) { m.blinking = true; renderTable(); } });
  on('#dmBlinkCancel', () => { current().blinking = false; renderTable(); });
  $$('.token.npc').forEach(t => t.addEventListener('click', () => { if (PICK.unit) { unitPickClick(byId(t.dataset.tok)); return; } if (t.dataset.dragged || PICK.react || PICK.area) return;   // v1.9: during a hex pick the map handles the click
    const u = byId(t.dataset.tok), hc = current();
    if (hc && hc.side === 'pc' && hc.control !== 'npc' && G.atk && G.atk.d6 == null && !t.classList.contains('down') && G.atk.target !== u.id) { setAtkTarget(u.id); return; }
    if (u.card && CARD[u.card] && !heroViewOf()) openNpcCategory(u.id); }));
  wireDrag();
}
// v1.10: click-to-move. Clicking a highlighted (green) hex moves the unit whose turn it is, with undo, exactly like dragging it there.
let LAST_DRAG = 0;
function clickMove(ev, mp) {
  if (!G || G.phase !== 'battle' || G.over || G.busy || PICK.react || PICK.area || PICK.unit || Date.now() - LAST_DRAG < 350) return;
  if (ev.target.closest('.token')) return;
  const u = current(); if (!u || !canDrag(u)) return;
  const hv = heroViewOf(); if (hv && hv !== u) return;
  if (u.side === 'npc' && hv) return;
  const m2 = $('#map') || mp, r = m2.getBoundingClientRect(); if (!r.width) return;
  const hx = pxToHex((ev.clientX - r.left) / r.width * GR.imgW, (ev.clientY - r.top) / r.height * GR.imgH);
  if (hx.c === u.c && hx.r === u.r) return;
  const ok = u.blinking ? blinkHexes(u).some(p => p.c === hx.c && p.r === hx.r) : !!reachable(u, moveBudget(u)).get(hk(hx));
  if (!ok) { toast(`${u.name}: pick a highlighted space${u.blinking ? ' (purple)' : ' (green)'}.`); return; }
  const pushed = pushUndo(`move ${u.name}`, true);
  const err = tryMove(u, hx); if (err) { toast(err); if (pushed) UNDO.stack.pop(); }
  renderTable();
}
function wireDrag() {
  const map = $('#map');
  $$('.token', map).forEach(tok => {
    tok.onpointerdown = e => {
      if (e.button !== 0) return;
      const u = byId(tok.dataset.tok);
      if (!canDrag(u)) {   // say why (your own token, or the monster in Human DM)
        const cu = current(), ownTurn = cu && (cu === u || (u.comp && compOwner(u) === cu)) && (u.side === 'pc' ? cu.control !== 'npc' : G.dmMode === 'human');
        if (G.phase === 'battle' && !G.over && (ownTurn || (u.side === 'pc' && !u.comp && u.control !== 'npc'))) { const why = moveBlockReason(u) || (G.busy ? 'Wait — something is still resolving.' : null); if (why) toast(`${u.name} can't move: ${why}`); }
        return;
      }
      e.preventDefault();
      const r = map.getBoundingClientRect(); let movedPx = 0;
      tok.setPointerCapture(e.pointerId); tok.classList.add('dragging');
      const toHex = ev => pxToHex((ev.clientX - r.left) / r.width * GR.imgW, (ev.clientY - r.top) / r.height * GR.imgH);
      const mv = ev => { movedPx += Math.abs(ev.movementX) + Math.abs(ev.movementY);
        tok.style.left = (ev.clientX - r.left) / r.width * 100 + '%'; tok.style.top = (ev.clientY - r.top) / r.height * 100 + '%';
        const hx = toHex(ev); tok.setAttribute('data-moved', `${hexDist(u, hx)} sp`); };
      const up = ev => { tok.removeEventListener('pointermove', mv); tok.removeEventListener('pointerup', up); tok.classList.remove('dragging');
        if (movedPx > 4) { tok.dataset.dragged = '1'; LAST_DRAG = Date.now();
          const own = G.phase === 'battle' && (u.side === 'pc' ? (u.comp ? compOwner(u) : u).control !== 'npc' : G.dmMode === 'human');
          const pushed = own && pushUndo(`move ${u.name}`, true);
          const err = tryMove(u, toHex(ev)); if (err) { toast(err); if (pushed) UNDO.stack.pop(); } renderTable(); } };
      tok.addEventListener('pointermove', mv); tok.addEventListener('pointerup', up);
    };
  });
}

// test hook (used by the automated browser test only)
// =====================================================================
// M1 (multiplayer plan §4.3): the game state as plain JSON. Sets/Maps are tagged and objects that appear in two places
// (e.g. G.atk.tok is also h.attacks[0]) keep their identity, so a restored game plays on exactly like the original.
// =====================================================================
const STATE_VERSION = 1;
function encodeState(root) {
  const count = new Map();
  (function scan(x) { if (!x || typeof x !== 'object') return; const n = (count.get(x) || 0) + 1; count.set(x, n); if (n > 1) return;
    if (x instanceof Map) x.forEach((v, k) => { scan(k); scan(v); }); else if (x instanceof Set) x.forEach(scan); else Object.values(x).forEach(scan); })(root);
  const ids = new Map(); let next = 0;
  const enc = x => {
    if (x === undefined) return null; if (typeof x === 'number' && !isFinite(x)) return { $num: String(x) };
    if (!x || typeof x !== 'object') return x;
    if (ids.has(x)) return { $ref: ids.get(x) };
    const shared = count.get(x) > 1, id = shared ? ++next : 0; if (shared) ids.set(x, id);
    let out;
    if (x instanceof Set) out = { $set: [...x].map(enc) };
    else if (x instanceof Map) out = { $map: [...x].map(([k, v]) => [enc(k), enc(v)]) };
    else if (Array.isArray(x)) out = shared ? { $arr: x.map(enc) } : x.map(enc);
    else { out = {}; for (const k of Object.keys(x)) { const v = x[k]; if (typeof v !== 'function' && v !== undefined) out[k] = enc(v); } }
    if (shared) out.$id = id;
    return out; };
  return enc(root);
}
function decodeState(data) {
  const ids = new Map();
  const dec = x => {
    if (!x || typeof x !== 'object') return x;
    if (Array.isArray(x)) return x.map(dec);
    if ('$ref' in x) return ids.get(x.$ref);
    if ('$num' in x) return Number(x.$num);
    let out;
    if ('$set' in x) { out = new Set(); if (x.$id) ids.set(x.$id, out); x.$set.forEach(v => out.add(dec(v))); return out; }
    if ('$map' in x) { out = new Map(); if (x.$id) ids.set(x.$id, out); x.$map.forEach(([k, v]) => out.set(dec(k), dec(v))); return out; }
    if ('$arr' in x) { out = []; if (x.$id) ids.set(x.$id, out); x.$arr.forEach(v => out.push(dec(v))); return out; }
    out = {}; if (x.$id) ids.set(x.$id, out);
    for (const k of Object.keys(x)) if (k !== '$id') out[k] = dec(x[k]);
    return out; };
  return dec(data);
}
function snapshotGame(g = G) { return g ? { v: STATE_VERSION, dataVersion: C.version, assetVersion: C.assetVersion, seq: g.seq || 0, dice: DICE.state, state: encodeState(g) } : null; }
function restoreGame(snap) {
  if (!snap) { G = null; return null; }
  if (snap.v !== STATE_VERSION) throw new Error(`Saved game format ${snap.v} needs version ${STATE_VERSION}: please reload.`);
  const g = decodeState(snap.state);
  if (g.atk && !Object.getOwnPropertyDescriptor(g.atk, 'spell')) { const A = g.atk; Object.defineProperty(A, 'spell', { get: () => isSpellA(A), enumerable: false }); }
  G = g; if (G.map) setGrid(G.map);
  return G;
}
// M1 (plan §3): player actions go through these entry points. In hot-seat play they run here as before; on a joined player's
// device (MP.remote) they are sent to the DM's device, which checks and runs them and sends back the new state.
const MP_ACTIONS = {};
const mpWrap = (name, f) => { MP_ACTIONS[name] = f; return function (...a) { return MP.remote ? MP.send(name, a) : f.apply(this, a); }; };
tryMove = mpWrap('tryMove', tryMove); pressAttack = mpWrap('pressAttack', pressAttack); rollHeroAttack = mpWrap('rollHeroAttack', rollHeroAttack);
finishAttack = mpWrap('finishAttack', finishAttack); endTurn = mpWrap('endTurn', endTurn); castSpell = mpWrap('castSpell', castSpell);
castSmite = mpWrap('castSmite', castSmite); playFromHand = mpWrap('playFromHand', playFromHand); useActivation = mpWrap('useActivation', useActivation);
layOnHands = mpWrap('layOnHands', layOnHands); selectWolfAttack = mpWrap('selectWolfAttack', selectWolfAttack); dashNow = mpWrap('dashNow', dashNow); selectFor = mpWrap('selectFor', selectFor);
setAtkTarget = mpWrap('setAtkTarget', setAtkTarget); setAtkWeapon = mpWrap('setAtkWeapon', setAtkWeapon); adjDmg = mpWrap('adjDmg', adjDmg);
endBearForm = mpWrap('endBearForm', endBearForm); renameHero = mpWrap('renameHero', renameHero); doUndo = mpWrap('doUndo', doUndo);
{ const fx = (k, a) => { if (MP.fx) MP.fx(k, a); };   // M3: the DM's animations are replayed on the players' devices
  const aa = animateAttack; animateAttack = (a, t, kind) => { fx('atk', [a?.id, t?.id, kind]); return aa(a, t, kind); };
  const fh = flashHurt; flashHurt = u => { fx('hurt', [u?.id]); return fh(u); };
  const mp_ = missPuff; missPuff = u => { fx('miss', [u?.id]); return mp_(u); };
  const pw = playWalk; playWalk = m => { const pts = WALK[m.id]; if (pts && pts.length > 1) fx('walk', [m.id, pts]); return pw(m); }; }
{ const pu = pushUndo; pushUndo = (label, force) => { if (MP.remote) { MP.lastLabel = typeof label === 'string' ? label : ''; return false; } const ok = pu(label, force); if (ok && G) G.seq = (G.seq || 0) + 1; return ok; }; }
window.__AI = { t114: { flankDmg: (h, t) => flanking(h, t), looseIt: u => looseIt(u), afterAttack114: (...a) => afterAttack114(...a), monsterAttack: (...a) => monsterAttack(...a), oppositeHex, flanking, grabbable, backstabbable, releaseGrabs, pushUnit, afterMove, effTough, effSpeed, flatSpeed, isProne, applyProne, makeHero, weaponChoices, attackParts: (...a) => attackParts(...a) }, mp: { MP, groupedNames, heroStats, paused:()=>!!pausedBattle, roll: n => roll(n), encodeState, decodeState, snapshotGame, restoreGame, DICE, MP_ACTIONS, getG: () => G, setG: g => { G = g; }, showLobby: f => showLobby(f), startTable: () => startTable(), startBattle: () => startBattle(), renderTable: () => renderTable(), toast: m => toast(m), ask: (...a) => ask(...a), pushUndo: (l, f) => pushUndo(l, f), UNDO, UI, VIEW, PICK, current: () => G && current(), byId: id => byId(id), autoHeroTurn: h => autoHeroTurn(h), endTurn: () => MP_ACTIONS.endTurn(), esc, modal, save: () => save(), isPlayable: s => isPlayable(s), CARD, userTurn: () => userTurn(), askAs: (w, f) => askAs(w, f), autoMonsterTurn: m => autoMonsterTurn(m), openNpcCategory: id => openNpcCategory(id), endPick: (k, v) => endPick(k, v), ANIM, WALK, HURT, showOutcome, animateAttack: (a, t, k) => animateAttack(a, t, k), flashHurt: u => flashHurt(u), missPuff: u => missPuff(u), playWalk: m => playWalk(m), autoArea: (h, id) => autoArea(h, id), lobbyBg: () => lobbyBg(), showDmSetup: () => showDmSetup(), partyInfo: () => partyInfo(), store: () => store, pickHex: (k, d) => pickHex(k, d), buildEncounter: (n, l) => buildEncounter(n, l), chooseArea: (h, id) => chooseArea(h, id) }, setGrid: m => setGrid(m), puTiming, migrateV112: () => migrateV112(), V112_MIGRATED: () => V112_MIGRATED, buildFromChar: ch => buildFromChar(ch), lobbyBg: () => lobbyBg(), activeCards: h => [...activeCards(h)], levelBase, t: { autoFreeCards, heroSave, resolveNpcAttack, pullToward, expireEndOfTurn, occupied, fits, footprint, reachable, areaCreatures, inMap, logLine: (m, c) => log(m, c), gridInfo: () => ({ rad: GR.hexRadius, cols: GMAX.c, rows: GMAX.r, k: GK }), attackState, isArmed, askAs, ask, withView, clickMove, laHumanChoice, playOptions, dashBlocksCard, castSpell, canCast, asHero, smiteOptions, castSmite, layOnHands, attackParts, attackRange, targetCheck, newAttack, critMin, effSpeed, effTough, legalMonsterTargets, hide, poison, offGuard, isHidden, engaged, weaponChoices, KW, E, monsterCanAttack, canBlink, blinkTo, blinkHexes, monsterAttack, npcTurnStart, rangedSpot, pickTarget, npcRanged,
    heroReach, aiStepAway, npcAttackOptions, parseNpcAbility, areaTargets, modeReady, legendaryWindow, laPlan, laAvailable, laPoolSize, doLegendary, tacticPlan, npcDash, autoMove, attackableNow, canReachToAttack,
    damage: (t, n, o) => damage(t, n, o), mitigateHit: (t, n, o, apply) => mitigateHit(t, n, o, apply), evalAttack: () => evalAttack(), gainLife: (u, n, src) => gainLife(u, n, src), heal: (u, n, src) => heal(u, n, src), healBy: (s0, t, n, w) => healBy(s0, t, n, w), isDownHero, downHit, heroDies, checkEnd: () => checkEnd(),
    nextTurn: () => nextTurn(), isBarbarian, isRaging, ragingCond, isWall, inMap, reachable, tryMove, edgeBlocked, startRage, ensureBattleRage, formatDmgMath, formatAtkMathNote, formatAttackRoll, rollAttackDice, advantageReason, isOwnedByMe, isProne, applyProne, flatSpeed, dashBlock, doDash, afterMove: u => afterMove(u), offerReaction, resolveAnOpening, offerAnOpeningReactions, reactionApplies, heroMeleeRange, anOpeningInRange, canUseReaction, spendReaction, resetReaction, reactionBoxHtml, fluteWhy, fluteCells, fluteOnCooldown, hasSilverFlute, useSilverFlute, hexDist, hexDist0, countercharmAtkPenalty, countercharmResBonus, countercharmHolders, spellSaveResParts, resolveSpellSave, formatResParts, clickFluteHex: (c, r) => { if (!PICK.react) return { ok: false, reason: 'not picking' }; const p = PICK.react.cells.find(x => x.c === c && x.r === r); if (!p) return { ok: false, reason: 'beyond range or illegal' }; endPick('react', p); return { ok: true, dest: p }; }, cancelFlute: () => { if (!PICK.react) return false; endPick('react', null); return true; }, reactionCardIds, resolveMoveReactions, glaiveAttack, isUnshakable, isThrownWeapon, discardPowerUp, refillPU: h => refillPU(h), highlightRange: u => highlightRange(u), spellRangeOf: (h, id) => spellRangeOf(h, id), endTurn: () => endTurn(), heroTurnStart: u => heroTurnStart(u), npcMenace: u => npcMenace(u), useFogCloud, checkBloodied, evalAttack: () => evalAttack(), placeStart, autoHeroTurn: h => autoHeroTurn(h), syncLife: () => syncLife(), auditLife: () => auditLife(), makeMonster, walkStepMs: () => walkStepMs(), actText: h => actText(h), levelBase, atkSummary, actLeft: (h, e) => actLeft(h, e), wLeft: (h, e) => wLeft(h, e), spellSlotOK: (h, l) => spellSlotOK(h, l), syncNormals: h => syncNormals(h), useOneAction: h => useOneAction(h), reactMove: (h, n, t, l) => reactMove(h, n, t, l), reactCells, endPick, PICK, isAreaSave, areaShape, areaCellsAt, areaCreatures, chainNext: (h, sh, ids) => chainNext(h, sh, ids), autoChain: (h, sh) => autoChain(h, sh), isOnce, spellRng: (h, r) => spellRng(h, r), autoArea: (h, id) => autoArea(h, id), resolveAreaSave: (h, id, a) => resolveAreaSave(h, id, a), castSpell: (h, id, o) => castSpell(h, id, o), canCast: (h, id) => canCast(h, id), pullToward: (s, t, n, o) => pullToward(s, t, n, o), pullPathToward: (s, t, n) => pullPathToward(s, t, n), hexesWithin: (c, r) => hexesWithin(c, r), terrainAt: p => terrainAt(p), pickEntangle: (h, id, o) => pickEntangle(h, id, o), resolveEntangle: (h, id, a, o) => resolveEntangle(h, id, a, o), entangleCheck: (c, t, o) => entangleCheck(c, t, o), entangleRecheck: (u, o) => entangleRecheck(u, o), entangleTargets, entangleStick, entangleRelease, maybeEntangleEnter, spellFlipValue, flipCountdown, flipCountdownText, tickSpellFlips, resetSpellsForBattle, flipDown, flipAllUp, flipOneUp, spellFlipOf: (h, id) => (h.spellFlip || {})[id], startBattle: () => startBattle(), aiPickSpell: h => aiPickSpell(h), monsterMoved: (m, p) => monsterMoved(m, p), playWalk: m => playWalk(m), WALK, isFlying, isInvisible, isConcealed, canSee, unconceal, spellDmgBonus, spellDmgParts, dazeApply, dazeRecheck, dazeRelease, applyDazeSkip, offerCuttingWords, offerManaCharm, useActivation, activations, flipOneUp, consumeFocusSpell, offerLifeward, flushAfterDamage, damage: (tt, nn, oo) => damage(tt, nn, oo) },
  get G() { return G; }, UNDO, UI, VIEW, viewer: () => viewer(), setView: v => setView(v), isMine: (v, u) => isMine(v, u), openGallery, openHeroCategory: (h, c, s) => openHeroCategory(h, c, s), openNpcCategory: s => openNpcCategory(s), capRange, applyRangeRule, npcScaleAtk: m => npcScaleAtk(m), partyLevelG: () => partyLevelG(), ANIM, HURT, autoMonsterTurn: m => autoMonsterTurn(m), narrate: (k, d) => narrate(k, d), applySettings, openSettings, paceMs, npcModes: m => npcModes(m), npcModeFor: (m, h, k) => npcModeFor(m, h, k), monsterAttack: (m, h, k) => monsterAttack(m, h, k), moveBlockReason: u => moveBlockReason(u), dashBlock: h => dashBlock(h), FX, CARD, store, MON, creatureToken, current: () => G && current(), hexPx, hexDist, reachable: (u, n) => reachable(u, n), tryMove: (u, h) => tryMove(u, h), byId, renderTable: () => renderTable(), syncLife: () => syncLife() };

applyRangeRule();
applySettings();
const V112_MIGRATED = migrateV112();
if (MP.boot && MP.boot()) { /* online table: net.js shows the join screen or reconnects */ } else if (store.current && store.players.includes(store.current)) showLobby(); else showStart();
})();
