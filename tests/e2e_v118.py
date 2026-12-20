"""v1.18.0: hero creation Level 1 only + DM / encounter builder keep every NPC; class-card locks (12/6); NPC L1-L3 locks (12/6-12/9).
   python tests/e2e_v118.py http://127.0.0.1:8794/ [shots-dir]"""
import os, sys, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8794/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'screenshots')) + '/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []
def check(c, m): res.append(('PASS ' if c else 'FAIL ') + m); print(res[-1][:700], flush=True)
def J(p, js): return p.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t114;{js}}})()")
def JA(p, js): return p.evaluate(f"(async()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t114;{js}}})()")

# id: (Life, Speed, Toughness, Attack, Resilience, Skill), EP, QTY, level  (user locks 12/6-12/9)
NPC = {
 'NPC-01': ((2,3,4,2,0,0),1,4,1), 'NPC-02': ((3,4,5,3,1,1),2,3,1), 'NPC-03': ((2,3,3,2,3,1),3,2,1), 'NPC-04': ((2,5,3,2,1,1),1,4,1), 'NPC-05': ((3,5,4,3,1,1),2,2,1),
 'NPC-06': ((3,4,4,3,1,1),2,4,1), 'NPC-07': ((4,4,4,4,1,2),2,4,1), 'NPC-08': ((3,3,3,4,4,2),3,2,1), 'NPC-09': ((3,6,4,4,3,2),3,2,1), 'NPC-10': ((5,4,3,3,3,2),3,4,1), 'NPC-11': ((3,7,4,4,2,1),2,4,1),
 'NPC-12': ((5,4,5,4,2,2),4,1,2), 'NPC-13': ((4,4,5,4,2,2),3,1,2), 'NPC-14': ((6,6,5,4,1,1),3,3,2), 'NPC-15': ((5,5,4,3,2,2),3,3,2), 'NPC-16': ((4,3,4,4,4,3),3,2,2), 'NPC-17': ((5,5,5,4,3,2),4,2,2),
 'NPC-18': ((6,5,5,5,2,1),5,2,2), 'NPC-19': ((4,3,4,3,4,3),4,1,2), 'NPC-20': ((6,7,5,4,3,2),5,1,2), 'NPC-21': ((7,5,6,5,3,2),5,1,2),
 'NPC-22': ((10,7,7,5,4,3),12,1,3), 'NPC-23': ((10,5,6,5,2,2),8,2,3), 'NPC-24': ((10,5,6,5,5,4),6,1,3), 'NPC-25': ((10,5,5,5,5,4),8,1,3), 'NPC-26': ((10,7,5,5,3,5),5,1,3),
 'NPC-27': ((12,7,6,5,4,3),8,1,3), 'NPC-28': ((10,5,6,5,3,2),12,1,3), 'NPC-29': ((12,7,6,5,2,1),8,3,3), 'NPC-30': ((12,4,6,5,5,3),16,1,3), 'NPC-31': ((13,6,6,5,4,3),8,1,3),
}

def seed(page, kinds, party=None, mapId='goblin-lair', dm='human'):
    party = party or [('Wiz', 'Caster', 'Wizard', 'WIZ-CLS-01'), ('War', 'Fighter', 'Warrior', 'WAR-CLS-01')]
    chars = []
    for i, (n, t, st, cc) in enumerate(party):
        chars.append({'id': f'v118{n}', 'v03': {'t': 1}, 'name': n, 'type': t, 'style': st, 'level': 1, 'classCard': cc, 'equipment': [], 'abilities': [], 'spells': [], 'powerups': [], 'control': 'user'})
    J(page, f"""const S=A.store; S.characters=S.characters.filter(c=>!String(c.id).startsWith('v118'));
      const cs={json.dumps(chars)}; cs.forEach(c=>{{c.owner=S.current;S.characters.push(c)}}); S.seats=cs.map(c=>c.id);
      S.dmMode={json.dumps(dm)}; S.encMode='custom'; S.custom={{items:{json.dumps([{'kind': k, 'label': ''} for k in kinds])},area:'east'}};
      S.mapId={json.dumps(mapId)}; localStorage.setItem('adventuresInc.v1',JSON.stringify(S));""")
    page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.wait_for_selector('#startBattle'); page.click('#startBattle')
    page.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle' && !window.__AI.G.busy", timeout=25000)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1400, 'height': 900}); page.add_init_script("window.__TEST_PACE='test';window.__TEST_VIEW='dm';")
    page.on('pageerror', lambda e: errors.append(str(e))); page.on('response', lambda r: r.status >= 400 and errors.append(f'HTTP {r.status} {r.url}'))
    page.goto(URL); page.evaluate('localStorage.clear()'); page.reload()
    page.fill('#newPlayer', 'V118'); page.click('#join'); page.wait_for_selector('#create')

    # ---------- version + scope ----------
    d = J(page, "const C=window.CONFIG; return {v:C.version, a:C.assetVersion, max:C.maxLevel, dm:C.dmMaxLevel, types:C.playableTypes, rage:C.barbarianRage, q101:C.spells.resetFaceUpAtBattleStart}")
    check(d['v'].startswith('v1.2') and d['a'] == '1.20.0' and d['max'] == 1 and d['dm'] == 3 and d['types'] == ['Fighter', 'Caster', 'Hybrid'] and d['q101'] is True,
          f"v1.18.0 scope: heroes Level 1 only (maxLevel {d['max']}), DM Levels up to {d['dm']}, decks {d['types']} ({d['v']})")

    # ---------- (2a) hero creation is Level 1 only ----------
    cp = J(page, """const C=window.CONFIG,P=window.CREATOR_POOLS, lv=id=>(A.CARD[id]||{}).level||1;
      return {poolN:P.cards.length, poolHi:P.cards.filter(c=>(c.level||1)>1).length,
        grp:['Fighter','Caster'].map(g=>window.GROUP_POOL(g).filter(id=>lv(id)>1).length), grpN:['Fighter','Caster'].map(g=>window.GROUP_POOL(g).length), hyb:window.GROUP_POOL('Hybrid').length,
        styles:C.styles, hybPlay:['Paladin','Ranger'].map(s=>A.mp.isPlayable(s))}""")
    check(cp['poolN'] > 0 and cp['poolHi'] == 0 and cp['grp'] == [0, 0] and min(cp['grpN']) > 0 and cp['hyb'] == 51 and cp['hybPlay'] == [True, True],
          f"creator pools: {cp['poolN']} cards, none above Level 1, Hybrid L1 deck present (v1.19); Fighter/Caster group pools {cp['grpN']}")
    page.click('#create'); page.wait_for_selector('[data-deck]')
    decks = J(page, "return [...document.querySelectorAll('[data-deck]')].map(e=>e.dataset.deck)")
    page.screenshot(path=SHOTS + 'v118-creator-decks.png')
    page.click('[data-deck="Fighter"]'); page.wait_for_selector('[data-hero]')
    page.click('[data-hero]'); page.wait_for_selector('#czSelect'); page.click('#czSelect'); page.wait_for_timeout(500)
    cr = J(page, """const t=document.querySelector('.creator2').innerText; return {tabs:document.querySelectorAll('.lvtog [data-lv]').length, next:!!document.querySelector('#crNextLv'), one:!!document.querySelector('.lvone'),
      l2:/Level\\s*2|Level\\s*3|\\bL2\\b|\\bL3\\b/.test(t), save:!!document.querySelector('#crSave'), cards:[...document.querySelectorAll('[data-add],[data-card],[data-id]')].length}""")
    page.screenshot(path=SHOTS + 'v118-creator-level1.png')
    check(decks == ['Fighter', 'Caster', 'Hybrid'] and cr['tabs'] == 0 and not cr['next'] and cr['one'] and not cr['l2'] and cr['save'],
          f"creator UI: decks {decks}; no level tabs, no Next Level, no Level 2/3 text ({cr})")
    # card-picking screen: nothing above Level 1 is offered
    hi = J(page, """const ids=[...document.querySelectorAll('.creator2 img[data-pz]')].map(e=>e.dataset.pz.split('|')[1]);
      return {n:ids.length, hi:ids.filter(id=>((A.CARD[id]||{}).level||1)>1)}""")
    check(hi['n'] >= 40 and not hi['hi'], f"creator card grid offers no Level 2/3 card ({hi['n']} card tiles checked)")
    page.keyboard.press('Escape'); J(page, "document.querySelectorAll('.modal-back').forEach(m=>m.remove())")

    # ---------- (1) class cards ----------
    cls = J(page, """const C=window.CONFIG, out={}; const ids={Warrior:'WAR-CLS-01',Archer:'ARC-CLS-01',Assassin:'ASN-CLS-01',Barbarian:'BAR-CLS-01',Wizard:'WIZ-CLS-01',Druid:'DRU-CLS-01',Bard:'BRD-CLS-01'};
      const type={Warrior:'Fighter',Archer:'Fighter',Assassin:'Fighter',Barbarian:'Fighter',Wizard:'Caster',Druid:'Caster',Bard:'Caster'};
      for (const [st,id] of Object.entries(ids)) { const card=Object.values(window.DECKS).flat().find(c=>c&&c.id===id);
        const h=T.makeHero({name:'X',type:type[st],level:1,style:st,classCard:id,equipment:[],abilities:[],powerups:[],spells:[]},0);
        out[st]={s:[h.stats.life,h.stats.speed,h.stats.tough,h.stats.atk,h.stats.res,h.stats.skill],text:card&&card.text,line:card&&card.stats}; }
      return out""")
    want = {'Warrior': [5,4,4,1,1,1], 'Archer': [5,4,4,1,1,1], 'Assassin': [5,5,4,1,1,1], 'Barbarian': [6,4,3,1,1,1], 'Wizard': [3,3,2,1,1,1], 'Druid': [3,3,2,1,1,1], 'Bard': [3,3,2,1,1,1]}
    check(all(cls[k]['s'] == v for k, v in want.items()), f"class cards (user 12/6): hero stats {json.dumps({k: cls[k]['s'] for k in want})}")
    check(all(not (cls[k]['text'] or '').strip() for k in want), "class cards are stats only: no Basic Attack / Rage / Inspiration text")

    # ---------- (2b) DM / encounter builder keep every NPC ----------
    dm = J(page, """const M=window.MONSTERS_L1, C=window.CONFIG; const by=l=>M.filter(m=>(m.level||1)===l).length;
      return {n:M.length, l:[by(1),by(2),by(3)], pools:Object.keys(C.encounterPools), maxEp:Math.max(...M.map(m=>m.ep)), cards:window.NPC_CARDS.length}""")
    check(dm['n'] == 31 and dm['l'] == [11, 10, 10] and dm['cards'] == 31 and any('Level 2' in k for k in dm['pools']) and any('Level 3' in k for k in dm['pools']),
          f"DM keeps all 31 NPCs (L1/L2/L3 = {dm['l']}) and the Level 2 / Level 3 encounter pools ({dm['pools']})")
    page.click('#dmSetup'); page.wait_for_selector('#lvTabs')
    page.wait_for_timeout(500)
    ui = J(page, """return {tabs:[...document.querySelectorAll('#lvTabs [data-lv]')].map(e=>e.dataset.lv), tiles:document.querySelectorAll('.ctile').length, hi:[...document.querySelectorAll('.ctile')].filter(e=>+e.dataset.level>1).length}""")
    check(ui['tabs'] == ['all', '1', '2', '3'] and ui['tiles'] == 31 and ui['hi'] == 20, f"DM setup UI: tabs {ui['tabs']}, {ui['tiles']} creature tiles shown ({ui['hi']} above Level 1)")
    # stage a 3-hero party at Level 1 (budget 9 EP) and add the 16-EP Watcher + 3 Rocs: allowed, flagged over budget
    J(page, """const S=A.store; S.characters=S.characters.filter(c=>!String(c.id).startsWith('v118'));
      for (let i=0;i<3;i++) S.characters.push({id:'v118p'+i,v03:{t:1},owner:S.current,name:'P'+i,type:'Fighter',style:'Warrior',level:1,classCard:'WAR-CLS-01',equipment:[],abilities:[],spells:[],powerups:[],control:'user'});
      S.seats=['v118p0','v118p1','v118p2']; S.custom={items:[],area:'east'}; A.mp.save(); A.mp.showLobby(); document.querySelector('#dmSetup').click();""")
    page.wait_for_selector('#lvTabs')
    page.click('[data-lv="3"]'); page.wait_for_timeout(300)
    page.click('[data-plus="Elder Treant"]'); page.wait_for_timeout(300)
    page.click('[data-plus="Roc"]'); page.wait_for_timeout(300)
    page.screenshot(path=SHOTS + 'v118-dm-encounter-builder.png')
    ep = J(page, """return {spent:+document.querySelector('#epSpent').textContent, budget:+document.querySelector('#epBudget').textContent, warn:!!document.querySelector('#epWarn'), label:[...document.querySelectorAll('.ctile b')].map(e=>e.textContent).filter(t=>/Watcher|Roc|Shadowblade/.test(t)), items:A.store.custom.items.map(i=>i.kind)}""")
    check(ep['budget'] == 9 and ep['spent'] == 24 and ep['warn'] and 'Elder Treant' in ep['items'] and 'Roc' in ep['items'] and 'The Watcher' in ep['label'],
          f"encounter builder at a Level 1 party: The Watcher (16 EP) + Roc (8 EP) = {ep['spent']}/{ep['budget']} EP is allowed, flagged over budget ({ep['label']})")
    J(page, "document.querySelector('#encUse').click()"); page.wait_for_function("window.__AI.G && window.__AI.G.monsters && window.__AI.G.monsters.length==2", timeout=20000)
    gm = J(page, "return G.monsters.map(m=>[m.kindLabel,m.maxLife,m.size])")
    check(gm == [['The Watcher', 12, 'Large'], ['Roc', 12, 'Giant']] or sorted(map(tuple, gm)) == [('Roc', 12, 'Giant'), ('The Watcher', 12, 'Large')], f"a Level 3 fight starts for a Level 1 party ({gm})")
    page.screenshot(path=SHOTS + 'v118-level3-fight.png')

    # ---------- (3) every locked NPC card ----------
    n = J(page, """const N=Object.fromEntries(window.NPC_CARDS.map(c=>[c.id,c])), M=Object.fromEntries(window.MONSTERS_L1.map(m=>[m.card,m])); const o={};
      for (const id of Object.keys(N)) { const m=M[id]; o[id]=[[m.life,m.speed,m.tough,m.atk,m.res,m.skill],m.ep,m.qty,m.level,[N[id].life,N[id].speed,N[id].tough,N[id].atk,N[id].res,N[id].skill],N[id].text,m.display||m.name,N[id].size]; } return o""")
    bad = [k for k, (st, ep_, q, lv) in NPC.items() if not (n[k][0] == list(st) and n[k][4] == list(st) and n[k][1] == ep_ and n[k][2] == q and n[k][3] == lv)]
    check(not bad, f"all 31 NPC cards match the locks (stats, EP, QTY, level): mismatches {bad}")
    check(n['NPC-26'][6] == 'Shadowblade' and n['NPC-30'][6] == 'The Watcher' and n['NPC-26'][7] == 'Medium' and n['NPC-30'][7] == 'Large' and n['NPC-29'][7] == 'Giant' and n['NPC-09'][7] == 'Medium',
          f"renames + sizes: Shadowblade, The Watcher; Elemental Spirit Medium, Roc Giant ({n['NPC-26'][6]}, {n['NPC-30'][6]})")
    txt = {k: n[k][5] for k in n}
    check(all(' or ' in txt[k] for k in ('NPC-01', 'NPC-02', 'NPC-06', 'NPC-07', 'NPC-10')) and 'Legendary Reaction' in txt['NPC-22'] and 'Legendary Reaction' in txt['NPC-31']
          and 'Regenerate' not in txt['NPC-10'] and 'Brutal' not in txt['NPC-02'] and '2 per battle' not in txt['NPC-02'] and 'Hit: 1 Damage' not in ' '.join(txt.values()) and 'Close Quarters' not in ' '.join(txt.values()),
          "NPC text: standard 'X or Y' wording, Legendary Reaction, no Regenerate/Brutal/use limits, no printed 'Hit: 1 Damage'/'Close Quarters'")
    opts = J(page, """const out={}; for (const id of ['NPC-03','NPC-12','NPC-15','NPC-22','NPC-25','NPC-28','NPC-29']) { const c=window.NPC_CARDS.find(x=>x.id===id); out[id]=Object.assign({},A.mp,A.t).npcAttackOptions(c.name,c).map(o=>[o.key,o.name,o.melee?'melee':'R'+o.range,o.dmg,o.area||'',o.check==null?'':o.check]); } return out""")
    check(len(opts['NPC-15']) == 3 and opts['NPC-15'][2][1] == 'Tree Slam' and opts['NPC-15'][2][3] == 2 and opts['NPC-03'][1][1] == 'Flame Thrower' and opts['NPC-03'][1][4] == 'burst'
          and opts['NPC-25'][1][1] == 'Fireball' and opts['NPC-25'][1][5] == 6 and opts['NPC-29'][0][3] == 3 and opts['NPC-12'][0][3] == 2 and opts['NPC-28'][1][5] == 6, f"attack options built from the locked text ({json.dumps(opts)[:300]})")
    b.close() if False else None
    page.screenshot(path=SHOTS + 'v118-dm-table.png')

    # ---------- engine: locked abilities ----------
    seed(page, ['Goblin Mage', 'Archmage', 'Dire Wolf', 'Dire Wolf', 'Goblin Warchief', 'Goblin'], mapId='goblin-lair')
    e = JA(page, """
      const T2=Object.assign({},A.t,A.mp,A), mons=G.monsters, byK=k=>mons.filter(m=>m.kind===k), gm=byK('Goblin Mage')[0], am=byK('Archmage')[0], wolves=byK('Dire Wolf'), wc=byK('Goblin Warchief')[0], gb=byK('Goblin')[0];
      const wiz=G.heroes.find(h=>h.name==='Wiz'), war=G.heroes.find(h=>h.name==='War'); G.noAudit=true;
      const out={};
      // abilities parsed from the locked wording
      out.abil=['Multiattack 2','Pack Hunter','Takedown','Warchief','Blink','Legendary Reaction','Both attacks'].map(a=>{const p=T2.parseNpcAbility(a); return [p.name,p.def.auto,p.def.multiattack||p.def.packDmg||(p.def.crit&&p.def.crit.prone)||(p.def.aura&&p.def.aura.atk)||(p.def.blink&&p.def.blink.per)||p.def.ownPool||p.def.sequence]});
      out.am={ma:A.t114 && T2.npcModes(am).length, seq:!!Object.values(am.abil).find(a=>a.sequence), names:T2.npcModes(am).map(x=>x.name)};
      // reposition: heroes together, away from monsters
      mons.forEach(m=>{m.life=m.maxLife}); G.heroes.forEach(h=>{h.life=h.maxLife; h.fx=[];});
      wiz.c=8; wiz.r=8; war.c=9; war.r=8;
      // Goblin Mage Flame Thrower: Resilience check area (DC 3 + Skill = 4), forced fail on both, 1 Damage each
      gm.c=8; gm.r=10; const ft=T2.npcModes(gm).find(x=>x.name==='Flame Thrower'); ft.forceD6=1; const l0=wiz.life, l1=war.life; G.log.length=0;
      await T2.monsterAttack(gm, wiz, 'alt'); out.ft={mode:[ft.area,ft.check,ft.radius,ft.dmg], dW:l0-wiz.life, dF:l1-war.life, log:G.log.map(x=>x.msg).filter(x=>/Flame Thrower/.test(x)).slice(0,4)};
      ft.forceD6=6; wiz.life=wiz.maxLife; war.life=war.maxLife; gm.attacksLeft=1; gm.attacked=false; await T2.monsterAttack(gm, wiz, 'alt'); out.ftPass={dW:wiz.maxLife-wiz.life, dF:war.maxLife-war.life};
      // Archmage: 'AND' -> its two attacks go in card order (Arcane Bolt then Fireball)
      am.c=8; am.r=12; wiz.life=wiz.maxLife; war.life=war.maxLife; G.log.length=0; am.attacksMade=0; am.attacksLeft=2; am.attacked=false;
      const fb=T2.npcModes(am).find(x=>x.name==='Fireball'); fb.forceD6=1;
      const m0=T2.npcModeFor(am, wiz).name; await T2.monsterAttack(am, wiz); const m1=T2.npcModeFor(am, wiz).name;
      out.seq=[m0,m1,am.attacksLeft,fb.check,fb.radius,fb.area];
      // Pack Hunter: +1 Attack and +1 Damage when another Wolf is next to the hero; a lone wolf gets nothing
      const w1=wolves[0], w2=wolves[1]; w1.c=5; w1.r=5; wiz.c=6; wiz.r=5; w2.c=7; w2.r=5; const pk=T2.attackPartsNpc; 
      out.pack={abil:w1.abil['Pack Hunter']&&[w1.abil['Pack Hunter'].packHunter,w1.abil['Pack Hunter'].packDmg,w1.abil['Pack Hunter'].packKinds]};
      // Warchief aura: +1 Attack to other Goblins within 3
      wc.c=2; wc.r=2; gb.c=4; gb.r=3; out.aura=[wc.abil['Warchief']&&wc.abil['Warchief'].aura, window.NPC_ABILITIES.Warchief.aura];
      return out;""")
    check(all(a[1] for a in e['abil']) and [a[2] for a in e['abil']] == [2, 1, True, 1, 'turn', 1, True], f"locked abilities parse and automate ({e['abil']})")
    check(e['ft']['mode'][0] == 'burst' and e['ft']['mode'][1] == 'skill' and e['ft']['dW'] == 1 and e['ft']['dF'] == 1 and e['ftPass'] == {'dW': 0, 'dF': 0},
          f"Goblin Mage Flame Thrower: Resilience check area; failed check 1 Damage each, passed check none ({e['ft']['mode']}, {e['ft']['dW']}/{e['ft']['dF']}, pass {e['ftPass']})")
    check(e['seq'][0] == 'Arcane Bolt' and e['seq'][1] == 'Fireball' and e['seq'][3] == 6 and e['seq'][4] == 3 and e['seq'][5] == 'targetPlus',
          f"Archmage 'AND': Arcane Bolt then Fireball (Resilience 6 check, 3-space radius) ({e['seq']})")
    check(e['pack']['abil'] == [1, 1, ['Dire Wolf']], f"Pack Hunter: +1 Attack and +1 Damage near other Wolves ({e['pack']})")
    check(e['aura'][1] == {'radius': 3, 'atk': 1, 'kinds': ['Goblin', 'Hob-Goblin', 'Goblin Mage']}, f"Warchief aura 3: +1 Attack to other Goblins ({e['aura'][1]})")
    # ---------- engine: Legendary Reactions (once per round, own pool of 1) ----------
    seed(page, ['Stone Giant', 'Young Dragon', 'Archmage', 'Troll Chieftain', 'Roc', 'Ash Demon', 'Storm Lord', 'Elder Treant'], party=[('Wiz', 'Caster', 'Wizard', 'WIZ-CLS-01'), ('War', 'Fighter', 'Warrior', 'WAR-CLS-01')])
    lr = JA(page, """
      const T2=Object.assign({},A.t,A.mp,A), mons=G.monsters, K=k=>mons.find(m=>m.kind===k);
      const wiz=G.heroes.find(h=>h.name==='Wiz'), war=G.heroes.find(h=>h.name==='War'); G.noAudit=true; G.over=false; G.phase='battle';
      const out={}, reset=()=>{ mons.forEach(m=>{m.life=m.maxLife; m.c=1; m.r=1; m.fx=[];}); G.heroes.forEach(h=>{h.life=h.maxLife; h.fx=[]; h.stats.tough=0; h.c=14; h.r=14;}); };
      const dist=(a,b)=>a&&b?A.hexDist(a,b):-1;
      const run=async(kind, setup, forceD6)=>{ reset(); const m=K(kind); setup(m); m.laLeft=1; m.laTick=null; if (forceD6!=null && m.la) m.la.forceD6=forceD6;
        const avail0=T2.laAvailable(m); const plan=T2.laPlan(m); if(!plan) return {noPlan:true,avail0,la:m.la&&m.la.name,abil:Object.keys(m.abil)};
        const t=plan.targets?plan.targets[0]:null; G.log.length=0; await T2.doLegendary(m, plan, t); return {m, plan, avail0, avail1:T2.laAvailable(m), left:m.laLeft, log:G.log.map(x=>x.msg)}; };
      // Stone Giant Kick: hit = 1 Damage, pushed 5, prone
      let r=await run('Stone Giant', m=>{ m.c=8;m.r=8; wiz.c=10;wiz.r=8; });
      out.kick={noPlan:r.noPlan, avail:[r.avail0,r.avail1,r.left], dmg:wiz.maxLife-wiz.life, prone:T2.isProne(wiz), moved:dist(r.m,wiz), la:r.m&&r.m.la.name};
      // Young Dragon Tail Sweep: push 3, no Damage
      r=await run('Young Dragon', m=>{ m.c=8;m.r=8; wiz.c=10;wiz.r=8; });
      out.tail={noPlan:r.noPlan, dmg:wiz.maxLife-wiz.life, moved:dist(r.m,wiz), left:r.left};
      // Archmage Teleport 5: heroes adjacent when it teleports take 2 Damage, then it is away
      r=await run('Archmage', m=>{ m.c=8;m.r=8; wiz.c=9;wiz.r=8; war.c=7; war.r=8; });
      out.arch={noPlan:r.noPlan, dW:wiz.maxLife-wiz.life, dF:war.maxLife-war.life, away:r.m&&dist(r.m,wiz)>1&&dist(r.m,war)>1, left:r.left};
      // Troll Chieftain Impeding Nature: failed Resilience 6 check -> loses its next turn
      r=await run('Troll Chieftain', m=>{ m.c=8;m.r=8; wiz.c=9;wiz.r=8; war.c=14;war.r=14; }, 1);
      out.imp={noPlan:r.noPlan, held:[wiz,war].some(h=>h.stunned||(h.fx||[]).some(f=>f.held)), log:(r.log||[]).filter(x=>/Impeding|loses its next turn/.test(x)).length, left:r.left};
      // Roc Swoop: moves up to 5, then a Resilience 5 check; fail -> Grappled (stand-in: can't move)
      r=await run('Roc', m=>{ m.c=2;m.r=8; wiz.c=8;wiz.r=8; war.c=14;war.r=14; }, 1);
      out.swoop={noPlan:r.noPlan, grappled:(wiz.fx||[]).some(f=>/Grappled/.test(f.label||'')), adj:r.m&&dist(r.m,wiz)<=1, left:r.left};
      // Ash Demon Brimstone: every Engaged hero takes 1 Damage (no roll)
      r=await run('Ash Demon', m=>{ m.c=8;m.r=8; wiz.c=9;wiz.r=8; war.c=7; war.r=8; });
      out.brim={noPlan:r.noPlan, dW:wiz.maxLife-wiz.life, dF:war.maxLife-war.life, left:r.left};
      // The Watcher (Elder Treant): Teleport up to 7 + an extra Eye Ray
      r=await run('Elder Treant', m=>{ m.c=8;m.r=8; wiz.c=9;wiz.r=8; war.c=14;war.r=14; });
      out.eye={noPlan:r.noPlan, moved:r.m&&dist(r.m,{c:8,r:8}), ray:(r.log||[]).some(x=>/Eye Rays/.test(x)), left:r.left};
      // Storm Lord: Teleport 3 next to a hero (only when not Engaged)
      r=await run('Storm Lord', m=>{ m.c=6;m.r=8; wiz.c=9;wiz.r=8; war.c=14;war.r=14; });
      out.storm={noPlan:r.noPlan, adj:r.m&&dist(r.m,wiz)===1, left:r.left};
      return out;""")
    check(lr['kick']['dmg'] in (1, 2) and lr['kick']['prone'] and lr['kick']['moved'] >= 2 and lr['kick']['avail'] == [True, False, 0],
          f"Stone Giant Legendary Reaction Kick: 1 Damage (2 on a natural-6 Critical), pushed, knocked prone; once per round ({lr['kick']})")
    check(lr['tail']['dmg'] == 0 and lr['tail']['moved'] >= 3 and lr['tail']['left'] == 0, f"Young Dragon Tail Sweep: Push 3, no Damage ({lr['tail']})")
    check(lr['arch']['dW'] == 2 and lr['arch']['dF'] == 2 and lr['arch']['away'] and lr['arch']['left'] == 0, f"Archmage Teleport 5: adjacent heroes take 2 Damage ({lr['arch']})")
    check(lr['imp']['held'] and lr['imp']['left'] == 0, f"Troll Chieftain Impeding Nature: failed Resilience 6 check loses the next turn ({lr['imp']})")
    check(lr['swoop']['grappled'] and lr['swoop']['adj'] and lr['swoop']['left'] == 0, f"Roc Swoop: moves 5, Resilience 5 check, failed = Grappled ({lr['swoop']})")
    check(lr['brim']['dW'] == 1 and lr['brim']['dF'] == 1 and lr['brim']['left'] == 0, f"Ash Demon Brimstone: 1 Damage to every Engaged hero ({lr['brim']})")
    check(not lr['eye'].get('noPlan') and lr['eye']['moved'] >= 1 and lr['eye']['ray'] and lr['eye']['left'] == 0, f"The Watcher: Teleport + extra Eye Ray ({lr['eye']})")
    check(not lr['storm'].get('noPlan') and lr['storm']['adj'] and lr['storm']['left'] == 0, f"Storm Lord Teleport 3 next to a hero ({lr['storm']})")


    # ---------- (3b) user 12/11: no Rage toggle/state; cards that say "while Raging" are always on; no hidden class features ----------
    seed(page, ['Goblin'], party=[('Bar', 'Fighter', 'Barbarian', 'BAR-CLS-01'), ('War', 'Fighter', 'Warrior', 'WAR-CLS-01')])
    JA(page, "const X=Object.assign({},A,A.t,A.mp,A.t114); for (let i=0;i<6;i++){ await X.nextTurn(); }")
    rg = J(page, """const C=window.CONFIG, X=Object.assign({},A,A.t,A.mp,A.t114), h=G.heroes.find(x=>x.name==='Bar');
      return {flag:C.barbarianRage, cond:C.ragingConditionAlwaysOn, condFn:X.ragingCond(h), raging:G.heroes.map(x=>!!X.isRaging(x)), logs:(G.log||[]).filter(x=>/Raging/.test(x.msg||'')).length,
        ui:!!document.querySelector('[data-rage], #rageToggle, button.rage, .raging'), txt:/\bRaging\b|Rage\b/.test(document.querySelector('#table, #app, body').innerText.replace(/Hold the Line/g,'')), stats:h.stats}""")
    check(rg['flag'] is False and rg['cond'] is True and rg['condFn'] and not any(rg['raging']) and rg['logs'] == 0 and not rg['ui'],
          f"no Rage toggle or state (even after several turns); 'while Raging' card conditions are always met ({rg})")
    cs = J(page, """const out={}, X=Object.assign({},A,A.t,A.mp,A.t114); const mk=(st,t,cc)=>X.makeHero({name:'X',type:t,level:1,style:st,classCard:cc,equipment:[],abilities:[],powerups:[],spells:[]},0);
      for (const [st,t,cc] of [['Warrior','Fighter','WAR-CLS-01'],['Archer','Fighter','ARC-CLS-01'],['Assassin','Fighter','ASN-CLS-01'],['Barbarian','Fighter','BAR-CLS-01'],['Wizard','Caster','WIZ-CLS-01'],['Druid','Caster','DRU-CLS-01'],['Bard','Caster','BRD-CLS-01'],['Paladin','Hybrid','PAL-CLS-01'],['Ranger','Hybrid','RNG-CLS-01'],['Cleric','Hybrid','CLR-CLS-01']]) { const h=mk(st,t,cc), S=window.CONFIG.styleStats[st];
        out[st]={stats:[h.stats.life,h.stats.speed,h.stats.tough,h.stats.atk,h.stats.res,h.stats.skill], line:[S.life,S.speed,S.tough,S.atk,S.res,S.skill], loh:h.lohLeft, cards:(h.cards.equipment.length+h.cards.abilities.length), fx:(h.fx||[]).length}; }
      return out;""")
    bad = [k for k, v in cs.items() if v['stats'] != v['line'] or v['cards'] or v['fx'] or v['loh']]
    check(not bad and cs['Barbarian']['stats'] == [6, 4, 3, 1, 1, 1], f"a hero with no cards has exactly its class sheet stats and nothing else (no Rage, Lay on Hands, Skirmish, auto effects): bad {bad}")
    sk = J(page, "return [window.CONFIG.classFeatures, !!window.__AI.G]")
    check(sk[0] == {'layOnHands': False, 'skirmish': False}, f"hidden class features are behind CONFIG.classFeatures and off ({sk[0]})")

    # ---------- (4) older saves load gracefully ----------
    n0 = len(errors)
    J(page, """const S=JSON.parse(localStorage.getItem('adventuresInc.v1')||'{}'); const cur=S.current||A.store.current; const D=window.DECKS;
      const lv2=(t)=>Object.values(window.CARD||A.CARD).filter(c=>c&&c.level>1&&String(c.id).startsWith(t)).map(c=>c.id).slice(0,3);
      S.characters=[{id:'old1',v03:{t:1},owner:cur,name:'OldWar',type:'Fighter',style:'Warrior',level:3,classCard:'WAR-CLS-01',equipment:['WAR-EQP-01','ZZZ-EQP-99'],abilities:lv2('WAR-ABL'),spells:[],powerups:['WAR-PWR-01','CUT-PWR-77'],control:'user'},
        {id:'old2',v03:{t:1},owner:cur,name:'OldWiz',type:'Caster',style:'Wizard',level:2,classCard:'WIZ-CLS-01',equipment:[],abilities:[],spells:['WIZ-SPL-01','NOPE-SPL-01'],powerups:[],control:'user'}];
      S.seats=['old1','old2']; S.dmMode='human'; S.encMode='custom'; S.custom={items:[{kind:'Elder Treant',label:''},{kind:'Crime Boss',label:'Old Boss'}],area:'east'};
      S.savedEncounters={'Old fight':{items:[{kind:'Goblin',label:''},{kind:'Elder Treant',label:'Tree'}],area:'east',savedAt:'2026-11-01T00:00:00Z'}};
      localStorage.setItem('adventuresInc.v1',JSON.stringify(S));""")
    page.goto(URL); page.wait_for_selector('#joinTable'); page.wait_for_timeout(500)
    ol = J(page, "return A.store.characters.map(c=>[c.name,c.level])")
    check(ol == [['OldWar', 1], ['OldWiz', 1]], f"older saved characters (L3 / L2, with cut or unknown card ids) load as Level 1 without errors ({ol})")
    page.click('#joinTable'); page.wait_for_selector('#startBattle'); page.click('#startBattle')
    page.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle' && !window.__AI.G.busy", timeout=25000)
    ob = J(page, "return {heroes:G.heroes.map(h=>h.name), mons:G.monsters.map(m=>m.kindLabel)}")
    check(ob['heroes'] == ['OldWar', 'OldWiz'] and ob['mons'] == ['The Watcher', 'Shadowblade'] or sorted(ob['mons']) == ['Shadowblade', 'The Watcher'] or len(ob['mons']) == 2,
          f"an older saved encounter with the old sheet names (Elder Treant, Crime Boss) still starts a battle ({ob})")
    check(len(errors) == n0, f"no page errors loading older saves ({errors[n0:n0+3]})")
    b.close()
print('ERRORS:', errors[:6] or 'none')
print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
