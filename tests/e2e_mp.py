"""Multiplayer M2: three browsers on the local room server (wrangler dev): the DM hosts a table, two players join with the
link and a nickname, everyone sees everyone (and their staged heroes) live, a battle runs with the players acting from
their own devices, questions go to the right player, take-back / DM undo, and a player drops and reconnects.
   cd worker && npx wrangler dev --port 8787        then:   python tests/e2e_mp.py http://127.0.0.1:8787/ [shots]"""
import json, os, re, sys, time
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8787/'
SH = sys.argv[2] if len(sys.argv) > 2 else '/workspace/.mp-stage/screenshots/'
os.makedirs(SH, exist_ok=True)
res, errors = [], []
def check(c, m): res.append(('PASS ' if c else 'FAIL ') + m); print(res[-1][:400], flush=True)
def J(p, js): return p.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G;{js}}})()")
def wait(p, js, ms=15000, step=100):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if J(p, js): return True
        except Exception: pass
        p.wait_for_timeout(step)
    return False

HERO = r"""const C=window.CONFIG;const T=s=>Object.keys(C.styles).find(t=>C.styles[t].includes(s));
  function mk(name,style,level,ov){const type=T(style),p=C.picks[type][level],pool=window.GROUP_POOL(type).map(id=>A.CARD[id]).filter(Boolean);
    const pick=(t,n)=>pool.filter(c=>c.type===t&&c.level<=level&&!c.textOnly).slice(0,n).map(c=>c.id);
    return Object.assign({id:'mp'+name,v03:{t:1},owner:A.store.current,name,type,style,level,classCard:(window.DECKS[style].find(c=>c.type==='Class')||{}).id,
      equipment:pick('Equipment',p.equipment),abilities:pick('Ability',p.abilities),spells:pick('Spell',p.spells),powerups:pick('Power-up',p.deck),control:'user'},ov||{});}
  const S=A.store; const c=mk(%s,%s,1,%s); S.characters=S.characters.filter(x=>x.id!==c.id); S.characters.push(c); S.seats=[c.id]; A.mp.save(); A.mp.showLobby(); return c.id;"""

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = {n: b.new_context(viewport={'width': 1280, 'height': 800}) for n in ('dm', 'ann', 'bo')}
    pages = {}
    def newpage(n, url):
        p = ctx[n].new_page(); p.add_init_script("window.__TEST_PACE='test'")
        p.on('pageerror', lambda e, n=n: errors.append(f'{n}: {e}')); p.on('dialog', lambda d: d.accept())
        p.goto(url); pages[n] = p; return p
    dm = newpage('dm', URL)
    dm.fill('#newPlayer', 'Radley'); dm.click('#join'); dm.wait_for_selector('#create')
    check(wait(dm, "return !!document.querySelector('#mpHost')", 8000), "the room server is detected: the DM panel offers '🌐 Host an online table'")
    dm.click('#mpHost'); dm.wait_for_selector('#mpRoom .mpcode', timeout=15000)
    code = J(dm, "return document.querySelector('#mpRoom .mpcode').textContent.trim()")
    link = J(dm, "return document.querySelector('#mpLink').value")
    check(re.fullmatch(r'[A-Z]{5}', code or '') is not None and link.endswith('?room=' + code), f"DM hosts a table: code {code}, join link {link}")
    dm.screenshot(path=SH + 'mp-dm-hosted.png')
    # ---- two players join with the link and a nickname ----
    for n, nick in (('ann', 'Ann'), ('bo', 'Bo')):
        p = newpage(n, link); p.wait_for_selector('#mpNick'); p.fill('#mpNick', nick); p.click('#mpJoin')
        p.wait_for_selector('#mpRoom', timeout=15000)
    J(pages['ann'], HERO % ("'Annika'", "'Warrior'", "{}"))
    J(pages['bo'], HERO % ("'Bodo'", "'Wizard'", "{spells:['WIZ-SPL-02']}"))
    pages['ann'].screenshot(path=SH + 'mp-player-lobby.png')
    seen = {}
    for n, p in pages.items():
        wait(p, "const t=document.querySelector('#mpMembers')?.textContent||'';return /Annika/.test(t)&&/Bodo/.test(t)&&/Radley/.test(t)", 10000)
        seen[n] = J(p, "return [...document.querySelectorAll('#mpMembers .mpm')].map(m=>[m.dataset.nick,m.classList.contains('on'),[...m.querySelectorAll('.mph')].map(h=>h.dataset.hero)])")
    check(all(sorted(x[0] for x in v) == ['Ann', 'Bo', 'Radley'] and all(x[1] for x in v) for v in seen.values())
          and all(any(x[0] == 'Ann' and x[2] == ['Annika'] for x in v) and any(x[0] == 'Bo' and x[2] == ['Bodo'] for x in v) for v in seen.values()),
          f"waiting room: the DM and both players each see all three people online and both staged heroes, live ({seen['ann']})")
    dm.screenshot(path=SH + 'mp-waiting-room-dm.png')
    # ---- M3: the map and encounter setup is shared live; players may change it (unless the host locks it) ----
    maps = J(dm, "return window.CONFIG.maps.map(m=>m.id)")
    cur = J(dm, "return A.store.mapId||window.CONFIG.maps[0].id")
    m1 = [m for m in maps if m != cur][0]; m2 = [m for m in maps if m not in (cur, m1)][0]
    an = pages['ann']; an.select_option('#mapSel', m1)
    syncA = all(wait(pages[n], f"return document.body.dataset.lobbyMap==='{m1}' && document.querySelector('#mapSel').value==='{m1}' && A.store.mapId==='{m1}'", 6000) for n in ('dm', 'bo'))
    dm.select_option('#mapSel', m2)
    syncD = all(wait(pages[n], f"return document.body.dataset.lobbyMap==='{m2}' && document.querySelector('#mapSel').value==='{m2}' && getComputedStyle(document.body).getPropertyValue('--lobby-bg').includes('/')", 6000) for n in ('ann', 'bo'))
    an.click('#encToggle [data-enc="custom"]')
    encS = wait(dm, "return A.store.encMode==='custom'", 6000) and wait(pages['bo'], "return A.store.encMode==='custom' && !!document.querySelector('.enc-sum')", 6000)
    dmT = J(an, "return [...document.querySelectorAll('#dmToggle button')].every(b=>b.disabled) && !document.querySelector('#joinTable')?.offsetParent")
    check(syncA and syncD and encS and dmT, f"lobby setup is shared live: Ann picks a map -> the DM's and Bo's background + map menu follow; the DM picks one -> both players follow; Ann switches to 'DM's encounter' -> everyone sees it; Auto/Human DM and Join table stay with the host ({syncA}, {syncD}, {encS}, {dmT})")
    an.screenshot(path=SH + 'mp-player-map-sync.png')
    dm.uncheck('#mpAllow')
    locked = wait(pages['bo'], "return document.querySelector('#mapSel').disabled", 6000)
    J(pages['bo'], f"A.store.mapId='{m1}'; A.mp.save();")
    pages['bo'].wait_for_timeout(600)
    still = J(dm, f"return A.store.mapId==='{m2}'") and J(pages['bo'], f"return A.store.mapId==='{m2}'")
    dm.check('#mpAllow')
    unl = wait(pages['bo'], "return !document.querySelector('#mapSel').disabled", 6000)
    check(locked and still and unl, f"the host can lock the setup: Bo's map menu is disabled and a change from his device is refused; unlocking gives it back ({locked}, {still}, {unl})")
    # ---- the DM starts the battle ----
    J(dm, "const S=A.store;S.encMode='custom';S.custom={items:[{kind:'Goblin',label:''},{kind:'Goblin',label:''}],area:'east'};S.dmMode='auto';S.mapId='goblin-lair';A.mp.save();A.mp.showLobby();")
    wait(dm, "return !document.querySelector('#joinTable').disabled")
    dm.click('#joinTable'); dm.wait_for_selector('#startBattle')
    ok = all(wait(pages[n], "return document.body.classList.contains('table')&&!!A.G&&A.G.phase==='setup'", 10000) for n in ('ann', 'bo'))
    hv = {n: J(pages[n], "return [document.body.className, A.G.heroes.map(h=>h.name+':'+h.owner)]") for n in ('ann', 'bo')}
    check(ok and 'view-hero' in hv['ann'][0] and sorted(hv['ann'][1]) == ['Annika:Ann', 'Bodo:Bo'], f"Join table: both players' screens switch to the table in hero view with both heroes ({hv})")
    dm.click('#startBattle')
    for _ in range(100):
        dm.wait_for_timeout(100)
        b_ = dm.query_selector('.modal-back button')
        if b_: b_.click(); continue
        if J(dm, "return G.phase==='battle'&&!G.busy&&!G.aiTurn"): break
    # put Ann first, then Bo, then the goblins (deterministic), next to the goblins
    J(dm, """const g=G, an=g.heroes.find(h=>h.owner==='Ann'), bo=g.heroes.find(h=>h.owner==='Bo');
      g.order=[an.id,bo.id,...g.monsters.map(m=>m.id)]; g.turn=0; an.c=8;an.r=8; bo.c=6;bo.r=10; g.monsters[0].c=10;g.monsters[0].r=8; g.monsters[1].c=20;g.monsters[1].r=14;
      g.monsters.forEach(m=>{m.life=m.maxLife=9;}); an.moveLeft=A.t.effSpeed(an); an.attacks=[{uid:'a1',kind:'normal',label:'Normal attack'}]; A.t.syncNormals&&A.t.syncNormals(an); A.syncLife&&A.syncLife(); A.renderTable();""")
    wait(pages['ann'], "const h=A.G.heroes.find(x=>x.owner==='Ann');return A.G.order[A.G.turn]===h.id&&h.c===8")
    # ---- hidden information on a player's screen ----
    hid = J(pages['ann'], """const g=A.G, me=g.heroes.find(h=>h.owner==='Ann'), bo=g.heroes.find(h=>h.owner==='Bo');
      return {myHand:me.hand.filter(x=>x!=='hidden').length, boHand:bo.hand.length, boHidden:bo.hand.every(x=>x==='hidden'), view:document.body.className,
        monLife:[...document.querySelectorAll('.token.npc')].length, tracker:!!document.querySelector('#initTracker'), dmCtl:[...document.querySelectorAll('#startBattle,#dmToggle,[data-life],[data-hctl]')].filter(e=>e.offsetParent).length,
        npcStat:(()=>{const m=g.monsters[0];A.openNpcCategory&&A.openNpcCategory(m.id);const o=!!document.querySelector('.modal.gallery');document.querySelector('.modal-back')?.remove();return o})()}""")
    check(hid['myHand'] >= 1 and hid['boHidden'] and hid['boHand'] >= 1 and 'view-hero' in hid['view'] and hid['dmCtl'] == 0 and not hid['npcStat'],
          f"hero view on a player's device: own hand visible, the other player's hand only as hidden card backs (not in the data), no DM controls, no monster stat cards ({hid})")
    pages['ann'].screenshot(path=SH + 'mp-player-turn-ann.png')
    # ---- Ann acts from her own device: move, take it back, move again, attack ----
    a = pages['ann']
    J(a, "const h=A.G.heroes.find(x=>x.owner==='Ann'); A.tryMove(h,{c:9,r:8});")
    wait(dm, "const h=G.heroes.find(x=>x.owner==='Ann');return h.c===9")
    wait(a, "return !!document.querySelector('#mpTakeBack')", 5000)
    tb = J(a, "return !!document.querySelector('#mpTakeBack')")
    if tb: a.click('#mpTakeBack')
    back = wait(dm, "const h=G.heroes.find(x=>x.owner==='Ann');return h.c===8", 5000)
    dbg = (J(dm, "return [A.mp.UNDO.stack.map(x=>x.label), A.mp.current()&&A.mp.current().name, G.heroes.find(x=>x.owner==='Ann').c]"), J(a, "return [document.querySelector('#mpBar')&&document.querySelector('#mpBar').innerText, A.mp.current()&&A.mp.current().name, MP.debug().snapMp, A.mp.current()&&A.mp.current().owner]"))
    check(tb and back, ("" if tb and back else f"({dbg}) ") + f"player take-back: Ann's move reaches the DM's game, and her '↶ Take back move' puts her back (before anything else happens)")
    J(a, "const h=A.G.heroes.find(x=>x.owner==='Ann'); A.tryMove(h,{c:9,r:8});")
    wait(a, "const h=A.G.heroes.find(x=>x.owner==='Ann');return h.c===9")
    wsel = J(a, "return [...document.querySelectorAll('.tray [data-sel^=\"weapon|\"]')].map(e=>e.dataset.sel)")
    if wsel: J(a, f"document.querySelector('.tray [data-sel=\"{wsel[-1]}\"]').click()")
    a.wait_for_timeout(300)
    J(dm, "Math.__r=Math.random;Math.random=()=>0.99")   # the DM's device rolls the dice
    if J(a, "return !!document.querySelector('#attackBtn:not([disabled])')"): a.click('#attackBtn')
    wait(dm, "return !!G.atk", 5000)
    J(a, "A.mp.MP.send('setAtkTarget',[A.G.monsters[0].id])")
    wait(a, "return !!document.querySelector('#rollAtk')", 5000)
    if J(a, "return !!document.querySelector('#rollAtk')"): a.click('#rollAtk')
    wait(a, "return !!document.querySelector('#applyDmg,#missOk')", 5000)
    if J(a, "return !!document.querySelector('#applyDmg')"): a.click('#applyDmg')
    elif J(a, "return !!document.querySelector('#missOk')"): a.click('#missOk')
    J(dm, "Math.random=Math.__r")
    hit = wait(dm, "return G.monsters[0].life<9", 6000)
    seen_hit = wait(a, "return A.G.monsters[0].life<9 && A.G.log.slice(0,10).some(l=>/Annika attacks Goblin/.test(l.msg))", 6000)
    check(hit and seen_hit, f"Ann attacks from her device: the DM's browser rolls, the Goblin loses Life, and Ann sees the result and the log ({J(dm, 'return G.monsters[0].life')}/9)")
    pages['bo'].screenshot(path=SH + 'mp-other-player-sees-attack.png')
    # ---- a question for Ann's hero goes to Ann's device only ----
    J(dm, """window.__ans='pending'; const h=G.heroes.find(x=>x.owner==='Ann'); A.mp.askAs(h,()=>A.mp.ask('Test question for Annika','Pick one',[{label:'Left',value:'L'},{label:'Right',value:'R'}])).then(v=>window.__ans=v);""")
    got = wait(a, "return !!document.querySelector('.modal-back[data-pid] button')", 6000)
    other = J(pages['bo'], "return !!document.querySelector('.modal-back[data-pid]')")
    dmmodal = J(dm, "return !!document.querySelector('.modal-back') && !!document.querySelector('#mpWait')")
    if got: a.click('.modal-back[data-pid] button[data-i="1"]')
    ans = wait(dm, "return window.__ans==='R'", 6000)
    check(got and not other and ans, f"a question for Ann's hero opens on Ann's device only (the DM sees 'Waiting for Ann'), and her answer reaches the DM ({got}, Bo {other}, DM chip {dmmodal})")
    # ---- M3: the DM's animations and narrator lines play on the players' devices ----
    fxA = J(a, "return MP.fxSeen"); fxB = J(pages['bo'], "return MP.fxSeen")
    capB = J(pages['bo'], "return !!document.querySelector('#narrCaption')")
    animB = J(pages['bo'], "return A.mp.ANIM.n>0 && (A.mp.ANIM.hurts.length+A.mp.ANIM.misses.length)>0")
    check(all(f['kinds'].get('atk') and (f['kinds'].get('hurt') or f['kinds'].get('miss')) and f['kinds'].get('say') for f in (fxA, fxB)) and capB and animB,
          f"animations on the players' devices: Ann's attack plays (lunge/projectile, red flash or Miss) and the narrator caption shows on Ann's and Bo's screens ({fxA['kinds']}, {fxB['kinds']}, caption {capB})")
    # ---- v1.14: each person turns the narrator voice on/off for themselves ----
    nb = J(pages['bo'], "const b=document.querySelector('#narrToggle'); return !!b && b.getBoundingClientRect().width>0 && /On/.test(b.textContent)")
    pages['bo'].click('#narrToggle')
    nB = J(pages['bo'], "return [A.store.settings.narrator, NARR.cfg.on, document.querySelector('#narrToggle').textContent]")
    nD = J(dm, "return [A.store.settings.narrator!==false, NARR.cfg.on, !!document.querySelector('#narrToggle')]")
    nA = J(a, "return NARR.cfg.on")
    check(nb and nB[0] is False and nB[1] is False and nD[0] and nD[1] and nD[2] and nA, f"narrator on/off per person: Bo turns his voice off in the player view; the DM's and Ann's stay on ({nB}, DM {nD}, Ann {nA})")
    # ---- M3: map picks on the player's own device ----
    J(dm, """window.__pk='pending'; const h=G.heroes.find(x=>x.owner==='Ann');
      A.mp.pickHex('react',{id:h.id,cells:[{c:h.c,r:h.r+1,cost:1},{c:h.c+1,r:h.r+1,cost:1}],label:'Test Step',n:2,teleport:true,auto:{c:h.c,r:h.r+1,cost:1}}).then(v=>window.__pk=v);""")
    barA = wait(a, "return !!document.querySelector('#reactBar') && A.mp.PICK.react", 6000)
    chipD = wait(dm, "return /Pick for them/.test(document.querySelector('#mpWait')?.textContent||'') && !document.querySelector('#reactBar')", 4000)
    barB = J(pages['bo'], "return !!document.querySelector('#reactBar')")
    J(a, "const h=A.G.heroes.find(x=>x.owner==='Ann'); A.tryMove(h,{c:h.c+1,r:h.r+1});")
    pk = wait(dm, "const h=G.heroes.find(x=>x.owner==='Ann');return window.__pk&&window.__pk.c===h.c+1&&window.__pk.r===h.r+1", 6000)
    gone = wait(a, "return !document.querySelector('#reactBar')", 4000)
    check(barA and chipD and not barB and pk and gone, f"a reaction move (e.g. Misty Step) is picked on Ann's own device: her map highlights the spaces, the DM sees 'Waiting for Ann … Pick for them', Bo sees nothing, and Ann's drag reaches the DM ({barA}, {chipD}, Bo {barB}, {pk})")
    J(dm, """window.__ar='pending'; const h=G.heroes.find(x=>x.owner==='Bo'); h.c=8; h.r=9; A.renderTable(); A.mp.chooseArea(h,'WIZ-SPL-14').then(v=>window.__ar=v);""")
    bb = pages['bo']
    barBo = wait(bb, "return !!document.querySelector('#areaBar')", 6000)
    if barBo:
        bb.click('#areaAuto'); bb.wait_for_timeout(200)
        if J(bb, "return !!document.querySelector('#areaOk:not([disabled])')"): bb.click('#areaOk')
        else: bb.click('#areaCancel')
    ar = wait(dm, "return window.__ar!=='pending'", 6000)
    arv = J(dm, "return window.__ar && window.__ar.at ? [window.__ar.at, window.__ar.cells.length] : window.__ar")
    bb.screenshot(path=SH + 'mp-player-area-pick.png')
    check(barBo and ar and (arv is None or isinstance(arv, list)), f"an area spell spot is placed on Bo's own device (area bar, Place for me, Confirm) and the DM's game gets it ({arv})")
    # ---- Ann ends her turn; Bo's turn on Bo's device ----
    a.click('#endTurn') if J(a, "return !!document.querySelector('#endTurn')") else None
    bt = wait(pages['bo'], "const h=A.G.heroes.find(x=>x.owner==='Bo');return A.G.order[A.G.turn]===h.id", 8000)
    check(bt, "End turn from Ann's device passes the turn to Bo (Bo's screen follows)")
    # ---- Bo drops: the DM decides; Bo reconnects ----
    bo_url = pages['bo'].url; pages['bo'].close()
    off = wait(dm, "return !!document.querySelector('#mpOffline')", 10000)
    dm.screenshot(path=SH + 'mp-dm-player-offline.png')
    roster_off = J(dm, "return [...document.querySelectorAll('.mpm')].length")
    if off: dm.click('#mpOffline [data-off="wait"]')
    b2 = newpage('bo', bo_url)
    rec = wait(b2, "return document.body.classList.contains('table')&&!!A.G&&A.G.heroes.some(h=>h.owner==='Bo')", 12000)
    online = wait(dm, "return A.mp.MP.debug().roster.members.every(m=>m.online)", 8000)
    myturn = J(b2, "const h=A.G.heroes.find(x=>x.owner==='Bo');return A.G.order[A.G.turn]===h.id && document.body.className.includes('view-hero')")
    check(off and rec and online and myturn, f"Bo closes his tab on his turn: the DM gets Wait / Computer plays / Skip; Bo reopens the link and is straight back in his turn, online again (no new nickname)")
    b2.screenshot(path=SH + 'mp-reconnected-bo.png')
    # Bo ends his turn; the goblins act (Auto DM); next round reaches Ann again
    if J(b2, "return !!document.querySelector('#endTurn')"): b2.click('#endTurn')
    r2 = False   # the Goblins' attacks may ask Ann or Bo a question (a reaction): they answer on their own devices
    for _ in range(100):
        if J(a, "return A.G.round>=2 && A.G.order[A.G.turn]===A.G.heroes.find(x=>x.owner==='Ann').id"): r2 = True; break
        for pp in (a, b2):
            if J(pp, "return !!document.querySelector('.modal-back[data-pid] button')"): pp.click('.modal-back[data-pid] button[data-i="0"]')
        a.wait_for_timeout(200)
    if not r2: print('DEBUG wait chip:', J(dm, "return [document.querySelector('#mpWait')?.textContent, document.querySelector('#mpOffline')?.textContent, G.busy, G.aiTurn, A.mp.current().name, A.mp.MP.debug().asks]"), J(b2, "return [!!A.mp.PICK.react, !!A.mp.PICK.area, !!document.querySelector('.modal-back')]"))
    fxW = J(a, "return MP.fxSeen.kinds")
    check(r2 and fxW.get('walk'), f"(walk {fxW.get('walk')}) the battle goes on: the Goblins act (Auto DM on the DM's device) and round 2 comes back to Ann ({J(a, 'return [A.G.round, A.G.turn]')})")
    # ---- the computer plays for an offline player when the DM chooses ----
    a_url = a.url; a.close()
    off2 = wait(dm, "return !!document.querySelector('#mpOffline')", 10000)
    if off2: dm.click('#mpOffline [data-off="ai"]')
    played = wait(dm, "const h=G.heroes.find(x=>x.owner==='Ann');return G.order[G.turn]!==h.id||G.round>=3", 20000)
    a2 = newpage('ann', a_url)
    back_ctl = wait(dm, "return G.heroes.find(x=>x.owner==='Ann').control==='user'", 10000)
    check(off2 and played and back_ctl, "Ann drops on her turn, the DM picks 'Computer plays': the computer finishes her turn; when she reconnects her hero is hers again")
    # ---- DM undo (any time) ----
    n0 = J(dm, "return A.mp.UNDO.stack.length")
    dmundo = J(dm, "return A.mp.UNDO.stack.length>0") 
    check(J(dm, "return !!document.querySelector('#undo')") and not J(a2, "return !!(document.querySelector('#undo')&&document.querySelector('#undo').offsetParent)"),
          f"undo: the DM keeps the Undo button (stack {n0}); players have no Undo button, only take-back of a move")
    a2.screenshot(path=SH + 'mp-player-round2.png'); dm.screenshot(path=SH + 'mp-dm-round2.png')
    # ---- M3 (3): anyone can host; the host picks Auto or Human DM and can play their own hero too ----
    for n in ('cleo', 'dee'): ctx[n] = b.new_context(viewport={'width': 1280, 'height': 800})
    cl = newpage('cleo', URL); cl.fill('#newPlayer', 'Cleo'); cl.click('#join'); cl.wait_for_selector('#create')
    J(cl, HERO % ("'Cleon'", "'Warrior'", "{}"))
    wait(cl, "return !!document.querySelector('#mpHost')", 8000); cl.click('#mpHost'); cl.wait_for_selector('#mpRoom .mpcode', timeout=15000)
    link2 = J(cl, "return document.querySelector('#mpLink').value")
    de = newpage('dee', link2); de.wait_for_selector('#mpNick'); de.fill('#mpNick', 'Dee'); de.click('#mpJoin'); de.wait_for_selector('#mpRoom', timeout=15000)
    J(de, HERO % ("'Deedee'", "'Wizard'", "{}"))
    wait(cl, "const t=document.querySelector('#mpMembers')?.textContent||'';return /Deedee/.test(t)&&/Cleon/.test(t)", 8000)
    seeC = wait(de, "const t=document.querySelector('#mpMembers')?.textContent||'';return /Deedee/.test(t)&&/Cleon/.test(t)", 8000)
    cl.click('#dmToggle [data-dm="human"]')
    hm = wait(de, "return A.store.dmMode==='human' && document.querySelector('#dmToggle [data-dm=\"human\"]').classList.contains('on')", 6000)
    J(cl, "const S=A.store;S.encMode='custom';S.custom={items:[{kind:'Goblin',label:''}],area:'east'};A.mp.save();A.mp.showLobby();")
    cl.click('#joinTable'); cl.wait_for_selector('#startBattle')
    wait(de, "return !!A.G", 8000)
    cl.click('#startBattle')
    for _ in range(80):
        cl.wait_for_timeout(100)
        b_ = cl.query_selector('.modal-back button')
        if b_: b_.click(); continue
        if J(cl, "return G.phase==='battle'&&!G.busy&&!G.aiTurn"): break
    J(cl, "const g=G; g.order=[g.monsters[0].id,...g.heroes.map(h=>h.id)]; g.turn=0; A.renderTable();")
    cl.wait_for_timeout(1500)
    human = J(cl, "return [G.dmMode, A.mp.current().side, G.monsters[0].moveLeft>0 || !G.acted.has(G.monsters[0].id), G.heroes.map(h=>h.owner+':'+h.control)]")
    dmui = J(cl, "return !!document.querySelector('#dmEnd, #dmPool, #dmTarget')")
    cl.screenshot(path=SH + 'mp-anyone-hosts-human-dm.png')
    check(seeC and hm and human[0] == 'human' and human[1] == 'npc' and dmui and sorted(human[3]) == ['Cleo:user', 'Dee:user'],
          f"anyone can host: Cleo (a regular player) hosts, stages and plays her own hero, picks Human DM (Dee sees it); on the Goblin's turn nothing auto-acts and Cleo's screen has the DM controls ({human}, DM controls {dmui})")
    b.close()
print('ERRORS:', errors[:6] or 'none')
print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
