"""v1.12.0 checks: the three-screen creator (deck backs -> hero cards -> level picks + Spells screen), level-up replace picks,
Power-Up quantity 1/2 shown side by side, Save Character into Staging, migration of older saved characters, and the lobby
background following the selected map. Called from tests/e2e.py after the v1.11.1 section, or standalone:
   python tests/e2e_v112.py http://127.0.0.1:8766/"""
import json, os, sys
from e2e_v111 import J


def run_v112(page, check, SHOTS, URL, answer_modals=None):
    def clean(): J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.mouse.move(2, 2)
    J(page, "localStorage.setItem('adventuresInc.legacyPool','0')")   # the new creator (older sections use the step creator)
    page.goto(URL); page.wait_for_selector('#create')
    CP = J(page, "return {picks:CREATOR_POOLS.picks, mustDrop:CREATOR_POOLS.mustDrop, hero:CREATOR_POOLS.heroOrder, news:CREATOR_POOLS.newCards.map(c=>c.id), src:CREATOR_POOLS.source}")
    st = lambda: J(page, "const q=s=>[...document.querySelectorAll(s)];return {lv:q('[data-lv]').map(b=>[b.textContent,b.disabled,b.classList.contains('on')]), save:!!document.querySelector('#crSave')&&!document.querySelector('#crSave').disabled, next:document.querySelector('#crNextLv')?[document.querySelector('#crNextLv').textContent,document.querySelector('#crNextLv').disabled]:null, cnt:Object.fromEntries(q('[data-cnt]').map(e=>[e.dataset.cnt,e.textContent])), chosen:Object.fromEntries(q('[data-cg]').map(s=>[s.dataset.cg,[...s.querySelectorAll('.cslot:not(.dropped) img')].map(i=>i.dataset.chz.split('|')[1])])), grey:Object.fromEntries(q('[data-pg]').map(g=>[g.dataset.pg,[g.querySelectorAll('.pc').length,g.querySelectorAll('.pc.grey').length]]))}")
    def pick(g, n, qty=None, skip=0):
        """open the zoom on the first free card of a pool group and Select (or set copies) n cards, stepping with the › button"""
        if qty == 'deck':   # fill a Power-Up deck to n using as few cards as needed (2 copies first)
            k = J(page, "return document.querySelectorAll('[data-pg=\"%s\"] .pc:not(.grey):not(.on)').length" % g); two = max(1, n - k); qty = [2] * two + [1] * (n - 2 * two); n = len(qty)
        elif qty: qty = [qty] * n
        free = J(page, "return [...document.querySelectorAll('[data-pg=\"%s\"] .pc')].map((p,i)=>[i,p.classList.contains('grey')||p.classList.contains('on')]).filter(x=>!x[1]).map(x=>x[0])" % g)
        page.locator(f'[data-pg="{g}"] [data-pz]').nth(free[skip]).click(position={'x': 8, 'y': 20});   # v1.13: pool cards may overlap (click the visible left edge)
        page.wait_for_selector('.cz')
        for i in range(n):
            if qty: page.click(f'.cz [data-czq="{qty[i]}"]')
            else: page.click('#czPick')
            if i < n - 1: page.click('#czNext')
        page.click('#czClose')

    # ---------- screen 1: deck backs ----------
    page.click('#create'); page.wait_for_selector('.deckback')
    try: page.wait_for_function("[...document.querySelectorAll('.deckback img')].every(i=>i.complete&&i.naturalWidth>0)", timeout=5000)
    except Exception: pass   # the check below reports which back failed to load
    s1 = J(page, "return [...document.querySelectorAll('.deckback')].map(b=>{const i=b.querySelector('img');return [b.dataset.deck, !!i&&i.complete&&i.naturalWidth>0, i?i.getAttribute('src'):'' , getComputedStyle(b.querySelector('.dbface')).backgroundImage.slice(0,15)]})")
    clean(); page.screenshot(path=SHOTS + 'v112-creator-screen1.png')
    check([x[0] for x in s1] == ['Fighter', 'Caster', 'Hybrid'] and all(x[1] and 'img/decks/back_' in x[2] and '?v=1.' in x[2] and 'gradient' in x[3] for x in s1),
          f"v1.12 screen 1: three deck backs (Fighter / Caster / Hybrid) with Broheem's images, CSS-coloured fallback underneath ({s1})")
    # ---------- screen 2: hero cards + zoom ----------
    page.click('[data-deck="Fighter"]'); page.wait_for_selector('.herofig'); page.wait_for_function("[...document.querySelectorAll('.herofig img')].every(i=>i.complete)", timeout=5000)
    s2 = J(page, "return [...document.querySelectorAll('.herofig')].map(f=>[f.querySelector('figcaption').textContent, f.querySelector('img').naturalWidth>0])")
    page.click('[data-hero="BAR-CLS-01"]'); page.wait_for_selector('.cz img'); page.wait_for_timeout(150)
    z = J(page, "const i=document.querySelector('.cz img').getBoundingClientRect();return {h:i.height,w:i.width,cap:document.querySelector('.cz figcaption').textContent,sel:document.querySelector('#czSelect')?.textContent}")
    clean(); page.screenshot(path=SHOTS + 'v112-creator-screen2.png')
    page.click('#czNext'); cap2 = J(page, "return document.querySelector('.cz figcaption').textContent"); page.click('#czPrev')
    check([x[0] for x in s2] == ['Warrior', 'Barbarian', 'Archer', 'Assassin'] and all(x[1] for x in s2), f"v1.12 screen 2: Fighter hero cards as images in the order Warrior, Barbarian, Archer, Assassin ({s2})")
    check(z['h'] <= 0.9 * 800 + 1 and z['h'] >= 0.6 * 800 and 'Barbarian' in (z['sel'] or '') and 'Archer' in cap2, f"v1.12 screen 2: clicking a hero card zooms it to the centre (≤ 90% of the screen, {round(z['h'])}px of 800) with a Select button and ‹ › ({z}, next: {cap2[:30]})")
    page.click('#czSelect'); page.wait_for_selector('[data-pg]')
    # ---------- screen 3: level 1 ----------
    a = st(); pz = J(page, "return Object.fromEntries([...document.querySelectorAll('[data-pg]')].map(g=>[g.dataset.pg,[...g.querySelectorAll('[data-pz]')].map(i=>i.dataset.pz.split('|')[1])]))")
    exp = J(page, "const P=CREATOR_POOLS.cards.filter(c=>c.cls==='Fighter'&&c.level===1);return Object.fromEntries(['equipment','abilities','powerups'].map(g=>[g,[...new Set(P.filter(c=>c.type===g).map(c=>c.id))].filter(id=>A.CARD[id])]))")
    nums = J(page, "return document.querySelectorAll('.cr2 [data-draw], .cr2 .draw').length + (/draw/i.test(document.querySelector('.cr2').textContent)?1:0)")
    check([x[0] for x in a['lv']] == ['Level 1', 'Level 2', 'Level 3'] and [x[1] for x in a['lv']] == [False, True, True] and not a['save'], f"v1.12 screen 3: Level toggle 1/2/3 (later levels locked until the picks are done; Save off) ({a['lv']}, save {a['save']})")
    check(all(sorted(pz[g]) == sorted(exp[g]) for g in exp) and list(pz) == ['equipment', 'abilities', 'powerups'], f"v1.12 screen 3: only Level 1 cards, from the WHOLE Fighter deck (v1.13 note 3: no per-style filter), grouped Equipment / Abilities / Power-Ups ({ {g: len(pz[g]) for g in pz} })")
    check(nums == 0, f"v1.12: the creator shows no draw numbers ({nums})")
    pick('equipment', 2)
    b = st()
    check(len(b['chosen']['equipment']) == 2 and b['grey']['equipment'][1] == b['grey']['equipment'][0] - 2, f"v1.12 screen 3: 2 Equipment picks fill the group and the leftover cards grey out ({b['grey']['equipment']}, chosen {b['chosen']['equipment']})")
    pick('abilities', CP['picks']['Fighter']['1']['abilities'])
    pick('powerups', 10, qty='deck')
    c = st(); pu = c['chosen']['powerups']; first = pu[0] if pu else None
    sbs = J(page, r"""const imgs=[...document.querySelectorAll('[data-cg="powerups"] .cslot img')].map(i=>[i.dataset.chz.split('|')[1], i.getBoundingClientRect()]);
      for(let k=0;k+1<imgs.length;k++) if(imgs[k][0]===imgs[k+1][0]) return {id:imgs[k][0], dy:Math.abs(imgs[k][1].top-imgs[k+1][1].top), dx:imgs[k+1][1].left-imgs[k][1].right}; return null""")
    clean(); page.screenshot(path=SHOTS + 'v112-fighter-2-copies.png')
    check(len(pu) == 10 and sbs and sbs['dy'] < 2 and -80 <= sbs['dx'] < 20 and pu.count(sbs['id']) == 2, f"v1.12 Power-Ups: a deck of 10 with quantity 2 of one card shows the two copies side by side ({sbs}, {len(pu)} cards)")
    over = J(page, "const id=document.querySelector('[data-pg=\"powerups\"] .pc.on [data-pz]')?.dataset.pz;return [...document.querySelectorAll('[data-pg=\"powerups\"] .pc .copies')].map(e=>e.textContent)")
    check('×2' in over and max(pu.count(x) for x in pu) == 2, f"v1.12 Power-Ups: max 2 copies per card ({over})")
    check(c['next'] and not c['next'][1] and c['save'], f"v1.12 screen 3: when all Level 1 picks are done the top-right buttons light up (Next Level Choices / Save Character) ({c['next']}, save {c['save']})")
    clean(); page.screenshot(path=SHOTS + 'v112-creator-screen3.png')
    # ---------- level 2: picks from any reachable level, replace an older card ----------
    page.click('#crNextLv'); page.wait_for_timeout(80)
    d = st(); pk2 = CP['picks']['Fighter']['2']
    old_eq = d['chosen']['equipment']
    page.click(f'[data-drop="equipment|{old_eq[0]}"]')
    J(page, "const c=document.querySelector('[data-earlier=\"equipment\"]'); if(c&&!c.checked){c.checked=true;c.dispatchEvent(new Event('change'))}")
    pick('equipment', pk2['equipment'])
    pick('abilities', pk2['abilities'])
    e = st()
    check(old_eq[0] not in e['chosen']['equipment'] and len(e['chosen']['equipment']) == 2 + pk2['equipment'] - 1 and len(e['chosen']['abilities']) == CP['picks']['Fighter']['1']['abilities'] + pk2['abilities'],
          f"v1.12 level-up: Level 2 adds {pk2['equipment']} Equipment (any reachable level) replacing an older one, and {pk2['abilities']} Abilities ({e['cnt'].get('equipment')}; {e['cnt'].get('abilities')})")
    # power-up swaps at L2 (Fighter swap up to 5): add 2, drop 2 -> deck stays 10
    pick('powerups', 2, qty=1)
    f1 = st()
    olds = J(page, "return [...document.querySelectorAll('[data-cg=\"powerups\"] .cslot.old [data-drop]')].map(b=>b.dataset.drop)")
    page.click(f'[data-drop="{olds[0]}"]'); page.click(f'[data-drop="{olds[-1]}"]')
    f2 = st()
    check(not f1['save'] and f2['save'] and len(f2['chosen']['powerups']) == 10 and pk2['powerups'] == 5, f"v1.12 Power-Ups: Fighter Level 2 swaps up to {pk2['powerups']}; the deck must come back to 10 before Save lights up ({f1['cnt'].get('powerups')} -> {f2['cnt'].get('powerups')})")
    # back to an earlier level and change a pick
    page.click('[data-lv="1"]'); page.wait_for_timeout(60)
    l1eq = st()['chosen']['equipment']; page.click(f'[data-rm="equipment|{l1eq[-1]}"]')
    g1 = st()
    pick('equipment', 1); g2 = st()
    check(g1['lv'][1][1] is True and not g1['save'] and not g2['lv'][1][1] and g2['save'], f"v1.12: going back to Level 1 and changing a pick re-locks Level 2 / Save until the pick is made again ({g1['lv'][1]}, {g2['lv'][1]})")
    page.click('[data-lv="2"]'); page.wait_for_timeout(60)
    page.fill('#crName', 'Grokk v112')
    page.click('#crSave'); page.wait_for_selector('#catalog'); page.wait_for_timeout(150)
    sv = J(page, "const c=A.store.characters.find(c=>c.name==='Grokk v112');return c?{id:c.id,lv:c.level,style:c.style,cls:c.classCard,eq:c.equipment,ab:c.abilities.length,pu:c.powerups.length,dup:c.powerups.some((x,i,a)=>a.indexOf(x)!==i),b:c.build&&c.build.v}:null")
    check(sv and sv['lv'] == 2 and sv['style'] == 'Barbarian' and sv['cls'] == 'BAR-CLS-01' and old_eq[0] not in sv['eq'] and sv['pu'] == 10 and sv['dup'] and sv['b'] == 112, f"v1.12: Save Character returns to the main page with a Level 2 Barbarian (replaced card gone, 10 Power-Ups with 2 copies, level build kept) ({sv})")
    page.drag_and_drop(f'.cat-tile[data-char="{sv["id"]}"]', '#staging'); page.wait_for_timeout(100)
    check(J(page, "return A.store.seats.includes(%s)" % json.dumps(sv['id'])), "v1.12: the saved character drags into the Staging Area")
    # edit re-opens on the level screen with the same picks
    tile_edit = J(page, "const b=document.querySelector('.cat-tile[data-char=%s] [data-edit], [data-edit=%s]');if(b){b.click();return true}return false" % (json.dumps(sv['id']), json.dumps(sv['id'])))
    if tile_edit:
        page.wait_for_selector('[data-pg]'); ed = st()
        check(len(ed['chosen']['equipment']) == 2 and ed['lv'][0][2], f"v1.12: Edit re-opens the creator on the level screen with the saved picks ({ed['cnt']})")
        page.click('#crCancel2')
    # ---------- Caster: Spells screen ----------
    page.click('#create'); page.wait_for_selector('.deckback'); page.click('[data-deck="Caster"]'); page.wait_for_selector('.herofig')
    cs = J(page, "return [...document.querySelectorAll('.herofig figcaption')].map(f=>f.textContent)")
    page.click('[data-hero="WIZ-CLS-01"]' if J(page, "return !!document.querySelector('[data-hero=\"WIZ-CLS-01\"]')") else '.herofig'); page.wait_for_selector('#czSelect'); page.click('#czSelect'); page.wait_for_selector('[data-pg]')
    pc = CP['picks']['Caster']
    pick('equipment', pc['1']['equipment']); pick('abilities', pc['1']['abilities']); pick('powerups', 10, qty='deck')
    page.click('#crSpells'); page.wait_for_selector('[data-pg="spells"]')
    pick('spells', pc['1']['spells']); h1 = st()
    clean(); page.screenshot(path=SHOTS + 'v112-caster-spells.png')
    page.click('#crNextLv'); page.wait_for_timeout(60)
    h2a = st(); kept = h2a['chosen']['spells']
    pick('spells', pc['2']['spells']) if J(page, "return document.querySelectorAll('[data-pg=\"spells\"] .pc:not(.grey)').length") >= pc['2']['spells'] else (J(page, "const c=document.querySelector('[data-earlier=\"spells\"]');c.checked=true;c.dispatchEvent(new Event('change'))"), pick('spells', pc['2']['spells']))
    h2b = st()
    page.click(f'[data-drop="spells|{kept[0]}"]'); h2c = st()
    check(cs == ['Wizard', 'Druid', 'Bard'], f"v1.12 screen 2: Caster hero cards Wizard, Druid, Bard ({cs})")
    check(len(h1['chosen']['spells']) == 3 and h1['next'] and h1['next'][0] == 'Next Spell Level' and not h1['next'][1] and J(page, "return !!document.querySelector('#crCardsScr')"),
          f"v1.12 Spells screen: Wizard Level 1 picks and knows 3 spells; 'Next Spell Level' / 'Save Character' and a way back to the cards ({h1['cnt']})")
    check(len(h2b['chosen']['spells']) == 5 and 'must replace 1' in h2b['cnt']['spells'] and len(h2c['chosen']['spells']) == 4 and CP['mustDrop']['Caster']['3']['spells'] == 1 and pc['3']['spells'] == 2,
          f"v1.12 level-up: Wizard Level 2 = +2 −1 = 4 spells known (Level 3 +2 −1 = 5 from the pool table) ({h2b['cnt']['spells']} -> {h2c['cnt']['spells']})")
    wsp = J(page, "return [...document.querySelectorAll('[data-pg=\"spells\"] [data-pz]')].map(i=>i.dataset.pz.split('|')[1])")
    wexp = J(page, "return [...new Set(CREATOR_POOLS.cards.filter(c=>c.cls==='Caster'&&c.type==='spells'&&c.level<=2).map(c=>c.id))].filter(id=>A.CARD[id])")
    check(sorted(wsp) == sorted(wexp) and any(x[:3] in ('DRU', 'BRD') for x in wsp), f"v1.12 ruling: a Wizard can pick any Caster spell at a level reached, Druid and Bard spells included ({len(wsp)} spells at L2)")
    page.click('#crCardsScr'); page.wait_for_timeout(60); cpu = st()['cnt'].get('powerups', '')
    check('swapped 0/3' in cpu, f"v1.12 ruling: Caster Level 2 swaps up to 3 Power-Ups ({cpu})")
    page.click('#crCancel2')
    # ---------- Hybrid: knows 2 / 3 / 4 spells, never swaps them; any Hybrid-deck spell ----------
    page.click('#create'); page.wait_for_selector('.deckback'); page.click('[data-deck="Hybrid"]'); page.wait_for_selector('.herofig')
    page.click('[data-hero="PAL-CLS-01"]' if J(page, "return !!document.querySelector('[data-hero=\"PAL-CLS-01\"]')") else '.herofig'); page.wait_for_selector('#czSelect'); page.click('#czSelect'); page.wait_for_selector('[data-pg]')
    ph = CP['picks']['Hybrid']; known, swaps, rep_btns, hsp = [], [], [], []
    for L in (1, 2, 3):
        if L > 1:
            page.click('#crNextLv'); page.wait_for_timeout(60)
            if J(page, "return !!document.querySelector('#crCardsScr')"): page.click('#crCardsScr'); page.wait_for_timeout(60)
        swaps.append(st()['cnt'].get('powerups', ''))
        for g in ('equipment', 'abilities'):
            if J(page, "return document.querySelectorAll('[data-pg=\"%s\"] .pc:not(.grey)').length" % g) < ph[str(L)][g]:
                J(page, "const c=document.querySelector('[data-earlier=\"%s\"]'); if(c&&!c.checked){c.checked=true;c.dispatchEvent(new Event('change'))}" % g)
            pick(g, ph[str(L)][g])
        if L == 1: pick('powerups', 10, qty='deck')
        page.click('#crSpells'); page.wait_for_selector('[data-pg="spells"]')
        if L == 1: hsp = J(page, "return [...document.querySelectorAll('[data-pg=\"spells\"] [data-pz]')].map(i=>i.dataset.pz.split('|')[1])")
        rep_btns.append(J(page, "return document.querySelectorAll('[data-drop^=\"spells|\"]').length"))
        pick('spells', ph[str(L)]['spells']); known.append(len(st()['chosen']['spells']))
    hs = st()
    hexp = J(page, "return [...new Set(CREATOR_POOLS.cards.filter(c=>c.cls==='Hybrid'&&c.type==='spells'&&c.level<=1).map(c=>c.id))].filter(id=>A.CARD[id])")
    check(known == [2, 3, 4] and rep_btns == [0, 0, 0] and hs['save'], f"v1.12 ruling: a Hybrid knows 2 / 3 / 4 spells at L1 / L2 / L3 and never swaps a spell (no Replace on spells; Save lights up) (known {known}, replace buttons {rep_btns})")
    check(sorted(hsp) == sorted(hexp) and len({x[:3] for x in hsp}) >= 2, f"v1.12 ruling: a Paladin picks from any Hybrid-deck spell at a level reached (Paladin / Cleric / Ranger) ({hsp})")
    check('swapped 0/4' in swaps[1] and 'swapped 0/2' in swaps[2], f"v1.12 ruling: Hybrid Power-Up swaps 4 at L2 and 2 at L3 ({swaps[1:]})")
    page.click('#crCancel2')
    tot = J(page, "const n=k=>CREATOR_POOLS.cards.filter(c=>c.cls===k).length;return [n('Fighter'),n('Caster'),n('Hybrid')]")
    sw = J(page, "const p=CREATOR_POOLS.picks;return ['Fighter','Caster','Hybrid'].map(k=>[p[k][2].powerups,p[k][3].powerups])")
    check(tot[2] >= 48 and sw == [[5, 2], [3, 2], [4, 2]], f"v1.12 ruling: the Hybrid deck has the 48 locked L1 cards + class cards (v1.19; was 94 incl. L2/L3) (Fighter {tot[0]}, Caster {tot[1]}); Power-Up swaps L2/L3 = Fighter 5/2, Caster 3/2, Hybrid 4/2 ({sw})")
    # ---------- v0.4 grid NEW cards: text-only placeholders in the creator ----------
    nw = J(page, "const ids=CREATOR_POOLS.newCards.map(c=>c.id);return {n:ids.length, ok:ids.filter(id=>A.CARD[id]&&(A.CARD[id].textOnly||A.CARD[id].hasArt||id==='BAR-PWR-04')&&A.CARD[id].img.includes('img/cards/'+id+'.jpg')).length}")
    st404 = J(page, "return Promise.all(CREATOR_POOLS.newCards.map(c=>fetch('img/cards/'+c.id+'.jpg').then(r=>r.status))).then(a=>a.filter(s=>s!==200).length)") if False else page.evaluate("Promise.all(CREATOR_POOLS.newCards.map(c=>fetch('img/cards/'+c.id+'.jpg').then(r=>r.status))).then(a=>a.filter(s=>s!==200).length)")
    check(nw['n'] == len(CP['news']) and nw['ok'] == nw['n'] and st404 == 0 and 'grid' in CP['src'], f"v1.12: the {nw['n']} NEW cards from Malcom's v0.4 grid show in the creator as text-only faces (all load) ({nw}, source: {CP['src']})")
    # ---------- migration: older saved characters keep every card ----------
    J(page, r"""const S=A.store; S.characters.push({id:'old112',owner:S.current,name:'Old Merla',type:'Caster',style:'Wizard',level:3,classCard:'WIZ-CLS-01',
        equipment:A.store.characters.length?['WIZ-EQP-01']:[], abilities:[], spells:CREATOR_POOLS.cards.filter(c=>c.cls==='Caster'&&c.type==='spells'&&c.style!=='Druid'&&c.style!=='Bard').slice(0,5).map(c=>c.id),
        powerups:CREATOR_POOLS.cards.filter(c=>c.cls==='Caster'&&c.type==='powerups').slice(0,10).map(c=>c.id), v03:{t:1}});
      localStorage.setItem('adventuresInc.v1',JSON.stringify(S));""")
    before = J(page, "const c=A.store.characters.find(c=>c.id==='old112');return [c.equipment,c.abilities,c.spells,c.powerups]")
    page.goto(URL); page.wait_for_selector('#catalog'); page.wait_for_timeout(300)
    mg = J(page, "const c=A.store.characters.find(c=>c.id==='old112');const all=g=>[1,2,3].flatMap(l=>c.build.add[l][g]);return {same:JSON.stringify([c.equipment,c.abilities,c.spells,c.powerups]), b:c.build&&c.build.v, mig:c.build&&c.build.migrated, n:A.V112_MIGRATED(), cover:['equipment','abilities','spells','powerups'].every(g=>JSON.stringify(all(g).slice().sort())===JSON.stringify(c[g].slice().sort())), lvl:c.level}")
    check(mg['same'] == json.dumps(before, separators=(',', ':')) and mg['b'] == 112 and mg['mig'] and mg['cover'] and mg['lvl'] == 3, f"v1.12 migration: an older saved character keeps every card and its level, and gets a level-by-level build for the new creator ({mg})")
    # ---------- lobby background follows the selected map (live, also in another open tab) ----------
    maps = J(page, "return CONFIG.maps.map(m=>m.id)")
    tgt = maps[2] if len(maps) > 2 else maps[-1]
    page.select_option('#mapSel', tgt); page.wait_for_timeout(300)
    bg = J(page, "return [getComputedStyle(document.body).backgroundImage, document.body.dataset.lobbyMap]")
    # another open screen (the table / DM) changes the map: the 'storage' event updates this lobby live
    tg2 = maps[1]
    bg2 = J(page, "const o=JSON.parse(localStorage.getItem('adventuresInc.v1'));o.mapId=%s;window.dispatchEvent(new StorageEvent('storage',{key:'adventuresInc.v1',newValue:JSON.stringify(o)}));return [getComputedStyle(document.body).backgroundImage, document.body.dataset.lobbyMap, document.querySelector('#mapSel').value]" % json.dumps(tg2))
    page.select_option('#mapSel', tgt); page.wait_for_timeout(200)
    clean(); page.screenshot(path=SHOTS + 'v112-lobby-map-bg.png')
    J(page, "A.store.seats=[];document.querySelector('#dmSetup, [data-dmsetup], #toDm')&&0")
    bgst = page.evaluate("u=>fetch(u).then(r=>r.status)", bg[0].split('"')[1]) if '"' in bg[0] else 0
    check(bgst == 200 and '/css/img/' not in bg[0] and bg[1] == tgt and f'img/maps/{tgt}' in bg[0] and bg2[1] == tg2 == bg2[2] and f'img/maps/{tg2}' in bg2[0], f"v1.12: the lobby background follows the Map dropdown, live, and follows a map change made on another open screen ({bg[1]}: {bg[0][:70]}; other screen -> {bg2[1]}; image HTTP {bgst})")
    # clean up
    J(page, "A.store.characters=A.store.characters.filter(c=>c.id!=='old112'&&c.name!=='Grokk v112');A.store.seats=[];localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));localStorage.removeItem('adventuresInc.legacyPool');")


if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8766/'
    os.makedirs('/tmp/sm', exist_ok=True)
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
        try: run_v112(page, check, sys.argv[2] if len(sys.argv) > 2 else '/tmp/sm/', URL)
        except Exception as e: import traceback; traceback.print_exc(); fails.append('FAIL exception ' + str(e)[:300])
        print('\n'.join(notes + fails)); print('ERRORS:', errors or 'none'); print(f'{len(notes)} passed, {len(fails)} failed')
        b.close()
