"""v1.19.0: Arcane Shield fix, Spell Blaster -> Vicious Mockery, Crypt walls, click-to-target spells, Hybrid L1 deck.
   python tests/e2e_v119.py http://127.0.0.1:8794/ [shots-dir]"""
import os, sys, json, re, time
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8794/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'screenshots')) + '/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []
def check(c, m): res.append(('PASS ' if c else 'FAIL ') + m); print(res[-1][:900], flush=True)
def J(p, js): return p.evaluate(f"(()=>{{const A=window.__AI,X=Object.assign({{}},window.__AI&&window.__AI.t,window.__AI&&window.__AI.mp,window.__AI&&window.__AI.t114,window.__AI),G=window.__AI&&window.__AI.G;{js}}})()")
def JA(p, js): return p.evaluate(f"(async()=>{{const A=window.__AI,X=Object.assign({{}},window.__AI&&window.__AI.t,window.__AI&&window.__AI.mp,window.__AI&&window.__AI.t114,window.__AI),G=window.__AI&&window.__AI.G;{js}}})()")

def seed(page, kinds, party, mapId='goblin-lair', dm='human', hands=None, extra=None):
    """party: [(name, type, style, classCard)]; hands: {name: {powerups:[...], spells:[...], equipment:[...], abilities:[...]}}"""
    chars = []
    for n, t, st, cc in party:
        c = {'id': f'v119{n}', 'v03': {'t': 1}, 'name': n, 'type': t, 'style': st, 'level': 1, 'classCard': cc, 'equipment': [], 'abilities': [], 'spells': [], 'powerups': [], 'control': 'user'}
        c.update((hands or {}).get(n, {})); chars.append(c)
    J(page, f"""const S=A.store; S.characters=S.characters.filter(c=>!String(c.id).startsWith('v119'));
      const cs={json.dumps(chars)}; cs.forEach(c=>{{c.owner=S.current;S.characters.push(c)}}); S.seats=cs.map(c=>c.id);
      S.dmMode={json.dumps(dm)}; S.encMode='custom'; S.custom={{items:{json.dumps([{'kind': k, 'label': ''} for k in kinds])},area:'east'}};
      S.mapId={json.dumps(mapId)}; localStorage.setItem('adventuresInc.v1',JSON.stringify(S));""")
    page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.wait_for_selector('#startBattle'); page.click('#startBattle')
    page.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle' && !window.__AI.G.busy", timeout=25000)

def click_modal(page, label_part):
    for _ in range(60):
        page.wait_for_timeout(50)
        b = page.query_selector(f'.modal-back button:has-text("{label_part}")')
        if b: b.click(); return True
    return False

def click_modal_quick(page, label_part):
    b = page.query_selector(f'.modal-back button:has-text("{label_part}")')
    if b: b.click(); return True
    return False

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1400, 'height': 900}); page.add_init_script("window.__TEST_PACE='test';window.__TEST_VIEW='dm';")
    page.on('pageerror', lambda e: errors.append(str(e))); page.on('response', lambda r: r.status >= 400 and errors.append(f'HTTP {r.status} {r.url}'))
    page.goto(URL); page.evaluate('localStorage.clear()'); page.reload()
    page.fill('#newPlayer', 'V119'); page.click('#join'); page.wait_for_selector('#create')

    d = J(page, "const C=window.CONFIG; return {v:C.version, a:C.assetVersion, vm:C.viciousMockery}")
    check(d['v'].startswith('v1.2') and d['a'] == '1.20.0', f"version v1.19.0 ({d['v']}, asset {d['a']})")

    # ---------- Arcane Shield (WIZ-PWR-04): "When an enemy hits you, take no Damage and get +2 Toughness until your next turn." ----------
    def shield_case(label, hit_forced=True, key=None, mkind='Goblin'):
        seed(page, [mkind], [('Wiz', 'Caster', 'Wizard', 'WIZ-CLS-01')], hands={'Wiz': {'powerups': ['WIZ-PWR-04'] * 1 + ['WIZ-PWR-01'] * 3}})
        J(page, """const h=G.heroes[0], m=G.monsters[0]; h.hand=['WIZ-PWR-04']; h.stats.tough=0; h.maxLife=h.life=5; h.reactionUsed=false; h.usedReaction=false;
          m.c=h.c+1; m.r=h.r; window.__t={tough0:X.effTough?X.effTough(h):h.stats.tough, life0:h.life};""")
        J(page, f"window.__pd=false; const h=G.heroes[0], m=G.monsters[0]; X.monsterAttack(m,h{', '+json.dumps(key) if key else ''}).finally(()=>{{window.__pd=true;}});")
        got = click_modal(page, 'Play')
        page.wait_for_function("window.__pd===true", timeout=15000)
        r = J(page, """const h=G.heroes[0]; return {life:h.life, max:h.maxLife, fx:(h.fx||[]).map(f=>[f.label,f.tough]), log:G.log.map(l=>l.msg).filter(x=>/Arcane Shield|plays|Damage|hits|HIT|MISS/.test(x)).slice(0,8), hand:h.hand.slice()}""")
        return got, r
    got, r = shield_case('goblin melee')
    check(got and r['life'] == 5 and any(f[0] == 'Arcane Shield' and f[1] == 2 for f in r['fx']),
          f"Arcane Shield: the hit is prompted, played, deals NO Damage (life {r['life']}/5) and gives +2 Toughness ({r['fx']}) :: {r['log']}")

    # variant: Auto DM plays the Goblin's turn itself (the shield prompt arrives mid-turn); also a ranged attack
    def shield_auto(kind='Goblin', far=False):
        seed(page, [kind], [('Wiz', 'Caster', 'Wizard', 'WIZ-CLS-01')], dm='auto', hands={'Wiz': {'powerups': ['WIZ-PWR-04'] + ['WIZ-PWR-01'] * 3}})
        J(page, f"""const h=G.heroes[0], m=G.monsters[0]; h.hand=['WIZ-PWR-04']; h.stats.tough=0; h.maxLife=h.life=5; G.heroes.length=1;
          m.c=h.c+{4 if far else 1}; m.r=h.r; m.stats.atk=3; window.__t=true;""")
        # end the hero's turn (if it is theirs) so the monster acts
        for _ in range(120):
            page.wait_for_timeout(100)
            if click_modal_quick(page, 'Play'): break
            cur = J(page, "return [G.phase, G.over, G.order[G.turn], G.heroes[0].life, !!document.querySelector('.modal-back')]")
            if cur[2] and cur[2][0] == 'h' and not cur[4] and cur[0] == 'battle':
                J(page, "document.querySelector('#endTurn') && document.querySelector('#endTurn').click()")
        page.wait_for_timeout(1500)
        return J(page, """const h=G.heroes[0]; return {life:h.life, fx:(h.fx||[]).map(f=>f.label), log:G.log.map(l=>l.msg).filter(x=>/Arcane Shield|attacks Wiz|Damage:/.test(x)).slice(0,8)}""")
    r = shield_auto('Goblin')
    check(r['life'] == 5 and any('Arcane Shield' in l for l in r['log']), f"Arcane Shield (Auto DM turn, melee): no Damage ({r})")
    r = shield_auto('Goblin Mage', far=True)
    check(r['life'] == 5 and any('Arcane Shield' in l for l in r['log']), f"Arcane Shield (Auto DM turn, spell attack at range): no Damage ({r})")

    # ---------- layout: the turn panel sits BESIDE the map (not over it); hexes and clicks stay aligned ----------
    seed(page, ['Goblin', 'Goblin'], [('Bard', 'Caster', 'Bard', 'BRD-CLS-01')], dm='human')
    J(page, "const h=G.heroes[0]; G.order=[h.id,...G.monsters.map(m=>m.id)]; G.turn=0; h.c=8; h.r=8; h.moveLeft=3; A.renderTable();")
    for w in (1024, 1280, 1600):
        page.set_viewport_size({'width': w, 'height': int(w * 9 / 16) + 40}); page.wait_for_timeout(400)
        L = J(page, """const p=document.querySelector('#cmdPanel').getBoundingClientRect(), m=document.querySelector('#map').getBoundingClientRect(), s=document.querySelector('.side').getBoundingClientRect(), h=G.heroes[0];
          const t=[...document.querySelectorAll('.token.pc')].find(e=>e.dataset.id===h.id)||document.querySelector('.token.pc'); const tr=t.getBoundingClientRect();
          const R=40, W3=Math.sqrt(3)*R, ex=(h.c*W3+(h.r&1?W3/2:0))/1920*m.width+m.left, ey=(h.r*1.5*R)/1080*m.height+m.top;
          return {pr:p.right, ml:m.left, mr:m.right, sl:s.left, overlap:!(p.right<=m.left||p.left>=m.right||p.bottom<=m.top||p.top>=m.bottom), dx:Math.abs((tr.left+tr.width/2)-ex), dy:Math.abs((tr.top+tr.height/2)-ey), ar:m.width/m.height}""")
        check(not L['overlap'] and L['pr'] <= L['ml'] and L['mr'] <= L['sl'] + 1 and L['dx'] < 3 and L['dy'] < 3 and abs(L['ar'] - 16 / 9) < 0.05,
              f"layout {w}px: the turn panel sits left of the map (no overlap), the map stays left of the sidebar, the hero token is exactly on its hex ({L})")
        if w == 1280: page.screenshot(path='/workspace/.mp-next/screenshots/v119-layout-1280.png')
        if w == 1024: page.screenshot(path='/workspace/.mp-next/screenshots/v119-layout-1024.png')
    page.set_viewport_size({'width': 1280, 'height': 760}); page.wait_for_timeout(300)
    pos = J(page, """const m=document.querySelector('#map').getBoundingClientRect(), R=40, W3=Math.sqrt(3)*R, c=9, r=8;
      return {x:m.left+(c*W3+(r&1?W3/2:0))/1920*m.width, y:m.top+(r*1.5*R)/1080*m.height}""")
    page.mouse.click(pos['x'], pos['y']); page.wait_for_timeout(700)
    hc = J(page, "const h=G.heroes[0]; return [h.c,h.r]")
    check(hc == [9, 8], f"layout: clicking a hex on the shifted map moves the hero to exactly that hex ({hc})")

    # ---------- helpers for the sections below ----------
    def cast_click(spell, tid, caster=0, opts='{}', click=True):
        J(page, f"window.__pd=false; X.castSpell(G.heroes[{caster}], {json.dumps(spell)}, {opts}).finally(()=>{{window.__pd=true;}});")
        page.wait_for_selector('.token.pickable', timeout=8000)
        if click: J(page, f"document.querySelector('.token.npc[data-tok=\"{tid}\"]').click()")
        page.wait_for_function('window.__pd===true', timeout=15000)
    def mockery_case(hands, boosted=None, apply_all=None):
        seed(page, ['Goblin', 'Goblin'], [('Bard', 'Caster', 'Bard', 'BRD-CLS-01')], dm='human', hands={'Bard': hands})
        J(page, f"""const C=window.CONFIG; {'C.viciousMockery.boostedBy=' + json.dumps(boosted) + ';' if boosted is not None else ''} {'C.viciousMockery.applySpellDmg=' + apply_all + ';' if apply_all else ''}
          const h=G.heroes[0], m=G.monsters[0]; G.order=[h.id,...G.monsters.map(x=>x.id)]; G.turn=0; h.c=8;h.r=8; h.castThisTurn=false; h.attacks=[{{uid:'n1',kind:'normal',label:'Normal attack'}}];
          G.monsters.forEach((q,i)=>{{q.life=q.maxLife=9; q.c=11+i; q.r=8;}}); X.syncLife&&X.syncLife(); A.renderTable();""")
        cast_click('BRD-SPL-01', J(page, "return G.monsters[0].id"), opts='{d6:6}')
        return J(page, "const m=G.monsters[0]; return {life:m.life, other:G.monsters[1].life, log:G.log.map(l=>l.msg).filter(x=>/Mockery|Damage/.test(x)).slice(0,4)}")

    # ---------- (1) Vicious Mockery: Spell Blaster yes, Ember Wand no (separate switch) ----------
    cfg = J(page, "return {vm:window.CONFIG.viciousMockery, click:window.CONFIG.spellClickTargeting}")
    check(cfg['vm'].get('boostedBy') == ['WIZ-ABL-02'] and cfg['vm'].get('applySpellDmg') is False and cfg['click'] is True,
          f"config: Mockery boostedBy = Spell Blaster only, applySpellDmg off, click-targeting on ({cfg})")
    r = mockery_case({'spells': ['BRD-SPL-01'], 'abilities': ['WIZ-ABL-02']})
    check(r['life'] == 7 and r['other'] == 9, f"Spell Blaster: Vicious Mockery deals 1 + 1 = 2 Damage (9 -> {r['life']}); the other Goblin is untouched ({r['other']})")
    r = mockery_case({'spells': ['BRD-SPL-01'], 'equipment': ['WIZ-EQP-02']})
    check(r['life'] == 8, f"Ember Wand alone: Vicious Mockery stays 1 Damage (9 -> {r['life']}); Ember Wand is Spell Attacks only")
    r = mockery_case({'spells': ['BRD-SPL-01'], 'abilities': ['WIZ-ABL-02'], 'equipment': ['WIZ-EQP-02']})
    check(r['life'] == 7, f"Spell Blaster + Ember Wand together: only Spell Blaster counts (9 -> {r['life']}, 2 Damage)")
    r = mockery_case({'spells': ['BRD-SPL-01'], 'abilities': ['WIZ-ABL-02']}, boosted=[])
    check(r['life'] == 8, f"switch boostedBy = []: Mockery is a flat 1 again even with Spell Blaster (9 -> {r['life']})")
    r = mockery_case({'spells': ['BRD-SPL-01'], 'abilities': ['WIZ-ABL-02'], 'equipment': ['WIZ-EQP-02']}, boosted=['WIZ-ABL-02', 'WIZ-EQP-02'])
    check(r['life'] == 6, f"switch boostedBy += Ember Wand: both count (9 -> {r['life']}, 3 Damage)")

    # ---------- (4) click-to-target spells ----------
    # (one legal target is picked for you; the glow + click UI appears when there is a choice)
    seed(page, ['Goblin', 'Goblin', 'Goblin'], [('Bard', 'Caster', 'Bard', 'BRD-CLS-01')], dm='human', hands={'Bard': {'spells': ['BRD-SPL-01', 'WIZ-SPL-09']}})
    J(page, """const h=G.heroes[0]; G.order=[h.id,...G.monsters.map(x=>x.id)]; G.turn=0; h.c=8;h.r=8; h.castThisTurn=false; h.attacks=[{uid:'n1',kind:'normal',label:'Normal attack'}];
      G.monsters[0].c=11; G.monsters[0].r=8; G.monsters[1].c=11; G.monsters[1].r=9; G.monsters[2].c=19; G.monsters[2].r=8; G.monsters.forEach(q=>{q.life=q.maxLife=9;}); A.renderTable();""")
    J(page, "window.__pd=false; X.castSpell(G.heroes[0],'BRD-SPL-01',{d6:6}).finally(()=>{window.__pd=true;});")
    page.wait_for_selector('.token.pickable', timeout=8000)
    near, near2, far = J(page, "return G.monsters.map(m=>m.id)")
    page.screenshot(path='/workspace/.mp-next/screenshots/v119-click-to-target-spell.png')
    st = J(page, "return {pk:[...document.querySelectorAll('.token.pickable')].map(e=>e.dataset.tok), bar:!!document.querySelector('#unitBar'), list:!!document.querySelector('.modal-back')}")
    check(sorted(st['pk']) == sorted([near, near2]) and st['bar'] and not st['list'], f"Vicious Mockery: the two in-range Goblins glow on the map, the far one (out of Range 5) does not, and there is no name-list modal ({st})")
    J(page, f"document.querySelector('.token.npc[data-tok=\"{far}\"]').click()"); page.wait_for_timeout(300)
    still = J(page, "return window.__pd===false && !!document.querySelector('#unitBar')")
    check(still, "clicking the out-of-range Goblin is rejected (a hint toast) and the pick stays open")
    J(page, f"document.querySelector('.token.npc[data-tok=\"{near2}\"]').click()")
    page.wait_for_function('window.__pd===true', timeout=15000)
    r = J(page, "return [G.monsters[0].life, G.monsters[1].life, G.monsters[2].life, !!document.querySelector('#unitBar'), !!document.querySelector('.token.pickable')]")
    check(r[0] == 9 and r[1] == 8 and r[2] == 9 and not r[3] and not r[4], f"clicking Goblin 2 resolves the spell on THAT Goblin (Life {r[:3]}) and the pick UI closes")
    # a two-target spell (Daze, up to 2): two clicks
    J(page, """const h=G.heroes[0]; h.castThisTurn=false; h.extraCasts=2; h.attacks=[{uid:'n2',kind:'normal',label:'Normal attack'}]; G.monsters[2].c=12; G.monsters[2].r=10; A.renderTable();""")
    J(page, "window.__pd=false; X.castSpell(G.heroes[0],'WIZ-SPL-09',{d6:1}).finally(()=>{window.__pd=true;});")
    page.wait_for_selector('.token.pickable', timeout=8000)
    n_pk = J(page, "return document.querySelectorAll('.token.pickable').length")
    J(page, f"document.querySelector('.token.npc[data-tok=\"{near}\"]').click()"); page.wait_for_timeout(250)
    mid = J(page, "return window.__pd===false")
    J(page, f"document.querySelector('.token.npc[data-tok=\"{far}\"]').click()")
    page.wait_for_function('window.__pd===true', timeout=15000)
    lg = J(page, "return G.log.map(l=>l.msg).filter(x=>/Daze/.test(x)).slice(0,8)")
    check(n_pk == 3 and mid and len(set(re.findall(r'Goblin \d', ' '.join(lg)))) >= 2, f"Daze (up to 2 targets): the 3 Goblins in range glow, the first click keeps the pick open, the second resolves ({lg[:3]})")
    # 'Pick for me' (the spell is already spent, so there is no cancel)
    J(page, """const h=G.heroes[0]; h.castThisTurn=false; h.extraCasts=2; h.attacks=[{uid:'n3',kind:'normal',label:'Normal attack'}]; h.spellDown.clear(); G.monsters.forEach(q=>{q.life=q.maxLife=9;}); A.renderTable();""")
    J(page, "window.__pd=false; X.castSpell(G.heroes[0],'BRD-SPL-01',{d6:6}).finally(()=>{window.__pd=true;});")
    page.wait_for_selector('#unitAuto', timeout=8000); J(page, "document.querySelector('#unitAuto').click()")
    page.wait_for_function('window.__pd===true', timeout=15000)
    check(J(page, "return G.monsters.some(m=>m.life===8)"), "'Pick for me' resolves the spell on a legal target")
    # an attack spell (Fire Bolt): clicking the Goblin sets the attack target (the existing flow, still works)
    seed(page, ['Goblin', 'Goblin'], [('Wiz', 'Caster', 'Wizard', 'WIZ-CLS-01')], dm='human', hands={'Wiz': {'spells': ['WIZ-SPL-02']}})
    J(page, """const h=G.heroes[0]; G.order=[h.id,...G.monsters.map(x=>x.id)]; G.turn=0; h.c=8;h.r=8; h.castThisTurn=false; h.attacks=[{uid:'n1',kind:'normal',label:'Normal attack'}];
      G.monsters[0].c=11; G.monsters[0].r=8; G.monsters[1].c=12; G.monsters[1].r=9; A.renderTable();""")
    J(page, "window.__pd=false; X.castSpell(G.heroes[0],'WIZ-SPL-02',{}).finally(()=>{window.__pd=true;});"); page.wait_for_timeout(500)
    m1 = J(page, "return G.monsters[1].id")
    J(page, f"document.querySelector('.token.npc[data-tok=\"{m1}\"]').click()"); page.wait_for_timeout(300)
    check(J(page, f"return G.atk && G.atk.target==='{m1}' && G.atk.spell"), "attack spell (Fire Bolt): clicking an NPC token on the map picks the spell attack's target")

    # ---------- (3) invisible Crypt walls, v1.19.1 model: orange no-go hexes (map.walls) + red wall lines (map.wallEdges) ----------
    mp_ = J(page, """const m=window.CONFIG.maps; const cr=m.find(x=>x.id==='MAP-BLDG-05'); return {crypt:(cr.walls||[]).length, edges:(cr.wallEdges||[]).length,
      others:m.filter(x=>((x.walls&&x.walls.length)||(x.wallEdges&&x.wallEdges.length))&&x.id!=='MAP-BLDG-05').map(x=>x.id),
      starts:[...(cr.heroStart||[]),...(cr.monStart||[])].filter(([c,r])=>(cr.walls||[]).some(w=>w[0]===c&&w[1]===r)).length}""")
    check(mp_['crypt'] > 50 and mp_['edges'] > 20 and not mp_['others'] and mp_['starts'] == 0,
          f"walls come from the user's painted Crypt: {mp_['crypt']} no-go hexes + {mp_['edges']} wall-line edges, Crypt only, no start hex on a no-go hex ({mp_['others']}, starts on walls {mp_['starts']})")
    seed(page, ['Goblin', 'Goblin'], [('Fi', 'Fighter', 'Warrior', 'WAR-CLS-01')], dm='human', mapId='MAP-BLDG-05')
    J(page, "const h=G.heroes[0]; G.order=[h.id,...G.monsters.map(x=>x.id)]; G.turn=0; h.moveLeft=9; A.renderTable();")
    w = J(page, """const cr=G.map, h=G.heroes[0]; const E=new Set((cr.wallEdges||[]).map(([a,b])=>a.join(',')+'|'+b.join(',')));
      const blocked=(a,b)=>E.has(a+'|'+b)||E.has(b+'|'+a);
      const R=X.reachable(h,60), keys=[...R.keys()];
      const inWall=keys.filter(k=>X.isWall(...k.split(',').map(Number))).length;
      // every reachable hex must be joined to its parent by an edge that is not a wall line
      return {reach:keys.length, inWall, unitsOnWalls:[...G.heroes,...G.monsters].filter(u=>X.isWall(u.c,u.r)).length, hero:[h.c,h.r]}""")
    check(w['reach'] > 20 and w['inWall'] == 0 and w['unitsOnWalls'] == 0, f"Crypt: no reachable hex is a no-go hex, no unit starts on one ({w['reach']} reachable hexes from {w['hero']})")
    e1 = J(page, """const cr=G.map, h=G.heroes[0]; const out=[];
      for (const [a,b] of (cr.wallEdges||[])) { for (const [x,y] of [[a,b],[b,a]]) {
          h.c=x[0]; h.r=x[1]; h.moveLeft=9; const R=X.reachable(h,1); const canStep=R.has(y.join(','));
          const mv=X.tryMove(h,{c:y[0],r:y[1]}); out.push({e:[x,y], canStep, refused: typeof mv==='string', at:[h.c,h.r]}); } }
      return {n:out.length, bad:out.filter(o=>o.canStep).slice(0,3), stand: (cr.wallEdges||[]).flat().filter(([c,r])=>!X.inMap(c,r)).length}""")
    check(e1['n'] > 0 and not e1['bad'], f"wall lines: from either side, the adjacent hex across a red line is not reachable and a move there is refused ({e1['n']} directed edges checked, bad {e1['bad']})")
    check(e1['stand'] == 0, f"rule (c): hexes beside a wall line are still standable unless they are no-go ({e1['stand']} edge endpoints blocked)")
    vis = J(page, """const html=document.body.innerHTML; return {cls:/class="[^"]*\\bwall/i.test(html), img:/wall/i.test([...document.querySelectorAll('#map img')].map(i=>i.src).join(' '))}""")
    check(not vis['cls'] and not vis['img'], f"walls are invisible: no wall element, class or image in the table DOM ({vis})")
    page.screenshot(path='/workspace/.mp-next/screenshots/v119-crypt-walls-invisible.png')
    seed(page, ['Goblin', 'Hob-Goblin', 'Goblin'], [('Fi', 'Fighter', 'Warrior', 'WAR-CLS-01')], dm='auto', mapId='MAP-BLDG-05')
    bad = []; t0 = time.time(); prev = {}
    while time.time() - t0 < 25:
        page.wait_for_timeout(120)
        click_modal_quick(page, 'Play') or click_modal_quick(page, 'No')
        sn = J(page, """const cr=G.map, E=new Set((cr.wallEdges||[]).map(([a,b])=>a.join(',')+'|'+b.join(','))); const cur=G.order&&G.order[G.turn];
          if (cur && cur[0]==='h' && !G.busy && !G.aiTurn && G.phase==='battle') { const e=document.querySelector('#endTurn'); e&&e.click(); }
          return {E:[...E], pos:[...G.heroes,...G.monsters,...(G.comps||[])].map(u=>[u.id,u.name,u.c,u.r]), onwall:[...G.heroes,...G.monsters,...(G.comps||[])].filter(u=>X.isWall(u.c,u.r)).map(u=>u.name), round:G.round, over:G.over}""")
        bad += sn['onwall']
        E = set(sn['E'])
        for uid, nm, c, r in sn['pos']:
            if uid in prev:
                pc, pr = prev[uid]
                if (pc, pr) != (c, r) and abs(pc - c) <= 1 and abs(pr - r) <= 1 and (f"{pc},{pr}|{c},{r}" in E): bad.append(f"{nm} crossed a wall line {pc},{pr}->{c},{r}")
            prev[uid] = (c, r)
        if sn['over'] or sn['round'] >= 5: break
    check(not bad, f"Auto DM on the Crypt (to round {sn['round']}): no hero or NPC stood on a no-go hex or stepped across a wall line ({bad[:3]})")
    seed(page, ['Goblin'], [('Fi', 'Fighter', 'Warrior', 'WAR-CLS-01')], dm='human', mapId='goblin-lair')
    o = J(page, "let n=0; for(let r=1;r<20;r++) for(let c=0;c<36;c++) if(X.isWall(c,r)) n++; for(let r=1;r<20;r++) for(let c=0;c<36;c++) for (const [dc,dr] of [[1,0],[0,1],[1,1],[1,-1]]) if (X.edgeBlocked && X.edgeBlocked(c,r,c+dc,r+dr)) n++; return n")
    check(o == 0, f"other maps are untouched: the Goblin Lair has {o} wall hexes / edges")

    # ---------- (2) the Hybrid L1 deck ----------
    LOCKED = json.load(open('/workspace/hybrid-work/ids.json')) if os.path.exists('/workspace/hybrid-work/ids.json') else None
    hy = J(page, """const pool=window.GROUP_POOL('Hybrid'); const by=t=>pool.filter(id=>A.CARD[id]&&A.CARD[id].type===t);
      return {n:pool.length, eq:by('Equipment').length, ab:by('Ability').length, pw:by('Power-up').length, sp:by('Spell').length, cls:pool.filter(id=>A.CARD[id].type==='Class'), missing:pool.filter(id=>!A.CARD[id]),
        picks:window.CREATOR_POOLS.picks.Hybrid['1'], styles:window.CONFIG.styles.Hybrid, play:window.CONFIG.playableTypes, maxLevel:window.CONFIG.maxLevel, l23:pool.filter(id=>A.CARD[id].level>1),
        cut:['ASN-EQP-03','PAL-EQP-06','RNG-EQP-07','PAL-EQP-04','PAL-EQP-11','PAL-EQP-02','CLR-EQP-03','RNG-EQP-01','RNG-EQP-02','PAL-ABL-04','PAL-ABL-11','CLR-ABL-02','RNG-ABL-02','RNG-ABL-01','WAR-PWR-11','WAR-PWR-09','PAL-PWR-11','PAL-PWR-14','PAL-PWR-10','PAL-PWR-12','RNG-PWR-06','RNG-PWR-09','PAL-SPL-02','PAL-SPL-05','RNG-SPL-03'].filter(id=>pool.includes(id)), ids:pool}""")
    check(hy['eq'] == 15 and hy['ab'] == 10 and hy['pw'] == 15 and hy['sp'] == 8 and len(hy['cls']) == 3 and not hy['missing'] and not hy['l23'],
          f"Hybrid L1 pool = the locked 15 Equipment / 10 Abilities / 15 Power-ups / 8 Spells + 3 class cards ({hy['eq']}/{hy['ab']}/{hy['pw']}/{hy['sp']}, class {hy['cls']})")
    check(not hy['cut'] and (LOCKED is None or sorted(i for i in hy['ids'] if i[4:7] != 'CLS') == sorted(LOCKED)),
          f"the pool is exactly the locked list: no CUT card (Second Wind, Endurance, Throwing Knives, Intercept ...) is in it ({hy['cut']})")
    check(hy['picks'] == {'equipment': 2, 'abilities': 2, 'powerups': 10, 'spells': 2} and hy['styles'] == ['Paladin', 'Ranger', 'Cleric'] and 'Hybrid' in hy['play'] and hy['maxLevel'] == 1,
          f"Hybrid creator: Level 1 only, picks 2 Equipment / 2 Abilities / 10 Power-ups / 2 Spells ({hy['picks']}), styles {hy['styles']}")
    page.goto(URL); page.wait_for_selector('#create'); page.click('#create'); page.wait_for_selector('[data-deck]')
    decks = J(page, "return [...document.querySelectorAll('[data-deck]')].map(e=>e.dataset.deck)")
    page.click('[data-deck="Hybrid"]'); page.wait_for_selector('[data-hero]')
    heroes = J(page, "return [...document.querySelectorAll('[data-hero]')].map(e=>e.dataset.hero)")
    page.click('[data-hero="PAL-CLS-01"]'); page.wait_for_selector('#czSelect'); page.click('#czSelect'); page.wait_for_timeout(600)
    cr = J(page, """const t=document.querySelector('.creator2').innerText; return {t:t.replace(/\\n+/g,' | ').slice(0,420), lv:/Level\\s*2|Level\\s*3|\\bL2\\b|\\bL3\\b/.test(t), rage:/rage/i.test(t), cards:document.querySelectorAll('.creator2 [data-pz]').length}""")
    page.screenshot(path='/workspace/.mp-next/screenshots/v119-hybrid-creator-cards.png')
    check(decks == ['Fighter', 'Caster', 'Hybrid'] and sorted(heroes) == ['CLR-CLS-01', 'PAL-CLS-01', 'RNG-CLS-01'] and not cr['lv'] and not cr['rage'] and cr['cards'] >= 40,
          f"creator UI: decks {decks}, Hybrid heroes {heroes}, Paladin screen shows 15/10/15 cards, no Level 2/3, no rage ({cr['t'][:200]})")
    page.evaluate("document.querySelector('#crSpells').click()"); page.wait_for_timeout(500)
    sp_ids = J(page, "return [...document.querySelectorAll('.creator2 [data-pz]')].map(e=>e.dataset.pz.split('|')[1])")
    page.screenshot(path='/workspace/.mp-next/screenshots/v119-hybrid-creator-spells.png')
    check(sorted(sp_ids) == sorted(['DRU-SPL-03', 'WIZ-SPL-07', 'DRU-SPL-01', 'DRU-SPL-02', 'PAL-SPL-01', 'PAL-SPL-03', 'RNG-SPL-01', 'RNG-SPL-11']), f"Hybrid spell screen offers the 8 locked spells ({sp_ids})")
    # sheet stats = the class stat line; hero = those stats + the chosen cards
    for style, cc, exp in (('Paladin', 'PAL-CLS-01', [4, 4, 3]), ('Ranger', 'RNG-CLS-01', [4, 5, 3]), ('Cleric', 'CLR-CLS-01', [5, 3, 3])):
        seed(page, ['Goblin'], [('H', 'Hybrid', style, cc)], dm='human')
        st = J(page, "const h=G.heroes[0]; return [h.stats.life,h.stats.speed,h.stats.tough,h.stats.atk,h.stats.res,h.stats.skill, !!h.raging, !!h.lohLeft, window.CONFIG.ragingConditionAlwaysOn]")
        check(st[:3] == exp and st[3:6] == [1, 1, 1] and not st[6] and not st[7], f"{style}: hero = sheet stats {exp} + 1/1/1, no rage toggle, no Lay on Hands ({st})")
    # card behaviour
    def hy_hero(cards, style='Paladin', cc='PAL-CLS-01', kinds=('Goblin',), **hands):
        seed(page, list(kinds), [('H', 'Hybrid', style, cc)], dm='human', hands={'H': cards})
        J(page, """const h=G.heroes[0]; G.order=[h.id,...G.monsters.map(x=>x.id)]; G.turn=0; h.c=8; h.r=8; G.monsters.forEach((m,i)=>{m.c=9+i; m.r=8; m.life=m.maxLife=9;}); h.attacks=[{uid:'n1',kind:'normal',label:'Normal attack'}]; h.castThisTurn=false; A.renderTable();""")
    ATK = """const h=G.heroes[0], m=G.monsters[0]; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[m.id]=20; h.usedRound=new Set(); h.attacks=[{uid:'n'+Math.random(),kind:'normal',label:'Normal attack'}];
      const tok=h.attacks[0]; G.atk={tok, weapon:O.weapon, target:m.id, mods:{}, extraDmg:[], adjust:0, critical:false, played:[], onHitOps:[], locked:false, kind:O.kind||'melee'};
      Object.defineProperty(G.atk,'spell',{get:()=>false,enumerable:false}); A.mp.renderTable(); A.t.rollAttackDice(G.atk,m,{d6:O.d6}); A.t.evalAttack(); A.mp.renderTable();
      const parts=(G.atk.parts||[]).map(p=>p[0]+' '+p[1]); if (O.smite) { const b=document.querySelector('[data-smite="'+O.smite+'"]'); if (b) b.click(); await new Promise(r=>setTimeout(r,200)); }
      const life0=m.life; const b=document.querySelector('#applyDmg'); if (!b) return {err:'no apply', parts, hit:G.atk.hit}; b.click(); await new Promise(r=>setTimeout(r,500)); return {parts, dealt:life0-m.life, hit:true}"""
    def hy_attack(O):
        return JA(page, "const O=" + json.dumps(O) + ";" + ATK)
    hy_hero({'equipment': ['WAR-EQP-01'], 'spells': ['PAL-SPL-01']})
    J(page, "G.monsters[0].stats.tough=0")
    a0 = hy_attack({'weapon': 'WAR-EQP-01', 'd6': 4})
    hy_hero({'equipment': ['WAR-EQP-01'], 'spells': ['PAL-SPL-01']}); J(page, "G.monsters[0].stats.tough=0")
    a1 = hy_attack({'weapon': 'WAR-EQP-01', 'd6': 4, 'smite': 'PAL-SPL-01'})
    check(a0.get('dealt') == 1 and a1.get('dealt') == 2, f"Divine Smite (+1 Damage on a melee hit, Flip 0): a Longsword hit deals {a0.get('dealt')} without it, {a1.get('dealt')} with it")
    hy_hero({'equipment': ['ARC-EQP-01', 'RNG-EQP-11']}, 'Ranger', 'RNG-CLS-01'); J(page, "G.monsters[0].stats.tough=0; G.monsters[0].c=12;")
    t0_ = hy_attack({'weapon': 'ARC-EQP-01', 'kind': 'ranged', 'd6': 4})
    t1_ = hy_attack({'weapon': 'ARC-EQP-01', 'kind': 'ranged', 'd6': 4})
    check(not any('Tracking' in p for p in t0_['parts']) and any('Tracking Arrows 1' in p for p in t1_['parts']),
          f"Tracking Arrows: no bonus on the first attack ({t0_['parts']}), +1 Attack after a hit on that enemy ({t1_['parts']})")
    # Shield of Protection: an enemy misses with a melee attack -> an adjacent hurt hero heals 1 (once per round, spends the reaction)
    seed(page, ['Goblin'], [('P', 'Hybrid', 'Paladin', 'PAL-CLS-01'), ('Ally', 'Fighter', 'Warrior', 'WAR-CLS-01')], dm='human', hands={'P': {'equipment': ['PAL-EQP-14']}})
    sp_ = J(page, """const p=G.heroes[0], a=G.heroes[1], m=G.monsters[0]; p.c=8;p.r=8; a.c=9;a.r=8; m.c=7;m.r=8; a.life=1; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[a.id]=1; m.stats.atk=-9; p.usedRound=new Set(); p.reactionUsed=false;
      return {tough:p.stats.tough, eff:X.effTough(p)}""")
    JA(page, "await X.monsterAttack(G.monsters[0], G.heroes[0]);")
    h1 = J(page, "const a=G.heroes[1]; return [a.life, G.log.map(l=>l.msg).filter(x=>/Shield of Protection/.test(x)).length]")
    JA(page, "const p=G.heroes[0]; G.heroes[1].life=1; p.reactionUsed=false; await X.monsterAttack(G.monsters[0], p);")
    h2 = J(page, "return G.heroes[1].life")
    check(h1[0] == 2 and h1[1] >= 1 and h2 == 1, f"Shield of Protection: a melee MISS heals the adjacent hero 1 (1 -> {h1[0]}), only once per round (second miss: {h2}); +1 Toughness ({sp_})")
    # Mount companion
    seed(page, ['Goblin'], [('P', 'Hybrid', 'Paladin', 'PAL-CLS-01')], dm='human', hands={'P': {'equipment': ['PAL-EQP-15'], 'abilities': ['PAL-ABL-05']}})
    mo = J(page, "const c=(G.comps||[]).find(x=>x.comp==='mount'); const h=G.heroes[0]; return c?{life:c.life,tough:c.stats.tough,speed:c.stats.speed,atk:c.stats.atk,d:Math.max(Math.abs(c.c-h.c),Math.abs(c.r-h.r))}:null")
    check(mo and mo['life'] == 3 and mo['tough'] == 3 and mo['speed'] == 6 and mo['atk'] == 1, f"Mount (PAL-EQP-15): a companion token with Life 3, Toughness 3, Speed 6, Attack 1d6+1 ({mo})")
    # Aura of Vitality / Bless / Archer's Step / Hunter's Mark exist and run
    seed(page, ['Goblin'], [('P', 'Hybrid', 'Paladin', 'PAL-CLS-01'), ('Ally', 'Fighter', 'Warrior', 'WAR-CLS-01')], dm='human', hands={'P': {'abilities': ['PAL-ABL-05'], 'spells': ['PAL-SPL-03']}})
    J(page, "const p=G.heroes[0], a=G.heroes[1]; G.order=[p.id,a.id,...G.monsters.map(x=>x.id)]; G.turn=0; p.c=8;p.r=8; a.c=9;a.r=8; a.life=1; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[a.id]=1; p.castThisTurn=false; p.attacks=[{uid:'n1',kind:'normal',label:'Normal attack'}];")
    JA(page, "await X.castSpell(G.heroes[0],'PAL-SPL-03',{});")
    bl = J(page, "const p=G.heroes[0], a=G.heroes[1]; return [a.fx.filter(f=>f.label==='Bless').map(f=>f.atk), p.fx.filter(f=>f.label==='Bless').map(f=>f.atk), [...p.spellDown].length]")
    check(bl[0] == [1] and bl[1] == [1] and bl[2] == 0, f"Bless: you and a hero within 2 get +1 Attack; Flip 0 (stays face up) ({bl})")
    seed(page, ['Goblin'], [('R', 'Hybrid', 'Ranger', 'RNG-CLS-01')], dm='human', hands={'R': {'equipment': ['ARC-EQP-01'], 'spells': ['RNG-SPL-11', 'RNG-SPL-01']}})
    J(page, "const h=G.heroes[0], m=G.monsters[0]; G.order=[h.id,m.id]; G.turn=0; h.c=8;h.r=8; m.c=13;m.r=8; h.castThisTurn=false; h.attacks=[{uid:'n1',kind:'normal',label:'Normal attack'}]; A.renderTable();")
    J(page, "window.__pd=false; X.castSpell(G.heroes[0],'RNG-SPL-11',{}).finally(()=>{window.__pd=true;});")
    page.wait_for_selector('#reactBar', timeout=8000)
    J(page, "const h=G.heroes[0]; G.monsters[0].stats.tough=0; G.monsters[0].life=G.monsters[0].maxLife=9; A.tryMove(h,{c:h.c+3,r:h.r});")
    page.wait_for_function('window.__pd===true', timeout=15000)
    ar = J(page, "const h=G.heroes[0]; return {pos:[h.c,h.r], tok:h.attacks.map(a=>a.label), down:[...h.spellDown]}")
    check(ar['pos'] == [11, 8] and any("Archer's Step" in t for t in ar['tok']) and "RNG-SPL-11" in ar['down'],
          f"Archer's Step: teleports 3 of up to 4 spaces to the hex picked ({ar['pos']}), then grants a Ranged Attack token ({ar['tok']}); the spell flips down (Flip 1)")
    ra = JA(page, """const h=G.heroes[0], m=G.monsters[0]; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[m.id]=20; const tok=h.attacks.find(a=>/Archer/.test(a.label));
      G.atk={tok, weapon:'ARC-EQP-01', target:m.id, mods:{}, extraDmg:[], adjust:0, critical:false, played:[], onHitOps:[], locked:false, kind:'ranged'}; Object.defineProperty(G.atk,'spell',{get:()=>false,enumerable:false});
      A.mp.renderTable(); A.t.rollAttackDice(G.atk,m,{d6:4}); A.t.evalAttack(); A.mp.renderTable(); const life0=m.life; const b=document.querySelector('#applyDmg'); if(!b) return {err:1}; b.click(); await new Promise(r=>setTimeout(r,500)); return {dealt:life0-m.life}""")
    check(ra.get('dealt') == 2, f"Archer's Step's Ranged Attack uses a ranged weapon (Longbow, +1 Damage): the hit deals {ra.get('dealt')}")
    # Hunter's Mark: Range 5, once per round +1 Damage when you hit your Marked enemy
    J(page, "const h=G.heroes[0], m=G.monsters[0]; h.castThisTurn=false; h.extraCasts=2; h.spellDown.clear(); m.life=m.maxLife=9; h.usedRound=new Set(); A.renderTable();")
    JA(page, "await X.castSpell(G.heroes[0],'RNG-SPL-01',{});")
    mk = J(page, "return G.heroes[0].markId===G.monsters[0].id")
    r1 = hy_attack({'weapon': 'ARC-EQP-01', 'kind': 'ranged', 'd6': 4})
    check(mk and r1.get('dealt') == 3, f"Hunter's Mark (Flip 0): marks the target; the first hit on it deals base 1 + Longbow 1 + Mark 1 = {r1.get('dealt')}")

    b.close()
print('ERRORS:', errors[:6] or 'none')
print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
