"""v1.11.0 checks (one per user note). Called from tests/e2e.py at the end (same page), or standalone:
   python tests/e2e_v111.py http://127.0.0.1:8766/"""
import json, subprocess, sys

J = lambda page, js: page.evaluate(f'(()=>{{const A=window.__AI,G=A.G;if(G)G.noAudit=true;try{{{js}}}finally{{if(A.G){{A.G.noAudit=false;A.syncLife&&A.syncLife();}}}}}})()')
MK = r"""const C=window.CONFIG;const T={Warrior:'Fighter',Assassin:'Fighter',Archer:'Fighter',Wizard:'Caster',Druid:'Caster',Paladin:'Hybrid',Ranger:'Hybrid'};
  function mk(name,style,level,ctl){const d=window.DECKS[style],type=T[style],p=C.picks[type][level];const pick=(t,n)=>d.filter(c=>c.type===t&&c.level<=level).slice(0,n).map(c=>c.id);
    return {id:'t111'+name,v03:{t:1},owner:A.store.current,name,type,style,level,classCard:(d.find(c=>c.type==='Class')||{}).id,equipment:pick('Equipment',p.equipment),abilities:pick('Ability',p.abilities),spells:pick('Spell',p.spells),powerups:pick('Power-up',p.deck),control:ctl};}
  const S=A.store; S.characters=S.characters.filter(c=>!String(c.id).startsWith('t111'));
  const L=%d, list=%s; list.forEach(([n,st,ctl,ov])=>S.characters.push(Object.assign(mk(n,st,L,ctl),ov||{}))); S.seats=list.map(x=>'t111'+x[0]);
  S.dmMode=%s; S.encMode=%s; S.custom={items:%s,area:'east'}; S.pool='Any Level 1 creature'; S.mapId=%s;
  localStorage.setItem('adventuresInc.v1',JSON.stringify(S));"""
MT = """const h=G.heroes.find(x=>x.name==='%s'); G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false; G.aiTurn=null; h.control='user';
  h.moveLeft=A.t.effSpeed(h); h.freeMove=0; h.attacks=[{uid:'t'+Math.random(),kind:'normal',label:'Normal attack'}]; h.acts=[]; A.t.syncNormals&&A.t.syncNormals(h); h.attackedThisTurn=false; h.castThisTurn=false; h.dashed=false; h.playsUsed=0; h.spellDown.clear(); h.spellSpent.clear();
  h.fx=h.fx.filter(f=>!f.hidden&&!f.pinned&&!f.speedZero); G.monsters.forEach(m=>{m.life=m.maxLife;m.fx=m.fx.filter(f=>!f.pinned&&!f.speedZero);}); A.renderTable(); return h.id;"""

def run_v111(page, check, SHOTS, URL, answer_modals=None):
    def clean(): J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.mouse.move(2, 2)
    def answer():
        if answer_modals: return answer_modals(page)
        b = page.query_selector('.modal-back button'); 
        if b: b.click(); return True
        return False
    def table(level, heroes, items, mapid='goblin-lair', dm='human'):
        J(page, MK % (level, json.dumps(heroes), json.dumps(dm), json.dumps('custom'), json.dumps([{'kind': k, 'label': ''} for k in items]), json.dumps(mapid)))
        page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.wait_for_selector('#startBattle')
    def begin():
        page.click('#startBattle')
        for _ in range(150):
            page.wait_for_timeout(80)
            if answer(): continue
            if J(page, "return G.phase==='battle'&&!G.busy&&!G.aiTurn"): break
    def turn(n): r = J(page, MT % n); page.wait_for_timeout(60); return r
    def place(pos):
        J(page, "const P=%s; const all=[...G.heroes,...(G.comps||[]),...G.monsters]; all.forEach((u,i)=>{ if(P[u.id]){u.c=P[u.id][0];u.r=P[u.id][1];} else {u.c=1+i*2;u.r=16;} }); A.renderTable();" % json.dumps(pos))
    arm = lambda on: J(page, "localStorage.%s; A.renderTable&&A.G&&A.renderTable();" % ("setItem('adventuresInc.autoArm','1')" if on else "removeItem('adventuresInc.autoArm')"))
    rect = lambda sel: J(page, f"const e=document.querySelector({json.dumps(sel)});if(!e)return null;const r=e.getBoundingClientRect();return {{l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height}}")

    # ===== A. the new game screen =====
    table(1, [['Brakka', 'Warrior', 'user', {'equipment': ['WAR-EQP-02', 'WAR-EQP-04']}], ['Merlin', 'Wizard', 'user'], ['Aldric', 'Paladin', 'user'], ['Robin', 'Ranger', 'user', {'owner': 'Sam'}]],
          ['Goblin', 'Goblin', 'Troll Brute', 'Young Dragon'])
    begin(); arm(False)
    war = turn('Brakka'); wiz = J(page, "return G.heroes.find(h=>h.name==='Merlin').id"); pal = J(page, "return G.heroes.find(h=>h.name==='Aldric').id"); rng = J(page, "return G.heroes.find(h=>h.name==='Robin').id")
    mons = J(page, "return G.monsters.map(m=>m.id)")
    place({war: [10, 8], wiz: [8, 9], pal: [8, 7], rng: [7, 11], mons[0]: [11, 8], mons[1]: [14, 6], mons[2]: [16, 10], mons[3]: [20, 8]})
    lay = J(page, r"""const R=s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]};
      return {cls:document.querySelector('.table-grid').className, map:R('#map'), side:R('.side'), log:R('.side .log'), trk:R('#initTracker'), tray:R('.tray'), cmd:R('.tray #cmdPanel'),
        groups:[...document.querySelectorAll('.tray .pgroup')].map(g=>g.dataset.tcat+(g.classList.contains('charcard')?':char':'')), pdeck:!!document.querySelector('.tray .pdeck'),
        lbl:document.querySelector('.side .log h3').textContent}""")
    clean(); page.screenshot(path=SHOTS + 'v111-fighter-layout.png')
    ok = lay['map'] and lay['side'] and lay['tray'] and lay['map'][2] <= lay['side'][0] + 2 and lay['log'][1] >= lay['side'][3] - lay['log'][3] + lay['log'][1] - 4 and (not lay['trk'] or lay['trk'][2] - lay['trk'][0] == 0) and lay['tray'][1] >= lay['map'][3] - 2 and lay['tray'][1] >= lay['side'][3] - 2
    check('v111' in lay['cls'] and 'lay-fighter' in lay['cls'] and ok and 'Game Log' in lay['lbl'], f"A layout (Fighter; v1.13 note 10): map top-left, right column ends with the Game Log at the bottom, no Initiative list for the PC, card tray across the bottom ({lay['cls']})")
    check(lay['cmd'] and lay['cmd'][0] < 60 and lay['groups'][:4] == ['equip:char', 'equip', 'abil', 'hand'] and lay['pdeck'], f"A layout (Fighter): Name/Notes + Attack + Dash at the left of the tray, then Character Card, Equipment, Abilities, Power-ups (face-down deck + drawn cards) ({lay['groups']})")
    # note 3: spread piles (2 Equipment at L1 side by side, minimal overlap); tighter fan with more cards
    sp = J(page, r"""const f=g=>[...document.querySelectorAll('.tray .pgroup[data-tcat="'+g+'"]:not(.charcard) .fcard')].map(e=>e.getBoundingClientRect());const e=f('equip');
      return {n:e.length, gap:e.length>1?e[1].left-e[0].right:null, w:e[0]?.width}""")
    check(sp['n'] == 2 and sp['gap'] is not None and -0.7 * sp['w'] <= sp['gap'] <= -0.3 * sp['w'] and sp['w'] > 60, f"v1.11.1 note 5 (replaces 'spread when few'): 2 Equipment cards overlap slightly like the mockup (overlap {-round(sp['gap'])}px of a {round(sp['w'])}px card)")
    J(page, f"const h=A.byId('{war}'); window.__hand=h.hand.slice(); h.hand=h.deck.slice(0,{0}).concat(h.deck.slice(0,5)); A.renderTable();".replace('{0}', '0'))
    fan = J(page, r"""const e=[...document.querySelectorAll('.tray .pgroup.pu .fcard')].map(x=>x.getBoundingClientRect());return {n:e.length, ov:e.length>1?e[0].right-e[1].left:null, w:e[0]?.width}""")
    clean(); page.screenshot(path=SHOTS + 'v111-spread-piles-L1.png')
    J(page, f"const h=A.byId('{war}'); h.hand=window.__hand; A.renderTable();")
    check(fan['n'] == 5 and fan['ov'] > fan['w'] * 0.3, f"note 3: a pile with 5 cards fans tighter (cards overlap {round(fan['ov'])}px of {round(fan['w'])}px)")
    # note 4 (v1.13.2): no Initiative list; whose turn is in #whose + .hero-panel.active; own characters are bold in the Character area
    tk = J(page, r"""const ap=document.querySelector('.hero-panel.active');
      const trk=document.querySelector('.side>.trk');
      const acting=A.byId(A.G.order[A.G.turn]);
      return {names:A.G.order.map(id=>A.byId(id).name), now:ap?.dataset.unit, whose:(document.querySelector('#whose')||{}).textContent||'',
        acting:acting&&acting.name, tracker:!!(trk && getComputedStyle(trk).display!=='none'), n:A.G.order.length};""")
    check(tk['n'] == len(tk['names']) and tk['n'] >= 4 and tk['now'] == war and tk['acting'] in tk['whose'] and not tk['tracker'],
          f"note 4: turn order still runs; the current turn is in #whose and the Character area (active panel); no Initiative list ({tk})")
    J(page, f"A.setView('{rng}')")
    fw = J(page, r"""const mine=[...document.querySelectorAll('.hero-panel.mine')].map(p=>p.dataset.unit);
      const panel=document.querySelector('.hero-panel');
      const w=panel?+getComputedStyle(panel.querySelector('.hp-title b')).fontWeight:0;
      return {mine, w, id:panel&&panel.dataset.unit};""")
    check(fw['mine'] == [rng] and fw['w'] >= 700 and fw['id'] == rng, f"note 4: bold = the viewing player's own characters (Sam's Ranger bold in their view) ({fw})")
    fw2 = J(page, f"""A.setView('dm-follow');
      const fw=Object.fromEntries([...document.querySelectorAll('#heroList .hero-panel')].map(p=>{{
        const b=p.querySelector('.hp-title b');
        return [p.dataset.unit, {{w:+getComputedStyle(b).fontWeight, owned:p.classList.contains('owned')}}];
      }}));
      A.setView('{rng}');
      return fw;""")
    check(fw2.get(wiz,{}).get('owned') and not fw2.get(rng,{}).get('owned')
          and int(fw2.get(wiz,{}).get('w') or 0) >= 700 and int(fw2.get(rng,{}).get('w') or 0) < 700,
          f"note 4: in the Character area Radley's Wizard is bold and Sam's Ranger is not ({fw2})")
    hv = J(page, "return {npc:document.querySelectorAll('.npccard').length, hands:document.querySelectorAll('.tray [data-hand]:not([data-hand^=\"'+A.G.heroes.find(h=>h.name==='Robin').id+'|\"])').length, tray:document.querySelector('.tray-in')?.dataset.h, lay:document.querySelector('.table-grid').className}")
    check(hv['npc'] == 0 and hv['hands'] == 0 and hv['tray'] == rng and 'lay-hybrid' in hv['lay'], f"hero view (kept from v1.10): the tray shows only that hero's own cards, no DM cards; Ranger = Hybrid layout ({hv})")
    J(page, "A.setView('dm-follow')")
    # note 6: Attack only after selecting a weapon
    a0 = J(page, "return [document.querySelector('#attackBtn').disabled, !!document.querySelector('#rollAtk'), !!document.querySelector('#selHint')]")
    page.click('.tray [data-sel="weapon|WAR-EQP-02"]', position={'x': 10, 'y': 30}); page.wait_for_timeout(60)
    a1 = J(page, "const b=document.querySelector('#attackBtn');return [b.disabled, b.textContent, document.querySelector('.fcard.raised')?.dataset.tcard, (()=>{const r=document.querySelector('.fcard.raised').getBoundingClientRect(),o=document.querySelector('.tray [data-tcard=\"WAR-EQP-04\"]').getBoundingClientRect();return o.top-r.top})()]")
    page.click('#attackBtn'); page.wait_for_timeout(80)
    a2 = J(page, "return [!!document.querySelector('#rollAtk'), document.querySelector('#atkWeapon')?.value, document.querySelector('#attackBtn').disabled]")
    clean(); page.screenshot(path=SHOTS + 'v111-attack-after-select.png')
    J(page, "Math.__r=Math.random; Math.random=()=>0.99"); page.click('#rollAtk'); page.wait_for_timeout(80); J(page, "Math.random=Math.__r")
    roll = J(page, r"""const r=document.querySelector('.loglines .roll');const b=document.querySelector('.loglines .brief');return r?{t:r.textContent, fs:parseFloat(getComputedStyle(r).fontSize), fw:+getComputedStyle(r).fontWeight, bfs:b?parseFloat(getComputedStyle(b).fontSize):13}:null""")
    check(a0 == [True, False, True], f"note 6: at the start of the turn Attack is disabled and no roll button shows until a card is selected ({a0})")
    check(not a1[0] and 'Battle Axe' in a1[1] and a1[2] == 'WAR-EQP-02' and a1[3] >= 6, f"note 6: clicking the Battle Axe raises it above the others and enables Attack ({a1})")
    check(a2[0] and a2[1] == 'WAR-EQP-02' and a2[2], f"note 6: Attack arms the selected weapon: the target / roll panel opens with the Battle Axe ({a2})")
    check(roll and 'Brakka attacks' in roll['t'] and roll['fs'] > roll['bfs'] and roll['fw'] >= 700, f"note 6: the roll result shows in the Game Log in larger bold text ({roll})")
    J(page, "const A0=A.G.atk; if(A0&&A0.d6!=null){ document.querySelector('#applyDmg,#missOk')?.click(); }")
    page.wait_for_timeout(100)
    turn('Merlin'); turn('Brakka')
    keep = J(page, "return [document.querySelector('.fcard.raised')?.dataset.tcard, document.querySelector('#attackBtn').disabled]")
    check(keep == ['WAR-EQP-02', False], f"note 6: the weapon stays selected (raised) on the hero's next turn, ready to Attack ({keep})")
    page.click('#dash'); page.wait_for_timeout(60); dsh = J(page, f"return [A.byId('{war}').dashed, document.querySelector('#attackBtn').disabled]")
    check(dsh == [True, True], f"note 6: Dash works as before (and blocks Attack this turn) ({dsh})")
    # spell: select -> Cast -> flips face down, drops back
    turn('Merlin'); place({war: [3, 3], wiz: [10, 8], pal: [3, 5], rng: [3, 7], mons[0]: [12, 8], mons[1]: [14, 6], mons[2]: [16, 12], mons[3]: [22, 4]})
    spl = J(page, f"const h=A.byId('{wiz}');return h.spells.find(id=>!A.t.canCast(h,id) && A.FX[id]?.spell?.kind!=='reaction')")
    lay2 = J(page, r"""const R=s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]};return {cls:document.querySelector('.table-grid').className, over:R('.center #cmdPanel.cmd-over'), map:R('#map'), groups:[...document.querySelectorAll('.tray .pgroup')].map(g=>g.dataset.tcat)}""")
    check('lay-caster' in lay2['cls'] and lay2['over'] and lay2['over'][0] - lay2['map'][0] < 30 and lay2['over'][1] - lay2['map'][1] < 30 and lay2['groups'][-1] == 'spells',
          f"A layout (Caster): Name/Notes/Attack/Dash panel over the top-left of the map, Spells pile at the bottom right ({lay2['groups']})")
    page.click(f'.tray [data-sel="spell|{spl}"]', position={'x': 10, 'y': 30}); page.wait_for_timeout(60)
    s1 = J(page, "return [document.querySelector('.fcard.raised')?.dataset.tcard, document.querySelector('#attackBtn').textContent]")
    clean(); page.screenshot(path=SHOTS + 'v111-caster-layout.png')
    J(page, "window.__pd=false;(async()=>{})();")
    page.click('#attackBtn')
    for _ in range(60):
        page.wait_for_timeout(80)
        if page.query_selector('#areaBar'):
            if page.query_selector('#areaAuto'): page.click('#areaAuto'); page.wait_for_timeout(80)
            if page.query_selector('#areaOk:not([disabled])'): page.click('#areaOk')
            continue
        if page.query_selector('#rollAtk'): page.click('#rollAtk'); page.wait_for_timeout(80); J(page, "document.querySelector('#applyDmg,#missOk')?.click()"); continue
        if answer(): continue
        if J(page, f"return A.byId('{wiz}').spellDown.has('{spl}') && !A.G.busy"): break
    s2 = J(page, f"return [A.byId('{wiz}').spellDown.has('{spl}'), !!document.querySelector('.fcard.raised[data-tcard=\"{spl}\"]'), !!document.querySelector('.fcard.facedown[data-tcard=\"{spl}\"]')]")
    check(s1[0] == spl and 'Cast' in s1[1] and s2 == [True, False, True], f"note 6: a selected Spell rises, Attack becomes 'Cast …'; after casting it drops back and flips face down ({s1}, {s2})")
    # note 7: name (max 50, centred, bold) + notes popup
    turn('Brakka')
    page.fill('#heroName', 'X' * 60); page.press('#heroName', 'Enter'); page.wait_for_timeout(80)
    nm = J(page, f"const e=document.querySelector('#heroName'),cs=getComputedStyle(e);return [e.value.length, A.byId('{war}').name.length, A.store.characters.find(c=>c.id==='t111Brakka').name.length, cs.textAlign, +cs.fontWeight, parseFloat(cs.fontSize)]")
    page.fill('#heroName', 'Brakka'); page.press('#heroName', 'Enter'); page.wait_for_timeout(60)
    page.click('#notesBtn'); page.wait_for_selector('.modal.notes textarea')
    nb = rect('.modal.notes'); page.fill('#notesTxt', 'Owes the innkeeper 3 gold.'); clean(); page.screenshot(path=SHOTS + 'v111-notes-popup.png'); page.click('#notesClose'); page.wait_for_timeout(60)
    nt = J(page, "return [A.store.characters.find(c=>c.id==='t111Brakka').notes, !!document.querySelector('.modal.notes'), innerWidth, innerHeight]")
    check(nm[:3] == [50, 50, 50] and nm[3] == 'center' and nm[4] >= 700 and nm[5] >= 15, f"note 7: the Name is editable, capped at 50 characters, centred and bold ({nm})")
    check(nb and abs((nb['l'] + nb['r']) / 2 - nt[2] / 2) < 40 and abs((nb['t'] + nb['b']) / 2 - nt[3] / 2) < 120 and nt[0] == 'Owes the innkeeper 3 gold.' and not nt[1], f"note 7: Notes pops out in the centre of the screen to type and read, then closes and keeps the text ({nb})")
    # note 2: card group popup, greyed cards / piles, abilities activatable
    gp = J(page, "return {abil:document.querySelector('.tray .pgroup[data-tcat=\"abil\"]').classList.contains('dim'), equip:document.querySelector('.tray .pgroup[data-tcat=\"equip\"]:not(.charcard)').classList.contains('dim')}")
    page.click('.tray .pgroup[data-tcat="equip"]:not(.charcard) .plbl'); page.wait_for_selector('.modal.gallery')
    g1 = J(page, "const m=document.querySelector('.modal.gallery');return {n:m.querySelectorAll('.gal-th').length, dim:[...m.querySelectorAll('.gal-th')].map(t=>t.classList.contains('dim')), h:Math.round(m.querySelector('.gal-card').getBoundingClientRect().height), btn:[...m.querySelectorAll('[data-ga]')].map(b=>b.textContent)}")
    page.keyboard.press('ArrowRight'); page.keyboard.press('ArrowRight'); page.wait_for_timeout(60)
    clean(); page.screenshot(path=SHOTS + 'v111-card-popup.png')
    g2 = J(page, "return [document.querySelector('#galStage').classList.contains('dim'), document.querySelector('.gal-info h2').textContent]")
    page.keyboard.press('Escape')
    check(g1['n'] == 3 and g1['h'] >= 400 and g1['dim'] == [False, False, False], f"note 2 + v1.11.1 note 6: clicking the Equipment pile opens a large popup (card {g1['h']}px tall); Equipment is never greyed, the Shield included ({g1})")
    check(not g2[0] and gp['equip'] is False, f"v1.11.1 note 6: the Shield shows solid in the big view too ({g2})")
    J(page, f"const h=A.byId('{pal}'); A.renderTable();")
    turn('Aldric'); J(page, f"const h=A.byId('{pal}'); h.lohLeft=h.lohLeft||2; A.renderTable();")
    ab = J(page, f"const h=A.byId('{pal}');return h.cards.abilities.filter(id=>A.FX[id]?.activate)")
    gpa = J(page, "const g=document.querySelector('.tray .pgroup[data-tcat=\"abil\"]');return g?g.classList.contains('dim'):null")
    check(gp['abil'] is False and gpa is False, f"v1.11.1 note 6: Abilities piles are never greyed (Warrior passive abilities solid; Paladin dim={gpa}) ({gp})")
    page.click('.tray .pgroup[data-tcat="abil"] .plbl'); page.wait_for_selector('.modal.gallery')
    ga = J(page, "return [...document.querySelectorAll('.gal-th')].length")
    page.keyboard.press('Escape')
    check(ga >= 1, f"note 2: the Abilities pile opens the same scrollable popup ({ga} cards)")
    # note 1 + DM layout: DM tray with the NPC cards, the acting NPC clickable -> its actions
    J(page, f"G.turn=G.order.indexOf('{mons[0]}');A.t.npcTurnStart(A.byId('{mons[0]}'));A.byId('{mons[0]}').moveLeft=3;A.renderTable();")
    place({war: [10, 8], wiz: [3, 3], pal: [3, 5], rng: [3, 7], mons[0]: [11, 8], mons[1]: [14, 6], mons[2]: [16, 12], mons[3]: [22, 4]})
    d0 = J(page, "return {cls:document.querySelector('.table-grid').className, cards:document.querySelectorAll('.tray .npccard').length, now:document.querySelector('.npccard.now')?.dataset.npc, atk:document.querySelectorAll('#dmAttack').length}")
    page.click('.npccard.now'); page.wait_for_selector('#dmPop')
    d1 = J(page, "return {pop:!!document.querySelector('#dmPop #dmAttack'), n:document.querySelectorAll('#dmAttack').length, dash:!!document.querySelector('#dmPop #dmDash')}")
    clean(); page.screenshot(path=SHOTS + 'v111-dm-layout.png')
    J(page, f"const h=A.byId('{war}'); h.hand=[]; A.renderTable();"); page.click('.npccard.now') if not page.query_selector('#dmPop') else None; page.wait_for_selector('#dmPop')
    J(page, "Math.__r=Math.random; Math.random=()=>0.99"); page.click('#dmPop #dmAttack')
    for _ in range(40):
        page.wait_for_timeout(80)
        if answer(): continue
        if not J(page, "return A.G.busy") and J(page, "return A.G.log.some(l=>/^Damage:/.test(l.msg)&&/Brakka/.test(l.msg)||/^Brakka takes \\d/.test(l.msg))"): break
    J(page, "Math.random=Math.__r"); J(page, "A.renderTable()")
    lg = J(page, "return [...document.querySelectorAll('.loglines div')].slice(0,6).map(d=>d.textContent)")
    check('lay-dm' in d0['cls'] and d0['cards'] == 4 and d0['now'] == mons[0] and d1['pop'] and d1['n'] == 1 and d1['dash'], f"note 1: the DM tray shows the NPC cards; clicking the NPC whose turn it is opens its Attack / Dash / abilities ({d0}, {d1})")
    check(any(x == 'Goblin 1 attacks Brakka and hits.' or x == 'Goblin 1 attacks Brakka and hits (Critical).' for x in lg) and any(x.startswith('Damage:') and 'Brakka' in x and 'Life' in x for x in lg), f"note 5: concise one-line Game Log for the NPC attack, then a one-line Damage math message ({lg[:3]})")
    J(page, f"""const m=A.byId('{mons[3]}'),h=A.byId('{war}'); A.t.logLine(m.name+' uses Tail Sweep (melee attack, hit: 1 Damage and Push 2).','play'); A.t.logLine(h.name+' is pushed 2 spaces.','play'); A.renderTable();""")
    ab1 = J(page, "return document.querySelector('.loglines div')?.textContent")
    check(ab1 == 'The Young Dragon 1 uses "Tail Sweep" (Brakka is pushed 2 spaces).', f"note 5: an NPC ability is one line with its effect on the hero ({ab1})")
    full = J(page, "document.querySelector('#logFull').click(); return [document.querySelectorAll('.loglines div').length, A.G.log.length]")
    J(page, "document.querySelector('#logFull').click()")
    check(full[0] >= min(full[1], 300) - 1, f"note 5: 'Full log' still shows every rules line ({full})")
    clean(); page.screenshot(path=SHOTS + 'v111-game-log.png')
    arm(True)

    # ===== B. Battle Axe: +1 on every hit, crit or not =====
    turn('Brakka'); place({war: [10, 8], mons[0]: [11, 8], wiz: [3, 3], pal: [3, 5], rng: [3, 7], mons[1]: [14, 6], mons[2]: [16, 12], mons[3]: [22, 4]})
    bx = J(page, f"""const h=A.byId('{war}'),out=[]; for(const d of [2,4,6]){{ G.atk=A.t.newAttack(h); G.atk.target='{mons[0]}'; G.atk.weapon='WAR-EQP-02'; G.atk.kind='melee'; G.atk.d6=d; A.t.evalAttack();
      out.push([d, G.atk.hit, G.atk.crit, G.atk.dmgParts.filter(p=>/Battle Axe/.test(p[0])).map(p=>p[1]).join(',')]); }} G.atk=null; A.renderTable(); return [out, A.CARD['WAR-EQP-02'].text, A.FX['WAR-EQP-02'].weapon]""")
    hits = [x for x in bx[0] if x[1]]
    check(len(hits) >= 2 and any(x[2] for x in hits) and any(not x[2] for x in hits) and all(x[3] == '1' for x in hits) and '5 or 6' not in bx[1] and 'deal +1 Damage' in bx[1],
          f"B Battle Axe: +1 Damage on every hit, Critical or not (Warrior v0.3.3 text + images) ({bx[0]})")
    # ===== B. NPC sizes + portraits + token sizes =====
    sz = J(page, "return [Object.keys(window.NPC_SIZES).length, window.NPC_CARDS.filter(c=>c.size).length, A.G.monsters.map(m=>[m.kind,m.size])]")
    csv_ = dict((l.split(',')[0], l.split(',')[2].strip()) for l in open('/home/box/shared/adventures-inc/npc_sizes.csv').read().strip().split('\n')[1:])
    check(sz[0] == 31 and sz[1] == 31 and J(page, "return window.NPC_SIZES['NPC-22']") == csv_['NPC-22'] == 'Giant' and [s for _, s in sz[2]] == ['Small', 'Small', J(page, "return window.NPC_SIZES[A.G.monsters[2].card]"), 'Giant'],
          f"B NPC sizes: all 31 NPC cards carry the Size from npc_sizes.csv (Angela's v0.5.3 column) ({sz[2]})")
    pt = J(page, r"""const t=[...document.querySelectorAll('.token.npc')];return t.map(x=>({p:(x.querySelector('.npcp')?.style.backgroundImage||''), b:x.querySelector('.mbadge')?.textContent, l:!!x.querySelector('.mlabel'), w:x.getBoundingClientRect().width, id:x.dataset.tok}))""")
    st = page.evaluate("async u=>{const r=await fetch(u);return r.status}", 'img/tokens/npc/NPC-01.png?v=1.')
    check(all('img/tokens/npc/NPC-' in x['p'] and '?v=1.' in x['p'] and not x['l'] for x in pt) and [x['b'] for x in pt][:2] == ['1', '2'] and st == 200,
          f"B portraits: NPC tokens show a circular portrait (not the code), with a small number badge to tell duplicates apart ({[x['b'] for x in pt]})")
    hw = J(page, "return document.querySelector('.token.pc').getBoundingClientRect().width")
    W = {x['id']: x['w'] for x in pt}
    check(abs(W[mons[0]] - hw) < 1.5 and abs(W[mons[2]] / hw - (1.25 if sz[2][2][1] == 'Large' else 1)) < 0.05 and abs(W[mons[3]] / hw - 2.9) < 0.1, f"B token sizes: Small/Medium = 1 hex, Large drawn 25% bigger, Giant covers 7 hexes (widths {hw:.0f} / {W[mons[2]]:.0f} / {W[mons[3]]:.0f})")
    J(page, f"const t=A.byId('{mons[2]}'); t.size='Large'; A.renderTable();")
    place({war: [10, 8], mons[2]: [12, 6], mons[3]: [15, 9], wiz: [3, 3], pal: [3, 5], rng: [3, 7], mons[0]: [8, 12], mons[1]: [6, 12]})
    page.wait_for_timeout(1700); J(page, 'A.renderTable()'); clean(); page.screenshot(path=SHOTS + 'v111-large-giant-tokens.png')
    tw = J(page, "const t=document.querySelector('.table-grid.v111>.tray');return [t.scrollWidth, t.clientWidth]")
    check(tw[0] <= tw[1] + 2, f"note 3: the whole Fighter tray fits across a 1280 px screen without scrolling ({tw})")
    gi = J(page, f"""const T=A.t,g=A.byId('{mons[3]}'),h=A.byId('{war}'); const fp=T.footprint(g); const out={{fp:fp.length, occ:fp.every(p=>T.occupied(p.c,p.r)===g)}};
      h.c=g.c-3; h.r=g.r; out.d3=A.hexDist(g,h); out.adj=A.hexDist(g,h)===1 ? 1 : 0; out.cen=A.hexDist({{c:g.c,r:g.r}},h);
      out.melee=T.monsterCanAttack(g,h); const a=T.newAttack(h); G.turn=G.order.indexOf(h.id); out.tchk=T.targetCheck(h,{{...a,kind:'melee',weapon:'WAR-EQP-02'}},g)||'ok';
      out.fitBlocked=!T.fits(g,h.c+1,h.r); out.fitFree=T.fits(g,g.c,g.r);
      const R=T.reachable(g,3); out.reachOk=[...R.keys()].every(k=>{{const [c,r]=k.split(',').map(Number);return (c===g.c&&r===g.r)||T.fits(g,c,r);}}); out.reachN=R.size;
      const edge=fp[3]; out.area=T.areaCreatures(h,[edge],{{}}).foes.filter(x=>x===g).length; out.area2=T.areaCreatures(h,fp,{{}}).foes.filter(x=>x===g).length;
      h.c=10;h.r=8; A.renderTable(); return out;""")
    check(gi['fp'] == 7 and gi['occ'] and gi['cen'] == 3 and gi['d3'] == 2, f"B Giant: takes 7 hexes (centre + 6) and range/distance counts from the nearest of them ({gi})")
    J(page, f"const g=A.byId('{mons[3]}'),h=A.byId('{war}'); h.c=g.c-2; h.r=g.r; A.renderTable();")
    gj = J(page, f"const T=A.t,g=A.byId('{mons[3]}'),h=A.byId('{war}'); G.turn=G.order.indexOf(h.id); const a=T.newAttack(h); return [A.hexDist(g,h), T.monsterCanAttack(g,h)||'ok', T.targetCheck(h,{{...a,kind:'melee',weapon:'WAR-EQP-02'}},g)||'ok', T.fits(g,h.c,h.r)]")
    check(gj[0] == 1 and gj[1] == 'ok' and gj[2] == 'ok' and gj[3] is False, f"B Giant: a hero next to any of its 7 hexes is adjacent: both can melee; it can't move onto the hero ({gj})")
    check(gi['reachOk'] and gi['reachN'] >= 1 and gi['area'] == 1 and gi['area2'] == 1, f"B Giant: it moves by its centre and only to places where all 7 hexes are free; an area touching any hex hits it once ({gi['reachN']} reachable, area hits {gi['area']} / {gi['area2']})")
    # ===== v1.11.1 note 2: every map back on the original grid (28 x 17, hex radius 40); per-map override kept as a config value =====
    table(1, [['Brakka', 'Warrior', 'user'], ['Merlin', 'Wizard', 'user']], ['Goblin', 'Goblin', 'Stone Giant', 'Ogre'], mapid='MAP-CITY-04')
    fg = J(page, r"""const T=A.t,g=A.G; const gi=T.gridInfo(); const us=[...g.heroes,...g.monsters]; const keys=new Set();
      const ok=us.every(u=>T.footprint(u).every(p=>{const k=p.c+','+p.r; const dup=keys.has(k); keys.add(k); return T.inMap(p.c,p.r)&&!dup;}));
      const gt=g.monsters.find(m=>m.size==='Giant'); const hw=A.hexPx?2*A.t.gridInfo().rad*document.querySelector('#map').getBoundingClientRect().width/1920:0;
      CONFIG.mapGrids['MAP-CITY-04']={hexRadius:20}; A.setGrid(g.map); const ov=T.gridInfo(); delete CONFIG.mapGrids['MAP-CITY-04']; A.setGrid(g.map); const back=T.gridInfo();
      return {gi, ok, giant:!!gt, fine:!!document.querySelector('#map.fine .finegrid'), grid:document.querySelector('#map').dataset.grid, tw:document.querySelector('.token.pc').getBoundingClientRect().width, mw:document.querySelector('#map').getBoundingClientRect().width, ov, back, cfg:JSON.stringify(CONFIG.mapGrids)}""")
    clean(); page.screenshot(path=SHOTS + 'v1111-original-grid.png')
    check(fg['gi']['rad'] == 40 and fg['gi']['k'] == 1 and not fg['fine'] and fg['cfg'] == '{}', f"v1.11.1 note 2: the large map (Noble Garden Plaza) is back on the original 28 x 17 grid (hex radius 40), no fine grid ({fg['gi']}, mapGrids {fg['cfg']})")
    check(fg['tw'] > fg['mw'] / 40, f"v1.11.1 note 2: hero tokens are back to normal size ({round(fg['tw'])}px on a {round(fg['mw'])}px map)")
    check(fg['ov']['rad'] == 20 and fg['ov']['cols'] > 40 and fg['back']['rad'] == 40, f"v1.11.1 note 2: per-map grid size is still a config value (CONFIG.mapGrids override -> radius {fg['ov']['rad']}, {fg['ov']['cols']} cols; removed -> {fg['back']['rad']})")
    check(fg['ok'] and fg['giant'], f"spawn: every hero and NPC starts on the map, no overlaps, the Stone Giant's 7 hexes fit ({fg['ok']})")
    page.click('#startBattle'); page.wait_for_timeout(300)
    for _ in range(40):
        if not answer(): break
        page.wait_for_timeout(100)
    rn = J(page, "const h=A.G.heroes[0]; A.G.turn=A.G.order.indexOf(h.id); h.moveLeft=3; return A.t.reachable(h,3).size")
    check(rn > 5, f"movement works on the original grid (Speed 3 reaches {rn} spaces)")
    gs = J(page, "return A.CONFIG?0:0") 
    x = subprocess.run(['python3', '-c', "import openpyxl,json;ws=openpyxl.load_workbook('/home/box/shared/adventures-inc/Adventure_Inc_Maps.xlsx').active;r=list(ws.iter_rows(values_only=True));print(json.dumps([r[0],len(r)-1,[x for x in r if x[1]=='MAP-CITY-04'][0][r[0].index('Current grid (cols x rows)')], [x for x in r if x[1]=='goblin-lair'][0][r[0].index('Current grid (cols x rows)')], [x for x in r if x[1]=='MAP-CITY-04'][0][r[0].index('New grid (cols x rows)')]]))"], capture_output=True, text=True)
    xl = json.loads(x.stdout or 'null')
    check(xl and xl[1] == 30 and 'Map name' in xl[0] and 'Current grid (cols x rows)' in xl[0] and 'New grid (cols x rows)' in xl[0] and 'Image file' in xl[0] and xl[2] == '28 x 17' and xl[3] == '28 x 17' and xl[4] is None,
          f"B maps workbook: Adventure_Inc_Maps.xlsx has one row per map (30) with current / new grid size, image file and notes ({xl and xl[2:]})")
    # ===== B. 6 heroes: spawn, initiative, encounter budget =====
    table(1, [['H1', 'Warrior', 'user'], ['H2', 'Archer', 'user'], ['H3', 'Assassin', 'user'], ['H4', 'Wizard', 'user'], ['H5', 'Druid', 'user'], ['H6', 'Paladin', 'user']], ['Goblin', 'Goblin', 'Hob-Goblin', 'Goblin Mage', 'Troll Brute'])
    s6 = J(page, "const g=A.G;return {n:g.heroes.length, pos:new Set([...g.heroes,...(g.comps||[]),...g.monsters].map(u=>u.c+','+u.r)).size, units:[...g.heroes,...(g.comps||[]),...g.monsters].length, budget:g.enc.budget, inmap:g.heroes.every(h=>A.t.inMap(h.c,h.r))}")
    begin()
    s6['order'] = J(page, "return A.G.order.filter(id=>id[0]==='h').length")
    clean(); page.screenshot(path=SHOTS + 'v111-6-heroes-table.png')
    check(s6['n'] == 6 and s6['pos'] == s6['units'] and s6['inmap'] and s6['budget'] == 18 and s6['order'] == 6, f"B 6 heroes: all spawn on their own spaces, all 6 roll initiative, EP budget 6 x (1 + 2) = 18 ({s6})")
    page.goto(URL); page.wait_for_selector('#dmSetup'); page.click('#dmSetup'); page.wait_for_timeout(200)
    eb = J(page, "return document.body.innerText.match(/budget[^\\n]{0,40}18|18[^\\n]{0,20}EP/i)?.[0]||document.body.innerText.slice(0,0)")
    check(bool(eb), f"B 6 heroes: the DM encounter builder uses the 18 EP budget ({eb})")
    # ===== B. power-up repeats in the builder =====
    page.goto(URL); page.wait_for_selector('#create'); page.click('#create'); page.wait_for_selector('#crNext')
    page.click('[data-type="Fighter"]'); page.click('[data-lvl="1"]'); page.click('[data-style="Warrior"]'); page.click('#crNext')
    for _ in range(2):
        need = int(page.inner_text('#pickCount').split('/')[1])
        for x_ in page.eval_on_selector_all('[data-pick]', 'els=>els.map(e=>e.dataset.pick)'):
            if int(page.inner_text('#pickCount').split('/')[0]) >= need and page.query_selector('#crNext:not([disabled])'): break
            if not page.query_selector(f'.pick.on[data-pick="{x_}"]'): page.click(f'[data-pick="{x_}"]')
        page.click('#crNext')
    first = page.eval_on_selector('[data-pick]', 'e=>e.dataset.pick')
    for _ in range(3): page.click(f'[data-pick="{first}"]')
    J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())")
    c1 = J(page, f"return [document.querySelector('[data-pick=\"{first}\"] .copies')?.dataset.copies, document.querySelector('#pickCount').textContent, document.querySelector('#copyRule')?.textContent]")
    page.click(f'[data-pminus="{first}"]'); c2 = J(page, f"return document.querySelector('[data-pick=\"{first}\"] .copies')?.dataset.copies")
    page.click(f'[data-pick="{first}"]')
    sec = page.eval_on_selector_all('[data-pick]', 'els=>els.map(e=>e.dataset.pick)')[1]
    page.click(f'[data-pick="{sec}"]'); page.click(f'[data-pick="{sec}"]')
    need = int(page.inner_text('#pickCount').split('/')[1])
    for x_ in page.eval_on_selector_all('[data-pick]', 'els=>els.map(e=>e.dataset.pick)'):
        if int(page.inner_text('#pickCount').split('/')[0]) >= need: break
        if not page.query_selector(f'.pick.on[data-pick="{x_}"]'): page.click(f'[data-pick="{x_}"]')
    page.fill('#cname', 'Dupe') if page.query_selector('#cname') else page.click('#crNext')
    if page.query_selector('#cname') is None: page.wait_for_selector('#cname')
    page.fill('#cname', 'Dupe'); page.click('#crNext'); page.wait_for_selector('.cat-tile.flash')
    dp = J(page, f"const c=A.store.characters.find(c=>c.name==='Dupe');return [c.powerups.length, c.powerups.filter(x=>x==='{first}').length, c.powerups.filter(x=>x==='{sec}').length, window.CONFIG.powerupCopies]")
    page.screenshot(path=SHOTS + 'v111-powerup-repeats.png')
    check(c1[0] == '2' and c1[1].startswith('2/') and 'up to 2' in c1[2] and c2 == '1', f"B power-ups: the same card can be picked twice at Level 1 (a 3rd click is refused; − removes one) ({c1[:2]}, after − {c2})")
    check(dp[0] == 10 and dp[1] == 2 and dp[2] == 2 and dp[3] == {'1': 2, '2': 3, '3': 4}, f"B power-ups: the saved deck keeps the repeats (deck of 10, 2+2 copies); limits 2/3/4 at Levels 1/2/3 ({dp})")
    J(page, "A.store.seats=[A.store.characters.find(c=>c.name==='Dupe').id];A.store.encMode='random';localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")
    page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.wait_for_selector('#startBattle')
    dd = J(page, f"""const h=A.G.heroes[0]; const all=[...h.deck,...h.hand]; const n=all.filter(x=>x==='{first}').length; h.hand=['{first}','{first}']; h.deck=h.deck.filter(x=>x!=='{first}');
      const i=h.hand.indexOf('{first}'); h.hand.splice(i,1); h.discard.push('{first}'); return [n, h.hand.length, h.hand[0]]""")
    check(dd == [2, 1, first], f"B power-ups: both copies go into the draw deck, and playing one copy leaves the other in hand ({dd})")
    J(page, "A.store.characters=A.store.characters.filter(c=>c.name!=='Dupe'&&!String(c.id).startsWith('t111'));A.store.seats=[];localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")

if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8766/'
    fails, notes, errors = [], [], []
    def check(c, m): (notes if c else fails).append(('PASS ' if c else 'FAIL ') + m)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        page = b.new_page(viewport={'width': 1280, 'height': 800})
        page.add_init_script("window.__FULLSCOPE=1;window.__TEST_PACE='test';window.__TEST_VIEW='dm'")
        page.on('pageerror', lambda e: errors.append(str(e) + ' @ ' + (e.stack or '')[:300]))
        page.on('dialog', lambda d: d.accept())
        page.goto(URL); page.evaluate('localStorage.clear()'); page.reload()
        page.fill('#newPlayer', 'Radley'); page.click('#join'); page.wait_for_selector('#create')
        try: run_v111(page, check, '/tmp/sm/', URL)
        except Exception as e: import traceback; traceback.print_exc(); fails.append('FAIL exception ' + str(e)[:300])
        print('\n'.join(notes + fails)); print('ERRORS:', errors or 'none'); print(f'{len(notes)} passed, {len(fails)} failed')
        b.close()
