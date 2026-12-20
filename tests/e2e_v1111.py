"""v1.11.1 checks (owner notes 3-7 + the creator on the v0.3 decks). Called from tests/e2e.py after the v1.11 section, or standalone:
   python tests/e2e_v1111.py http://127.0.0.1:8766/"""
import json, sys, os
from e2e_v111 import J, MK, MT


def run_v1111(page, check, SHOTS, URL, answer_modals=None):
    def clean(): J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.mouse.move(2, 2)
    def answer():
        if answer_modals: return answer_modals(page)
        b = page.query_selector('.modal-back button')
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
    dismiss = lambda: J(page, "document.querySelectorAll('.modal-back').forEach(m=>m.remove())")

    # ================= note 4: creator on the consolidated v0.3 decks =================
    J(page, "localStorage.setItem('adventuresInc.legacyPool','2')")   # v1.12: the v1.11.1 step creator on the v0.3 pools (the new 3-screen creator is tested in e2e_v112); the real creator (older checks use the pre-v0.3 Style decks)
    dk = J(page, r"""const V=window.DECKS_V03,C=A.CARD; const g=k=>V.groups[k].ids; const sp=g('Caster').filter(id=>C[id].type==='Spell');
      const news=V.newCards.map(c=>c.id), kept=[...new Set([...g('Fighter'),...g('Caster'),...g('Hybrid')])].filter(id=>!news.includes(id));
      return {n:[g('Fighter').length,g('Caster').length,g('Hybrid').length], sp:[sp.length, ...['Wizard','Druid','Bard'].map(s=>sp.filter(i=>V.groups.Caster.home[i]===s).length)],
        styles:CONFIG.styles, missing:[...g('Fighter'),...g('Caster'),...g('Hybrid')].filter(id=>!C[id]).length, news:news.length,
        keptArt:kept.filter(id=>C[id].hasArt===false||C[id].textOnly).length, newImg:V.newCards.every(c=>C[c.id].img.includes('img/cards/'+c.id+'.jpg')),
        textOnly:V.newCards.filter(c=>C[c.id].textOnly).map(c=>c.id), mapped:V.newCards.filter(c=>!C[c.id].textOnly).map(c=>c.id),
        bar:A.levelBase('Fighter',1,'Barbarian'), war:A.levelBase('Fighter',1,'Warrior')}""")
    check(dk['n'] == [66, 84, 66] and dk['sp'] == [33, 13, 10, 10] and dk['missing'] == 0, f"note 4: decks follow the v0.3 cut list: Fighter 66, Caster 84 (33 spells: Wizard 13, Druid 10, Bard 10), Hybrid 66; every card exists ({dk['n']}, {dk['sp']})")
    check(dk['styles'] == {'Fighter': ['Warrior', 'Archer', 'Assassin', 'Barbarian'], 'Caster': ['Wizard', 'Druid', 'Bard'], 'Hybrid': ['Paladin', 'Ranger', 'Cleric']}, f"note 4: Styles (character cards) per Class ({dk['styles']})")
    check(dk['bar'] == {'life': 6, 'speed': 4, 'tough': 3, 'atk': 1, 'res': 1, 'skill': 1} and dk['war']['life'] == 5 and dk['war']['tough'] == 4, f"note 4: the Style gives the base stats (Barbarian 6/4/3/1/1/1, Warrior 5/3/4/1/1/1) ({dk['bar']})")
    check(dk['news'] == 46 and dk['newImg'] and dk['keptArt'] == 0, f"note 4: the 46 NEW cards (52 deck rows with shared copies) get a text-only face; every kept card keeps its art ({dk['news']} new, kept without art: {dk['keptArt']})")
    st = page.evaluate("async ids=>{const r=await Promise.all(ids.map(i=>fetch('img/cards/'+i+'.jpg').then(x=>x.status)));return r.filter(s=>s!==200).length}", dk['textOnly'] + dk['mapped'])
    check(st == 0, f"note 4: every text-only card face loads ({len(dk['textOnly']) + len(dk['mapped'])} images, {st} missing)")
    page.goto(URL); page.wait_for_selector('#create'); page.click('#create'); page.wait_for_selector('#crNext')
    cr = J(page, "return {cls:[...document.querySelectorAll('#crClass [data-type]')].map(b=>b.textContent), lv:document.querySelectorAll('[data-lvl]').length, st:[...document.querySelectorAll('[data-style]')].map(b=>b.dataset.style)}")
    page.click('[data-style="Barbarian"]'); page.wait_for_timeout(60)
    clean(); page.screenshot(path=SHOTS + 'v1111-creator-class-level.png')
    page.click('#crNext'); page.wait_for_timeout(60)
    eq = J(page, "const ids=[...document.querySelectorAll('[data-pick]')].map(e=>e.dataset.pick);return {ids, pre:[...new Set(ids.map(i=>i.slice(0,3)))].sort(), to:document.querySelectorAll('.pick .tonly').length}")
    exp = J(page, "return DECKS_V03.groups.Fighter.ids.filter(id=>A.CARD[id].type==='Equipment'&&A.CARD[id].level<=1)")
    for i in range(2): page.click(f'[data-pick="{eq["ids"][i]}"]')
    page.click('#crNext'); ab = J(page, "return [...document.querySelectorAll('[data-pick]')].length")
    abl = J(page, "return [...document.querySelectorAll('[data-pick]')].map(e=>e.dataset.pick)")
    for i in range(2): page.click(f'[data-pick="{abl[i]}"]')
    page.click('#crNext'); pus = J(page, "return [...document.querySelectorAll('[data-pick]')].map(e=>e.dataset.pick)")
    clean(); page.screenshot(path=SHOTS + 'v1111-creator-picks.png')
    for i in range(10): page.click(f'[data-pick="{pus[i % len(pus)]}"]')
    page.click('#crNext'); page.wait_for_timeout(60)
    sh = J(page, "return [...document.querySelectorAll('#sheetStats [data-stat]')].map(e=>[e.dataset.stat, e.querySelector('b').textContent])")
    page.fill('#cname', 'Grukk'); page.click('#crNext'); page.wait_for_timeout(100)
    sv = J(page, "const c=A.store.characters.find(c=>c.name==='Grukk');return c?{type:c.type, style:c.style, cls:c.classCard, eq:c.equipment, v:!!c.v03}:null")
    check(cr['cls'] == ['Fighter', 'Caster', 'Hybrid'] and cr['lv'] == 3 and cr['st'] == ['Warrior', 'Archer', 'Assassin', 'Barbarian'], f"note 4: the creator offers only Fighter / Caster / Hybrid, then Level, plus the character card ({cr})")
    check(sorted(eq['ids']) == sorted(exp) and len(set(eq['pre'])) >= 3, f"note 4: picks come from the whole Fighter deck (shared pool across styles: {eq['pre']}, {len(eq['ids'])} L1 Equipment)")
    check(ab > 0 and len(pus) > 0 and dict(sh).get('life') == '6' and sv and sv['style'] == 'Barbarian' and sv['cls'] == 'BAR-CLS-01' and sv['v'], f"note 4: a Barbarian saves with its class card and 6 Life ({dict(sh)}, {sv})")
    # migration of an old saved character (cut + merged cards)
    J(page, r"""const S=A.store, D=window.DECKS.Warrior, V=window.DECKS_V03; const cut=D.filter(c=>V.cuts.includes(c.id));
      S.characters.push({id:'legacyW',owner:S.current,name:'Old Gorm',type:'Fighter',style:'Warrior',level:1,classCard:'WAR-CLS-01',equipment:['WAR-EQP-01', cut.find(c=>c.type==='Equipment').id],
        abilities:cut.filter(c=>c.type==='Ability'&&c.level<=1).slice(0,2).map(c=>c.id), spells:[], powerups:D.filter(c=>c.type==='Power-up'&&c.level<=1).slice(0,10).map(c=>c.id)});
      localStorage.setItem('adventuresInc.v1',JSON.stringify(S));""")
    page.goto(URL); page.wait_for_selector('#catalog'); page.wait_for_timeout(500)
    mg = J(page, r"""const c=A.store.characters.find(c=>c.id==='legacyW'), pool=GROUP_POOL('Fighter'), P=CONFIG.picks.Fighter[1];
      return {ok:[...c.equipment,...c.abilities,...c.powerups].every(id=>pool.includes(id)), n:[c.equipment.length,c.abilities.length,c.powerups.length], need:[P.equipment,P.abilities,P.deck], v:c.v03, toast:[...document.querySelectorAll('.toast')].map(t=>t.textContent).join('|'), rep:A.V03_MIGRATED()}""")
    check(mg['ok'] and mg['n'] == mg['need'] and mg['v'] and mg['v']['dropped'] and 'v0.3 decks' in mg['toast'], f"note 4: an old saved Warrior still loads: cut cards are swapped for cards from the v0.3 Fighter deck, counts stay legal, and the lobby says so ({mg['v']}, {mg['toast'][:80]})")
    J(page, "A.store.characters=A.store.characters.filter(c=>c.id!=='legacyW'&&c.name!=='Grukk');localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")

    # ================= note 3 + 6: Paladin post-hit Smite; colours & states =================
    table(1, [['Aldric', 'Paladin', 'user', {'equipment': ['PAL-EQP-01', 'PAL-EQP-03'], 'spells': ['PAL-SPL-01', 'PAL-SPL-03']}], ['Robin', 'Ranger', 'user', {'spells': ['RNG-SPL-02']}], ['Brakka', 'Warrior', 'user']],
          ['Goblin', 'Goblin', 'Troll Brute'])
    begin(); arm(False); dismiss()
    pal = turn('Aldric'); rng = J(page, "return G.heroes.find(h=>h.name==='Robin').id"); war = J(page, "return G.heroes.find(h=>h.name==='Brakka').id"); mons = J(page, "return G.monsters.map(m=>m.id)")
    place({pal: [10, 8], rng: [8, 10], war: [3, 3], mons[0]: [11, 8], mons[1]: [18, 6], mons[2]: [22, 12]})
    J(page, f"const h=A.byId('{pal}'); h.hand=['PAL-PWR-10','PAL-PWR-11','BAR-PWR-01','RNG-PWR-06']; h.playsUsed=0; A.renderTable();")
    st0 = J(page, r"""const t=document.querySelector('.tray'); const q=s=>[...t.querySelectorAll(s)];
      return {eqOff:q('.pgroup[data-tcat="equip"] .fcard.off').length, abOff:q('.pgroup[data-tcat="abil"] .fcard.off').length, dimEqAb:q('.pgroup[data-tcat="equip"].dim,.pgroup[data-tcat="abil"].dim').length,
        spOff:q('.pgroup[data-tcat="spells"] .fcard.off').map(e=>e.dataset.tcard), spDim:!!t.querySelector('.pgroup[data-tcat="spells"].dim'),
        hand:Object.fromEntries(q('.hand-card').map(e=>[e.dataset.card, e.classList.contains('off')?'off':'on']))}""")
    clean(); page.screenshot(path=SHOTS + 'v1111-turn-start-states.png')
    check(st0['eqOff'] == 0 and st0['abOff'] == 0 and st0['dimEqAb'] == 0, f"note 6: Equipment and Abilities are solid, never greyed ({st0})")
    check(st0['spOff'] == [] and not st0['spDim'], f"note 6: at the start of the Paladin's turn every Spell shows usable, Divine Smite included ({st0['spOff']})")
    check(st0['hand'] == {'PAL-PWR-10': 'off', 'PAL-PWR-11': 'on', 'BAR-PWR-01': 'on', 'RNG-PWR-06': 'off'}, f"note 6: Power-ups grey unless usable now: before-attack Reckless Swing usable at turn start (was greyed until an attack was armed); Intercept (reaction) ready; after-attack Holy Strike / Hit and Run greyed ({st0['hand']})")
    tm = J(page, "return ['PAL-PWR-10','PAL-PWR-11','BAR-PWR-01','RNG-PWR-06','WAR-PWR-04','ARC-PWR-01','WAR-PWR-11'].map(id=>A.puTiming(id))")
    check(tm == ['after', 'anytime', 'before', 'after', 'before', 'before', 'anytime'], f"note 6: every Power-up has one timing from its text (Holy Strike after, Intercept anytime, Reckless Swing before, Hit and Run after, Crucial Strike before, Volley before, Second Wind anytime) ({tm})")
    allt = J(page, r"""const ids=[...new Set(Object.values(DECKS_V03.groups).flatMap(g=>g.ids))].filter(id=>A.CARD[id].type==='Power-up'); const t=ids.map(id=>A.puTiming(id));
      const bad=ids.filter(id=>{const w=A.FX[id]?.when, p=A.puTiming(id); return (w==='beforeRoll'&&p!=='before')||(['afterRoll','onHit','onCrit'].includes(w)&&p!=='after')||((w||'').startsWith('react')&&p!=='anytime');});
      return {n:ids.length, ok:t.every(x=>['before','after','anytime'].includes(x)), bad, c:{before:t.filter(x=>x==='before').length, after:t.filter(x=>x==='after').length, anytime:t.filter(x=>x==='anytime').length}}""")
    check(allt['ok'] and not allt['bad'], f"note 6: all {allt['n']} Power-ups in the v0.3 decks have exactly one timing, consistent with when the site lets them play ({allt['c']}, mismatches {allt['bad']})")
    # popup: timing label
    page.click('.tray .pgroup.pu .plbl'); page.wait_for_selector('.modal.gallery')
    pl = J(page, "return [...document.querySelectorAll('.gal-th')].map((t,i)=>{t.click();return [document.querySelector('.gal-info h2').textContent, document.querySelector('.gal-info .putime')?.textContent||'', document.querySelector('#galStage').classList.contains('dim')]})")
    J(page, "document.querySelectorAll('.gal-th')[0].click()")
    clean(); page.screenshot(path=SHOTS + 'v1111-powerup-timing-popup.png')
    page.keyboard.press('Escape')
    check([x[1] for x in pl] == ['⏱ After attack', '⏱ Anytime', '⏱ Before attack', '⏱ After attack'] and [x[2] for x in pl] == [True, False, False, True], f"note 6: the popup shows each Power-up's timing as a small label and greys only the ones not usable now ({pl})")
    # play the before-attack card at turn start: it starts the attack with +2
    rs = J(page, f"const h=A.byId('{pal}'); const o=A.t.playOptions?A.t.playOptions(h,'BAR-PWR-01'):null; return o?[o[0].label,o[0].disabled]:null")
    check(rs and rs[1] is False, f"note 6: a before-attack Power-up can be played at the start of the turn ({rs})")
    # note 3: select weapon -> Attack -> hit -> Smite offered in the roll result
    page.click('.tray [data-sel="weapon|PAL-EQP-01"]', position={'x': 10, 'y': 30}); page.click('#attackBtn'); page.wait_for_timeout(80)
    J(page, "Math.__r=Math.random; Math.random=()=>0.8"); page.click('#rollAtk'); page.wait_for_timeout(120); J(page, "Math.random=Math.__r")
    sm = J(page, r"""const A0=G.atk; return {hit:!!(A0&&A0.hit), row:!!document.querySelector('#smiteRow'), btn:[...document.querySelectorAll('#smiteRow [data-smite]')].map(b=>b.dataset.smite),
      spOff:[...document.querySelectorAll('.tray .pgroup[data-tcat="spells"] .fcard.off')].map(e=>e.dataset.tcard), holy:document.querySelector('.hand-card[data-card="PAL-PWR-10"]')?.classList.contains('off')}""")
    sv = J(page, "const b=document.querySelector('#smiteRow [data-smite]');if(!b)return null;const r=b.getBoundingClientRect();const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return !!e&&(e===b||b.contains(e))")
    clean(); page.screenshot(path=SHOTS + 'v1111-smite.png')
    check(sv is True, f"note 3: the Smite button is visible (scrolled into view in the turn panel, not hidden behind the tray) ({sv})")
    check(sm['hit'] and sm['row'] and sm['btn'] == ['PAL-SPL-01'], f"note 3: after the Paladin's melee hit, Divine Smite is offered right in the roll result (it was only in the hidden spell bar) ({sm})")
    check(sm['spOff'] == ['PAL-SPL-03'] and sm['holy'] is False, f"note 3/6: after the hit Divine Smite stays solid (Bless greys: mid-attack) and the after-attack power-up Holy Strike lights up ({sm})")
    page.click('#smiteRow [data-smite="PAL-SPL-01"]'); page.wait_for_timeout(150)
    for _ in range(6):
        if not answer(): break
        page.wait_for_timeout(80)
    sd = J(page, f"const h=A.byId('{pal}'); return [h.spellDown.has('PAL-SPL-01'), G.log.slice(0,12).map(l=>l.msg).join(' | ')]")
    check(sd[0] and 'Divine Smite' in sd[1], f"note 3: clicking it casts Divine Smite on the hit (the spell flips face down; the log shows it) ({sd[1][:160]})")
    J(page, "document.querySelector('#applyDmg,#missOk')?.click()"); page.wait_for_timeout(100)
    for _ in range(6):
        if not answer(): break
        page.wait_for_timeout(80)
    # Ranger strike (post-hit spell on a Hybrid) via the popup too
    turn('Robin'); place({pal: [3, 5], rng: [10, 8], war: [3, 3], mons[0]: [11, 8], mons[1]: [18, 6], mons[2]: [22, 12]})
    wpn = J(page, f"return document.querySelector('.tray .pgroup[data-tcat=\"equip\"]:not(.charcard) [data-sel^=\"weapon|\"]')?.dataset.sel")
    page.click(f'.tray [data-sel="{wpn}"]', position={'x': 10, 'y': 30}); page.click('#attackBtn'); page.wait_for_timeout(80)
    J(page, "Math.__r=Math.random; Math.random=()=>0.8"); page.click('#rollAtk'); page.wait_for_timeout(120); J(page, "Math.random=Math.__r")
    rb = J(page, "return [!!(G.atk&&G.atk.hit), [...document.querySelectorAll('#smiteRow [data-smite]')].map(b=>b.dataset.smite)]")
    page.click('.tray .pgroup[data-tcat="spells"] .plbl'); page.wait_for_selector('.modal.gallery')
    gb = J(page, "return [...document.querySelectorAll('#galStage [data-ga]')].map(b=>b.textContent)")
    page.keyboard.press('Escape')
    check(rb[0] and rb[1] == ['RNG-SPL-02'] and any('Ensnaring Strike on this hit' in b for b in gb), f"note 3: the Ranger's Ensnaring Strike (post-hit spell) is offered after a hit, in the roll result and in the Spells popup ({rb}, {gb})")
    J(page, "document.querySelector('#applyDmg,#missOk')?.click()"); page.wait_for_timeout(100)
    for _ in range(6):
        if not answer(): break
        page.wait_for_timeout(80)

    # ================= notes 5 + 7: grouped, slightly overlapping piles with centred names; type tints =================
    pal = turn('Aldric'); J(page, f"const h=A.byId('{pal}'); h.hand=['PAL-PWR-10','PAL-PWR-11','BAR-PWR-01']; A.renderTable();")
    gr = J(page, r"""const gs=[...document.querySelectorAll('.tray .tray-in>.pgroup')].filter(g=>!g.classList.contains('charcard'));
      const R=e=>e.getBoundingClientRect(); const o=gs.map(g=>{const c=[...g.querySelectorAll('.fan .fcard')].map(R), l=g.querySelector('.plbl'), lr=R(l), gr=R(g);
        return {cat:g.dataset.tcat, lbl:l.childNodes[0].textContent.trim(), centred:getComputedStyle(l).textAlign==='center', lblMid:Math.abs((lr.left+lr.right)/2-(gr.left+gr.right)/2), above:lr.bottom<=c[0].top+14,
          ov:c.length>1?(c[0].right-c[1].left)/c[0].width:null, bg:getComputedStyle(g).backgroundColor, lc:getComputedStyle(l).color, l:gr.left, r:gr.right}});
      const gaps=o.slice(1).map((x,i)=>Math.round(x.l-o[i].r));
      const oc=k=>{const e=document.querySelector('.tray .fcard.ty-'+k);return e?getComputedStyle(e).outlineColor:null};
      return {o, gaps, oc:{equip:oc('equip'),abil:oc('abil'),pu:oc('pu'),spell:oc('spell')}}""")
    clean(); page.screenshot(path=SHOTS + 'v1111-tray-groups.png')
    cats = [x['cat'] for x in gr['o']]
    check(cats == ['equip', 'abil', 'hand', 'spells'] and all(x['centred'] and x['above'] and x['lblMid'] < 4 for x in gr['o']) and [x['lbl'] for x in gr['o']] == ['Equipment', 'Abilities', 'Power-ups', 'Spells'],
          f"note 5: each card type is its own group with its name centred above it ({[(x['lbl'], round(x['lblMid'], 1)) for x in gr['o']]})")
    check(min(gr['gaps']) >= 16, f"note 5: clear space between the groups ({gr['gaps']} px)")
    ovs = [x['ov'] for x in gr['o'] if x['ov'] is not None]
    check(ovs and all(0.3 <= v <= 0.8 for v in ovs), f"note 5: cards inside a group overlap slightly like the mockup ({[round(v, 2) for v in ovs]} of a card width)")
    check(len(set(gr['oc'].values())) == 4 and None not in gr['oc'].values() and len({x['bg'] for x in gr['o']}) == 4 and len({x['lc'] for x in gr['o']}) == 4,
          f"note 7: Equipment, Abilities, Power-ups and Spells each have their own tint (card edges, group background, label) ({gr['oc']})")
    tints = {}
    for cat in ['equip', 'abil', 'hand', 'spells']:
        page.click(f'.tray .pgroup[data-tcat="{cat}"]:not(.charcard) .plbl'); page.wait_for_selector('.modal.gallery')
        if cat == 'equip': J(page, "document.querySelectorAll('.gal-th')[1]?.click()")
        tints[cat] = J(page, "const s=document.querySelector('#galStage');return [s.dataset.ty, getComputedStyle(s.querySelector('.gal-card')).boxShadow.split(') ')[0]+')', getComputedStyle(s.querySelector('.gal-info h2')).color]")
        if cat == 'spells': clean(); page.screenshot(path=SHOTS + 'v1111-tint-popup.png')
        page.keyboard.press('Escape')
    check([tints[c][0] for c in ['equip', 'abil', 'hand', 'spells']] == ['equip', 'abil', 'pu', 'spell'] and len({tints[c][1] for c in tints}) == 4 and
          all(tints[c][2] == gr['o'][i]['lc'] for i, c in enumerate(['equip', 'abil', 'hand', 'spells'])),
          f"note 7: the popups use the same tint per type as the tray ({tints})")
    J(page, "A.store.characters=A.store.characters.filter(c=>!String(c.id).startsWith('t111'));A.store.seats=[];localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));localStorage.removeItem('adventuresInc.legacyPool');")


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
        try: run_v1111(page, check, '/tmp/sm/', URL)
        except Exception as e: import traceback; traceback.print_exc(); fails.append('FAIL exception ' + str(e)[:300])
        print('\n'.join(notes + fails)); print('ERRORS:', errors or 'none'); print(f'{len(notes)} passed, {len(fails)} failed')
        b.close()
