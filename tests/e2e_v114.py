"""v1.14 checks (user, 2026-11-01): stand-alone Fighter + Caster, Level 1 only; per-person narrator on/off.
Runs WITHOUT window.__FULLSCOPE (the shipped scope).   python tests/e2e_v114.py http://127.0.0.1:8772/"""
import sys, os
from playwright.sync_api import sync_playwright
URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8772/'
SH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'screenshots') + '/'
res, errors = [], []
def check(c, m): res.append(('PASS ' if c else 'FAIL ') + m); print(res[-1][:400], flush=True)
def J(p, js): return p.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G;{js}}})()")
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1280, 'height': 800}); page.add_init_script("window.__TEST_PACE='test'")
    page.on('pageerror', lambda e: errors.append(str(e))); page.on('response', lambda r: r.status >= 400 and errors.append(f'HTTP {r.status} {r.url}')); page.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    page.goto(URL); page.evaluate('localStorage.clear()'); page.reload()
    page.fill('#newPlayer', 'Radley'); page.click('#join'); page.wait_for_selector('#create')
    d = J(page, """const C=window.CONFIG, P=window.CREATOR_POOLS, lv=id=>(A.CARD[id]||{}).level||1;
      return {ver:C.version, types:C.playableTypes, styles:C.styles, max:C.maxLevel, hyb:['Paladin','Ranger'].map(s=>A.mp.isPlayable(s)),
        pool:P.cards.filter(c=>c.level>1).length, poolN:P.cards.length, grp:['Fighter','Caster'].map(g=>window.GROUP_POOL(g).filter(id=>lv(id)>1).length),
        grpN:['Fighter','Caster'].map(g=>window.GROUP_POOL(g).length), hgrp:window.GROUP_POOL('Hybrid').length,
        mons:window.MONSTERS_L1.filter(m=>(m.level||1)>1).length, monN:window.MONSTERS_L1.length, pools:Object.keys(C.encounterPools)}""")
    check(d['ver'].startswith('v1.') and d['types'] == ['Fighter', 'Caster', 'Hybrid'] and d['max'] == 1 and d['hyb'] == [True, True]
          and d['pool'] == 0 and d['poolN'] > 0 and d['grp'] == [0, 0] and min(d['grpN']) > 0 and d['hgrp'] == 51,   # v1.19: the Hybrid L1 deck is back (15+10+15+8 cards + 3 class cards)
          
          f"v1.19 scope: Fighter, Caster and (Level 1 only) Hybrid decks; every creator card is Level 1 ({d['styles']}, pools {d['grpN']}, creator cards {d['poolN']})")
    check(d['mons'] > 0 and d['monN'] == 31 and any('Level 2' in k for k in d['pools']) and any('Level 3' in k for k in d['pools']),
          f"v1.18 DM side: ALL 31 NPC/monster cards (some above Level 1) and the Level 2/3 encounter pools are back (heroes stay Level 1) ({d['monN']}, {d['pools']})")
    # the creator: two decks, hero cards, Level 1 only (no level tabs, no Next Level)
    page.click('#create'); page.wait_for_selector('[data-deck]')
    decks = J(page, "return [...document.querySelectorAll('[data-deck]')].map(e=>e.dataset.deck)")
    page.click('[data-deck="Fighter"]'); page.wait_for_selector('[data-hero]')
    heroes = J(page, "return [...document.querySelectorAll('[data-hero] figcaption')].map(e=>e.textContent)")
    page.click('[data-hero]'); page.wait_for_selector('#czSelect'); page.click('#czSelect'); page.wait_for_timeout(300)
    cr = J(page, "return {tabs:document.querySelectorAll('.lvtog [data-lv]').length, next:!!document.querySelector('#crNextLv'), one:!!document.querySelector('.lvone'), save:!!document.querySelector('#crSave')}")
    page.screenshot(path=SH + 'v114-creator-level1.png')
    check(decks == ['Fighter', 'Caster', 'Hybrid'] and len(heroes) >= 1 and cr['tabs'] == 0 and not cr['next'] and cr['one'] and cr['save'],
          f"creator: decks {decks}, hero cards {heroes}; Level 1 only — no level tabs and no 'Next Level' ({cr})")
    page.keyboard.press('Escape'); J(page, "document.querySelectorAll('.modal-back').forEach(m=>m.remove())")
    # encounter budgets at Level 1: 3 EP per hero, filled with Level 1 creatures, never over
    enc = J(page, """const out=[]; for (const n of [1,2,3,4,6]) { A.store.pool='Any creature up to the party level (priced)'; const e=A.mp.buildEncounter?A.mp.buildEncounter(n,1):null; if(!e){out.push(null);continue;}
        out.push([n, e.budget, e.ep, e.list.length, e.list.every(m=>(m.level||1)===1)]); } return out""")
    check(all(x and x[1] == 3 * x[0] and 0 < x[2] <= x[1] and x[4] for x in enc), f"random encounters at Level 1: budget = 3 EP per hero, filled with Level 1 creatures and never over ({enc})")
    # an older Level 3 character drops back to Level 1 and its Level 1 cards
    mg = J(page, """const S=A.store, P=window.CREATOR_POOLS, c3=P.cards.filter(c=>c.cls==='Fighter'); const st=window.CONFIG.styles.Fighter[0];
      const ids=window.DECKS_V03.groups.Fighter.ids; S.characters.push({id:'old3',name:'Oldie',type:'Fighter',style:st,level:3,classCard:(window.DECKS[st].find(c=>c.type==='Class')||{}).id,
        equipment:['WAR-EQP-04','WAR-EQP-08'],abilities:[],spells:[],powerups:[],control:'user'}); A.mp.save(); return 1""")
    page.reload(); page.wait_for_selector('#create')
    old = J(page, "const c=A.store.characters.find(x=>x.id==='old3'); return [c.level, c.equipment.length]")
    check(old[0] == 1 and old[1] <= 2, f"a saved Level 3 character loads as Level 1 with at most the Level 1 picks ({old})")
    # narrator: a clear on/off button in the lobby and at the table, saved in this browser
    n0 = J(page, "const b=document.querySelector('#narrToggle'); return [!!b && getComputedStyle(b).display!=='none' && b.getBoundingClientRect().width>0, b&&b.textContent]")
    page.click('#narrToggle')
    n1 = J(page, "return [document.querySelector('#narrToggle').textContent, A.store.settings.narrator, window.NARR?NARR.cfg.on:null]")
    page.reload(); page.wait_for_selector('#create')
    n2 = J(page, "return [document.querySelector('#narrToggle').textContent, A.store.settings.narrator]")
    check(n0[0] and 'On' in n0[1] and 'Off' in n1[0] and n1[1] is False and n1[2] is False and 'Off' in n2[0] and n2[1] is False,
          f"narrator toggle in the lobby: On -> Off (voice off), still Off after a reload ({n0[1]} -> {n1[0]} -> {n2[0]})")
    J(page, """const S=A.store; const st=window.CONFIG.styles.Fighter[0]; S.seats=['old3']; S.encMode='random'; A.mp.save(); A.mp.showLobby();""")
    page.click('#joinTable'); page.wait_for_selector('#startBattle')
    t = J(page, "const b=document.querySelector('#narrToggle'); return [!!b && getComputedStyle(b).display!=='none' && b.getBoundingClientRect().width>0, b.textContent, G.heroes[0].level]")
    page.click('#narrToggle'); t2 = J(page, "return [document.querySelector('#narrToggle').textContent, A.store.settings.narrator]")
    page.screenshot(path=SH + 'v114-table-narrator.png')
    check(t[0] and 'Off' in t[1] and 'On' in t2[0] and t2[1] is True and t[2] == 1, f"narrator toggle at the table too (Off -> On); the hero plays at Level 1 ({t}, {t2})")
    # ---- §19 rulings (engine level) ----
    page.click('#startBattle'); page.wait_for_function("window.__AI.G && window.__AI.G.monsters && window.__AI.G.monsters.length>0", timeout=20000)
    r = J(page, """const T=A.t114,C=window.CONFIG,CARD=window.CARD_BY_ID||{},FX=window.CARD_FX;
      const fg=window.DECKS_V03.groups.Fighter.ids;
      const pool=window.CREATOR_POOLS.cards.map(c=>c.id||c);
      const h=G.heroes[0], m=G.monsters[0]; G.monsters.slice(1).forEach(x=>x.life=0); G.heroes.slice(1).forEach(x=>x.life=0);
      h.c=5;h.r=5; m.c=6;m.r=5; m.size='Medium'; m.fx=[];
      const opp=T.oppositeHex(h,m), grab=T.grabbable(h).length;
      m.fx.push({grabbedBy:h.id,speedZero:true}); h.c=8;h.r=8; T.releaseGrabs(); const released=!m.fx.some(f=>f.grabbedBy);
      m.size='Giant'; h.c=5;h.r=5; const giant=T.grabbable(h).length; m.size='Medium';
      const hands=Object.values(FX).filter(f=>f&&f.weapon&&(f.weapon.hands||f.weapon.paired)).length;
      const ch={name:'T',type:'Fighter',level:1,style:C.styles.Fighter[0].id||C.styles.Fighter[0],equipment:Object.keys(FX).filter(id=>/^(WAR|BAR|ASN|ARC)-EQP/.test(id)&&FX[id].stats&&FX[id].stats.tough>0&&!FX[id].stats.speed).slice(0,3),abilities:[],powerups:[],spells:[]};
      let tc=null; try{ const hh=T.makeHero(ch,0); tc=[hh.stats.tough,ch.equipment.length]; }catch(e){tc=String(e)}
      return {opp:!!opp,grab,released,giant,hands,crit:C.combat.critBonusDamage,cap:C.statCap[1],jav:fg.includes('WAR-EQP-11')&&!fg.includes('ASN-EQP-07'),
        javPool:pool.includes('WAR-EQP-11')&&!pool.includes('ASN-EQP-07'),td:FX['ASN-EQP-01'].weapon,jv:FX['WAR-EQP-11'].weapon,v:!!C.v114,tc}""")
    check(r['v'] and r['crit'] == 1 and r['cap'] == 2 and r['hands'] == 0 and r['tc'] == [6, 3], f"§19: crit +1, L1 cap +2, no hand rules ({r})")
    check(r['opp'] and r['grab'] == 1 and r['released'] and r['giant'] == 0, "§19: Backstab opposite hex found; Grab targets adjacent non-Giants and ends when not adjacent")
    check(r['jav'] and r['javPool'] and r['jv'].get('impose') and r['jv'].get('noPickup') and r['td'].get('twice') and r['td'].get('throwRange') == 4,
          f"§20/Q95: Javelin (unlimited, Impose 4-6) in the L1 slot; Twin Daggers Range 4 + 2nd attack ({r['td']}, {r['jv']})")
    r2 = page.evaluate("""async()=>{const A=window.__AI,G=A.G,T=A.t114,C=window.CONFIG; const out={};
      const h=G.heroes[0], m=G.monsters[0]; m.life=Math.max(m.life,5); m.size='Medium'; m.fx=[]; h.fx=[]; h.attacks=[];
      const ch={name:'Kit',type:'Fighter',level:1,classCard:'WAR-CLS-01',style:C.styles.Fighter[0].id||C.styles.Fighter[0],equipment:['WAR-EQP-05'],abilities:[],powerups:[],spells:[]};
      const h2=T.makeHero(ch,1); h2.c=7; h2.r=5; h2.life=h2.maxLife||5; G.heroes.push(h2);
      const lg=()=>G.log.map(x=>x.msg).join('\\n');
      // flanking: h and h2 both touch m and are exactly 2 apart
      h.c=5;h.r=5; m.c=6;m.r=5; out.flank=T.flankDmg(h,m); h2.c=9;h2.r=9; out.noflank=T.flankDmg(h,m);
      // Charge: start 4 spaces away, end adjacent
      h.c=2;h.r=5; window.CARD_FX['WAR-PWR-16']; h.fx.push({charge114:{c:2,r:5},speed:2,until:'endTurn'}); h.c=5;h.r=5; T.afterMove(h);
      out.charge=h.attacks.map(a=>[a.kind,a.fixed===m.id,a.mode&&a.mode.atk]);
      // Loose It (AI says yes with an enemy near)
      h.attacks=[]; const ctl=h.control; h.control='npc'; await T.looseIt(h); h.control=ctl; out.loose=h.fx.filter(f=>f.meleeAtkBonus||f.looseVsMe).map(f=>[f.meleeAtkBonus||0,f.looseVsMe||0,f.until]);
      // Impose: force d6=6 and AI picks Prone
      const R=Math.random; Math.random=()=>0.99; const c0=h.control; h.control='npc';
      await T.afterAttack114(h,{tok:{kind:'normal'},kind:'ranged',hit:true},m,'WAR-EQP-11'); out.prone=m.fx.some(f=>f.prone&&!f.speedZero); out.spd=T.effSpeed(m); out.flat=T.flatSpeed(m);
      m.fx=[]; m.size='Giant'; await T.afterAttack114(h,{tok:{kind:'extra'},kind:'ranged',hit:true},m,'WAR-EQP-11'); out.giantImmune=!m.fx.some(f=>f.prone); m.size='Medium';
      h.control=c0; Math.random=R;
      // v1.16 Kite Shield: always-on +1 Toughness to an adjacent hero (a hero with room under the L1 cap); no once-per-round Block
      const ally=T.makeHero({name:'Ally',type:'Fighter',level:1,classCard:'WAR-CLS-01',style:C.styles.Fighter[0].id||C.styles.Fighter[0],equipment:[],abilities:[],powerups:[],spells:[]},8);
      ally.c=5; ally.r=5; ally.life=ally.maxLife||5; G.heroes.push(ally);
      h2.c=4; h2.r=5; h2.blockUsed=false; m.c=6; m.r=5;
      G.heroes.forEach(x=>{ if(x!==ally && x!==h2){ x.c=1; x.r=1; }});
      const t0=T.effTough(ally), tSelf=T.effTough(h2);
      const log0=lg();
      out.kite=t0===ally.stats.tough+1 && tSelf===h2.stats.tough && !/Blocks with the Kite Shield/.test(log0);
      out.kiteAura=t0; out.kiteSelf=tSelf; out.kiteStats=[ally.stats.tough,h2.stats.tough];
      G.heroes=G.heroes.filter(x=>x!==ally);
      G.heroes.pop(); return out;}""")
    check(r2['flank'] and not r2['noflank'], f"§19 Flanking: +1 Damage only when an ally touches the enemy exactly 2 spaces from you ({r2})")
    check(['extra', True, 1] in r2['charge'], f"§19 Charge: moving 2+ spaces toward an enemy gives an extra melee attack at +1 Attack ({r2['charge']})")
    check(sorted(r2['loose']) == [[0, 1, 'ownerNextTurn'], [1, 0, 'endTurn']], f"§19 Loose It: +1 melee Attack this turn, enemies +1 vs you until your next turn ({r2['loose']})")
    check(r2['prone'] and r2['giantImmune'] and r2.get('flat') is not None and r2.get('spd') == (r2['flat'] // 2), f"§20 Javelin Impose on 4-6: Prone (half Speed, not Speed 0); Giants immune ({r2})")
    check(r2['kite'], f"§20 Kite Shield: always-on +1 Toughness to an adjacent hero, no Block ({r2.get('kite')}, aura {r2.get('kiteAura')}, self {r2.get('kiteSelf')}, {r2.get('err')})")
    # ---- v1.15 Round 16 faces: a Fighter hand and a Caster hand ----
    def hand(ty, eq, ab, pu, sp, shot):
        J(page, f"""const h=G.heroes[0]; h.type='{ty}'; h.classCard='{ty}'==='Caster'?'WIZ-CLS-01':'WAR-CLS-01'; h.cards.equipment={eq}; h.cards.abilities={ab}; h.hand={pu}; h.spells={sp}; h.thrown={{}};
          G.turn=G.order?G.order.indexOf(h):G.turn; A.mp.renderTable();""")
        page.wait_for_timeout(1200)
        imgs = J(page, "return [...document.querySelectorAll('img.cardimg')].filter(i=>i.complete&&i.naturalWidth>0).map(i=>i.getAttribute('src'))")
        page.screenshot(path=SH + shot, full_page=True); return imgs
    fi = hand('Fighter', "['WAR-EQP-01','WAR-EQP-05','WAR-EQP-11']", "['WAR-ABL-04']", "['WAR-PWR-16','WAR-PWR-11','WAR-PWR-15']", "[]", 'v115-fighter-hand.png')
    ci = hand('Caster', "['WIZ-EQP-01','WIZ-EQP-06']", "['WIZ-ABL-01']", "['WIZ-PWR-04','WAR-PWR-11','WIZ-PWR-01']", "['WIZ-SPL-01','WIZ-SPL-02']", 'v115-caster-hand.png')
    check(any('r16/fighter/WAR-PWR-16' in x for x in fi) and any('r16/fighter/WAR-PWR-11' in x for x in fi) and not any('r16/caster' in x for x in fi),
          f"v1.15: Fighter hand shows the Round 16 red faces ({len(fi)} imgs)")
    check(any('r16/caster/WAR-PWR-11' in x for x in ci) and any('r16/caster/WIZ-SPL-01' in x for x in ci), f"v1.15: Caster hand shows the blue faces, incl. the Caster copy of Second Wind ({len(ci)} imgs)")
    bk = J(page, "return [window.CONFIG.deckBacks.Fighter, window.CONFIG.deckBacks.Caster, A.mp.MP ? 1 : 0]")
    check('r16/back_fighter' in bk[0] and 'r16/back_caster' in bk[1], f"v1.15: Broheem's red/blue deck backs ({bk})")
    b.close()
print('ERRORS:', errors[:6] or 'none')
print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
