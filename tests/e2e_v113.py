"""v1.13.0 checks (the user's 11 notes, 2026-10-29). Called from tests/e2e.py after the v1.12 section, or standalone:
   python tests/e2e_v113.py http://127.0.0.1:8767/ [shots-dir]
Note 8: cantrips removed completely (user decision 2026-10-29: no replacement basic attack; Casters use their spells)."""
import json, os, re, sys
from e2e_v111 import J

MK13 = r"""const C=window.CONFIG;const T=s=>Object.keys(C.styles).find(t=>C.styles[t].includes(s));
  function mk(name,style,level,ctl,ov){const type=T(style),p=C.picks[type][level],pool=window.GROUP_POOL(type).map(id=>A.CARD[id]).filter(Boolean);
    const pick=(t,n)=>pool.filter(c=>c.type===t&&c.level<=level&&!c.textOnly).slice(0,n).map(c=>c.id);
    return Object.assign({id:'t113'+name,v03:{t:1},owner:A.store.current,name,type,style,level,classCard:(window.DECKS[style].find(c=>c.type==='Class')||{}).id,
      equipment:pick('Equipment',p.equipment),abilities:pick('Ability',p.abilities),spells:pick('Spell',p.spells),powerups:pick('Power-up',p.deck),control:ctl},ov||{});}
  const S=A.store; S.characters=S.characters.filter(c=>!String(c.id).startsWith('t113'));
  const L=%d, list=%s; list.forEach(([n,st,ctl,ov])=>S.characters.push(mk(n,st,L,ctl,ov))); S.seats=list.map(x=>'t113'+x[0]);
  S.dmMode='human'; S.encMode='custom'; S.custom={items:%s,area:'east'}; S.mapId='goblin-lair'; localStorage.setItem('adventuresInc.v1',JSON.stringify(S));"""
MT13 = """const h=G.heroes.find(x=>x.name==='%s'); G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false; G.aiTurn=null; h.control='user'; h.moveLeft=A.t.effSpeed(h);
  h.attacks=[{uid:'t'+Math.random(),kind:'normal',label:'Normal attack'}]; h.acts=[]; A.t.syncNormals&&A.t.syncNormals(h); h.castThisTurn=false; h.dashed=false; h.playsUsed=0;
  A.UI.sel={}; A.UI.armed={}; A.renderTable(); return h.id;"""
STYLE_TAG = r'\((?:Fighter|Caster|Hybrid)(?:[- ]shared)?(?:\s*\+\s*(?:Fighter|Caster|Hybrid))*\.?\)|Fighter-shared|Caster-shared|Hybrid-shared|,\s*Hybrid\)'


def run_v113(page, check, SHOTS, URL, answer_modals=None):
    def clean(): J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.mouse.move(2, 2)
    def answer():
        if answer_modals: return answer_modals(page)
        b = page.query_selector('.modal-back button')
        if b: b.click(); return True
        return False
    def table(level, heroes, items=('Goblin',)):
        J(page, MK13 % (level, json.dumps(heroes), json.dumps([{'kind': k, 'label': ''} for k in items])))
        page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.wait_for_selector('#startBattle')
        page.click('#startBattle')
        for _ in range(150):
            page.wait_for_timeout(80)
            if answer(): continue
            if J(page, "return G.phase==='battle'&&!G.busy&&!G.aiTurn"): break
    def turn(n): r = J(page, MT13 % n); page.wait_for_timeout(60); return r
    def sel(hid, kind, cid):   # click the card in the tray (cards overlap: click near the top-left corner)
        page.wait_for_selector(f'.tray [data-sel="{kind}|{cid}"]', state='attached')   # tray cards overlap, so click it directly
        page.eval_on_selector(f'.tray [data-sel="{kind}|{cid}"]', 'e => e.click()'); page.wait_for_timeout(60)
        return J(page, "return [A.G.hlRange, document.querySelectorAll('#map .overlay .rg').length, document.querySelector('#attackBtn')?.textContent||'', A.G.atk?A.G.atk.weapon:null]")
    J(page, "localStorage.setItem('adventuresInc.legacyPool','0')")

    # ================= note 1: hero cards in one row, no scrolling, larger zoom =================
    page.goto(URL); page.wait_for_selector('#create')
    rows = {}
    for deck in ('Fighter', 'Caster', 'Hybrid'):
        page.click('#create'); page.wait_for_selector('.deckback'); page.click(f'[data-deck="{deck}"]'); page.wait_for_selector('.herofig')
        page.wait_for_function("[...document.querySelectorAll('.herofig img')].every(i=>i.complete)", timeout=5000)
        rows[deck] = J(page, r"""const f=[...document.querySelectorAll('.herofig')].map(x=>{const r=x.querySelector('img').getBoundingClientRect();return {n:x.querySelector('figcaption').textContent,t:Math.round(r.top),l:r.left,r:r.right,h:r.height,b:r.bottom}});
          const sc=[document.querySelector('.modal.creator2'),document.querySelector('.cr2 .heroes')].map(e=>e.scrollHeight-e.clientHeight);return {f,sc,vw:innerWidth,vh:innerHeight}""")
        if deck == 'Fighter':
            clean(); page.screenshot(path=SHOTS + 'v113-creator-heroes-row.png')
            page.click('[data-hero="WAR-CLS-01"]'); page.wait_for_selector('.cz img'); page.wait_for_timeout(150)
            zh = J(page, "const i=document.querySelector('.cz img').getBoundingClientRect();return [i.height,i.width]")
            clean(); page.screenshot(path=SHOTS + 'v113-creator-hero-zoom.png'); page.click('#czClose')
        page.click('#crCancel2')
    fr = rows['Fighter']
    check([x['n'] for x in fr['f']] == ['Warrior', 'Barbarian', 'Archer', 'Assassin'] and len({x['t'] for x in fr['f']}) == 1 and all(x['l'] >= 0 and x['r'] <= fr['vw'] and x['b'] <= fr['vh'] for x in fr['f']) and max(fr['sc']) <= 1,
          f"note 1: all four Fighter hero cards (Warrior first) sit side by side in one row, fully on screen, no scrolling ({[(x['n'], x['t'], round(x['l'])) for x in fr['f']]}, scroll {fr['sc']})")
    check(all(len({x['t'] for x in rows[k]['f']}) == 1 and max(rows[k]['sc']) <= 1 and len(rows[k]['f']) == 3 for k in ('Caster', 'Hybrid')) and min(x['h'] for x in fr['f']) >= 300,
          f"note 1: Caster and Hybrid heroes in one row too; hero cards are large ({round(min(x['h'] for x in fr['f']))}px tall; {[(k, [x['n'] for x in rows[k]['f']], sorted({x['t'] for x in rows[k]['f']}), rows[k]['sc']) for k in ('Caster', 'Hybrid')]})")
    check(zh[0] >= 0.85 * 800 and zh[0] <= 0.9 * 800 + 1, f"note 1: the selected hero card zooms to about 90% of the screen height ({round(zh[0])}px of 800)")

    # ================= note 3: every hero of a Class picks from the WHOLE Class deck =================
    pools = {}
    heroes = {'Fighter': ['Warrior', 'Barbarian', 'Archer', 'Assassin'], 'Caster': ['Wizard', 'Druid', 'Bard'], 'Hybrid': ['Paladin', 'Cleric', 'Ranger']}
    for deck, names in heroes.items():
        for nm in names:
            page.click('#create'); page.wait_for_selector('.deckback'); page.click(f'[data-deck="{deck}"]'); page.wait_for_selector('.herofig')
            cid = J(page, "return [...document.querySelectorAll('.herofig')].find(f=>f.querySelector('figcaption').textContent===%s).dataset.hero" % json.dumps(nm))
            page.click(f'[data-hero="{cid}"]'); page.wait_for_selector('#czSelect'); page.click('#czSelect'); page.wait_for_selector('[data-pg]')
            p = J(page, "return Object.fromEntries([...document.querySelectorAll('[data-pg]')].map(g=>[g.dataset.pg,[...g.querySelectorAll('[data-pz]')].map(i=>i.dataset.pz.split('|')[1]).sort()]))")
            if J(page, "return !!document.querySelector('#crSpells')"):
                page.click('#crSpells'); page.wait_for_selector('[data-pg="spells"]')
                p['spells'] = J(page, "return [...document.querySelectorAll('[data-pg=\"spells\"] [data-pz]')].map(i=>i.dataset.pz.split('|')[1]).sort()")
            if deck == 'Fighter' and nm == 'Warrior':
                clean(); page.screenshot(path=SHOTS + 'v113-creator-screen3.png')
                sz = J(page, r"""const m=document.querySelector('.modal.creator2').getBoundingClientRect(), pool=document.querySelector('.cr2-pool').getBoundingClientRect();
                  const pc=[...document.querySelectorAll('.cr2 .pc img')].map(i=>i.getBoundingClientRect().height);
                  const fill=[...document.querySelectorAll('.cr2 .pfan')].map(b=>{const r=b.getBoundingClientRect();const cs=[...b.querySelectorAll('.pc')].map(x=>x.getBoundingClientRect());
                    const area=cs.reduce((s,c)=>s+c.width*c.height,0);return area/(r.width*r.height)});
                  return {poolFrac:pool.height/m.height, minH:Math.min(...pc), fill}""")
            pools[nm] = p; page.click('#crCancel2')
    exp = J(page, r"""const P=CREATOR_POOLS,o={};for(const k of ['Fighter','Caster','Hybrid']){o[k]={};for(const g of ['equipment','abilities','powerups','spells']){
      const ids=[...new Set(P.cards.filter(c=>c.cls===k&&c.type===g&&c.level===1).map(c=>c.id))].filter(id=>A.CARD[id]).sort(); if(ids.length||g!=='spells') o[k][g]=ids;}}
      return o""")
    for deck, names in heroes.items():
        same = all(pools[n] == pools[names[0]] for n in names)
        whole = all(pools[names[0]].get(g) == exp[deck][g] for g in exp[deck])
        check(same and whole, f"note 3: {', '.join(names)} all pick from the SAME whole {deck} deck at Level 1 ({ {g: len(v) for g, v in pools[names[0]].items()} })")
    sp_mix = {re.sub(r'-.*', '', x) for x in pools['Bard'].get('spells', [])}
    check(len(sp_mix) >= 2, f"note 3: a Bard sees every Caster spell, not only Bard spells ({sorted(sp_mix)})")
    check(sz['poolFrac'] >= 0.4 and sz['minH'] >= 110 and min(sz['fill']) >= 0.3, f"note 11: the pool takes {round(sz['poolFrac'] * 100)}% of the creator height and its cards are scaled up ({round(sz['minH'])}px tall; cards cover {[round(f, 2) for f in sz['fill']]} of each group)")

    # ================= note 11: built-hand cards larger; note 4: no style designations =================
    page.click('#create'); page.wait_for_selector('.deckback'); page.click('[data-deck="Fighter"]'); page.wait_for_selector('.herofig')
    page.click('[data-hero="BAR-CLS-01"]'); page.wait_for_selector('#czSelect'); page.click('#czSelect'); page.wait_for_selector('[data-pg]')
    for g, n in (('equipment', 2), ('abilities', 2)):
        page.locator(f'[data-pg="{g}"] [data-pz]').first.click(position={'x': 8, 'y': 20}); page.wait_for_selector('.cz')
        for i in range(n):
            page.click('#czPick')
            if i < n - 1: page.click('#czNext')
        page.click('#czClose')
    ch = J(page, r"""const c=[...document.querySelectorAll('.cr2 .cslot img')].map(i=>i.getBoundingClientRect().height);
      const ttl=[...document.querySelectorAll('.cr2 [data-pz], .cr2 [data-chz]')].map(i=>i.title).join(' || ');
      return {minH:Math.min(...c), n:c.length, ttl, badge:document.querySelectorAll('.cr2 .stylebadge, .cr2 [data-style]').length}""")
    clean(); page.screenshot(path=SHOTS + 'v113-creator-built-hand.png')
    page.click('#crCancel2')
    check(ch['n'] == 4 and ch['minH'] >= 130, f"note 11: chosen cards in the built hand are scaled up ({round(ch['minH'])}px tall)")
    tags = J(page, r"""const re=new RegExp(%s);const bad=[];for(const k of ['Fighter','Caster','Hybrid'])for(const id of new Set(CREATOR_POOLS.cards.filter(c=>c.cls===k).map(c=>c.id))){const c=A.CARD[id];if(c&&c.type!=='Class'&&re.test((c.text||'')+' '+(c.stats||'')))bad.push(id)}return bad""" % json.dumps(STYLE_TAG))
    check(not tags and not re.search(STYLE_TAG, ch['ttl']) and ch['badge'] == 0, f"note 4: no style designation on any non-hero card text or in the creator (cards with tags: {tags})")
    faces = J(page, "return Promise.all(['SHF-EQP-01','BAR-PWR-02','SCH-PWR-01'].map(id=>fetch(A.CARD[id].img).then(r=>r.status)))") if False else page.evaluate("Promise.all(['SHF-EQP-01','BAR-PWR-02','SCH-PWR-01'].map(id=>fetch(window.__AI.CARD[id].img).then(r=>r.status)))")
    check(faces == [200, 200, 200], f"note 4: text-only faces re-rendered without a style line still load ({faces})")

    # ================= note 5: Hand Axe is a ranged weapon (Range 5, never picked up) =================
    ax = J(page, "const c=A.CARD['RNG-EQP-03'],w=CARD_FX['RNG-EQP-03'].weapon;return [c.text,c.stats,w.kind,w.range,!!w.noPickup]")
    check(ax == ['Weapon, Range 5. +1 Damage. You carry a bundle: thrown axes never need to be picked up.', 'Range 5; +1 Damage; no pickup', 'ranged', 5, True], f"note 5: Hand Axe data and text: ranged, Range 5, +1 Damage, a bundle (Q95, no pickup) ({ax})")
    table(1, [['Axe', 'Warrior', 'user', {'equipment': ['RNG-EQP-03', 'WAR-EQP-01']}], ['Bard', 'Bard', 'user', {'spells': ['BRD-SPL-01', 'BRD-SPL-04', 'BRD-SPL-03']}],
              ['Pal', 'Paladin', 'user', {'equipment': ['PAL-EQP-11', 'PAL-EQP-02'], 'spells': ['RNG-SPL-06', 'PAL-SPL-03']}]], ['Goblin', 'Goblin'])
    axe = turn('Axe'); gob = J(page, "return G.monsters.map(m=>m.id)")
    J(page, f"const h=A.byId('{axe}'),m=A.byId('{gob[0]}'),m2=A.byId('{gob[1]}');h.c=6;h.r=8;m.c=10;m.r=8;m2.c=20;m2.r=14;A.renderTable();")
    s_axe = sel(axe, 'weapon', 'RNG-EQP-03')
    check(s_axe[0] and s_axe[0]['n'] == 5 and not s_axe[0]['spell'] and 'Hand Axe' in s_axe[2] and s_axe[3] == 'RNG-EQP-03', f"note 5 + 2: selecting the Hand Axe makes it the attack's weapon and highlights Range 5 ({s_axe[0]}, button '{s_axe[2].strip()}')")
    page.click('#attackBtn'); page.wait_for_timeout(80); J(page, f"A.G.atk.target='{gob[0]}'; A.renderTable();")
    J(page, "Math.__r=Math.random; Math.random=()=>0.99"); page.click('#rollAtk'); page.wait_for_timeout(150); J(page, "Math.random=Math.__r")
    th = J(page, f"const h=A.byId('{axe}');return [JSON.stringify(h.thrown||{{}}), G.log.slice(0,10).map(l=>l.msg).filter(m=>/Hand Axe/.test(m)).join(' | '), G.log.slice(0,10).map(l=>l.msg).filter(m=>/lands in|pick it up/.test(m)).length]")
    check(th[0] == '{}' and 'attacks Goblin' in th[1] and 'ranged' in th[1].lower() and th[2] == 0, f"note 5: a Hand Axe attack 4 hexes away is a ranged attack and nothing lands for pick-up ({th[1][:140]}; thrown {th[0]})")
    # ================= note 2: toggling weapons updates the highlight =================
    turn('Axe'); J(page, f"const h=A.byId('{axe}'),m=A.byId('{gob[0]}');h.c=6;h.r=8;m.c=10;m.r=8;A.renderTable();")
    a1 = sel(axe, 'weapon', 'RNG-EQP-03'); a2 = sel(axe, 'weapon', 'WAR-EQP-01'); clean(); page.screenshot(path=SHOTS + 'v113-weapon-toggle-melee.png')
    a3 = sel(axe, 'weapon', 'RNG-EQP-03'); clean(); page.screenshot(path=SHOTS + 'v113-weapon-toggle-ranged.png')
    page.select_option('#atkWeapon', 'WAR-EQP-01') if J(page, "return !!document.querySelector('#atkWeapon')") else None
    a4 = J(page, "return [A.G.hlRange, document.querySelectorAll('#map .overlay .rg').length]")
    check(a1[0]['n'] == 5 and a2[0]['n'] == 1 and a3[0]['n'] == 5 and a2[1] < a1[1] and a2[3] == 'WAR-EQP-01', f"note 2: toggling Hand Axe -> Longsword -> Hand Axe changes the highlight 5 -> 1 -> 5 ({a1[1]} / {a2[1]} / {a3[1]} hexes) and the attack's weapon")
    # ================= notes 6 + 7: Caster (Bard) and Hybrid (Paladin) spell / weapon highlights =================
    bard = turn('Bard'); J(page, f"const h=A.byId('{bard}');h.c=6;h.r=8;A.renderTable();")
    b0 = J(page, "return [A.G.hlRange, document.querySelectorAll('#map .overlay .rg').length]")
    b1 = sel(bard, 'spell', 'BRD-SPL-01'); clean(); page.screenshot(path=SHOTS + 'v113-bard-spell-range.png')
    b2 = sel(bard, 'spell', 'BRD-SPL-04'); b3 = sel(bard, 'spell', 'BRD-SPL-03')
    b4 = sel(bard, 'spell', 'BRD-SPL-01')   # back to the first spell (note 8: a Caster has no weapon / basic attack to switch to)
    check(b1[0]['n'] == 5 and b1[0]['spell'] and 'Vicious Mockery' in b1[2] and b2[0]['n'] == 5 and b3[0]['n'] == 5 and b4[0]['n'] == 5 and 'Cast' in b2[2] and 'Shatter' in b2[2],
          f"notes 6 + 7 (Caster): the Bard's highlight and Cast button follow the selected spell (Vicious Mockery 5, Shatter 5, Hypnotic Pattern 5 from its card, back to 5) ({[x[0] for x in (b1, b2, b3, b4)]}, '{b2[2].strip()}')")
    pal = turn('Pal'); J(page, f"const h=A.byId('{pal}');h.c=6;h.r=8;A.renderTable();")
    p1 = sel(pal, 'weapon', 'PAL-EQP-11'); p2 = sel(pal, 'spell', 'RNG-SPL-06'); clean(); page.screenshot(path=SHOTS + 'v113-paladin-spell-range.png')
    p3 = sel(pal, 'weapon', 'PAL-EQP-02'); p4 = sel(pal, 'spell', 'PAL-SPL-03')
    check(p1[0]['n'] == 5 and not p1[0]['spell'] and p2[0]['n'] == 3 and p2[0]['spell'] and p3[0]['n'] == 1 and p4[0]['n'] == 2 and 'Cast' in p2[2] and 'Attack' in p3[2],
          f"note 7 (Hybrid): the Paladin's highlight and Attack/Cast button follow the chosen weapon or spell (javelin 5, Snare 3, melee 1, aura 2) ({[x[0] for x in (p1, p2, p3, p4)]})")

    # ================= note 12: selecting a weapon never deactivates the other Equipment =================
    table(1, [['Kni', 'Warrior', 'user', {'equipment': ['ASN-EQP-03', 'WAR-EQP-04', 'WAR-EQP-08', 'WAR-EQP-05']}]], ['Goblin'])
    kni = turn('Kni')
    EQJS = "const h=A.byId('%s');const c=[...document.querySelectorAll('.tray .pgroup[data-tcat=\"equip\"]:not(.charcard) .fcard')];" \
           "return {off:c.filter(e=>e.classList.contains('off')||(getComputedStyle(e).filter!=='none'&&!e.classList.contains('raised'))).map(e=>e.dataset.tcard)," \
           "dim:document.querySelector('.tray .pgroup[data-tcat=\"equip\"]:not(.charcard)').classList.contains('dim'),raised:c.filter(e=>e.classList.contains('raised')).map(e=>e.dataset.tcard)," \
           "tough:A.t.effTough(h),speed:A.t.effSpeed(h),n:c.length}" % kni
    st_eq = lambda: J(page, EQJS)
    e0 = st_eq(); sel(kni, 'weapon', 'ASN-EQP-03'); e1 = st_eq()
    page.click('#attackBtn'); page.wait_for_timeout(80); e2 = st_eq()
    clean(); page.screenshot(path=SHOTS + 'v113-weapon-selected-equipment-active.png')
    J(page, "A.openHeroCategory('%s','equip')" % kni); page.wait_for_selector('.modal.gallery')
    gd = J(page, "return [...document.querySelectorAll('.gal-th')].map(t=>[t.title||t.textContent.trim().slice(0,20), t.classList.contains('dim')||t.classList.contains('off')])")
    page.keyboard.press('Escape')
    check(e0['n'] == 4 and e1['raised'] == ['ASN-EQP-03'] and not e1['off'] and not e2['off'] and not e1['dim'] and not e2['dim'] and e1['tough'] == e0['tough'] == e2['tough'] and e1['speed'] == e0['speed'] == e2['speed'] and gd and not any(x[1] for x in gd),
          f"note 12: selecting Throwing Knives (and pressing Attack) leaves Chainmail, Boots and Kite Shield active: none greyed, Toughness {e0['tough']}->{e2['tough']}, Speed {e0['speed']}->{e2['speed']} unchanged, gallery not greyed ({e1['raised']}, off {e1['off']}/{e2['off']}, gallery {gd})")
    # ================= note 8: cantrips removed completely (user 2026-10-29: no replacement; Casters use their spells) =================
    c8 = J(page, r"""const A=window.__AI, ids=Object.keys(A.CARD), bad=ids.filter(i=>/cantrip/i.test((A.CARD[i].text||'')+' '+(A.CARD[i].stats||'')+' '+(A.CARD[i].name||'')));
      const gone=['DRU-PWR-03','WIZ-PWR-03','DRU-SPL-14']; bad.splice(0, bad.length, ...bad.filter(i=>!gone.includes(i)));
      return {bad, vcards:!!(A.CARD['cantrip:ranged']||A.CARD['cantrip:touch']), pool:CREATOR_POOLS.cards.filter(c=>gone.includes(c.id)).map(c=>c.id), fx:gone.slice(0,2).filter(i=>A.FX[i]),
        cfg:['cantripRange','touchAtk','touchDmg','hybridCantrips','cantripCloseQuarters'].filter(k=>k in CONFIG.spells), gl:Object.entries(window.KEYWORDS||{}).filter(([k,v])=>/cantrip/i.test(k+' '+v)).map(x=>x[0]),
        incl:['DRU-EQP-01','WIZ-EQP-01','DRU-ABL-02','WIZ-ABL-01'].map(i=>A.CARD[i].text), ember:A.CARD['WIZ-EQP-02'].text, bard:A.CARD['BRD-CLS-01'].text}""")
    check(not c8['bad'] and not c8['vcards'] and not c8['pool'] and not c8['fx'] and not c8['cfg'] and not c8['gl'] and all('cantrip' not in t and 'Spell Attacks get +1 Attack' in t for t in c8['incl']) and ('Fire Spell Attack' in c8['ember'] or 'spell damage' in c8['ember'].lower() or 'Spell Damage' in c8['ember']) and 'Inspiration' not in c8['bard'],
          f"note 8: no card, rule or config mentions cantrips; Quick Cast (extra cantrip, both decks) and Wild Shape: Bear (Touch Attack only) left the pools; 'including cantrips' text trimmed ({c8})")
    table(1, [['Wz8', 'Wizard', 'user', {'spells': ['WIZ-SPL-02']}], ['Pl8', 'Paladin', 'user']], ['Goblin'])
    wz8 = turn('Wz8'); g8 = J(page, "return G.monsters[0].id")
    J(page, f"const h=A.byId('{wz8}'),m=A.byId('{g8}');h.c=6;h.r=8;m.c=7;m.r=8;A.renderTable();")
    w8 = J(page, f"""const T=A.t,h=A.byId('{wz8}'),m=A.byId('{g8}');const tok=h.attacks[0];const ch=T.weaponChoices(h,tok).map(o=>o.v);
      const W=T.newAttack(h);const why=T.targetCheck(h,W,m);
      return {{ch, why, clsSel:!!document.querySelector('.tray [data-tcard="'+h.classCard+'"][data-sel]'), sel:[...document.querySelectorAll('.tray [data-sel]')].map(e=>e.dataset.sel)}}""")
    J(page, f"const h=A.byId('{wz8}');h.spellSpent.add('WIZ-SPL-02');h.control='npc';")
    log0 = J(page, "return G.log.length")
    ai = page.evaluate(f"(async()=>{{const A=window.__AI;try{{await A.t.autoHeroTurn(A.byId('{wz8}'));return 'ok'}}catch(e){{return 'ERR '+e.message}}}})()")
    ailog = J(page, f"return G.log.slice(0, G.log.length-{log0}).map(l=>l.msg).filter(m=>/Wz8 attacks/.test(m)).length")
    pl8 = turn('Pl8'); p8 = J(page, f"const T=A.t,h=A.byId('{pl8}');return T.weaponChoices(h,h.attacks[0]).map(o=>o.v)")
    check(w8['ch'] == [] and 'no basic attack' in (w8['why'] or '') and not w8['clsSel'] and not any(s.startswith('weapon|') for s in w8['sel']) and ai == 'ok' and ailog == 0 and '' in p8,
          f"note 8: a Wizard has no basic attack or cantrip (no weapon options, class card not selectable, attack refused: '{w8['why']}'); with no castable spell the computer-run Wizard ends its turn without attacking ({ai}); a Paladin keeps the Basic Attack ({p8})")
    # ================= note 10: layout =================
    table(1, [['Axe', 'Warrior', 'user'], ['Bard', 'Bard', 'user']], ['Goblin', 'Goblin']); gob = J(page, "return G.monsters.map(m=>m.id)")
    turn('Axe')
    lay = J(page, r"""const R=s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom,getComputedStyle(e).display]};
      return {side:R('.table-grid>.side'), map:R('#map'), det:R('.side>.details'), dock:R('.side>.dock'), log:R('.side>.log'), trk:R('.side>.trk'), tray:R('.table-grid>.tray'), cls:document.querySelector('.table-grid').className}""")
    clean(); page.screenshot(path=SHOTS + 'v113-layout-fighter.png')
    ok = lay['side'][0] >= lay['map'][2] - 2 and lay['det'][1] < lay['dock'][1] < lay['log'][1] and abs(lay['log'][3] - lay['side'][3]) <= 8 and (not lay['trk'] or lay['trk'][4] == 'none')
    check(ok, f"note 10: right sidebar = Character panel at the TOP, turn panel, Game Log at the BOTTOM; no Initiative list on a PC's turn ({lay['cls']}; det {round(lay['det'][1])}, dock {round(lay['dock'][1])}, log {round(lay['log'][1])}-{round(lay['log'][3])} of {round(lay['side'][3])}; trk {None if not lay['trk'] else lay['trk'][4]})")
    turn('Bard'); clean(); page.screenshot(path=SHOTS + 'v113-layout-caster.png')
    def _trk_disp():
        return J(page, r"""const e=document.querySelector('.side>.trk');
          return {disp:e?getComputedStyle(e).display:'none', cls:document.querySelector('.table-grid').className,
            whose:(document.querySelector('#whose')||{}).textContent||'',
            activeHero:document.querySelector('.hero-panel.active')?.dataset.unit||null,
            activeMon:document.querySelector('.mon.active, #enemyList .enemy.active')?.dataset.unit||null};""")
    lc = _trk_disp()
    J(page, f"G.turn=G.order.indexOf('{gob[0]}');A.t.npcTurnStart(A.byId('{gob[0]}'));A.renderTable();")
    ld = _trk_disp()
    clean(); page.screenshot(path=SHOTS + 'v113-layout-dm.png')
    check(lc['disp'] == 'none' and ld['disp'] == 'none' and lc['whose'] and ld['whose'] and ld['activeMon'] == gob[0],
          f"note 10: no Initiative list for PCs or the DM; current turn stays visible via #whose and the active Character/NPC highlight ({lc} / {ld})")

    # ================= note 9: power-up auto-redraw =================
    def redraw(style, n_play):
        table(1, [['PU', style, 'user']], ['Goblin'])
        hid = J(page, "return G.heroes[0].id"); gid = J(page, "return G.monsters[0].id")
        J(page, f"const h=A.byId('{hid}'),m=A.byId('{gid}');h.c=2;h.r=2;m.c=26;m.r=16;m.life=99;m.maxLife=99;G.dmMode='auto';A.renderTable();")
        out = [J(page, f"const h=A.byId('{hid}');return [h.hand.length,h.deck.length,h.discard.length,h.picks.slots,h.picks.play]")]
        def to_next_turn():
            r0 = J(page, 'return G.round')
            J(page, f"window.__et=false;(async()=>{{if(A.t.current?A.t.current():null);await A.t.endTurn();}})().finally(()=>window.__et=true)")
            for i in range(600):
                page.wait_for_timeout(60)
                if answer(): continue
                if J(page, f"return G.round>{r0}&&A.G.order[A.G.turn]==='{hid}'&&!G.busy&&!G.aiTurn"): break
                # an End Turn issued while the turn start was still settling (G.busy) is ignored, as a click would be: press it again
                if i % 20 == 19 and J(page, f"return window.__et&&G.round==={r0}&&A.G.order[A.G.turn]==='{hid}'&&!G.busy&&!G.aiTurn"):
                    J(page, "window.__et=false;A.t.endTurn().finally(()=>window.__et=true)")
        for k in n_play:   # play k cards this turn, then end the turn
            if J(page, f"return A.G.order[A.G.turn]!=='{hid}'"):
                for _ in range(200):
                    page.wait_for_timeout(60)
                    if answer(): continue
                    if J(page, f"return A.G.order[A.G.turn]==='{hid}'&&!G.busy&&!G.aiTurn"): break
            J(page, f"const h=A.byId('{hid}');for(let i=0;i<{k};i++){{const id=h.hand.shift();if(id){{h.discard.push(id);h.playsUsed++;}}}}")
            mid = J(page, f"const h=A.byId('{hid}');return [h.hand.length,h.deck.length,h.discard.length]")
            to_next_turn()
            out.append((mid, J(page, f"const h=A.byId('{hid}');return [h.hand.length,h.deck.length,h.discard.length]"), J(page, "return G.log.slice(0,40).map(l=>l.msg).filter(m=>/start of the turn|deck is empty/.test(m))[0]||''")))
        return hid, out
    hid, fo = redraw('Warrior', [2, 1])
    J(page, f"const h=A.byId('{hid}');h.deck=[];")
    J(page, f"const h=A.byId('{hid}');for(let i=0;i<2;i++){{const id=h.hand.shift();if(id){{h.discard.push(id);}}}}")
    emp = J(page, f"const h=A.byId('{hid}');const n=A.t.refillPU(h);return [n,h.hand.length,G.log.slice(0,3).map(l=>l.msg).join(' | ')]")
    check(fo[0] == [3, 7, 0, 3, 2] and fo[1][0] == [1, 7, 2] and fo[1][1] == [3, 5, 2] and 'draws 2' in fo[1][2] and fo[2][0] == [2, 5, 3] and fo[2][1] == [3, 4, 3] and 'draws 1' in fo[2][2],
          f"note 9 (Fighter L1): starts with 3 in play; plays 2 -> next turn auto-draws 2 back to 3; plays 1 -> draws 1 ({fo})")
    check(emp[0] == 0 and emp[1] == 1 and 'deck is empty' in emp[2], f"note 9: an empty draw pile draws nothing and says so in the log ({emp})")
    hid, co = redraw('Wizard', [1])
    check(co[0][:2] == [2, 8] and co[0][3:] == [2, 1] and co[1][0] == [1, 8, 1] and co[1][1] == [2, 7, 1] and 'draws 1' in co[1][2], f"note 9 (Caster L1): starts with 2 in play, plays 1, next turn auto-draws 1 back to 2 ({co})")
    clean(); page.screenshot(path=SHOTS + 'v113-powerup-redraw-log.png')
    J(page, "A.store.characters=A.store.characters.filter(c=>!String(c.id).startsWith('t113'));A.store.seats=[];localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));localStorage.removeItem('adventuresInc.legacyPool');")


if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8767/'
    SH = sys.argv[2] if len(sys.argv) > 2 else '/tmp/sm113/'
    os.makedirs(SH, exist_ok=True)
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
        try: run_v113(page, check, SH, URL)
        except Exception as e: import traceback; traceback.print_exc(); fails.append('FAIL exception ' + str(e)[:300])
        print('\n'.join(notes + fails)); print('ERRORS:', errors or 'none'); print(f'{len(notes)} passed, {len(fails)} failed')
        b.close()
