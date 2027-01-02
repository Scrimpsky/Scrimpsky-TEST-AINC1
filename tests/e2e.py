"""End-to-end test (headless Chrome via Playwright):  python tests/e2e.py [url]
Creates all 7 classes through the builder (Warrior, Assassin, Archer, Wizard, Druid, Paladin, Ranger), checks the Character Catalog
(edit / delete / drag-and-drop + click staging / persistence), joins the table with 1, 4 and 7 staged heroes, plays full battles in
Auto DM and Human DM (caster spells, smites/strikes, Lay on Hands, companions), checks movement/range, keyword cases and the DM setup.
Prints a summary; exits 1 on any failure or page error."""
import sys, random, re, json
from playwright.sync_api import sync_playwright
URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8765/'
SHOTS = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', 'screenshots') + '/'   # v1.13: the staging folder's own screenshots (never the live site)
errors, fails, notes = [], [], []
CASTS = []
def check(cond, msg):
    (notes if cond else fails).append(('PASS ' if cond else 'FAIL ') + msg)

def seat(page, name):
    J(page, f"const c=A.store.characters.find(c=>c.name==='{name}');if(!A.store.seats.includes(c.id))A.store.seats.push(c.id);localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")

TYPE_OF = {'Warrior': 'Fighter', 'Assassin': 'Fighter', 'Archer': 'Fighter', 'Wizard': 'Caster', 'Druid': 'Caster', 'Paladin': 'Hybrid', 'Ranger': 'Hybrid'}
def fill_step(page, first=()):
    """The exact user flow on one pick step: click the wanted cards, then top up to the required count
    (skipping a card if the Level 1 stat cap complains), then press Next."""
    need = int(page.inner_text('#pickCount').split('/')[1])
    for x in first:
        if not page.query_selector(f'.pick.on[data-pick="{x}"]'): page.click(f'[data-pick="{x}"]')
    for x in page.eval_on_selector_all('[data-pick]', 'els=>els.map(e=>e.dataset.pick)'):
        have = int(page.inner_text('#pickCount').split('/')[0])
        if have >= need and page.query_selector('#crNext:not([disabled])'): break
        if page.query_selector(f'.pick.on[data-pick="{x}"]'): continue
        if have >= need:   # cap problem: drop the most recent non-required pick
            last = [y for y in page.eval_on_selector_all('.pick.on', 'els=>els.map(e=>e.dataset.pick)') if y not in first][-1:]
            if last: page.click(f'[data-pick="{last[0]}"]')
        page.click(f'[data-pick="{x}"]')
    check(page.query_selector('#crNext:not([disabled])') is not None, f'builder step can be completed ({page.inner_text(".pick-head")[:60]})')
    page.click('#crNext')

def create(page, name, style, level, equip=(), abil=(), pwr_first=(), look=None, spells=(), shot=None):
    page.click('#create'); page.wait_for_selector('#crNext')
    page.click(f'[data-type="{TYPE_OF[style]}"]'); page.click(f'[data-lvl="{level}"]'); page.click(f'[data-style="{style}"]')
    if look: page.click(f'[data-look="{look}"]')
    page.click('#crNext')
    fill_step(page, equip); fill_step(page, abil)
    if TYPE_OF[style] != 'Fighter':
        check('Spells' in page.inner_text('.steps li.on'), f'{style}: the builder has a Spells step')
        if shot:
            for x in spells:
                if not page.query_selector(f'.pick.on[data-pick="{x}"]'): page.click(f'[data-pick="{x}"]')
            page.screenshot(path=SHOTS + shot)
        fill_step(page, spells)
    fill_step(page, pwr_first)
    page.fill('#cname', name); page.click('#crNext')
    page.wait_for_selector(f'.cat-tile.flash')
    tile = page.query_selector('.cat-tile.flash')
    check(tile is not None and name in tile.inner_text() and style in tile.inner_text(), f'{name} ({style}) appears in the Character Catalog right after Save')

J = lambda page, js: page.evaluate(f'(()=>{{const A=window.__AI,G=A.G;if(G)G.noAudit=true;try{{{js}}}finally{{if(A.G){{A.G.noAudit=false;A.syncLife&&A.syncLife();}}}}}})()')  # v1.8: test edits to Life are not 'unexplained heals'

def hex_screen(page, c, r):
    b = page.query_selector('#map').bounding_box()
    p = J(page, f'return A.hexPx({c},{r})')
    return b['x'] + p['x'] / 1920 * b['width'], b['y'] + p['y'] / 1080 * b['height']

def drag_unit(page, uid, c, r):
    u = J(page, f"const u=A.byId('{uid}');return [u.c,u.r]")
    x0, y0 = hex_screen(page, *u); x1, y1 = hex_screen(page, c, r)
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move(x1, y1, steps=6); page.mouse.up()
    page.wait_for_timeout(80)

def best_step(page, uid):
    # reachable hex closest to the nearest live, targetable opponent
    return J(page, f"""const u=A.byId('{uid}');const foes=(u.side==='pc'?G.monsters:G.heroes).filter(x=>x.life>0&&!(x.fx||[]).some(f=>f.hidden));
      if(!foes.length) return null; const budget=(u.moveLeft||0)+(u.freeMove||0); if(!budget) return null;
      const R=A.reachable(u,budget); let best=null;
      for(const [k,c] of R){{const [cc,rr]=k.split(',').map(Number); const d=Math.min(...foes.map(f=>A.hexDist({{c:cc,r:rr}},f)));
        if(!best||d<best.d||(d===best.d&&c<best.cost)) best={{c:cc,r:rr,d,cost:c}};}}
      const now=Math.min(...foes.map(f=>A.hexDist(u,f))); return best&&best.d<now?best:null;""")

def answer_modals(page):
    if page.query_selector('#reactAuto'):   # v1.9: a human picks the reaction-move hex; the old tests take the automatic choice
        page.click('#reactAuto'); return True
    if page.query_selector('#areaOk:not([disabled])'):
        page.click('#areaOk'); return True
    if page.query_selector('#areaBar'):   # v1.9: let the game place the area; if there is no good place, cancel (nothing is spent)
        if page.query_selector('#areaAuto'): page.click('#areaAuto'); page.wait_for_timeout(30)
        if not page.query_selector('#areaOk:not([disabled])'): page.click('#areaCancel')
        return True
    if page.query_selector('.modal.ask'):
        if page.query_selector('.modal.ask #pk'):
            cb = page.query_selector('.modal.ask input[type=checkbox]')
            if cb and not page.query_selector('.modal.ask input:checked'): cb.check()
            page.click('.modal.ask #pk')
        else: page.click('.modal.ask button[data-i="0"]')
        return True
    return False

def safe_click(page, sel, timeout=2500):
    # v1.9: the board can re-render under the click (a reaction kills the attacker, an NPC walk ends); retry on the next loop step instead of hanging
    try: page.click(sel, timeout=timeout); return True
    except Exception: return False

def try_play(page, prob):
    el = page.query_selector('.hand-card.playable')
    if el and random.random() < prob:
        try: el.click(timeout=2500)
        except Exception: return True
        btn = page.query_selector('.zoom-modal button.primary:not([disabled])')
        try:
            if btn: btn.click(timeout=2500)
            else: page.click('.zoom-modal [data-close]', timeout=2500)
        except Exception: pass
        return True
    return False

def play_battle(page, mode, shots=None, max_steps=900, rig=None):
    shots = shots or {}
    if rig: J(page, rig)
    page.click('#startBattle')
    steps = 0; moved_turn = set(); last_turn = None; nodm = 0
    while steps < max_steps:
        steps += 1
        page.wait_for_timeout(60)
        if answer_modals(page): continue
        if J(page, 'return G.over'): break
        cur = J(page, "const c=A.current();return c?{id:c.id,side:c.side,style:c.style||'',ctl:c.control||'',t:G.turn+':'+G.round}:null")
        if not cur or J(page, 'return G.busy||!!G.aiTurn'): continue
        if cur['side'] == 'pc' and cur['ctl'] == 'npc': continue   # NPC hero: the computer plays it
        if cur['t'] != last_turn: last_turn = cur['t']; moved_turn = set()
        if cur['side'] == 'npc':
            if not mode.startswith('human'): continue
            if 'dm' in shots and page.query_selector('#dmEnd'): page.screenshot(path=SHOTS + shots.pop('dm'))
            if page.query_selector('#dmBlink'):
                page.click('#dmBlink')
                sp = J(page, "const m=A.current(),T=A.t,h=T.pickTarget(m)||G.heroes.find(x=>x.life>0);return T.rangedSpot(m,h,T.blinkHexes(m).map(p=>({...p,cost:0})))")
                if 'blink' in shots: page.mouse.move(5, 400); page.wait_for_timeout(100); page.screenshot(path=SHOTS + shots.pop('blink'))
                drag_unit(page, cur['id'], sp['c'], sp['r']); continue
            if 'spell' in shots and page.query_selector('#dmAttack:not([disabled])') and J(page, 'return A.t.npcRanged(A.current())'):
                page.mouse.move(5, 400); page.wait_for_timeout(100); page.screenshot(path=SHOTS + shots.pop('spell'))
            if page.query_selector('#dmAttack:not([disabled])'): safe_click(page, '#dmAttack'); continue
            if page.query_selector('#dmAttack2:not([disabled])'): safe_click(page, '#dmAttack2'); continue
            if J(page, 'return A.current().attacked'):
                if page.query_selector('#dmEnd'): safe_click(page, '#dmEnd'); nodm = 0
                else:
                    nodm += 1
                    if nodm in (40, 200): print('  STUCK? no #dmEnd', J(page, "return {cur:A.current().name,busy:G.busy,ai:!!G.aiTurn,react:!!A.t.PICK.react,area:!!A.t.PICK.area,modal:!!document.querySelector('.modal'),dm:!!document.querySelector('.dm'),log:G.log.slice(0,4).map(l=>l.msg)}"))
                continue
            if 'mv' not in moved_turn:
                moved_turn.add('mv'); st = best_step(page, cur['id'])
                if st: drag_unit(page, cur['id'], st['c'], st['r']); continue
            if page.query_selector('#dmEnd'): safe_click(page, '#dmEnd')
            continue
        # ---- hero turn ----
        key = cur['style']
        if page.query_selector('[data-smite]'): safe_click(page, '[data-smite]'); continue
        if page.query_selector('#loh:not([disabled])') and J(page, "const h=A.current();return h.life<h.maxLife"): safe_click(page, '#loh'); continue
        cast = page.query_selector('[data-cast]:not([disabled])')
        if cast and not J(page, 'return !!(G.atk&&G.atk.d6!=null)') and random.random() < 0.8:
            try: CASTS.append(cast.inner_text()); cast.click(timeout=2500)
            except Exception: pass
            continue
        if key in shots and J(page, 'return G.round') >= 2 and page.query_selector('#rollAtk:not([disabled])') and (key != 'Archer' or J(page, "return G.atk&&G.atk.kind==='ranged'")):
            print('  shot', key, 'range hexes', J(page, "return document.querySelectorAll('.overlay .rg').length"))
            page.screenshot(path=SHOTS + shots.pop(key))
        if page.query_selector('#rollAtk:not([disabled])'):
            if try_play(page, 0.5): continue
            try: page.click('#rollAtk:not([disabled])', timeout=1500)
            except Exception: pass
            continue
        if page.query_selector('#rollAtk[disabled]') or not page.query_selector('#applyDmg, #missOk'):
            if 'mv' not in moved_turn:
                moved_turn.add('mv'); st = best_step(page, cur['id'])
                if st: drag_unit(page, cur['id'], st['c'], st['r']); continue
        if page.query_selector('#applyDmg'):
            if try_play(page, 0.6): continue
            safe_click(page, '#applyDmg'); continue
        if page.query_selector('#missOk'):
            if try_play(page, 0.6): continue
            safe_click(page, '#missOk'); continue
        if try_play(page, 0.3): continue
        if page.query_selector('#endTurn:not([disabled])'): safe_click(page, '#endTurn'); continue
    over = J(page, 'return G.over'); rnd = J(page, 'return G.round')
    if not over:
        page.screenshot(path='/tmp/stuck.png')
        print('STUCK:', J(page, "const c=A.current();return {cur:c&&c.name,side:c&&c.side,busy:G.busy,phase:G.phase,turn:G.turn,attacks:c&&c.attacks,atk:G.atk&&{d6:G.atk.d6,t:G.atk.target},modal:!!document.querySelector('.modal-back'),log:G.log.slice(0,8).map(l=>l.msg)}"))
    logs = J(page, 'return G.log.map(l=>l.msg)')
    print(f'[{mode}] result={over} rounds={rnd} steps={steps}')
    check(over in ('win', 'lose'), f'{mode} battle reached an end ({over}, {rnd} rounds)')
    return logs

RIG = """G.heroes.forEach(h=>{const pref={'Assassin':['ASN-PWR-18','ASN-PWR-01','ASN-PWR-06','ASN-PWR-17','ASN-PWR-22'],'Archer':['ARC-PWR-19','ARC-PWR-04','ARC-PWR-01'],'Warrior':['WAR-PWR-04']}[h.style]||[];
  const top=pref.filter(id=>h.deck.includes(id)); h.deck=[...top,...h.deck.filter(id=>!top.includes(id))];});"""

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1280, 'height': 800})
    page.add_init_script("window.__FULLSCOPE=1;window.__TEST_PACE='test';window.__TEST_VIEW='dm';try{if(!window.__NO_AUTOARM)localStorage.setItem('adventuresInc.autoArm','1');if(localStorage.getItem('adventuresInc.legacyPool')===null)localStorage.setItem('adventuresInc.legacyPool','1')}catch(e){}")   # v1.11: legacy checks roll directly; the v1.11 section turns this off to test select-then-Attack   # v1.7: animations + narrator at test speed
    page.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    page.on('pageerror', lambda e: errors.append(str(e) + ' @ ' + (e.stack or '').replace(chr(10), ' | ')[:500]))
    page.goto(URL); page.evaluate('localStorage.clear()'); page.reload()
    page.wait_for_selector('#join'); page.screenshot(path=SHOTS + '1-start-page.png')
    page.fill('#newPlayer', 'Radley'); page.click('#join'); page.wait_for_selector('#create')
    # creation screenshots: style picker (Assassin), equipment step
    page.click('#create'); page.click('[data-style="Assassin"]')
    check(page.query_selector('[data-style="Archer"]:not([disabled])') is not None, 'Archer is playable (not coming soon)')
    page.click('[data-type="Caster"]'); check(page.query_selector('[data-style="Wizard"]:not([disabled])') is not None and page.query_selector('[data-style="Druid"]:not([disabled])') is not None, 'Wizard and Druid are selectable (no longer coming soon)')
    page.click('[data-type="Hybrid"]'); check(page.query_selector('[data-style="Paladin"]:not([disabled])') is not None and page.query_selector('[data-style="Ranger"]:not([disabled])') is not None, 'Paladin and Ranger are selectable')
    # v1.6: Malcom's new Javelin cards (WAR-EQP-11, PAL-EQP-11) have no PNG yet: they are the only allowed text fallbacks
    PENDING_ART = []   # v1.7: Angela rendered the Javelins; v1.10.2: and all 7 Wizard L2/L3 spells
    meta = J(page, "return Object.fromEntries(['Wizard','Druid','Paladin','Ranger'].map(s=>[s,[window.DECKS[s].filter(c=>!c.hasArt&&!c.textOnly&&!(window.DECKS_V03||{newCards:[]}).newCards.some(n=>n.id===c.id)).map(c=>c.id), window.DECKS[s].length]]))")
    check(all(all(i in PENDING_ART for i in v[0]) and v[1] > 40 for v in meta.values()), f"all 4 new decks use Angela's rendered PNGs; no text fallbacks (v1.10.2 Wizard L2/L3 spells included; the v0.3 NEW cards are text-only by design): {meta}")
    page.click('[data-type="Fighter"]'); page.click('[data-style="Assassin"]')
    page.screenshot(path=SHOTS + '2a-create-type-style.png')
    page.click('#crNext'); page.click('[data-pick="ASN-EQP-01"]'); page.click('[data-pick="ASN-EQP-07"]')
    page.screenshot(path=SHOTS + '2b-create-equipment.png'); page.click('#crCancel')
    create(page, 'Brakka', 'Warrior', 1, ['WAR-EQP-01', 'WAR-EQP-04'], ['WAR-ABL-02', 'WAR-ABL-01'], ['WAR-PWR-04', 'WAR-PWR-01'])
    seat(page, 'Brakka')
    create(page, 'Vex', 'Assassin', 1, ['ASN-EQP-01', 'ASN-EQP-07'], ['ASN-ABL-02', 'ASN-ABL-06'],
           ['ASN-PWR-18', 'ASN-PWR-01', 'ASN-PWR-06', 'ASN-PWR-17', 'ASN-PWR-22', 'ASN-PWR-13', 'ASN-PWR-14'], look='ASN-CLS-01b')
    seat(page, 'Vex')
    page.click('#signout'); page.fill('#newPlayer', 'Sam'); page.click('#join')
    create(page, 'Wren', 'Archer', 1, ['ARC-EQP-01', 'ARC-EQP-04'], ['ARC-ABL-01', 'ARC-ABL-03'], ['ARC-PWR-19', 'ARC-PWR-04', 'ARC-PWR-01', 'ARC-PWR-13'])
    seat(page, 'Wren')
    create(page, 'Nyx', 'Assassin', 2, ['ASN-EQP-02', 'ASN-EQP-05', 'ASN-EQP-03'], ['ASN-ABL-04', 'ASN-ABL-05', 'ASN-ABL-09'], ['ASN-PWR-23', 'ASN-PWR-12'])
    chars = J(page, 'return A.store.characters.map(c=>[c.name,c.style,c.level,c.equipment.length,c.abilities.length,c.powerups.length])')
    check(['Nyx', 'Assassin', 2, 3, 3, 15] in chars, f'L2 Assassin picks 3/3/15: {chars[-1]}')
    page.goto(URL); page.wait_for_selector('#joinTable')
    check(J(page, 'return A.store.seats.length') == 3, '3 heroes seated')
    page.select_option('#poolSel', label='Goblins (Goblin, Hob-Goblin, Goblin Mage)')
    page.screenshot(path=SHOTS + '2c-waiting-room.png')
    # ---------- 3 heroes, Auto DM ----------
    page.click('[data-dm="auto"]'); page.click('#joinTable'); page.wait_for_selector('#startBattle')
    # ---- deterministic keyword checks (setup phase, tokens placed by script, then restored) ----
    res = J(page, r'''const T=A.t, H=n=>G.heroes.find(h=>h.name===n), M=G.monsters[0], out={};
      const save=[...G.heroes,...G.monsters].map(u=>[u,u.c,u.r]);
      [...G.heroes,...G.monsters].forEach((u,i)=>{u.c=2+i;u.r=15;});
      const wren=H('Wren'), vex=H('Vex'), br=H('Brakka');
      wren.c=10;wren.r=8; M.c=11;M.r=8;   // adjacent
      const tok={kind:'normal',label:'n'}; let a={tok,weapon:'ARC-EQP-01',kind:'ranged',mods:{},played:[]};
      out.cqAdj=T.attackParts(wren,a).some(p=>p[0]==='Close Quarters');
      M.c=15;M.r=8; out.cqFar=T.attackParts(wren,a).some(p=>p[0]==='Close Quarters');
      out.range5=T.targetCheck(wren,a,M); M.c=17;M.r=8; out.range7=T.targetCheck(wren,a,M);
      out.rangeVal=T.attackRange(wren,a);
      // Hidden: hidden hero is not a legal monster target
      T.hide(vex); out.hiddenTargets=T.legalMonsterTargets(M).map(h=>h.name); vex.fx=vex.fx.filter(f=>!f.hidden);
      // v1.7: Pinned was removed from the game: pinTarget does nothing (no condition, no Speed change)
      { const s0=T.effSpeed(M); T.KW.OPS.pinTarget(T.E,{h:wren,t:M}); out.pinnedSpeed=[s0, T.effSpeed(M), M.fx.length]; M.fx=[]; }
      // Poisoned keeps the higher N
      T.poison(M,2); T.poison(M,1); out.poisonN=M.poison; M.poison=0;
      // Quarry crit range (ranged vs Quarry = 5+)
      wren.quarry=M.id; out.quarryCrit=T.critMin(wren,a,M); wren.quarry=null;
      // melee Basic Attack weapon list for Archer (no melee bow)
      out.vexWeapons=T.weaponChoices(vex,{kind:'normal'}).map(o=>o.label);
      save.forEach(([u,c,r])=>{u.c=c;u.r=r;});
      return out;''')
    print('KEYWORD CHECKS:', res)
    check(res['cqAdj'] and not res['cqFar'], 'Close Quarters: -1 only while Engaged')
    check(res['rangeVal'] == 10 and res['range5'] is None and res['range7'] is None, 'Longbow Range 10 (v1.10) counted in hexes')
    check('Vex' not in res['hiddenTargets'], 'Hidden hero cannot be chosen as a monster target')
    check(res['pinnedSpeed'][0] == res['pinnedSpeed'][1] > 0 and res['pinnedSpeed'][2] == 0, f"Pinned no longer exists: a Pin effect adds no condition and keeps full Speed ({res['pinnedSpeed']})")
    check(res['poisonN'] == 2, 'Poisoned keeps the higher N')
    check(res['quarryCrit'] == 5, 'Quarry: ranged Critical on 5-6')
    # movement enforcement: after start, on first hero turn try an illegal long drag
    J(page, RIG); page.click('#startBattle')
    for _ in range(200):
        page.wait_for_timeout(60)
        if answer_modals(page): continue
        c = J(page, "const c=A.current();return c&&c.side==='pc'&&!G.busy?c.id:null")
        if c: break
    hid = c
    pos0 = J(page, f"const u=A.byId('{hid}');return [u.c,u.r,u.moveLeft]")
    far = (min(26, pos0[0] + 10), pos0[1])
    # v1.8 maps put the monsters' start area elsewhere: pick a far hex nobody stands on
    far = tuple(J(page, f"const u=A.byId('{hid}'),occ=new Set([...G.heroes,...G.monsters].map(x=>x.c+','+x.r));for(let d=10;d>=5;d--)for(const s of [1,-1])for(const dr of [0,1,-1,2,-2]){{const c=u.c+s*d,r=u.r+dr;if(c>=1&&c<=26&&r>=2&&r<=16&&!occ.has(c+','+r))return [c,r];}}return [{far[0]},{far[1]}]"))
    drag_unit(page, hid, *far)
    pos1 = J(page, f"const u=A.byId('{hid}');return [u.c,u.r]")
    check(pos1 == pos0[:2], f'too-far drag is refused (stayed at {pos1}, speed {pos0[2]})')
    page.screenshot(path=SHOTS + '6-range-and-move-highlight.png')
    # legal 1-hex move
    st = best_step(page, hid)
    if st:
        drag_unit(page, hid, st['c'], st['r'])
        p2 = J(page, f"const u=A.byId('{hid}');return [u.c,u.r,u.moveLeft]")
        check(p2[:2] == [st['c'], st['r']], f"legal move within Speed works ({pos0[2]} -> {p2[2]} left)")
    # override
    page.click('#freeMove'); drag_unit(page, hid, *far)
    p3 = J(page, f"const u=A.byId('{hid}');return [u.c,u.r]")
    check(p3 == list(far), 'Free move override lets you drag anywhere')
    drag_unit(page, hid, *pos0[:2]); page.click('#freeMove')
    # continue the battle (already started)
    page.evaluate("document.querySelector('#startBattle')")
    def cont(mode, shots):
        # same loop as play_battle without clicking start
        global play_battle
        return play_battle_inner(page, mode, shots)
    # reuse loop: patch startBattle click away
    orig_click = page.click
    logs = None
    def play_battle_inner(page, mode, shots):
        page.click = lambda sel, **k: None if sel == '#startBattle' else orig_click(sel, **k)
        try: return play_battle(page, mode, shots)
        finally: page.click = orig_click
    logs = play_battle_inner(page, 'auto-3heroes', {'Assassin': '3b-game-table-assassin.png', 'Archer': '3c-game-table-archer-range.png', 'Warrior': '3-game-table-auto-dm.png'})
    L = '\n'.join(logs)
    check('Quick Reflexes' in L, 'Quick Reflexes offered during the initiative pause')
    check('Initiative (1d6 + Speed)' in L, 'initiative rolled per character')
    page.screenshot(path=SHOTS + '5-battle-end.png')
    all_logs = [L]
    # ---------- Human DM rematches ----------
    for i in range(2):
        page.click('#rematch'); page.click('#dmToggle [data-dm="human"]')
        logs = play_battle(page, 'human-3heroes', {'dm': '4-game-table-human-dm.png'} if i == 0 else {}, rig=RIG)
        all_logs.append('\n'.join(logs))
    # ---------- DM setup: custom encounter (1 Troll + 2 Bandits), save/load, placement, both DM modes ----------
    page.click('#toDmSetup'); page.wait_for_selector('.ctiles')
    check(J(page, "return document.querySelectorAll('.ctile').length") == 11, 'DM setup shows all 11 Level 1 creatures from the sheet')
    names = page.eval_on_selector_all('.ctile b', 'els=>els.map(e=>e.textContent)')
    check('Woodland Creature' in names and 'Soldier/Mercenary' in names and J(page, "return A.MON['Woodlan Creature'].display") == 'Woodland Creature',
          'display names fixed (Woodland Creature, Soldier/Mercenary); sheet names kept as keys')
    page.click('#encClear') if page.query_selector('#encClear:not([disabled])') else None
    for _ in range(4): page.click('[data-plus="Troll"]')
    check(page.query_selector('[data-plus="Troll"][disabled]') is not None and J(page, "return A.store.custom.items.length") == 4, '+ is capped at QTY (Troll 4)')
    for _ in range(2): page.click('[data-minus="Troll"]')  # v1.10: 2 Trolls + 2 Bandits = 10 EP > budget 9
    page.click('[data-plus="Bandit"]'); page.click('[data-plus="Bandit"]')
    page.fill('[data-rename="0"]', 'Grak the Troll'); page.press('[data-rename="0"]', 'Tab')
    spent, budget = int(page.inner_text('#epSpent')), int(page.inner_text('#epBudget'))
    check((spent, budget) == (10, 9), f'EP meter: spent {spent} / budget {budget} (3 PCs x (L1+2), user rule v1.10)')
    check(page.query_selector('#epWarn') is not None and page.query_selector('#encUse:not([disabled])') is not None, 'over budget warns but does not block')
    page.select_option('#encArea', 'east')
    page.fill('#encName', 'Troll ambush'); page.click('#encSave')
    page.screenshot(path=SHOTS + 'dm-setup.png')
    page.click('#encClear')
    check(J(page, "return A.store.custom.items.length") == 0, 'Clear empties the encounter')
    page.click('#encRandom'); rnd_items = J(page, "return A.store.custom.items.map(i=>i.kind)")
    check(len(rnd_items) > 0 and int(page.inner_text('#epSpent')) <= 9, f'Random encounter fills within budget: {rnd_items}')
    page.goto(URL); page.wait_for_selector('#dmSetup')
    check(page.query_selector('.enc-sum .ctok') is not None, 'waiting room shows the DM encounter summary')
    page.click('#dmSetup'); page.select_option('#encLoadSel', 'Troll ambush'); page.click('#encLoad')
    loaded = J(page, "return A.store.custom.items.map(i=>[i.kind,i.label])")
    check(loaded == [['Troll', 'Grak the Troll'], ['Troll', ''], ['Bandit', ''], ['Bandit', '']], f'saved encounter reloads after a page reload: {loaded}')
    page.click('#encUse'); page.wait_for_selector('#startBattle')
    mons = J(page, "return G.monsters.map(m=>[m.name,m.tag,m.c,m.r,m.color])")
    print('DM ENCOUNTER:', mons)
    check([m[0] for m in mons] == ['Grak the Troll', 'Troll 2', 'Bandit 1', 'Bandit 2'] and [m[1] for m in mons] == ['TR1', 'TR2', 'BA1', 'BA2'], 'custom encounter + rename used at the table')
    check(all(16 <= m[2] <= 19 and 3 <= m[3] <= 14 for m in mons), 'creatures placed in the East starting area')
    check(len({m[4] for m in mons}) == 2, 'distinct token colour per creature type')
    drag_unit(page, 'm0', 14, 9)
    check(J(page, "const u=A.byId('m0');return [u.c,u.r]") == [14, 9], 'DM drags a creature to a starting hex in setup')
    page.screenshot(path=SHOTS + '7-dm-encounter-table.png')
    page.click('#dmToggle [data-dm="auto"]')
    logs = play_battle(page, 'auto-custom', rig=RIG); Lc = '\n'.join(logs); all_logs.append(Lc)
    check("DM's encounter" in Lc and 'Over the EP budget' in Lc, 'log notes the DM encounter and over-budget fight')
    check(page.query_selector('#rematch') and 'same encounter' in page.inner_text('#rematch'), 'rematch keeps the same encounter')
    page.click('#rematch'); page.click('#dmToggle [data-dm="human"]')
    check(J(page, "return G.monsters.map(m=>m.name)") == ['Grak the Troll', 'Troll 2', 'Bandit 1', 'Bandit 2'], 'rematch re-creates the DM encounter')
    logs = play_battle(page, 'human-custom', rig=RIG); all_logs.append('\n'.join(logs))
    # ---------- NPC cards: one of each creature with a special attack/ability, both DM modes ----------
    SPECIALS = ['Hob-Goblin', 'Goblin Mage', 'Woodlan Creature', 'Beast', 'Bandit', 'Mage', 'Elemental Spirit', 'Troll', 'Birds of Prey']
    page.click('#toDmSetup'); page.wait_for_selector('.ctiles')
    check(J(page, "return document.querySelectorAll('.ctile .ctcard').length") == 11, 'DM setup shows all 11 NPC card images')
    check(J(page, "return window.NPC_META.diffs.length") == 0, f"NPC deck stats match the Core Stats sheet (diffs: {J(page, 'return window.NPC_META.diffs')})")
    page.click('.ctile[data-kind="Mage"] .ctcard'); page.wait_for_selector('.zoom-modal')
    check('Teleport 3' in page.inner_text('.zoom-modal'), 'NPC card zooms with its rules text'); page.click('.zoom-modal [data-close]')
    page.click('#encClear')
    for k in SPECIALS: page.click(f'[data-plus="{k}"]')
    page.fill('[data-rename="7"]', 'Grak the Troll'); page.press('[data-rename="7"]', 'Tab')
    page.screenshot(path=SHOTS + 'npc-cards-dm-setup.png', full_page=True)
    page.click('#encUse'); page.wait_for_selector('#startBattle')
    check(J(page, "return document.querySelectorAll('.mon .npcthumb').length") == 9, 'DM area shows each creature card')
    check(J(page, "return document.querySelectorAll('.token.npc .tcard img').length") == 9, 'creature tokens carry a hover card')
    page.hover('.token.npc[data-tok="m7"]'); page.wait_for_timeout(150)
    check(page.is_visible('.token.npc[data-tok="m7"] .tcard'), 'hovering a creature token shows its card')
    page.click('.token.npc[data-tok="m7"]'); page.wait_for_selector('.modal.gallery')
    check('Regenerate' in page.inner_text('.modal.gallery'), 'clicking a creature token (DM view) opens its stat block big (v1.10 overlay)'); page.keyboard.press('Escape'); page.wait_for_timeout(100)
    badges = J(page, "return [...document.querySelectorAll('.mon')].map(e=>[...e.querySelectorAll('.st')].map(b=>b.textContent).join(','))")
    check(any('Regenerate' in b for b in badges) and any('Spell R5' in b for b in badges) and any('Flies' in b for b in badges) and any('Blink' in b for b in badges),
          f'ability badges shown: {badges}')
    npc = page.evaluate(r"""async () => { const A = window.__AI, G = A.G, T = A.t, out = {}; G.noAudit = true;
      const K = k => G.monsters.find(m => m.kind === k), H = n => G.heroes.find(h => h.name === n);
      const all = [...G.heroes, ...G.monsters], saved = all.map(u => [u, u.c, u.r]); all.forEach((u, i) => { u.c = 1 + (i % 3); u.r = 2 + i; });
      const gm = K('Goblin Mage'), mage = K('Mage'), es = K('Elemental Spirit'), tr = K('Troll'), bp = K('Birds of Prey'), be = K('Beast'), ba = K('Bandit'), hob = K('Hob-Goblin');
      const br = H('Brakka'), vex = H('Vex'), wren = H('Wren'); const rnd = Math.random;
      wren.c = 11; wren.r = 9; gm.c = 16; gm.r = 9; out.gm3 = T.monsterCanAttack(gm, wren); gm.c = 17; out.gm4 = T.monsterCanAttack(gm, wren);
      { const bc = [be.c, be.r]; be.c = 2; be.r = 16; out.troll2 = T.monsterCanAttack(be, wren); be.c = bc[0]; be.r = bc[1]; }   // v1.7: the Troll now has a Thrown Rock (R2); the Beast is melee only
      // Close Quarters on a Spell Attack while Engaged
      br.c = 6; br.r = 14; gm.c = 7; gm.r = 14; Math.random = () => 0.0; await T.monsterAttack(gm, br);
      out.cqLog = G.log.find(l => l.msg.includes('casts Firebolt')).msg;
      // Pounce, Dirty Blade, Brutal (forced d6 = 6)
      Math.random = () => 0.999;
      vex.c = 6; vex.r = 4; be.c = 7; be.r = 4; await T.monsterAttack(be, vex); out.pinned = vex.fx.some(f => f.pinned || /Pinned/.test(f.label || '')); out.vexSpeed = T.effSpeed(vex); out.vexBase = vex.stats.speed; out.pounce = vex.fx.some(f => f.pounce && f.atk === -1); out.pounceLog = G.log.slice(0, 10).map(l => l.msg).join(' | ');
      wren.c = 10; wren.r = 4; ba.c = 11; ba.r = 4; await T.monsterAttack(ba, wren); out.poison = wren.poison;
      br.c = 14; br.r = 4; hob.c = 15; hob.r = 4; const b0 = br.life; await T.monsterAttack(hob, br); out.brutalDmg = b0 - br.life;
      Math.random = rnd;
      // Regenerate: heals 1 if 1+ Life, never above start, never revives
      tr.life = 3; T.npcTurnStart(tr); out.regen = tr.life; tr.life = 5; T.npcTurnStart(tr); out.regenFull = tr.life; tr.life = 0; T.npcTurnStart(tr); out.regenDead = tr.life; tr.life = 5;
      // Blink: only if Engaged, once per fight, Teleport 3
      mage.c = 20; mage.r = 10; out.blinkFree = T.canBlink(mage); vex.c = 21; vex.r = 10; out.blinkEng = T.canBlink(mage);
      out.blinkBad = T.blinkTo(mage, { c: 25, r: 10 }); out.blinkOk = T.blinkTo(mage, { c: 18, r: 10 }); out.blinkPos = [mage.c, mage.r]; out.blinkAgain = T.canBlink(mage);
      mage.usedFight.delete('blink');
      // Flies: Birds pass over a wall of heroes; the Troll can't
      br.c = 11; br.r = 8; vex.c = 11; vex.r = 9; wren.c = 11; wren.r = 10; bp.c = 10; bp.r = 9; out.fly = A.reachable(bp, 2).has('12,9');
      tr.c = 10; tr.r = 9; bp.c = 1; bp.r = 16; out.walk = A.reachable(tr, 2).has('12,9');
      // caster positioning: in Range, not adjacent to any hero
      es.c = 15; es.r = 9; es.moveLeft = 5; const cells = [...A.reachable(es, 5)].map(([k, cost]) => { const [c, r] = k.split(',').map(Number); return { c, r, cost }; });
      const sp = T.rangedSpot(es, vex, cells); out.spot = [A.hexDist(sp, vex), Math.min(...G.heroes.map(h => A.hexDist(sp, h)))];
      es.moveLeft = 0;
      // reset
      all.forEach(u => { u.life = u.maxLife; u.fx = []; u.poison = 0; u.attacked = false; u.stunned = false; u.blockUsed = false; u.plateUsed = false; });
      saved.forEach(([u, c, r]) => { u.c = c; u.r = r; }); G.noAudit = false; A.syncLife(); A.renderTable(); return out; }""")
    print('NPC CHECKS:', npc)
    check(npc['gm3'] is None and 'out of Range 5' in (npc['gm4'] or '') and 'not adjacent' in (npc['troll2'] or ''), 'Spell Attack Range 5 (v1.10) vs melee adjacency')
    check('Close Quarters' in npc['cqLog'], 'Close Quarters -1 on an NPC Spell Attack while Engaged')
    check(not npc['pinned'] and npc['vexSpeed'] == npc['vexBase'] and npc['pounce'] and 'Pounce:' in npc['pounceLog'], f"Beast Pounce (v0.1.3): no Pin, full Speed {npc['vexSpeed']}, the target gets -1 Attack until the end of its next turn")
    check(npc['poison'] == 2, 'Bandit Dirty Blade: Critical -> Poisoned 2')
    check(npc['brutalDmg'] == 3, 'Hob-Goblin Brutal on a Critical: 1 + Critical +1 (v1.8 user rule) + Brutal +1 = 3 Damage (stacking OPEN)')
    check((npc['regen'], npc['regenFull'], npc['regenDead']) == (4, 5, 0), 'Troll Regenerate: +1, never above start, never revives')
    check(not npc['blinkFree'] and npc['blinkEng'] and npc['blinkBad'] and npc['blinkOk'] is None and npc['blinkPos'] == [18, 10] and not npc['blinkAgain'], 'Mage Blink: only when Engaged, Teleport 3, once per fight')
    check(npc['fly'] and not npc['walk'], 'Flies passes over creatures; walkers are blocked')
    check(npc['spot'][0] <= 5 and npc['spot'][1] >= 2, f"Auto DM caster ends in Range (5, v1.10) but not adjacent ({npc['spot']})")
    page.click('#dmToggle [data-dm="auto"]')
    logs = play_battle(page, 'auto-npc-specials', rig=RIG); Ln = '\n'.join(logs); all_logs.append(Ln)
    check(re.search(r'casts (Firebolt|Arcane Bolt|Elemental Bolt)', Ln) is not None, 'Auto DM casters cast Spell Attacks in battle')
    page.click('#rematch'); page.click('#dmToggle [data-dm="human"]')
    logs = play_battle(page, 'human-npc-specials', {'spell': '8-human-dm-spell-attack.png', 'blink': '9-human-dm-blink.png'}, rig=RIG); Lh = '\n'.join(logs); all_logs.append(Lh)
    check(re.search(r'casts (Firebolt|Arcane Bolt|Elemental Bolt)', Lh) is not None, 'Human DM casts Spell Attacks with the DM buttons')
    page.click('#toDmSetup'); page.select_option('#encLoadSel', 'Troll ambush'); page.click('#encLoad'); page.click('#encUse'); page.wait_for_selector('#startBattle')
    # other starting areas
    page.click('#toDmSetup'); page.select_option('#encArea', 'around'); page.click('#encUse'); page.wait_for_selector('#startBattle')
    ring = J(page, "const H=G.heroes;return G.monsters.map(m=>Math.min(...H.map(h=>A.hexDist(m,h))))")
    check(all(d >= 4 for d in ring), f'"Surround the heroes" places creatures around the party (distances {ring})')
    page.click('#toDmSetup'); page.select_option('#encArea', 'east'); page.click('#dmBack')
    page.click('[data-enc="random"]')
    page.click('#joinTable'); page.wait_for_selector('#startBattle')
    check(J(page, "return !G.enc.custom"), 'Random mode still auto-builds encounters')
    # ---------- solo Nyx (Shadow Cloak -> Hidden) Auto + Human ----------
    page.click('#leave')
    J(page, "A.store.seats=[];localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));"); seat(page, 'Nyx')
    page.goto(URL); page.wait_for_selector('#joinTable')
    if page.query_selector('[data-enc="random"]:not(.on)'): page.click('[data-enc="random"]')
    page.select_option('#poolSel', label='Basic Goblins only'); page.click('[data-dm="auto"]'); page.click('#joinTable')
    logs = play_battle(page, 'auto-solo-assassin'); L2 = '\n'.join(logs); all_logs.append(L2)
    check('Nyx is Hidden.' in L2, 'Shadow Cloak: Nyx starts the fight Hidden')
    page.click('#rematch'); page.click('#dmToggle [data-dm="human"]')
    logs = play_battle(page, 'human-solo-assassin'); all_logs.append('\n'.join(logs))
    # ---------- v1.5 lobby: Character Catalog + Staging Area + one Join table button ----------
    def fast(): J(page, "CONFIG.heroAI.delayMs=40;CONFIG.autoDmDelayMs=60;")
    def ids(): return J(page, "return Object.fromEntries(A.store.characters.map(c=>[c.name,c.id]))")
    def staged(): return page.eval_on_selector_all('#staging .stg b', 'els=>els.map(e=>e.textContent)')
    def unstage_all():
        while page.query_selector('[data-unstage]'): page.click('[data-unstage]')
    def stage(names, npc=(), how='click'):
        unstage_all(); I = ids()
        for n in names:
            if how == 'drag': page.drag_and_drop(f'.cat-tile[data-char="{I[n]}"]', '#staging')
            else: page.click(f'[data-stage="{I[n]}"]')
            want = 'npc' if n in npc else 'user'
            if page.query_selector(f'[data-ctl="{I[n]}|{want}"]:not(.on)'): page.click(f'[data-ctl="{I[n]}|{want}"]')
    page.click('#toLobby'); page.wait_for_selector('#catalog')
    check(page.query_selector('#go') is None and page.query_selector('[data-ready]') is None and page.query_selector('.readybtn') is None,
          'old Ready / "Everyone to the table" buttons are gone')
    check(len(page.query_selector_all('#joinTable')) == 1 and page.query_selector('.dmpanel #joinTable') is not None, 'a single Join table button, in the DM panel')
    # a legacy character saved by an older version (no "control"/"spells" field), like the user's Gorham
    J(page, """const b=A.store.characters.find(c=>c.name==='Brakka');const g=JSON.parse(JSON.stringify(b));delete g.control;delete g.spells;g.id='legacy-gorham';g.name='Gorham';g.owner='Radley';
      A.store.characters.push(g);A.store.seats=[];localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));""")
    page.goto(URL); page.wait_for_selector('#catalog')
    check(page.query_selector('.cat-tile[data-char="legacy-gorham"]') is not None, 'old characters show in the Character Catalog')
    check(page.query_selector('#joinTable[disabled]') is not None and page.query_selector('#staging.empty') is not None, 'Join table is disabled while the Staging Area is empty')
    # --- the user's exact flow for the 4 new classes (the Fighters were made through the same builder above) ---
    page.click('#signout'); page.fill('#newPlayer', 'Radley'); page.click('#join'); page.wait_for_selector('#catalog')
    create(page, 'Merlin', 'Wizard', 1, spells=['WIZ-SPL-02', 'WIZ-SPL-01'], shot='builder-wizard.png')
    create(page, 'Fern', 'Druid', 1, spells=['DRU-SPL-01', 'DRU-SPL-04'])
    create(page, 'Aldric', 'Paladin', 1, spells=['PAL-SPL-01'])
    create(page, 'Tamsin', 'Ranger', 1, spells=['RNG-SPL-02'])
    create(page, 'Lyra', 'Archer', 1, ['ARC-EQP-01', 'ARC-EQP-04'], ['ARC-ABL-01', 'ARC-ABL-07'], ['ARC-PWR-01', 'ARC-PWR-13'])
    page.goto(URL); page.wait_for_selector('#catalog')
    names = page.eval_on_selector_all('.cat-tile[data-char] b', 'els=>els.map(e=>e.textContent)')
    styles_in = J(page, "return [...new Set(A.store.characters.map(c=>c.style))].sort()")
    check(styles_in == sorted(TYPE_OF) and all(n in names for n in ['Brakka', 'Vex', 'Wren', 'Nyx', 'Merlin', 'Fern', 'Aldric', 'Tamsin', 'Lyra', 'Gorham']),
          f'after a reload the catalog holds every character, all 7 classes: {names}')
    spl = J(page, "return Object.fromEntries(A.store.characters.filter(c=>c.spells&&c.spells.length).map(c=>[c.name,c.spells.length]))")
    check(spl == {'Merlin': 2, 'Fern': 2, 'Aldric': 1, 'Tamsin': 1}, f'caster L1 = 2 spells, hybrid L1 = 1 spell: {spl}')
    # --- Edit: prefilled, saved in place ---
    I = ids(); page.click(f'[data-edit="{I["Fern"]}"]'); page.wait_for_selector('#crNext')
    check('Edit Fern' in page.inner_text('.cr-head') and page.query_selector('[data-style="Druid"].on') is not None, 'Edit opens the builder prefilled')
    for _ in range(3): page.click('#crNext')
    page.click('.pick.on[data-pick="DRU-SPL-04"]'); page.click('[data-pick="DRU-SPL-03"]'); page.click('#crNext')
    page.click('#crNext'); page.fill('#cname', 'Fern Oakheart')
    check('Save changes' in page.inner_text('#crNext'), 'edit ends with "Save changes"'); page.click('#crNext')
    fern = J(page, f"const c=A.store.characters.find(c=>c.id==='{I['Fern']}');return [c.name,c.spells,A.store.characters.length]")
    check(fern[0] == 'Fern Oakheart' and 'DRU-SPL-03' in fern[1] and 'DRU-SPL-04' not in fern[1] and fern[2] == len(I), f'edit saves in place (same id, no duplicate): {fern}')
    check('Fern Oakheart' in page.inner_text(f'.cat-tile[data-char="{I["Fern"]}"]'), 'edited name shows on the catalog tile')
    # --- Delete with confirm ---
    create(page, 'Tempy', 'Warrior', 1)
    I = ids(); page.click(f'[data-stage="{I["Tempy"]}"]')
    page.click(f'[data-delc="{I["Tempy"]}"]'); page.wait_for_selector('.modal.ask'); page.click('.modal.ask button[data-i="1"]')
    check(page.query_selector(f'.cat-tile[data-char="{I["Tempy"]}"]') is not None, 'Delete → Cancel keeps the character')
    page.click(f'[data-delc="{I["Tempy"]}"]'); page.wait_for_selector('.modal.ask'); page.click('.modal.ask button[data-i="0"]')
    check(page.query_selector(f'.cat-tile[data-char="{I["Tempy"]}"]') is None and I['Tempy'] not in J(page, 'return A.store.seats') and 'Tempy' not in ids(),
          'Delete → confirm removes it from the catalog and the Staging Area')
    # --- drag and drop + click fallback + ✕ + persistence ---
    unstage_all(); I = ids()
    page.drag_and_drop(f'.cat-tile[data-char="{I["Merlin"]}"]', '#staging')
    check(staged() == ['Merlin'] and page.query_selector(f'.cat-tile.staged[data-char="{I["Merlin"]}"]') is not None, 'drag a catalog tile into the Staging Area')
    page.click(f'[data-stage="{I["Aldric"]}"]')
    check(staged() == ['Merlin', 'Aldric'], 'Stage → button (click fallback) works')
    page.drag_and_drop(f'.stg[data-char="{I["Merlin"]}"]', '#catalog')
    check(staged() == ['Aldric'], 'drag a staged hero back to the catalog unstages it')
    page.click(f'[data-unstage="{I["Aldric"]}"]')
    check(staged() == [], '✕ unstages')
    stage(['Merlin', 'Fern Oakheart', 'Aldric', 'Tamsin'], npc=['Fern Oakheart', 'Tamsin'], how='drag')
    check(page.inner_text('#lobbyBudget') == '12' and '4 heroes' in page.inner_text('#joinTable'), 'EP budget from the staged count: 4 x (L1 + 2) = 12')
    page.goto(URL); page.wait_for_selector('#catalog')
    check(staged() == ['Merlin', 'Fern Oakheart', 'Aldric', 'Tamsin'] and len(page.query_selector_all('.stg.npc')) == 2, 'staging (and Run by me / NPC) survives a page reload')
    if page.query_selector('[data-enc="random"]:not(.on)'): page.click('[data-enc="random"]')
    page.select_option('#poolSel', label='Any Level 1 creature')
    page.screenshot(path=SHOTS + 'lobby-catalog-staging.png')
    # --- Join with 1 staged: a Run-by-me Wizard alone, Auto DM (spells cast through the spell bar) ---
    stage(['Merlin']); page.click('[data-dm="auto"]')
    page.click('#joinTable'); page.wait_for_selector('#startBattle'); fast()
    check(J(page, "return [G.heroes.length, G.heroes[0].name, G.enc.budget]") == [1, 'Merlin', 3], 'Join with 1 staged pulls in just Merlin (budget 3)')
    n0 = len(CASTS)
    # v1.8: a solo hero at 0 Life is Down = defeat, so the rig gives Merlin time to cast
    logs = play_battle(page, 'auto-1hero-wizard', rig="G.heroes.forEach(h=>{h.maxLife+=6;h.life=h.maxLife;});"); Lw = '\n'.join(logs); all_logs.append(Lw)
    check(len(CASTS) > n0 and 'Merlin casts' in Lw, f'Run-by-me Wizard casts spells from the spell bar ({CASTS[n0:n0 + 4]})')
    # --- Join with 4 staged: casters + hybrids, 2 Run by me + 2 NPC, Human DM then Auto DM ---
    page.click('#toLobby'); page.wait_for_selector('#catalog')
    stage(['Merlin', 'Fern Oakheart', 'Aldric', 'Tamsin'], npc=['Fern Oakheart', 'Tamsin']); page.click('[data-dm="human"]')
    page.click('#joinTable'); page.wait_for_selector('#startBattle'); fast()
    check(J(page, "return [G.heroes.length, G.enc.budget, G.heroes.filter(h=>h.control==='npc').map(h=>h.name).sort().join(',')]") == [4, 12, 'Fern Oakheart,Tamsin'], 'Join with 4 staged: 4 heroes, NPC flags kept, budget 12')
    logs = play_battle(page, 'human-4casters-hybrids'); all_logs.append('\n'.join(logs))
    page.click('#rematch'); page.click('#dmToggle [data-dm="auto"]'); fast()
    logs = play_battle(page, 'auto-4casters-hybrids'); all_logs.append('\n'.join(logs))
    # --- v1.11: the Staging Area holds up to 6 (user rule); try 7 (one of each class), the 7th is refused ---
    page.click('#toLobby'); page.wait_for_selector('#catalog')
    seven = ['Brakka', 'Vex', 'Merlin', 'Fern Oakheart', 'Aldric', 'Tamsin', 'Wren']
    stage(seven, npc=seven, how='drag'); page.click('[data-dm="auto"]')
    six_st = staged(); wren_btn = page.query_selector(f'[data-stage="{ids()["Wren"]}"][disabled]') is not None
    check(len(six_st) == 6 and 'Wren' not in six_st and wren_btn and '6 max (full)' in page.inner_text('#stageCount'), f'v1.11 staging cap: 6 characters max, the 7th is refused and Stage → is disabled when full ({six_st}, {page.inner_text("#stageCount")})')
    check(page.inner_text('#lobbyBudget') == '18' and '6 heroes' in page.inner_text('#joinTable'), 'v1.11: 6 staged, budget 6 x (L1 + 2) = 18')
    page.click('#joinTable'); page.wait_for_selector('#startBattle'); fast()
    t7 = J(page, "return {n:G.heroes.length,styles:[...new Set(G.heroes.map(h=>h.style))].length,pos:new Set(G.heroes.map(h=>h.c+','+h.r)).size,budget:G.enc.budget,panels:document.querySelectorAll('.hero-panel').length,spellrows:document.querySelectorAll('.spellrow').length}")
    check(t7['n'] == 6 and t7['styles'] == 6 and t7['pos'] == 6 and t7['budget'] == 18 and t7['panels'] >= 6 and t7['spellrows'] >= 4, f'table seats 6 heroes (6 classes), each on its own start space, budget 18: {t7}')
    page.screenshot(path=SHOTS + 'v111-6-hero-staging.png')
    logs = play_battle(page, 'auto-7classes-npc'); L7 = '\n'.join(logs); all_logs.append(L7)
    check(J(page, "return G.order.filter(id=>id[0]==='h').length") == 6, 'initiative includes all 6 heroes')
    page.click('#rematch'); page.click('#dmToggle [data-dm="human"]'); fast()
    logs = play_battle(page, 'human-7classes-npc'); L7h = '\n'.join(logs); all_logs.append(L7h)
    # 6 classes (v1.11 cap), everyone Run by me (the test plays them through the UI), Auto DM
    page.click('#toLobby'); page.wait_for_selector('#catalog')
    stage(seven[:6]); page.click('[data-dm="auto"]'); page.click('#joinTable'); page.wait_for_selector('#startBattle'); fast()
    logs = play_battle(page, 'auto-7classes-by-me'); L7u = '\n'.join(logs); all_logs.append(L7u)
    LC = '\n'.join([Lw, L7, L7h, L7u] + all_logs[-4:])
    for who in ['Merlin', 'Fern Oakheart', 'Aldric', 'Tamsin']:
        check(re.search(re.escape(who) + r' casts ', LC) is not None, f'{who} casts spells in battle')
    check(re.search(r'Aldric casts [\w\' ]*Smite on the hit', LC) is not None, 'Paladin Divine Smite fires on a melee hit')
    check(re.search(r'Tamsin casts [\w\' ]*Strike on the hit', LC) is not None, 'Ranger Ensnaring Strike fires on a weapon hit')
    # --- deterministic: every caster/hybrid spell can be cast (L3 heroes with every spell) ---
    page.click('#toLobby'); page.wait_for_selector('#catalog')
    J(page, """const C=window.CONFIG; for(const st of ['Wizard','Druid','Paladin','Ranger']){const D=window.DECKS[st],type=C.styles.Caster.includes(st)?'Caster':'Hybrid',P=C.picks[type][3],L=t=>D.filter(c=>c.type===t).map(c=>c.id);
      A.store.characters.push({id:'all'+st,v03:{t:1},owner:'Test',name:st+' (all spells)',type,style:st,level:3,classCard:D.find(c=>c.type==='Class').id,equipment:L('Equipment').slice(0,P.equipment),abilities:L('Ability').slice(0,P.abilities),spells:L('Spell'),powerups:L('Power-up').slice(0,P.deck),control:'user'});}
      A.store.seats=['allWizard','allDruid','allPaladin','allRanger'];A.store.dmMode='human';localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));""")
    page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.click('#startBattle'); page.wait_for_timeout(400)
    while page.query_selector('.modal-back') and answer_modals(page): page.wait_for_timeout(150)
    res = page.evaluate(r"""async ()=>{const A=__AI, G=A.G, t=A.t, res=[]; G.freeMove=true; G.noAudit=true;
      for(const h of G.heroes){ for(const id of [...h.spells]){
        const sp=A.FX[id]?.spell; if(!sp||['reaction','smite','strike'].includes(sp.kind)) continue;
        G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false; h.spellDown.clear(); h.spellSpent.clear(); h.castThisTurn=false; h.acts=[];
        h.attacks=[{uid:'u'+id,kind:'normal',label:'Normal attack'}]; h.fx=h.fx.filter(f=>!f.bear); h.life=Math.max(1,h.maxLife-2);
        G.monsters.forEach(m=>{ if(m.life<=0) m.life=m.maxLife; });
        const park=t.isAreaSave(id)?[...G.heroes,...(G.comps||[])].filter(x=>x!==h).map(x=>[x,x.c,x.r]):[]; park.forEach(([x],i)=>{x.c=2+(i%12)*2;x.r=16-Math.floor(i/12);});   // v1.9: area spells avoid allies, so park them
        if(park.length){ const m=G.monsters[0]; m.c=h.c+2; m.r=h.r; if(A.hexDist(m,h)!==2) m.c=h.c-2; }
        let why=t.canCast(h,id);
        if(why && /adjacent|in range/i.test(why)){ const m=G.monsters[0]; const occ=new Set([...G.heroes,...G.monsters].map(u=>u.c+','+u.r));
          for(const [dc,dr] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[-1,1],[1,-1],[-1,-1]]){const c=h.c+dc,r=h.r+dr; if(!occ.has(c+','+r)&&A.hexDist({c,r},h)===1){m.c=c;m.r=r;break;}}
          why=t.canCast(h,id); }
        const n0=G.log.length; let err=null;
        if(!why){ h.control='npc'; try{ await Promise.race([t.asHero(h,()=>t.castSpell(h,id)), new Promise((_,r)=>setTimeout(()=>r(new Error('timeout')),4000))]); }catch(e){err=String(e);} h.control='user'; }
        park.forEach(([x,c,r])=>{x.c=c;x.r=r;});
        const added=G.log.slice(0,G.log.length-n0).map(l=>l.msg);
        res.push({name:A.CARD[id].name,why,err,cast:added.some(m=>m.includes(' casts '))}); }}
      G.noAudit=false; A.syncLife(); return res;}""")
    bad = [r for r in res if r['why'] or r['err'] or not r['cast']]
    check(len(res) >= 45 and not bad, f'every castable spell resolves without errors ({len(res)} spells; problems: {bad[:3]})')
    page.click('#leave'); page.wait_for_selector('.modal.ask'); page.click('.modal.ask button[data-i="0"]'); page.wait_for_selector('#catalog')
    J(page, "A.store.characters=A.store.characters.filter(c=>!c.id.startsWith('all'));A.store.seats=[];localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")
    # ================= v1.6 =================
    I = ids()
    J(page, f"""const S=A.store; S.seats=['{I['Vex']}','{I['Merlin']}','{I['Aldric']}']; S.characters.forEach(c=>{{if(S.seats.includes(c.id)) c.control='user';}});
      S.dmMode='human'; S.encMode='custom'; S.custom={{items:[{{kind:'Beast',label:''}},{{kind:'Goblin',label:''}},{{kind:'Goblin',label:''}},{{kind:'Goblin',label:''}}],area:'east'}};
      localStorage.setItem('adventuresInc.v1',JSON.stringify(S));""")
    page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.wait_for_selector('#startBattle')
    check(page.query_selector('#undo[disabled]') is not None, 'Undo is disabled during setup (never undoes past the start of the battle)')
    page.click('#startBattle')
    for _ in range(60):
        page.wait_for_timeout(100)
        if answer_modals(page): continue
        if J(page, "return G.phase==='battle'&&!G.busy"): break
    MT = """const h=G.heroes.find(x=>x.name==='%s'); G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false; G.aiTurn=null; h.control='user';
      h.fx=h.fx.filter(f=>!f.hidden&&!f.pinned&&!f.speedZero);
      h.moveLeft=A.t.effSpeed(h); h.freeMove=0; h.attacks=[{uid:'t'+Math.random(),kind:'normal',label:'Normal attack'}]; h.acts=[]; A.t.syncNormals&&A.t.syncNormals(h); h.attackedThisTurn=false; h.castThisTurn=false; h.dashed=false; h.playsUsed=0; h.spellDown.clear(); h.spellSpent.clear();
      h.fx=h.fx.filter(f=>!f.hidden&&!f.pinned&&!f.speedZero); G.monsters.forEach(m=>{m.life=m.maxLife;m.fx=m.fx.filter(f=>!f.pinned&&!f.speedZero);}); A.renderTable(); return h.id;"""
    def make_turn(n): return J(page, MT % n)
    def place(pos):   # {unitId: [c, r]}; everyone else parked in a far corner row
        J(page, "const P=%s; const all=[...G.heroes,...G.monsters]; all.forEach((u,i)=>{ if(P[u.id]){u.c=P[u.id][0];u.r=P[u.id][1];} else {u.c=1+i*2;u.r=17;} }); A.renderTable();" % json.dumps(pos))
    U = lambda: J(page, 'return A.UNDO.stack.length')
    vex = make_turn('Vex'); mon = J(page, 'return G.monsters.map(m=>m.id)'); beast = J(page, "return G.monsters.find(m=>m.kind==='Beast').id")
    # --- 1. active hero box: yellow edge + blue tinge ---
    st = J(page, "const e=document.querySelector('.hero-panel.active');const cs=getComputedStyle(e);return {bg:cs.backgroundImage,sh:cs.boxShadow,id:e.dataset.unit}")
    check(st['id'] == vex and 'rgb(220, 233, 250)' in st['bg'] and 'rgb(255, 215, 94)' in st['sh'], f"active hero box has the yellow edge plus a blue tinge ({st['bg'][:50]})")
    # --- 6. one vertical hero list, collapsed except the active hero, click to expand ---
    hl = J(page, r"const ps=[...document.querySelectorAll('#heroList .hero-panel')];return {n:ps.length,asides:document.querySelectorAll('aside.heroes').length,xs:[...new Set(ps.map(p=>Math.round(p.getBoundingClientRect().left)))],col:ps.filter(p=>p.classList.contains('collapsed')).length,exp:ps.filter(p=>p.classList.contains('expanded')).map(p=>p.dataset.unit),bodyHidden:ps.filter(p=>p.classList.contains('collapsed')).every(p=>getComputedStyle(p.querySelector('.hp-body')).display==='none'),heads:ps.every(p=>/❤ \d+\/\d+/.test(p.querySelector('.hp-head').textContent))}")
    check(hl['n'] == 3 and hl['asides'] == 1 and len(hl['xs']) == 1, f'all heroes in one vertical list on one side ({hl})')
    check(hl['col'] == 2 and hl['exp'] == [vex] and hl['bodyHidden'] and hl['heads'], 'non-active heroes are collapsed to name, class, Life and status; the active hero is expanded')
    mer = J(page, "return G.heroes.find(h=>h.name==='Merlin').id")
    page.click(f'.hero-panel[data-unit="{mer}"] .hp-head b')
    check(page.query_selector(f'.hero-panel.expanded[data-unit="{mer}"]') is not None and page.is_visible(f'.hero-panel[data-unit="{mer}"] .hp-body'), 'clicking a collapsed hero expands it')
    page.click(f'.hero-panel[data-unit="{mer}"] .hp-head b')
    check(page.query_selector(f'.hero-panel.collapsed[data-unit="{mer}"]') is not None, 'clicking it again collapses it')
    # --- 5. surrounded Assassin can always move out through an empty hex (v1.7: Pinned removed) ---
    place({vex: [10, 8], mon[0]: [11, 8], mon[1]: [9, 8], mon[2]: [10, 7], mon[3]: [11, 7]})
    empty = J(page, f"const h=A.byId('{vex}');return [[10,9],[11,9],[9,9],[9,7]].filter(([c,r])=>A.hexDist({{c,r}},h)===1&&!G.monsters.some(m=>m.c===c&&m.r===r))")
    check(J(page, f"return A.moveBlockReason(A.byId('{vex}'))") is None and 'Move:' in page.inner_text('#moveInfo'), f'surrounded by a Beast and 3 Goblins (empty neighbours {empty}): no movement block')
    escaped = []
    for c, r in empty:
        J(page, f"A.byId('{vex}').c=10;A.byId('{vex}').r=8;A.byId('{vex}').moveLeft=A.t.effSpeed(A.byId('{vex}'));A.renderTable();")
        far = J(page, f"const h=A.byId('{vex}');const R=A.reachable(h,h.moveLeft);let best=null;for(const [k,cost] of R){{const [cc,rr]=k.split(',').map(Number);if(cost===2&&A.hexDist({{c:cc,r:rr}},{{c:{c},r:{r}}})===1&&!G.monsters.some(m=>A.hexDist(m,{{c:cc,r:rr}})<=1))best=[cc,rr];}}return best")
        tgt = far or [c, r]
        drag_unit(page, vex, *tgt)
        escaped.append(J(page, f"const h=A.byId('{vex}');return [h.c,h.r]") == tgt)
    check(len(empty) >= 1 and all(escaped), f'the surrounded Assassin moves away through each empty neighbouring hex ({escaped})')
    # all six sides blocked by enemies + allies: allies can be passed through (CONFIG.moveThroughAllies), enemies can't
    al = J(page, "return G.heroes.filter(h=>h.name!=='Vex').map(h=>h.id)")
    nb6 = J(page, "const out=[];for(let dc=-1;dc<=1;dc++)for(let dr=-1;dr<=1;dr++){const p={c:10+dc,r:8+dr};if(A.hexDist(p,{c:10,r:8})===1)out.push([p.c,p.r]);}return out")
    pos = {vex: [10, 8]}; ring = mon + al
    for i, (c, r) in enumerate(nb6): pos[ring[i]] = [c, r]
    place(pos); J(page, f"A.byId('{vex}').moveLeft=A.t.effSpeed(A.byId('{vex}'));A.renderTable();")
    check(J(page, f"const h=A.byId('{vex}');return A.reachable(h,h.moveLeft).size") > 1, 'ringed by 4 enemies + 2 allies: still able to move out past the allies')
    J(page, f"G.heroes.filter(h=>h.name!=='Vex').forEach((h,i)=>{{h.c=2+i;h.r=2;}}); G.monsters.slice(0,4).forEach(m=>{{}}); A.renderTable();")
    pos = {vex: [10, 8]}
    for i, (c, r) in enumerate(nb6[:4]): pos[mon[i]] = [c, r]
    for i, uid in enumerate(al): pos[uid] = [2 + i * 2, 2]
    place(pos)
    # v1.7: Pinned was removed from the game. The Beast's Pounce hit (forced d6 6) adds no condition; the surrounded hero
    # then moves its FULL Speed out through empty hexes (only creatures in the way block it).
    J(page, f"""const h=A.byId('{vex}');h.hand=[];h.life=h.maxLife;h.fx=h.fx.filter(f=>!f.hidden);window.__pd=false;const rnd=Math.random;Math.random=()=>0.999;
      A.t.monsterAttack(A.byId('{beast}'),h).finally(()=>{{Math.random=rnd;window.__pd=true;A.renderTable();}});""")
    for _ in range(50):
        page.wait_for_timeout(100)
        if page.query_selector('.modal.ask'): page.click('.modal.ask .btnrow button:last-child'); continue
        if J(page, 'return window.__pd'): break
    J(page, f"const h=A.byId('{vex}');h.life=h.maxLife;G.turn=G.order.indexOf(h.id);h.moveLeft=A.t.effSpeed(h);h.attacks=[{{uid:'p',kind:'normal',label:'Normal attack'}}];h.attackedThisTurn=false;h.dashed=false;A.renderTable();")
    pin = J(page, f"""const h=A.byId('{vex}');return {{pinnedFx:h.fx.some(f=>f.pinned||/Pinn/.test(f.label||'')),sp:A.t.effSpeed(h),base:h.stats.speed,why:A.moveBlockReason(h),
      badge:[...document.querySelectorAll('.st')].map(e=>e.textContent).filter(t=>/Pinned/.test(t)).length,cfg:CONFIG.pinned,
      log:G.log.slice(0,12).map(l=>l.msg).join(' | ')}}""")
    print('PIN:', pin)
    check(not pin['pinnedFx'] and pin['badge'] == 0 and pin['cfg'] is False, 'no Pinned condition exists: a Beast Pounce hit adds no Pinned effect or badge (CONFIG.pinned = false)')
    check('-1 Attack until the end of' in pin['log'] and J(page, f"return A.t.attackParts(A.byId('{vex}'),{{tok:{{mode:{{}}}},weapon:'',kind:'melee',mods:{{}},played:[]}}).some(p=>p[1]===-1&&/Pounce/.test(p[0]))"), 'new Pounce: the hit gives the hero -1 Attack (shown in its attack maths and the log)')
    check(pin['sp'] == pin['base'] and pin['why'] is None and 'Move:' in page.inner_text('#moveInfo'), f"after the Pounce hit the surrounded hero keeps full Speed {pin['sp']} and no movement block")
    full = J(page, f"const h=A.byId('{vex}');const R=A.reachable(h,h.moveLeft);for(const [k,cost] of R){{if(cost===h.moveLeft)return k.split(',').map(Number);}}return null")
    drag_unit(page, vex, *full)
    check(full is not None and J(page, f"const h=A.byId('{vex}');return [h.c,h.r,h.moveLeft]") == [full[0], full[1], 0], f"a surrounded hero moves its full Speed ({pin['sp']}) out through empty hexes to {full}")
    occ = J(page, f"const h=A.byId('{vex}');const R=A.reachable(h,99);return G.monsters.filter(m=>m.life>0).some(m=>R.has(m.c+','+m.r)&&R.get(m.c+','+m.r)>0)")
    check(not occ, 'occupied hexes (creatures in the way) are never reachable')
    # --- 2. Double move (Dash) ---
    vex = make_turn('Vex'); J(page, 'A.UNDO.stack=[];A.renderTable();')
    place({vex: [6, 9], mon[0]: [22, 4], mon[1]: [23, 6], mon[2]: [24, 8], mon[3]: [24, 12]})
    sp = J(page, f"return A.t.effSpeed(A.byId('{vex}'))")
    check(page.query_selector('#dash:not([disabled])') is not None, 'Double move (Dash) button is offered before attacking')
    page.click('#dash')
    d = J(page, f"const h=A.byId('{vex}');return {{ml:h.moveLeft,att:h.attacks.length,roll:!!document.querySelector('#rollAtk'),dashed:h.dashed,cards:h.hand.map(id=>A.t.E?1:1).length,play:h.hand.filter(id=>!A.t.E||true).length}}")
    check(d['ml'] == 2 * sp and d['att'] == 0 and not d['roll'] and d['dashed'], f'Dash gives 2 × Speed ({sp} → {d["ml"]}) and removes the attack (no Roll button)')
    blocked = J(page, f"""const h=A.byId('{vex}');return document.querySelectorAll('#dash').length===0 && [...document.querySelectorAll('[data-act]:not([disabled])')].every(b=>!A.t.dashBlocksCard(b.dataset.act.split('|').pop()))""")
    pw = J(page, f"const h=A.byId('{vex}');h.playsUsed=0;return ['ASN-PWR-08','ASN-PWR-17'].map(id=>(A.t.playOptions(h,id)[0]||{{}}).why||(A.t.playOptions(h,id)[0]||{{}}).title||JSON.stringify(A.t.playOptions(h,id)))")
    check(blocked and 'Dashing' in page.inner_text('.dock-left') and 'Dashed' in pw[0] and 'Dashed' not in pw[1], f'after a Dash attack power-ups (Extra Attack) and attack items are blocked, a non-attack power-up (Poison Cloud) is not blocked by the Dash: {pw}')
    tgt = J(page, f"const h=A.byId('{vex}');const R=A.reachable(h,h.moveLeft);let b=null;for(const [k,c] of R){{if(c===2*{sp}){{b=k.split(',').map(Number);break;}}}}return b")
    drag_unit(page, vex, *tgt)
    check(J(page, f"const h=A.byId('{vex}');return [h.c,h.r,h.moveLeft]") == [tgt[0], tgt[1], 0], f'the Dashing hero moves the full 2 × Speed = {2 * sp} spaces in one go')
    mer = make_turn('Merlin'); page.click('#dash')
    cast_ok = J(page, "return [...document.querySelectorAll('[data-cast]')].every(b=>b.disabled&&/Dashed/.test(b.title))")
    check(cast_ok, 'a Dashing caster cannot cast spells (buttons disabled with the reason)')
    vex = make_turn('Vex'); J(page, f"const h=A.byId('{vex}');h.attackedThisTurn=true;h.attacks=[];A.renderTable();")
    check(page.query_selector('#dash[disabled]') is not None and 'attack is already used' in (page.get_attribute('#dash', 'title') or ''), 'Dash is only available before attacking')
    # --- 3. Undo (button + Ctrl+Z): move, attack roll + damage, card play, spell, manual Life, end turn ---
    vex = make_turn('Vex'); J(page, 'A.UNDO.stack=[];A.renderTable();')
    place({vex: [10, 8], mon[1]: [11, 8], mon[0]: [20, 4], mon[2]: [22, 8], mon[3]: [22, 12]})
    p0 = J(page, f"const h=A.byId('{vex}');return [h.c,h.r,h.moveLeft]")
    drag_unit(page, vex, 9, 9 if J(page, "return A.hexDist({c:9,r:9},{c:10,r:8})") == 1 else 7)
    p1 = J(page, f"const h=A.byId('{vex}');return [h.c,h.r,h.moveLeft]")
    page.click('#undo')
    check(p1 != p0 and J(page, f"const h=A.byId('{vex}');return [h.c,h.r,h.moveLeft]") == p0, f'Undo button puts a moved token back (and its movement): {p1} → {p0}')
    # attack roll + damage, undone with Ctrl+Z (dice included)
    J(page, f"G.atk=null;A.renderTable();")
    page.select_option('#atkTarget', mon[1])
    life0 = J(page, f"return A.byId('{mon[1]}').life")
    page.click('#rollAtk'); rolled = J(page, 'return G.atk&&G.atk.d6')
    while answer_modals(page): page.wait_for_timeout(100)
    if page.query_selector('#applyDmg'): page.click('#applyDmg')
    elif page.query_selector('#missOk'): page.click('#missOk')
    for _ in range(5):
        page.wait_for_timeout(100)
        if not answer_modals(page): break
    after = J(page, f"return [A.byId('{mon[1]}').life, A.byId('{vex}').attacks.length]")
    page.keyboard.press('Control+z'); mid = J(page, 'return G.atk&&G.atk.d6')
    page.keyboard.press('Control+z')
    back = J(page, f"return [A.byId('{mon[1]}').life, A.byId('{vex}').attacks.length, G.atk?G.atk.d6:null]")
    check(rolled is not None and mid == rolled and back == [life0, 1, None], f'Ctrl+Z undoes the damage, then the dice roll itself (life {life0}→{after[0]}→{back[0]}, d6 {rolled}→{back[2]})')
    # card play
    J(page, f"const h=A.byId('{vex}');h.hand=['ASN-PWR-08',...h.hand.filter(x=>x!=='ASN-PWR-08')].slice(0,3);h.playsUsed=0;A.renderTable();")
    page.click('.hand-card[data-card="ASN-PWR-08"]'); page.click('.zoom-modal button.primary:not([disabled])')
    played = J(page, f"const h=A.byId('{vex}');return [h.hand.includes('ASN-PWR-08'),h.discard.includes('ASN-PWR-08'),h.playsUsed,h.attacks.length]")
    page.keyboard.press('Meta+z') if False else page.keyboard.press('Control+z')
    unplayed = J(page, f"const h=A.byId('{vex}');return [h.hand.includes('ASN-PWR-08'),h.discard.includes('ASN-PWR-08'),h.playsUsed,h.attacks.length]")
    check(played[:3] == [False, True, 1] and unplayed == [True, False, 0, 1], f'undo restores card state after playing Extra Attack: {played} → {unplayed}')
    # manual Life button
    lm = J(page, f"return A.byId('{mon[1]}').life")
    page.click(f'[data-life="{mon[1]}"][data-d="-1"]'); lm2 = J(page, f"return A.byId('{mon[1]}').life")
    page.keyboard.press('Control+z')
    check(lm2 == lm - 1 and J(page, f"return A.byId('{mon[1]}').life") == lm, 'undo reverts a manual Life change')
    # spell cast (Merlin, Magic Missile)
    mer = make_turn('Merlin'); J(page, f"const h=A.byId('{mer}');h.spells=['WIZ-SPL-01','WIZ-SPL-02'];h.c=8;h.r=8;A.renderTable();")
    lives0 = J(page, 'return G.monsters.map(m=>m.life)')
    page.click('[data-cast="WIZ-SPL-01"]')
    for _ in range(10):
        if not answer_modals(page): break
        page.wait_for_timeout(100)
    cs = J(page, f"const h=A.byId('{mer}');return [h.spellDown.has('WIZ-SPL-01'), G.monsters.map(m=>m.life)]")
    page.click('#undo')
    cs2 = J(page, f"const h=A.byId('{mer}');return [h.spellDown.has('WIZ-SPL-01'), G.monsters.map(m=>m.life)]")
    check(cs[0] and cs[1] != lives0 and cs2 == [False, lives0], f'undo reverts a spell (face-down state and Damage): {cs} → {cs2}')
    # end turn, and rewinding through Auto DM turns to the last user action
    vex = make_turn('Vex'); J(page, 'A.UNDO.stack=[];A.renderTable();')
    page.click('#dmToggle [data-dm="auto"]')
    J(page, f"const v='{vex}',m='{mer}';G.order=[v,...G.monsters.filter(x=>x.life>0).map(x=>x.id),m,...G.heroes.filter(h=>h.id!==v&&h.id!==m).map(h=>h.id)];G.turn=0;CONFIG.autoDmDelayMs=40;A.renderTable();")
    place({vex: [10, 8], mer: [8, 12], mon[0]: [16, 6], mon[1]: [17, 9], mon[2]: [16, 12], mon[3]: [18, 10]})
    snap = J(page, "return {pos:G.monsters.map(m=>[m.c,m.r]),life:G.heroes.map(h=>h.life),log:G.log.length}")
    page.click('#endTurn')
    for _ in range(200):
        page.wait_for_timeout(100)
        if answer_modals(page): continue
        if J(page, f"return A.current()&&A.current().id==='{mer}'&&!G.busy&&!G.aiTurn"): break
    moved = J(page, "return {pos:G.monsters.map(m=>[m.c,m.r]),log:G.log.length}")
    page.keyboard.press('Control+z')
    rew = J(page, f"return {{cur:A.current().id,pos:G.monsters.map(m=>[m.c,m.r]),life:G.heroes.map(h=>h.life),log:G.log.length}}")
    check(moved['pos'] != snap['pos'] and rew['cur'] == vex and rew['pos'] == snap['pos'] and rew['life'] == snap['life'] and rew['log'] == snap['log'] + 1,
          f'one Ctrl+Z after End turn rewinds every Auto DM monster turn back to the last user action ({moved["log"] - snap["log"]} log lines undone)')
    # never past the start of the battle
    while U(): page.click('#undo')
    page.keyboard.press('Control+z')
    check(page.query_selector('#undo[disabled]') is not None and J(page, "return G.phase") == 'battle' and 'Nothing to undo' in J(page, "return [...document.querySelectorAll('.toast')].map(t=>t.textContent).join(' ')"),
          'undo stops at the start of the battle (button disabled, "Nothing to undo")')
    # --- v16-table screenshot: blue active box, one expanded + collapsed heroes, Move line, Dash button ---
    vex = make_turn('Vex'); J(page, "A.UI.open.clear();A.renderTable();")
    place({vex: [10, 8], mer: [8, 11], mon[0]: [11, 8], mon[1]: [16, 6], mon[2]: [17, 10], mon[3]: [18, 12]})
    page.click(f'.hero-panel[data-unit="{mer}"] .hp-head b')
    page.mouse.move(5, 400); page.evaluate("document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v16-table.png')
    # --- 7. card browser: larger cards, scroll, full-size zoom, play from the browser ---
    J(page, f"const h=A.byId('{vex}');h.hand=['ASN-PWR-08','ASN-PWR-01','ASN-PWR-06','ASN-PWR-17','ASN-PWR-22'];h.playsUsed=0;A.renderTable();")
    page.click('#browseCards'); page.wait_for_selector('.card-browser')
    cb = J(page, "const s=document.querySelector('#cbStrip');const im=document.querySelector('.cb-item img');return {n:document.querySelectorAll('.cb-item').length,w:im.getBoundingClientRect().width,handW:document.querySelector('.hand-card')?.getBoundingClientRect().width||0,over:s.scrollWidth>s.clientWidth,playable:document.querySelectorAll('.cb-item.playable').length}")
    check(cb['n'] == 5 and cb['w'] > cb['handW'] * 1.5 and cb['over'], f'card browser shows the hand as a scrollable strip of larger cards ({cb})')
    page.evaluate("document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v16-card-browser.png')
    page.click('#cbNext'); page.wait_for_timeout(600)
    check(J(page, "return document.querySelector('#cbStrip').scrollLeft") > 0, '› scrolls the strip')
    page.click('.cb-item[data-cbi="0"] img'); page.wait_for_selector('.zoom.full img')
    page.wait_for_function("document.querySelector('.zoom.full img').complete")
    fz = J(page, "const i=document.querySelector('.zoom.full img');return {src:i.getAttribute('src'),nw:i.naturalWidth,h:i.getBoundingClientRect().height}")
    check('img/cards/full/' in fz['src'] and fz['nw'] == 750 and fz['h'] > 500, f'clicking a card opens a full-size close-up ({fz})')
    page.click('.zoom-modal [data-close]')
    page.click('[data-cbplay="0"]'); page.wait_for_timeout(200)
    pb = J(page, f"const h=A.byId('{vex}');return [h.hand.includes('ASN-PWR-08'),h.discard.includes('ASN-PWR-08'),h.attacks.length,!!document.querySelector('.card-browser')]")
    check(pb == [False, True, 2, False], f'Play works from the card browser (Extra Attack → 2 attacks): {pb}')
    mer = make_turn('Merlin'); page.click('#browseCards')
    sp_items = J(page, "return [...document.querySelectorAll('.cb-item')].filter(e=>/^Spell/.test(e.querySelector('.cb-name .muted').textContent)&&/Cast|Automatic/.test(e.querySelector('button').textContent)).length")
    check(sp_items == J(page, f"return A.byId('{mer}').spells.length"), 'spells appear in the card browser too (with Cast)')
    page.click('.card-browser [data-close]')
    # --- Javelins (user lock: ranged attacks come from Equipment only; WAR-EQP-11 v0.3.1, PAL-EQP-11 v0.1.2) ---
    jv = J(page, "return ['WAR-EQP-11','PAL-EQP-11'].map(id=>{const c=A.CARD[id];const w=A.FX[id].weapon;return [!!c, c&&c.hasArt, w.kind, w.range, w.carry, w.closeQuarters]})")
    check(all(v[0] and v[2] == 'ranged' and v[3] == 5 and v[4] == 2 and v[5] for v in jv), f'Javelins and Sun-Blessed Javelins are in the decks as ranged Equipment: Range 5 (v1.10), carry 2, Close Quarters ({jv})')
    jimg = J(page, "return Promise.all(['WAR-EQP-11','PAL-EQP-11'].map(id=>new Promise(r=>{const i=new Image();i.onload=()=>r(i.naturalWidth);i.onerror=()=>r(0);i.src=A.CARD[id].img;})))")
    check(all(x > 0 for x in jimg) and all(v[1] for v in jv), f"both Javelin cards now use Angela's rendered art ({jimg})")
    ald = make_turn('Aldric')
    J(page, f"const h=A.byId('{ald}');h.cards.equipment=['PAL-EQP-11',...h.cards.equipment.filter(i=>i!=='PAL-EQP-11')];h.thrown={{}};h.attacks=[h.attacks[0]||{{uid:'jv0',kind:'normal',label:'Normal attack',mode:{{}}}},{{uid:'jv1',kind:'extra',label:'Test extra attack',mode:{{}}}}];G.monsters.forEach(m=>{{m.life=m.maxLife=30;}});A.UNDO.stack=[];")
    tgtc = J(page, "for(let c=10;c<20;c++){if(A.hexDist({c:10,r:8},{c,r:8})===3)return c;}return null")
    place({ald: [10, 8], mon[1]: [tgtc, 8], mon[0]: [24, 2], mon[2]: [25, 14], mon[3]: [26, 16], vex: [3, 3], mer: [3, 6]})
    def wopt(): return J(page, "return [...document.querySelectorAll('#atkWeapon option')].map(o=>[o.value,o.textContent,o.disabled])")
    o = [x for x in wopt() if x[0] == 'PAL-EQP-11']
    check(o and '2 of 2 left' in o[0][1], f'Sun-Blessed Javelins offered as a Range 5 ranged weapon with 2 carried ({o})')
    def throw():
        page.select_option('#atkWeapon', 'PAL-EQP-11'); page.select_option('#atkTarget', mon[1])
        page.click('#rollAtk')
        for _ in range(10):
            page.wait_for_timeout(80)
            if answer_modals(page): continue
            if page.query_selector('#applyDmg'): page.click('#applyDmg')
            elif page.query_selector('#missOk'): page.click('#missOk')
            else: break
    smite_offered = []
    page.on('dialog', lambda d: d.dismiss())
    throw()
    t1 = J(page, f"const h=A.byId('{ald}');return {{n:(h.thrown['PAL-EQP-11']||[]).length,pos:h.thrown['PAL-EQP-11'],log:G.log.filter(l=>/lands in/.test(l.msg)).map(l=>l.msg).slice(-1)[0]||''}}")
    o = [x for x in wopt() if x[0] == 'PAL-EQP-11']
    check(t1['n'] == 1 and t1['pos'][0] == {'c': tgtc, 'r': 8} and '1 of 2 left' in t1['log'] and o and '1 of 2 left' in o[0][1], f"a throw lands in the target's space and leaves 1 of 2 Javelins ({t1['log']})")
    smt = J(page, "return G.log.slice(-8).some(l=>/Smite/.test(l.msg))")
    check(not smt, 'no Smite is offered on a Javelin throw (Smites need a melee hit)')
    u_before = J(page, 'return A.UNDO.stack.length')
    throw()
    t2 = J(page, f"const h=A.byId('{ald}');return [(h.thrown['PAL-EQP-11']||[]).length, document.querySelectorAll('.overlay polygon.thrown').length]")
    J(page, f"A.byId('{ald}').attacks.push({{uid:'jvt',kind:'extra',label:'Test extra attack',mode:{{}}}});G.atk=null;A.renderTable();")
    o = [x for x in wopt() if x[1].startswith('Sun-Blessed Javelins')]
    J(page, f"const h=A.byId('{ald}');h.attacks=h.attacks.filter(t=>t.uid!=='jvt');G.atk=null;A.renderTable();")
    check(t2[0] == 2 and t2[1] >= 2 and all(x[2] for x in o) and any('all thrown, pick one up first' in x[1] for x in o), f'after 2 throws both Javelins are on the map and the weapon is unavailable until picked up ({t2}, {o})')
    page.keyboard.press('Control+z'); page.keyboard.press('Control+z')
    tu = J(page, f"return (A.byId('{ald}').thrown['PAL-EQP-11']||[]).length")
    check(tu == 1, f'undo takes back a throw (Javelins on the map 2 → {tu})')
    throw()
    adj = J(page, f"const h=A.byId('{ald}');const R=A.reachable(h,h.moveLeft);for(const k of R.keys()){{const [c,r]=k.split(',').map(Number);if(A.hexDist({{c,r}},{{c:{tgtc},r:8}})===1&&!(c===h.c&&r===h.r))return [c,r];}}return null")
    drag_unit(page, ald, *adj)
    pk = J(page, f"const h=A.byId('{ald}');return {{left:(h.thrown['PAL-EQP-11']||[]).length,log:G.log.filter(l=>/picks up/.test(l.msg)).map(l=>l.msg).slice(-1)[0]||''}}")
    check(pk['left'] == 0 and '2 of 2 carried' in pk['log'], f"moving next to the space picks both Javelins back up ({pk['log']})")
    J(page, f"A.byId('{ald}').attacks.push({{uid:'jv2',kind:'extra',label:'Test extra attack',mode:{{}}}});G.atk=null;A.renderTable();")
    page.select_option('#atkWeapon', 'PAL-EQP-11'); page.select_option('#atkTarget', mon[1])
    cq = page.inner_text('.dock-left')
    check('Close Quarters' in cq, 'Close Quarters applies to a Javelin throw while Engaged')
    J(page, f"const h=A.byId('{ald}');h.cards.equipment=['WAR-EQP-11'];h.thrown={{}};A.renderTable();")
    o = [x for x in wopt() if x[0] == 'WAR-EQP-11']
    check(o and 'range 5, 2 of 2 left' in o[0][1], f'Warrior Javelins work the same way ({o})')
    # --- 2b. NPC hero Dashes when nothing is reachable ---
    vex = make_turn('Vex'); place({vex: [2, 9], mer: [2, 13], mon[0]: [25, 3], mon[1]: [26, 6], mon[2]: [26, 10], mon[3]: [25, 14]})
    J(page, "CONFIG.heroAI.delayMs=30;")
    check(not page.locator('[data-hctl]').count(), 'Controller assignments are locked in combat')
    J(page, f"const h=A.byId('{vex}');h.control='npc';A.mp.autoHeroTurn(h);")
    for _ in range(100):
        page.wait_for_timeout(100)
        if answer_modals(page): continue
        if J(page, "return G.log.some(l=>/^Vex Dashes/.test(l.msg))") and not J(page, 'return !!G.aiTurn'): break
    dl = J(page, f"return {{d:G.log.find(l=>/^Vex Dashes/.test(l.msg))?.msg||'',pos:[A.byId('{vex}').c,A.byId('{vex}').r]}}")
    check(dl['d'] != '' and dl['pos'][0] > 2 + 4, f"an NPC hero with nothing in reach Dashes toward the enemy ({dl})")
    J(page, f"const c=A.store.characters.find(c=>c.name==='Vex');c.control='user';localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")
    # ================= v1.7 =================
    # restore a clean, user-controlled table after the NPC Dash check
    J(page, "G.heroes.forEach(h=>{h.control='user';h.hand=[];h.life=h.maxLife;h.fx=[];}); G.monsters.forEach(m=>{m.life=m.maxLife=30;m.fx=[];m.attacked=false;m.stunned=false;}); G.aiTurn=null; G.busy=false; G.dmMode='auto'; CONFIG.heroAI.delayMs=30; A.renderTable();")
    gob = J(page, "return G.monsters.find(m=>m.kind==='Goblin').id")
    gob2 = J(page, "return G.monsters.filter(m=>m.kind==='Goblin')[1].id")
    J(page, """window.__fxSeen=[]; new MutationObserver(ms=>ms.forEach(m=>m.addedNodes.forEach(n=>{ if(n.className&&/fx-|hurt/.test(n.className)) window.__fxSeen.push(n.className); }))).observe(document.body,{childList:true,subtree:true});""")
    def mattack(mid, hid, key=None, rnd=0.999):
        k = f", '{key}'" if key else ''
        J(page, f"window.__pd=false;const rnd=Math.random;Math.random=()=>{rnd};A.t.monsterAttack(A.byId('{mid}'),A.byId('{hid}'){k}).finally(()=>{{Math.random=rnd;window.__pd=true;A.renderTable();}});")
        for _ in range(80):
            page.wait_for_timeout(50)
            if answer_modals(page): continue
            if J(page, 'return window.__pd'): break
    def lastlog(pat): return J(page, f"return (G.log.find(l=>{pat}.test(l.msg))||{{}}).msg||''")
    # --- 2. NPC ranged option (David's npc_deck.xlsx v0.1.3+ overrides CONFIG.npcRangedDraft) ---
    nm = J(page, """const k={};for(const n of window.NPC_CARDS){k[n.name]=n.attack2||null;}
      const mk=name=>{const m=G.monsters.find(x=>x.kind===name);return m?{alt:m.alt,modes:A.npcModes(m).map(x=>x.key+':'+x.name)}:null;};
      return {sheet:k, gob:mk('Goblin'), beast:mk('Beast'), draftG:CONFIG.npcRangedDraft.Goblin.name}""")
    s = nm['sheet']
    check(s['Goblin']['name'] == 'Short Bow' and s['Goblin']['range'] == 3 and s['Bandit']['range'] == 4 and s['Bandit']['atk'] == -1 and s['Troll']['name'] == 'Thrown Rock'
          and s['Beast'].get('none') and s['Woodland Creature'].get('none') and s['Birds of Prey'].get('none') and (s['Mage'].get('primary') or s['Mage'].get('none')),
          f"NPC ranged attacks are read from David's sheet (Goblin Short Bow R3, Bandit Sling R4 -1, Troll Thrown Rock; Beast/Woodland/Birds none; casters keep spells)")
    check(nm['gob']['alt']['src'] == 'sheet' and nm['gob']['modes'] == ['main:Rusty Blade', 'alt:Short Bow'] and nm['beast']['modes'] == ['main:Maul'],
          f"the sheet overrides CONFIG.npcRangedDraft; a Goblin has melee + Short Bow, the Beast melee only ({nm['gob']['modes']}, {nm['beast']['modes']})")
    tgt3 = J(page, "for(let c=10;c<20;c++){if(A.hexDist({c:10,r:8},{c,r:8})===3)return c;}return null")
    place({vex: [10, 8], gob: [11, 8], mer: [3, 3], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    ch = J(page, f"const m=A.byId('{gob}'),h=A.byId('{vex}');const a=A.npcModeFor(m,h)?.key;m.c={tgt3};const b=A.npcModeFor(m,h)?.key;m.c=17;const c=A.npcModeFor(m,h);m.c=11;return [a,b,c,A.t.monsterCanAttack?A.t.monsterCanAttack(m,h):null]")
    check(ch[0] == 'main' and ch[1] == 'alt' and ch[2] is None, f'Auto DM choice: adjacent → melee, at distance 3 → Short Bow, out of range → no attack ({ch[:3]})')
    mattack(gob, vex)
    l1 = lastlog('/^Goblin 1 attacks Vex/')
    place({vex: [10, 8], gob: [tgt3, 8], mer: [3, 3], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    mattack(gob, vex)
    l2 = lastlog('/^Goblin 1 attacks Vex/')
    check('(Rusty Blade)' in l1 and 'Short Bow, ranged, 3 sp' in l2, f'Auto DM attacks with the blade when adjacent and the bow at range ({l1[:60]} / {l2[:70]})')
    # Engaged with Merlin but shooting Vex (e.g. forced target): Close Quarters applies
    place({vex: [10, 8], gob: [tgt3, 8], mer: [tgt3 + 1, 8], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    J(page, "G.heroes.forEach(h=>{h.dead=false;h.life=Math.max(h.life,h.maxLife);h.downRounds=0;h.downHits=0;});A.renderTable();")
    mattack(gob, vex, 'alt')
    l3 = lastlog('/^Goblin 1 attacks Vex/')
    check('Close Quarters' in l3, f'a ranged NPC attack while Engaged gets Close Quarters ({l3[:110]})')
    # a full Auto DM turn at distance 3: the Goblin shoots instead of walking up
    place({vex: [10, 8], gob: [tgt3, 8], mer: [3, 3], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    J(page, f"const g=A.byId('{gob}');g.attacked=false;g.moved=false;g.moveLeft=A.t.effSpeed(g);G.order=['{gob}','{vex}',...G.order.filter(i=>i!=='{gob}'&&i!=='{vex}')];G.turn=0;G.dmMode='auto';A.renderTable();window.__pd=false;A.autoMonsterTurn(g).finally(()=>window.__pd=true);")
    for _ in range(100):
        page.wait_for_timeout(50)
        if answer_modals(page): continue
        if J(page, 'return window.__pd'): break
    l4 = lastlog('/^Goblin 1 attacks Vex/'); gpos = J(page, f"const g=A.byId('{gob}');return [g.c,g.r]")
    gtac = J(page, f"return A.byId('{gob}').tactic||''")
    if gtac == 'Charger':
        check('Rusty Blade' in l4 and J(page, f"return A.hexDist(A.byId('{gob}'),A.byId('{vex}'))") == 1, f'Auto DM turn (v1.8 Tactic Charger): a Goblin 3 spaces away charges in and uses its Rusty Blade ({l4[:70]})')
    else:
        check('Short Bow' in l4 and gpos == [tgt3, 8], f'Auto DM turn: a Goblin 3 spaces away stays put and shoots its Short Bow ({l4[:70]})')
    # Human DM gets both attack buttons
    place({vex: [10, 8], gob: [tgt3, 8], mer: [3, 3], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    J(page, f"G.heroes.forEach(h=>h.life=h.maxLife);const g=A.byId('{gob}');g.attacked=false;g.attacksLeft=1;g.attacksMade=0;g.dashed=false;G.order=['{gob}',...G.order.filter(i=>i!=='{gob}')];G.turn=0;G.dmMode='human';G.busy=false;G.aiTurn=null;A.renderTable();")
    hb = J(page, "return [document.querySelector('#dmAttack')?.textContent||'', document.querySelector('#dmAttack2')?.textContent||'']")
    check('Rusty Blade' in hb[0] and 'Short Bow (Range 5)' in hb[1], f'Human DM gets both attack buttons ({hb})')
    page.select_option('#dmTarget', vex)
    n0 = J(page, "return G.log.length")
    if page.query_selector('#dmAttack[disabled]'):
        ttl = J(page, "return document.querySelector('#dmAttack').title")
        check('no hero in reach' in ttl and page.query_selector('#dmAttack2:not([disabled])') is not None, f'Human DM: melee button is disabled with no adjacent hero, ranged enabled ({ttl})')
    else:
        page.click('#dmAttack'); page.wait_for_timeout(150)
        refused = J(page, f"return [G.log.length, [...document.querySelectorAll('.toast')].map(t=>t.textContent).join(' ')]")
        check(refused[0] == n0 and 'melee needs an adjacent target' in refused[1], f'Human DM: the melee button refuses a target 3 spaces away ({refused[1][:80]})')
    J(page, "window.__rnd=Math.random;Math.random=()=>0.999;")
    page.click('#dmAttack2')
    for _ in range(40):
        page.wait_for_timeout(50)
        if not answer_modals(page) and J(page, f"return A.byId('{gob}').attacked && !G.busy"): break
    J(page, "Math.random=window.__rnd;")
    l5 = lastlog('/^Goblin 1 attacks Vex/')
    check('Short Bow, ranged' in l5, f'Human DM: the Short Bow button makes the ranged attack ({l5[:70]})')
    J(page, "G.dmMode='auto';A.renderTable();")
    # deterministic Hidden check: when every hero is Hidden the Auto DM makes no attack
    J(page, f"G.heroes.forEach(h=>h.fx.push({{hidden:true,label:'Hidden',test:true}}));const g=A.byId('{gob}');g.attacked=false;g.attacksLeft=1;g.attacksMade=0;g.dashed=false;G.order=['{gob}',...G.order.filter(i=>i!=='{gob}')];G.turn=0;G.busy=false;G.aiTurn=null;window.__pd=false;A.autoMonsterTurn(g).finally(()=>window.__pd=true);")
    for _ in range(100):
        page.wait_for_timeout(50)
        if answer_modals(page): continue
        if J(page, 'return window.__pd'): break
    hid_l = lastlog('/^Goblin 1 has no target/')
    J(page, "G.heroes.forEach(h=>h.fx=h.fx.filter(f=>!f.test));G.busy=false;A.renderTable();")
    check('Goblin 1 has no target' in hid_l, f'Hidden: an Auto DM enemy with only Hidden heroes makes no attack ({hid_l[:80]})')
    # --- 1. attack animation + red flash ONLY when damage is taken ---
    vex = make_turn('Vex'); place({vex: [10, 8], gob: [11, 8], mer: [3, 3], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    J(page, "window.__fxSeen=[];G.heroes.forEach(h=>h.life=h.maxLife);A.renderTable();")
    def hero_attack(rnd, dmg=None):
        page.select_option('#atkTarget', gob)
        J(page, f"window.__rnd=Math.random;Math.random=()=>{rnd};")
        page.click('#rollAtk'); J(page, "Math.random=window.__rnd;")
        while answer_modals(page): page.wait_for_timeout(50)
        if dmg is not None: J(page, f"G.atk.dmg={dmg};A.renderTable();")
        if page.query_selector('#applyDmg'): page.click('#applyDmg')
        elif page.query_selector('#missOk'): page.click('#missOk')
        for _ in range(10):
            page.wait_for_timeout(40)
            if not answer_modals(page): break
    life0 = J(page, f"return A.byId('{gob}').life"); n0 = J(page, 'return A.ANIM.n')
    hero_attack(0.999)
    hit = J(page, f"return {{life:A.byId('{gob}').life, hurt:!!document.querySelector('.token[data-tok=\"{gob}\"].hurt'), n:A.ANIM.n, seen:window.__fxSeen.slice()}}")
    check(hit['n'] > n0 and any('fx-slash' in x for x in hit['seen']), f"a melee attack animates a slash at the target ({hit['seen'][:3]})")
    check(hit['life'] < life0 and hit['hurt'], f"on a damaging hit the target token flashes red ({life0} → {hit['life']} Life)")
    page.wait_for_timeout(J(page, 'return CONFIG.anim.hurtMs') + 300)
    check(not J(page, f"return !!document.querySelector('.token[data-tok=\"{gob}\"].hurt')"), 'the red flash ends after CONFIG.anim.hurtMs (v1.9: slower, 1.8 s)')
    J(page, f"A.byId('{vex}').attacks=[{{uid:'v17a',kind:'normal',label:'Normal attack',mode:{{}}}}];G.atk=null;window.__fxSeen=[];A.renderTable();")
    h0 = J(page, f"A.byId('{gob}').stats.tough=40;return A.ANIM.hurts.length"); m0 = J(page, 'return A.ANIM.misses.length')
    hero_attack(0.0)
    J(page, f"A.byId('{gob}').stats.tough=4;")
    ms = J(page, f"return {{hurt:!!document.querySelector('.token[data-tok=\"{gob}\"].hurt'), hurts:A.ANIM.hurts.length, misses:A.ANIM.misses.length, seen:window.__fxSeen.slice()}}")
    check(not ms['hurt'] and ms['hurts'] == h0 and ms['misses'] == m0 + 1 and any('fx-miss' in x for x in ms['seen']), f"a miss shows a 'Miss' puff and NO red flash ({ms})")
    J(page, f"A.byId('{vex}').attacks=[{{uid:'v17b',kind:'normal',label:'Normal attack',mode:{{}}}}];G.atk=null;A.renderTable();")
    life1 = J(page, f"return A.byId('{gob}').life")
    hero_attack(0.999, dmg=0)
    z = J(page, f"return {{life:A.byId('{gob}').life, hurt:!!document.querySelector('.token[data-tok=\"{gob}\"].hurt'), hurts:A.ANIM.hurts.length, key:A.ANIM && window.NARR.history.slice(-1)[0]?.key}}")
    check(z['life'] == life1 - 1 and z['hurt'] and z['hurts'] == h0 + 1, f"v1.9: a hit whose Damage works out to 0 still deals 1 (minimum 1 on every hit) and shows the red flash ({z}, life before {life1})")
    # ranged NPC projectile + screenshot (normal pace so the shot is in flight)
    place({vex: [10, 8], gob: [tgt3, 8], mer: [3, 3], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    J(page, f"for(const id of ['{vex}','{gob}']){{const u=A.byId(id);u.life=u.maxLife;u.down=false;u.fx=u.fx.filter(f=>!f.hidden);}}G.over=null;G.busy=false;G.atk=null;A.renderTable();")
    J(page, f"window.__fxSeen=[];window.__TEST_PACE='normal';window.__adm=CONFIG.autoDmDelayMs;delete CONFIG.autoDmDelayMs;A.applySettings();document.getElementById('fxLayer')?.replaceChildren();A.byId('{gob}').attacked=false;")
    J(page, f"window.__pd=false;const rnd=Math.random;Math.random=()=>0.999;A.t.monsterAttack(A.byId('{gob}'),A.byId('{vex}'),'alt').finally(()=>{{Math.random=rnd;window.__pd=true;A.renderTable();}});")
    for _ in range(40):
        page.wait_for_timeout(25)
        if J(page, "return !!document.querySelector('#fxLayer .fx-proj')"): break
    page.wait_for_timeout(120)
    page.screenshot(path=SHOTS + 'v17-attack-animation.png')
    proj = J(page, "return window.__fxSeen.filter(c=>/fx-proj/.test(c))")
    for _ in range(80):
        page.wait_for_timeout(50)
        if answer_modals(page): continue
        if J(page, 'return window.__pd'): break
    vh = J(page, f"return !!document.querySelector('.token[data-tok=\"{vex}\"].hurt')")
    J(page, "window.__TEST_PACE='test';if(window.__adm!=null)CONFIG.autoDmDelayMs=window.__adm;A.applySettings();")
    check(proj and 'arrow' in proj[0] and vh, f'a ranged NPC attack fires a projectile across the map and the hit hero flashes red ({proj[:1]}, hurt={vh}, log={J(page, "return G.log.slice(0,4).map(l=>l.msg)")}, st={J(page, f"const g=A.byId('{gob}'),v=A.byId('{vex}');return [g.stunned,g.life,v.life,A.t.isHidden?A.t.isHidden(v):'?',Math.abs(g.c-v.c),G.atk&&G.atk.d6]")})')
    # --- 3. narrator: mocked speechSynthesis, 4 moods, queue, captions ---
    J(page, "NARR.stop()"); page.wait_for_function("!NARR.busy", timeout=8000)
    J(page, """window.__spoken=[];window.__active=0;window.__maxActive=0;window.__caps=[];
      const voices=[{name:'Microsoft Zira',lang:'en-US',localService:true,voiceURI:'z'},{name:'Google UK English Male',lang:'en-GB',localService:false,voiceURI:'g'},{name:'Google US English',lang:'en-US',localService:false,voiceURI:'u'}];
      const mock={getVoices:()=>voices,speak(u){window.__active++;window.__maxActive=Math.max(window.__maxActive,window.__active);window.__spoken.push({text:u.text,rate:u.rate,pitch:u.pitch,volume:u.volume,voice:u.voice&&u.voice.name});
        setTimeout(()=>{window.__active--;u.onend&&u.onend();},window.__speakMs||60);},cancel(){},onvoiceschanged:null};
      Object.defineProperty(window,'speechSynthesis',{value:mock,configurable:true});
      window.SpeechSynthesisUtterance=function(t){this.text=t;};   // plain mock so the test can read voice/rate/pitch/volume
      A.store.settings.narrator=true;A.store.settings.voice='';A.applySettings();window.NARR_WAIT_CAP=3000;
      new MutationObserver(()=>{const c=document.getElementById('narrCaption');if(c&&c.classList.contains('show'))window.__caps.push([c.className,c.textContent]);}).observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['class']});""")
    J(page, """NARR.history.length=0; const P={name:'Gorham',side:'pc'}, M={name:'the Goblin',side:'npc'};
      A.narrate('attack',{a:P,t:M,hit:true,dmg:1,w:'Longsword'}); A.narrate('attack',{a:P,t:M,hit:false,dmg:0,w:'Longsword'});
      A.narrate('attack',{a:M,t:P,hit:true,dmg:1,w:'Short Bow'}); A.narrate('attack',{a:M,t:P,hit:false,dmg:0,w:'Short Bow'});""")
    page.wait_for_function("window.__spoken.length>=4 && !NARR.busy", timeout=8000)
    nr = J(page, """const fill=(t,v)=>t.replace(/\\{(\\w)\\}/g,(_,k)=>v[k]);
      const V={pcHit:{a:'Gorham',t:'the Goblin',d:1,w:'longsword'},pcMiss:{a:'Gorham',t:'the Goblin',d:0,w:'longsword'},npcHit:{a:'the Goblin',t:'Gorham',d:1,w:'short bow'},npcMiss:{a:'the Goblin',t:'Gorham',d:0,w:'short bow'}};
      return {h:NARR.history.map(x=>[x.key,x.mood,NARR.T[x.key].map(t=>fill(t,V[x.key]).toLowerCase()).includes(x.text.toLowerCase())]), sp:window.__spoken.slice(0,4), max:window.__maxActive,
        caps:window.__caps.map(c=>c[1]).filter((v,i,a)=>a.indexOf(v)===i), capMoods:window.__caps.map(c=>c[0])}""")
    print('NARR:', nr)
    check([x[0] for x in nr['h']] == ['pcHit', 'pcMiss', 'npcHit', 'npcMiss'] and [x[1] for x in nr['h']] == ['excited', 'grim', 'grim', 'excited'] and all(x[2] for x in nr['h']),
          'narrator picks the right mood template for each case: hero hit = excited, hero miss = grim, monster hit = grim, monster miss = excited')
    check(len(nr['sp']) == 4 and nr['max'] == 1, f"lines are queued and spoken one at a time (max {nr['max']} at once)")
    check(all(s_['voice'] == 'Google UK English Male' for s_ in nr['sp']), f"the narrator picks the male UK voice over the others ({nr['sp'][0]['voice']})")
    ex, gr = nr['sp'][0], nr['sp'][1]
    check(ex['pitch'] > gr['pitch'] and ex['rate'] > gr['rate'] and ex['volume'] > gr['volume'], f"excited lines are faster/higher/louder, grim lines slower/deeper/quieter ({ex['rate']},{ex['pitch']} vs {gr['rate']},{gr['pitch']})")
    check(len(nr['caps']) >= 4 and all(any(s_['text'] in c for c in nr['caps']) for s_ in nr['sp']), 'every spoken line is also shown as an on-screen caption')
    check('Hit!' in nr['sp'][0]['text'] or 'Yes!' in nr['sp'][0]['text'] or '!' in nr['sp'][0]['text'], f"hero hit line sounds excited: {nr['sp'][0]['text']}")
    # conditions, Down, victory
    J(page, f"""NARR.history.length=0; const g=A.byId('{gob}'), v=A.byId('{vex}'); A.t.KW.OPS.weakenT(A.t.E,{{h:v,t:g,card:{{name:'Frost Ray'}}}});
      A.t.poison(v,2); A.narrate('down',{{t:{{name:'Gorham',side:'pc'}}}}); A.narrate('down',{{t:{{name:'Goblin 3',side:'npc'}}}}); A.narrate('end',{{win:true}}); A.narrate('end',{{win:false}});""")
    page.wait_for_function("!NARR.busy", timeout=8000)
    cd = J(page, "return NARR.history.map(x=>[x.key,x.mood,x.text])")
    print('COND:', cd)
    check([x[0] for x in cd] == ['condNpc', 'condPc', 'downPc', 'downNpc', 'victory', 'defeat'] and [x[1] for x in cd] == ['excited', 'grim', 'grim', 'excited', 'excited', 'grim']
          and 'weakened' in cd[0][2] and 'poisoned' in cd[1][2], 'conditions, Down and the end of the fight are narrated with the right mood')
    # a real attack, narrated, with the caption on screen (screenshot)
    place({vex: [10, 8], gob: [11, 8], mer: [3, 3], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    J(page, f"A.byId('{vex}').attacks=[{{uid:'v17c',kind:'normal',label:'Normal attack',mode:{{}}}}];G.atk=null;window.__speakMs=2500;NARR.history.length=0;A.renderTable();")
    hero_attack(0.999)
    page.wait_for_timeout(250)
    cap = J(page, "const c=document.getElementById('narrCaption');return [c&&c.classList.contains('show'), c?c.textContent:'', NARR.history.slice(-1)[0]?.key]")
    page.screenshot(path=SHOTS + 'v17-narrator-caption.png')
    check(cap[0] and 'Vex' in cap[1] and cap[2] in ('pcHit', 'pcHitCrit'), f'a real hero hit is narrated and captioned ({cap[1][:80]})')
    J(page, "window.__speakMs=40;")
    page.wait_for_function("!NARR.busy", timeout=8000)
    # pacing: Auto DM turns wait for the narrator line (the next action starts only after the line ends)
    pc = J(page, "return [CONFIG.pace.slow > CONFIG.pace.normal && CONFIG.pace.normal > CONFIG.pace.fast, CONFIG.pace.normal >= 1200 && CONFIG.pace.normal <= 1500]")
    check(all(pc), 'action speed Slow / Normal / Fast (Normal about 1.35 s per action)')
    page.click('#settingsBtn')
    st = J(page, "return {pace:[...document.querySelectorAll('[data-pace]')].map(b=>b.textContent), voices:[...document.querySelectorAll('#setVoice option')].map(o=>o.value), narr:!!document.querySelector('#setNarr'), vol:!!document.querySelector('#setVol')}")
    page.click('[data-pace="fast"]'); fastp = J(page, "return [A.store.settings.pace, JSON.parse(localStorage.getItem('adventuresInc.v1')).settings.pace]")
    page.click('[data-pace="normal"]'); page.click('.settings-modal [data-close]')
    check(st['pace'] == ['Slow', 'Normal', 'Fast'] and 'Google UK English Male' in st['voices'] and st['narr'] and st['vol'] and fastp == ['fast', 'fast'],
          f"table settings: speed Slow/Normal/Fast (saved), narrator on/off, voice picker, volume ({st['pace']})")
    # undo still works with animations + narrator
    vex = make_turn('Vex'); place({vex: [10, 8], gob: [11, 8], mer: [3, 3], ald: [3, 6], beast: [24, 2], gob2: [25, 14], mon[3]: [26, 16]})
    J(page, "A.UNDO.stack=[];A.renderTable();")
    lu = J(page, f"return A.byId('{gob}').life")
    hero_attack(0.999)
    page.keyboard.press('Control+z'); page.keyboard.press('Control+z')
    check(J(page, f"return [A.byId('{gob}').life, G.atk?G.atk.d6:null]") == [lu, None], 'undo still rewinds an animated, narrated attack (Life and dice restored)')
    # --- 4. Pinned is gone; the old Pin cards are Malcom's Pin-free versions ---
    pf = J(page, """const ids=['ARC-ABL-05','ARC-PWR-03','ARC-PWR-24','RNG-PWR-18'];return {names:ids.map(i=>A.CARD[i].name), ops:JSON.stringify(ids.concat(['WIZ-SPL-03','DRU-SPL-08','RNG-EQP-07','WIZ-PWR-12']).map(i=>A.FX[i])),
      kw:Object.keys(A.t.KW.OPS).includes('weakenT')}""")
    check(pf['names'] == ['Crippling Shot', 'Staggering Shot', 'Driving Volley', 'Driving Shot'] and 'pinTarget' not in pf['ops'] and 'weakenT' in pf['ops'] and 'pushT' in pf['ops'],
          f"the 4 renamed cards and the old Pin cards use -1 Attack or a push, never Pin ({pf['names']})")
    wk = J(page, f"""const g=A.byId('{gob}');g.fx=[];const a0=g.stats.atk+A.t.E.G.monsters.length*0;A.t.KW.OPS.weakenT(A.t.E,{{h:A.byId('{vex}'),t:g,card:{{name:'Mud Pit'}}}});A.t.KW.OPS.weakenT(A.t.E,{{h:A.byId('{vex}'),t:g,card:{{name:'Mud Pit'}}}});
      const r=[g.fx.filter(f=>f.weakened).length,g.fx.reduce((s,f)=>s+(f.atk||0),0),g.fx.some(f=>f.pinned)];A.t.KW.OPS.cleanseT(A.t.E,{{t:g}});r.push(g.fx.length);return r""")
    check(wk == [1, -1, False, 0], f'-1 Attack until the end of its next turn: no stacking, no Pin, Cleansing Rain removes it ({wk})')
    # saved characters holding renamed cards still load (cards are stored by ID)
    J(page, """const st=JSON.parse(localStorage.getItem('adventuresInc.v1'));const D=window.DECKS.Archer,P=CONFIG.picks.Fighter[1],L=t=>D.filter(c=>c.type===t&&c.level<=1).map(c=>c.id);
      st.characters.push({id:'qRobin',v03:{t:1},owner:st.current,name:'Robin',type:'Fighter',style:'Archer',level:1,classCard:D.find(c=>c.type==='Class').id,equipment:L('Equipment').slice(0,P.equipment),
        abilities:['ARC-ABL-05',...L('Ability').filter(i=>i!=='ARC-ABL-05')].slice(0,P.abilities),spells:[],powerups:['ARC-PWR-03','ARC-PWR-24',...L('Power-up').filter(i=>i!=='ARC-PWR-03'&&i!=='ARC-PWR-24')].slice(0,P.deck),control:'user'});
      localStorage.setItem('adventuresInc.v1',JSON.stringify(st));""")
    page.once('dialog', lambda d: d.accept())
    page.goto(URL); page.wait_for_selector('#catalog')
    rb = J(page, "const c=A.store.characters.find(c=>c.name==='Robin');return {ok:!!c, names:[...c.abilities,...c.powerups].map(i=>A.CARD[i]?.name).filter(n=>/Crippling|Staggering|Driving/.test(n)), tile:document.querySelector('#catalog').textContent.includes('Robin')}")
    check(rb['ok'] and rb['tile'] and set(rb['names']) == {'Crippling Shot', 'Staggering Shot', 'Driving Volley'}, f"a saved character holding renamed cards still loads and shows the new names ({rb['names']})")
    J(page, "A.store.characters=A.store.characters.filter(c=>c.name!=='Robin');localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")
    # ================= v1.8 =================
    page.on('dialog', lambda d: d.accept())
    MK18 = r"""const C=window.CONFIG;const T={Warrior:'Fighter',Assassin:'Fighter',Archer:'Fighter',Wizard:'Caster',Druid:'Caster',Paladin:'Hybrid',Ranger:'Hybrid'};
      function mk(name,style,level,ctl){const d=window.DECKS[style],type=T[style],p=C.picks[type][level];const pick=(t,n)=>d.filter(c=>c.type===t&&c.level<=level).slice(0,n).map(c=>c.id);
        return {id:'t18'+name,v03:{t:1},owner:A.store.current,name,type,style,level,classCard:(d.find(c=>c.type==='Class')||{}).id,equipment:pick('Equipment',p.equipment),abilities:pick('Ability',p.abilities),spells:pick('Spell',p.spells),powerups:pick('Power-up',p.deck),control:ctl};}
      const S=A.store; S.characters=S.characters.filter(c=>!String(c.id).startsWith('t18'));
      const L=%d, list=%s; list.forEach(([n,st,ctl,ov])=>S.characters.push(Object.assign(mk(n,st,L,ctl),ov||{}))); S.seats=list.map(x=>'t18'+x[0]);
      S.dmMode=%s; S.encMode=%s; S.custom={items:%s,area:'east'}; S.pool=%s; S.mapId=%s;
      localStorage.setItem('adventuresInc.v1',JSON.stringify(S));"""
    def table18(level, heroes, dm='human', items=None, pool='Any Level 1 creature', mapid='goblin-lair', join=True):
        J(page, MK18 % (level, json.dumps(heroes), json.dumps(dm), json.dumps('custom' if items else 'random'), json.dumps([{'kind': k, 'label': ''} for k in (items or [])]), json.dumps(pool), json.dumps(mapid)))
        page.goto(URL); page.wait_for_selector('#joinTable')
        if join: page.click('#joinTable'); page.wait_for_selector('#startBattle')
    def begin():
        page.click('#startBattle')
        for _ in range(150):
            page.wait_for_timeout(80)
            if answer_modals(page): continue
            if J(page, "return G.phase==='battle'&&!G.busy&&!G.aiTurn"): break
    def wait_flag(flag='__pd', n=200):
        for _ in range(n):
            page.wait_for_timeout(50)
            if answer_modals(page): continue
            if J(page, f'return window.{flag}'): return True
        return False
    def run_js(code):   # run an async snippet, answering any prompt, until it finishes
        J(page, "window.__pd=false;window.__pr=null;(async()=>{" + code + "})().then(r=>{window.__pr=r;window.__pd=true;},e=>{window.__pr='ERR '+e.message+' '+e.stack;window.__pd=true;})")
        wait_flag(); return J(page, 'return window.__pr')
    def full_battle(level, heroes, dm, items=None, pool='Any Level 1 creature', mapid='goblin-lair', steps=2500):
        table18(level, heroes, dm, items, pool, mapid)
        page.click('#startBattle')
        for _ in range(steps):
            page.wait_for_timeout(40)
            if answer_modals(page): continue
            if J(page, 'return G.over'): break
        return J(page, "return {over:G.over,round:G.round,heals:G.heals,unexplained:G.unexplained,la:G.laUsed,mons:G.monsters.map(m=>m.name),healLines:G.log.filter(l=>/ heals \\d/.test(l.msg)).map(l=>l.msg),log:G.log.map(l=>l.msg)}")
    # --- A. the 20 new NPCs: every attack option, ability and Legendary Action is wired ---
    table18(1, [['T18Vex', 'Assassin', 'user']], join=False)
    d18 = J(page, """const N=window.NPC_CARDS;const lv=[1,2,3].map(l=>N.filter(n=>n.level===l).length);const bad=[];
      const ms=window.MONSTERS_L1.map((t,i)=>A.t.makeMonster(t,90+i,1));
      ms.forEach(m=>{const nc=N.find(n=>n.id===m.card); if(!nc){bad.push(m.kind+':nocard');return;}
        if(m.atks[0].dmg!==nc.attackDamage) bad.push(m.kind+':dmg');
        Object.entries(m.abil).forEach(([k,a])=>{ if(a.auto===false) bad.push(m.kind+':abil '+k); });
        if(nc.level===3&&!m.la) bad.push(m.kind+':noLA');
        if(nc.attack2&&!nc.attack2.none&&!m.atks[1]) bad.push(m.kind+':noAlt'); if(!m.tactic) bad.push(m.kind+':noTactic'); });
      const f=k=>ms.find(m=>m.kind===k), yd=f('Young Dragon'), tc=f('Troll Chieftain'), cb=f('Crime Boss');
      return {n:N.length,lv,bad,yd:[yd.atks[0].dmg,yd.atks[1].area,yd.atks[1].radius,yd.la.name], tc:[tc.abil.Multiattack.multiattack,!!tc.abil['Legendary Reaction']], cb:[cb.atks[0].dmg,cb.abil.Multiattack.multiattack,!!cb.abil['Dodge reaction']]}""")
    # v1.18: text-only (played by hand) abilities and L3 cards without a Legendary Reaction are part of the user's NPC lock, not wiring gaps
    HAND = ['Swamp Witch:abil Summon Swamp Creatures', 'Dark Knight:abil Unyielding attack', 'Lich:abil Summon Zombies', 'Lich:noLA', 'Crime Boss:abil Dodge reaction', 'Crime Boss:noLA', 'Elder Treant:abil Eye Ray effect', 'Elder Treant:abil Central Eye']
    check(d18['n'] == 31 and d18['lv'] == [11, 10, 10] and sorted(d18['bad']) == sorted(HAND), f"v1.18: 31 NPC cards (L1 11 / L2 10 / L3 10); every locked mechanic is wired; only the 'by hand' card texts are not ({d18['bad']})")
    check(d18['yd'] == [2, 'burst', 3, 'Tail Sweep'] and d18['tc'] == [2, True] and d18['cb'] == [2, 2, True],
          f"L3 details (v1.18 locks): Young Dragon Bite 2 + Fire Breath (burst 3) + Tail Sweep; Troll Chieftain Multiattack 2 + Legendary Reaction; Crime Boss/Shadowblade Poisoned Blade 2, Multiattack 2 ({d18['yd']}, {d18['tc']}, {d18['cb']})")
    # --- maps: all 30 Basic maps in the dropdown, grouped by environment ---
    og = J(page, "return [...document.querySelectorAll('#mapSel optgroup')].map(g=>[g.label.replace(/ \\(\\d+\\)/,''),g.children.length])")
    envs = dict(og)
    check(sum(envs.values()) == 30 and envs == {'Cave': 4, 'Buildings': 6, 'City': 4, 'Sewer': 4, 'Mountain': 4, 'River': 4, 'Coast': 4},
          f'the map dropdown has all 30 Basic maps grouped by environment ({og})')
    old3 = J(page, "return ['goblin-lair','mushroom-cavern','forest-river'].map(id=>!!document.querySelector('#mapSel option[value=\"'+id+'\"]'))")
    check(all(old3), 'the 3 existing maps are still in the dropdown (same ids, same pictures)')
    J(page, "const s=document.getElementById('mapSel');s.size=18;s.style.height='auto';s.style.position='relative';s.style.zIndex=5;s.value='MAP-CST-02';")
    page.wait_for_timeout(100); page.screenshot(path=SHOTS + 'v18-map-dropdown.png')
    mids = J(page, "return CONFIG.maps.map(m=>m.id)")
    badmaps = []
    for mid in mids:
        J(page, f"A.store.mapId='{mid}';A.store.encMode='random';A.store.pool='Goblins (Goblin, Hob-Goblin, Goblin Mage)';localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")
        page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.wait_for_selector('#startBattle')
        r = page.evaluate("""() => new Promise(res => { const G = window.__AI.G, u = getComputedStyle(document.getElementById('map')).backgroundImage.slice(5, -2), i = new Image();
          const units = [...G.heroes, ...G.monsters], av = G.map.avoid || {};
          const ok = units.every(x => x.c >= 0 && x.r >= 1 && !av[x.c + ',' + x.r]) && document.querySelectorAll('.token').length === units.length;
          i.onload = () => res([G.map.id, i.naturalWidth, i.naturalHeight, ok, G.map.grid ? G.map.grid.ok : true]); i.onerror = () => res([G.map.id, 0, 0, ok, false]); i.src = u; })""")
        if not (r[0] == mid and r[1] >= 1280 and abs(r[1] / max(1, r[2]) - 16 / 9) < 0.02 and r[3] and r[4]): badmaps.append(r)
    check(not badmaps and len(mids) == 30, f'every map loads at the table: 16:9 image, hex grid checked, all tokens start on open hexes ({len(mids)} maps; bad: {badmaps})')
    # --- B2. Critical = +1 Damage (heroes and NPCs); Brutal and Dirty Blade overlaps ---
    table18(1, [['T18Vex', 'Assassin', 'user'], ['T18Mer', 'Wizard', 'user'], ['T18Wen', 'Druid', 'user']], 'human', ['Goblin', 'Hob-Goblin', 'Bandit', 'Troll Brute', 'Thornwood Stalker', 'Goblin'])
    begin()
    cfg = J(page, "return [CONFIG.combat.critBonusDamage, CONFIG.combat.critBonusUserApproved, CONFIG.npc.brutalStacksWithCrit]")
    check(cfg == [1, True, True], f'CONFIG: critBonusDamage 1 (user-approved), Brutal stacks with it (OPEN) ({cfg})')
    H = J(page, "return Object.fromEntries(G.heroes.map(h=>[h.name,h.id]))"); M = J(page, "return Object.fromEntries(G.monsters.map(m=>[m.name,m.id]))")
    J(page, "G.heroes.forEach(h=>{h.cards.abilities=[];h.hand=[];h.spells=[];h.maxLife=h.life=20;h.stats.tough=2;}); A.renderTable();")
    crit = {}
    for mn, hn in [('Goblin 1', 'T18Vex'), ('Hob-Goblin 1', 'T18Mer'), ('Bandit 1', 'T18Wen'), ('Troll Brute 1', 'T18Vex')]:
        place({H[hn]: [10, 8], M[mn]: [11, 8]})
        J(page, f"A.byId('{H[hn]}').life=20;A.byId('{H[hn]}').poison=0;")
        mattack(M[mn], H[hn], None, 0.999)
        crit[mn] = J(page, f"const h=A.byId('{H[hn]}');return [20-h.life,h.poison]")
    check(crit == {'Goblin 1': [2, 0], 'Hob-Goblin 1': [3, 0], 'Bandit 1': [2, 2], 'Troll Brute 1': [3, 0]},
          f"NPC Critical +1: Goblin 1 -> 2, Hob-Goblin Brutal 1+1+1 = 3 (stacks, OPEN), Bandit 2 + Dirty Blade Poisoned 2 (no overlap), Troll Brute 2 -> 3 ({crit})")
    vex = make_turn('T18Vex'); place({vex: [10, 8], M['Goblin 1']: [11, 8]})
    J(page, f"A.byId('{M['Goblin 1']}').life=A.byId('{M['Goblin 1']}').maxLife=10;A.renderTable();")
    page.select_option('#atkTarget', M['Goblin 1'])
    J(page, "window.__rnd=Math.random;Math.random=()=>0.999;"); page.click('#rollAtk'); J(page, "Math.random=window.__rnd;")
    hp = J(page, "return [G.atk.crit, G.atk.dmgParts, G.atk.dmg]")
    check(hp[0] and ['Critical', 1] in hp[1], f'hero Critical: +1 Damage part "Critical" ({hp[1]})')
    page.click('#applyDmg'); page.wait_for_timeout(300)
    # --- B1. heal audit: every heal names its source; an unexplained Life gain is flagged ---
    au = page.evaluate(f"(()=>{{const A=window.__AI,G=A.G;const g=A.byId('{M['Goblin 2']}');g.life=g.maxLife-1;A.t.syncLife();g.life+=1;A.renderTable();return [G.unexplained.length,G.log[0].msg]}})()")
    check(au[0] >= 1 and 'Life audit' in au[1], f'the life audit flags any Life gain with no logged source ({au[1][:90]})')
    J(page, "G.unexplained=[];")
    sw = run_js(f"""const h=A.byId('{vex}');G.turn=G.order.indexOf(h.id);h.control='npc';h.hand=['ASN-PWR-10'];h.playsUsed=0;h.life=h.maxLife-3;h.attacks=[];A.t.syncLife();
      G.monsters.forEach(m=>{{m.c=26;m.r=16+(m.id.length%2);}}); await A.t.autoHeroTurn(h); return G.heals.slice(-1)[0];""")
    check(sw and sw.get('src', '').startswith('Second Wind'), f"the Assassin's only heal is the power-up Second Wind (ASN-PWR-10), auto-played by the NPC hero and logged with its source ({sw})")
    J(page, f"const h=A.byId('{vex}');h.control='user';G.busy=false;G.aiTurn=null;")
    # --- B5. NPC Dash: Auto DM, plus the Human DM Dash button ---
    gob = M['Goblin 1']
    place({H['T18Vex']: [2, 2], H['T18Mer']: [3, 2], H['T18Wen']: [2, 3], gob: [24, 14]})
    ds = run_js(f"""const g=A.byId('{gob}');G.turn=G.order.indexOf(g.id);G.dmMode='auto';A.t.npcTurnStart(g);g.moveLeft=A.t.effSpeed(g);const p0={{c:g.c,r:g.r}};
      const realEnd=A.t.endTurn; await A.autoMonsterTurn(g); return [A.hexDist(p0,g), A.t.effSpeed(g), G.log.find(l=>/Dashes/.test(l.msg))?.msg||'', g.attacksMade||0];""")
    check(ds and ds[0] > ds[1] and 'Dashes' in ds[2] and ds[3] == 0, f'Auto DM: an NPC with no hero in range of any attack Dashes (moved {ds and ds[0]} > Speed {ds and ds[1]}, no attack) ({ds and ds[2][:80]})')
    J(page, "G.busy=false;G.aiTurn=null;")
    place({H['T18Vex']: [2, 2], H['T18Mer']: [3, 2], H['T18Wen']: [2, 3], gob: [24, 14]})
    J(page, f"const g=A.byId('{gob}');G.dmMode='human';G.over=null;G.turn=G.order.indexOf(g.id);A.t.npcTurnStart(g);g.moveLeft=A.t.effSpeed(g);A.renderTable();")
    page.click('#dmDash'); page.wait_for_timeout(150)
    hd = J(page, f"const g=A.byId('{gob}');return [g.moveLeft, A.t.effSpeed(g), g.dashed, !!document.querySelector('#dmAttack:not([disabled])')]")
    check(hd[0] == 2 * hd[1] and hd[2] and not hd[3], f'Human DM: the Dash button gives 2 x Speed of movement and no attack ({hd})')
    # --- Tactics: Skirmisher steps away and shoots; can't step away two turns in a row ---
    ts = M['Thornwood Stalker 1']
    place({H['T18Vex']: [10, 8], ts: [11, 8], H['T18Mer']: [3, 3], H['T18Wen']: [3, 5]})
    sk = run_js(f"""const s=A.byId('{ts}');G.dmMode='auto';G.turn=G.order.indexOf(s.id);s.turnCount++;A.t.npcTurnStart(s);s.moveLeft=A.t.effSpeed(s);const p0={{c:s.c,r:s.r}};
      await A.autoMonsterTurn(s); const a=[A.hexDist(p0,{{c:s.c,r:s.r}})>0, Math.min(...G.heroes.map(h=>A.hexDist(s,h))), G.log.find(l=>/^Thornwood Stalker 1 attacks/.test(l.msg))?.msg||''];
      G.busy=false; const v=A.byId('{H['T18Vex']}'); v.c=s.c-1; v.r=s.r; if(A.hexDist(v,s)!==1){{v.c=s.c+1;}}
      s.turnCount++; A.t.npcTurnStart(s); s.moveLeft=A.t.effSpeed(s); const p1={{c:s.c,r:s.r}}; G.turn=G.order.indexOf(s.id); await A.autoMonsterTurn(s);
      return a.concat([s.c===p1.c&&s.r===p1.r, G.log.find(l=>/^Thornwood Stalker 1 attacks/.test(l.msg))?.msg||'', G.log.some(l=>/two turns in a row/.test(l.msg))]);""")
    check(sk and sk[0] and sk[1] > 1 and 'Thorn Darts' in sk[2] and sk[3] and 'Thorn Lash' in sk[4] and sk[5],
          f'Skirmisher: steps away from melee and uses its ranged option; next turn it may not step away again, so it stays and fights ({sk and [sk[2][:60], sk[4][:60]]})')
    J(page, "G.busy=false;G.aiTurn=null;G.dmMode='human';")
    # --- B3. Dying: Down, 3 rounds, 3 hits, heal-up, death, defeat ---
    J(page, "G.heroes.forEach(h=>{h.life=h.maxLife=5;h.dead=false;h.downRounds=0;h.downHits=0;});A.t.syncLife();A.renderTable();")
    v, mer, wen = H['T18Vex'], H['T18Mer'], H['T18Wen']
    place({v: [10, 8], mer: [12, 8], wen: [13, 10], gob: [11, 8]})
    dn = J(page, f"""const h=A.byId('{v}');A.t.damage(h,9,{{}});A.UI.open.add(h.id);A.renderTable();
      const p=document.querySelector('.hero-panel[data-unit="{v}"]');return [A.t.isDownHero(h), p.querySelector('.hp-status').textContent, !!document.querySelector('.token[data-tok="{v}"].dying'), G.over]""")
    check(dn[0] and 'Down: 3 rounds / 0 of 3 hits' in dn[1] and dn[2] and not dn[3], f'a hero at 0 Life is Down, not dead: badge "{dn[1][:40]}", token stays, the fight goes on')
    TICK = f"const h=A.byId('%s');G.acted=new Set();h.downRound=G.round-1;G.turn=Math.max(-1,G.order.indexOf(h.id)-1);G.busy=false;await A.t.nextTurn();G.busy=false;return [h.downRounds,h.dead];"
    t1 = run_js(TICK % v)
    hitr = run_js(f"const h=A.byId('{v}');A.t.downHit(h,A.byId('{gob}'));A.UI.open.add(h.id);A.renderTable();return document.querySelector('.hero-panel[data-unit=\"{v}\"] .hp-status').textContent;")
    t2 = run_js(TICK % v)
    J(page, f"A.UI.open.add('{v}');G.turn=G.order.indexOf('{mer}');A.renderTable();")
    page.mouse.move(5, 400); page.screenshot(path=SHOTS + 'v18-down-hero.png')
    bd = J(page, f"return document.querySelector('.hero-panel[data-unit=\"{v}\"] .hp-status').textContent")
    check(t1 == [2, False] and '1 of 3 hits' in hitr and t2 == [1, False] and 'Down: 1 round / 1 of 3 hits' in bd, f'Down counts down at the hero\'s turn (3 -> 2 -> 1) and counts enemy hits ("{bd[:40]}")')
    up = J(page, f"const h=A.byId('{v}');A.t.healBy(A.byId('{mer}'),h,2,'Healing test (Merlin)');A.renderTable();return [h.life,A.t.isDownHero(h),G.log.slice(0,3).map(l=>l.msg).join(' | ')]")
    check(up[0] == 2 and not up[1] and 'back up' in up[2], f'any heal brings a Down hero back up by that amount ({up[0]} Life: {up[2][:90]})')
    k3 = J(page, f"""const h=A.byId('{v}'),g=A.byId('{gob}');A.t.damage(h,9,{{}});A.t.downHit(h,g);A.t.downHit(h,g);A.t.downHit(h,g);A.renderTable();
      return [h.dead, !document.querySelector('.token[data-tok="{v}"]'), document.querySelector('.hero-panel[data-unit="{v}"] .hp-status').textContent, NARR.history.some(x=>x.key==='deadPc'||/dead|breathed|never to rise/.test(x.text||''))]""")
    check(k3[0] and k3[1] and 'Dead' in k3[2] and k3[3], f'3 enemy hits on a Down hero kill them; dead heroes leave the map; the narrator says so ({k3})')
    J(page, f"const h=A.byId('{mer}');A.t.damage(h,9,{{}});")
    r3 = [run_js(TICK % mer) for _ in range(3)]
    check(r3 == [[2, False], [1, False], [0, True]], f'not healed within 3 rounds: the Down hero dies ({r3})')
    pt = J(page, f"""const h=A.byId('{wen}'),g=A.byId('{gob}');const b=G.heroes.find(x=>x.id==='{v}');
      const d=A.byId('{mer}'); d.dead=false; d.life=0; d.downRounds=2; d.c=g.c-1; d.r=g.r; if(A.hexDist(d,g)!==1)d.c=g.c+1; h.c=g.c+2; h.r=g.r; g.moveLeft=3;
      const a=A.t.pickTarget(g)?.id; h.c=27; h.r=17; g.moveLeft=0; const far=[...G.heroes,...(G.comps||[])].filter(x=>x!==d&&x!==h).map((x,i)=>[x,x.c,x.r,(x.c=27-i-1,x.r=17)]);   /* v1.10.2: park companions too (they are targetable; a random earlier battle could leave the Wolf next to the Goblin) */ const c=A.t.pickTarget(g)?.id; far.forEach(([x,c0,r0])=>{{x.c=c0;x.r=r0;}}); return [a,c]""")
    check(pt[0] not in (None, mer) and pt[1] == mer, f'Auto DM targeting (OPEN): prefers a standing hero; attacks a Down hero only when no standing hero is reachable ({pt})')
    df = J(page, f"G.over=null;const h=A.byId('{wen}');A.t.damage(h,99,{{}});const e=A.t.checkEnd();return [e,G.over,G.heroes.map(x=>x.dead?'dead':A.t.isDownHero(x)?'down':'up')]")
    check(df[1] == 'lose' and 'up' not in df[2], f'defeat when every hero is dead or Down ({df})')
    # --- card browser: larger strip cards and a full-height close-up ---
    table18(1, [['T18Vex', 'Assassin', 'user'], ['T18Mer', 'Wizard', 'user']], 'human', ['Goblin'])
    begin()
    vx = make_turn('T18Vex')
    J(page, f"const h=A.byId('{vx}');h.hand=['ASN-PWR-08','ASN-PWR-01','ASN-PWR-06','ASN-PWR-17','ASN-PWR-22'];h.playsUsed=0;A.renderTable();")
    page.click('#browseCards'); page.wait_for_selector('.card-browser')
    page.wait_for_function("[...document.querySelectorAll('.cb-item img')].every(i=>i.complete)", timeout=8000)
    cbz = J(page, "const im=document.querySelector('.cb-item img').getBoundingClientRect();return [Math.round(im.width),Math.round(im.height),innerHeight]")
    page.evaluate("document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v18-card-browser-large.png')
    page.click('.cb-item[data-cbi="0"] img'); page.wait_for_selector('.zoom.full img'); page.wait_for_function("document.querySelector('.zoom.full img').complete")
    zh = J(page, "const r=document.querySelector('.zoom.full img').getBoundingClientRect();return [Math.round(r.height),innerHeight]")
    check(cbz[0] >= 360 and cbz[1] >= cbz[2] - 300, f'card browser: strip cards at least 360 px wide and as tall as the viewport allows ({cbz[0]}x{cbz[1]} in a {cbz[2]} px window)')
    check(zh[0] >= zh[1] - 60, f'card browser close-up is full height ({zh[0]} of {zh[1]} px)')
    page.keyboard.press('Escape'); J(page, "document.querySelectorAll('.modal-back').forEach(m=>m.remove())")
    # --- L3: Legendary Actions (both DM modes), area breath + recharge, Multiattack, Menace, Unbreakable, Hardened, Bloodied, Unstoppable ---
    table18(3, [['T18Vex', 'Assassin', 'user'], ['T18Bra', 'Warrior', 'user'], ['T18Ald', 'Paladin', 'user']], 'human', ['Young Dragon', 'Troll Chieftain', 'Elder Treant', 'Stone Giant'], mapid='MAP-MTN-02')
    begin()
    H = J(page, "return Object.fromEntries(G.heroes.map(h=>[h.name,h.id]))"); M = J(page, "return Object.fromEntries(G.monsters.map(m=>[m.kind,m.id]))")
    v, br, al = H['T18Vex'], H['T18Bra'], H['T18Ald']; yd, tc, et, sg = M['Young Dragon'], M['Troll Chieftain'], M['Elder Treant'], M['Stone Giant']
    J(page, "G.heroes.forEach(h=>{h.hand=[];h.spells=[];h.maxLife=h.life=30;}); G.monsters.forEach(m=>{m.life=m.maxLife;m.size='Medium';}); A.t.syncLife();")   # v1.11: these ability checks use 1-hex tokens; Giant footprints are checked in e2e_v111.py
    vx = make_turn('T18Vex')
    place({v: [10, 8], yd: [11, 8], br: [5, 5], al: [5, 7], tc: [24, 2], et: [25, 15], sg: [26, 9]})
    J(page, f"G.laPool=A.t.laPoolSize();G.laDamaging=0;G.laRound=G.round;G.dmMode='human';G.order=['{v}',...G.order.filter(i=>i!=='{v}')];G.turn=0;A.renderTable();")
    page.click('#endTurn')
    page.wait_for_selector('.modal.ask.la-modal', timeout=8000)
    lam = J(page, "return document.querySelector('.la-modal').textContent")
    page.screenshot(path=SHOTS + 'v18-dm-l3-boss.png')
    page.click('.la-modal button[data-i="0"]')
    for _ in range(80):
        page.wait_for_timeout(60)
        if answer_modals(page): continue
        if J(page, "return !G.busy && (G.laUsed||[]).length>0"): break
    lh = J(page, f"return [G.laUsed.slice(-1)[0], G.laPool, A.t.laPoolSize(), G.laDamaging, A.t.laAvailable(A.byId('{yd}')), G.log.find(l=>/Legendary Action/.test(l.msg))?.msg||'']")
    check('Tail Sweep' in lam and lh[0]['mode'] == 'human' and lh[0]['name'] == 'Tail Sweep' and lh[2] == 2 and lh[1] == 1 and lh[3] == 1 and lh[4] is False,
          f"Human DM: Legendary Action prompt at the end of a hero's turn; Tail Sweep used; pool 2 (3 heroes) -> 1; no 2nd damaging one this round ({lh[5][:80]})")
    la2 = run_js(f"""G.dmMode='auto';G.laPool=2;G.laDamaging=0;G.busy=false;const h=A.byId('{v}'),d=A.byId('{yd}');d.c=h.c+1;d.r=h.r;if(A.hexDist(d,h)!==1)d.c=h.c-1;
      const n0=G.laUsed.length; await A.t.legendaryWindow(h); return [G.laUsed.length-n0, G.laUsed.slice(-1)[0]];""")
    check(la2 and la2[0] == 1 and la2[1]['mode'] == 'auto', f'Auto DM uses a Legendary Action itself at the end of a hero turn ({la2})')
    # breath: area, one roll per hero, recharge 5-6
    br3 = run_js(f"""G.dmMode='human';const d=A.byId('{yd}'),hs=['{v}','{br}','{al}'].map(A.byId);d.c=14;d.r=8;hs[0].c=12;hs[0].r=8;hs[1].c=15;hs[1].r=10;hs[2].c=16;hs[2].r=6;
      A.t.npcTurnStart(d); const left0=d.attacksLeft; const rnd=Math.random; Math.random=()=>0.5; const n0=G.log.length;
      await A.t.monsterAttack(d, hs[0], 'alt'); const lines=G.log.slice(0,G.log.length-n0).filter(l=>/^Young Dragon 1 attacks .* \\(Fire Breath, area/.test(l.msg)).length;
      const rec=d.recharging.alt; Math.random=()=>0.0; d.turnCount++; A.t.npcTurnStart(d); const still=d.recharging.alt; Math.random=()=>0.9; d.turnCount++; A.t.npcTurnStart(d); Math.random=rnd;
      return [left0, lines, rec, still, d.recharging.alt];""")
    check(br3 == [2, 3, True, True, False], f'Young Dragon: Multiattack 2; Fire Breath hits every hero within 3 (one roll each), then recharges only on a d6 of 5-6 ({br3})')
    mz = J(page, f"""const t=A.byId('{tc}'),h=A.byId('{v}');t.c=h.c+1;t.r=h.r;if(A.hexDist(t,h)!==1)t.c=h.c-1;const l0=h.life;A.t.npcMenace(t);const men=l0-h.life;
      t.life=t.maxLife; const u1=A.t.damage(t,3,{{byHero:true}}); const u2=A.t.damage(t,1,{{byHero:true}});
      const g=A.byId('{sg}'); const g0=g.life; const hd=A.t.damage(g,2,{{byHero:true}});
      t.life=5; A.t.damage(t,1,{{crit:true,byHero:true}}); t.turnCount++; A.t.npcTurnStart(t); const noRegen=t.life; t.turnCount++; A.t.npcTurnStart(t);
      return [men,u1,t.ubUsed,u2,hd,g0-g.life,noRegen,t.life]""")
    check(mz == [1, 1, 1, 1, 1, 1, 4, 6], f'Menace 1 at turn start; Unbreakable reduces a 3-Damage hit to 1 (v1.9: never 0); Hardened 2 -> 1; a Critical stops Regenerate 2 for one turn ({mz})')
    bl = J(page, f"""const t=A.byId('{et}');const n0=G.monsters.length;t.life=t.maxLife;A.t.damage(t,Math.ceil(t.maxLife/2),{{byHero:true}});
      const add=G.monsters.slice(n0).map(m=>m.kind); const i=G.order.indexOf(t.id); const h=A.byId('{v}'); h.c=t.c-1; h.r=t.r; const p0=[t.c,t.r];
      A.t.E.push(h,t,2,1); A.t.E.weaken?A.t.E.weaken(t,h,'test'):0; return [add, G.order.slice(i+1,i+1+add.length).every(id=>add.length&&G.monsters.find(m=>m.id===id)), t.c===p0[0]&&t.r===p0[1], t.fx.some(f=>f.weakened)]""")
    check(bl[0] == ['Woodlan Creature', 'Woodlan Creature'] and bl[1] and bl[2] and not bl[3], f'Elder Treant: Bloodied calls 2 Woodland Creatures acting right after it; Unstoppable blocks push and -1 Attack ({bl})')
    # --- full battles: L2 Auto DM (NPC heroes), L3 Auto + Human DM with Legendary Actions; no unexplained heals ---
    party = [['T18Vex', 'Assassin', 'npc'], ['T18Ald', 'Paladin', 'npc'], ['T18Wen', 'Druid', 'npc'], ['T18Ran', 'Ranger', 'npc']]
    fb = [full_battle(2, party, 'auto', pool='Any Level 2 creature', mapid='MAP-CITY-01'),
          full_battle(3, party, 'auto', ['Young Dragon'], mapid='MAP-CAVE-02'),
          full_battle(2, party, 'auto', ['Troll Brute', 'Dark Knight'], mapid='MAP-RIVR-02')]
    for f in fb: all_logs.extend(f['log'])
    bad_src = [h for f in fb for h in (f['heals'] or []) if not h.get('src') or 'no source' in h['src']]
    check(all(f['over'] in ('win', 'lose') for f in fb), f"long Auto DM battles (L2 pool, L3 Young Dragon, L2 Troll Brute + Dark Knight) all end ({[(f['over'], f['round']) for f in fb]})")
    check(not any(f['unexplained'] for f in fb) and not bad_src and all('source:' in l for f in fb for l in f['healLines']),
          f"no unexplained heals over long battles; every heal names its source ({sum(len(f['heals'] or []) for f in fb)} heals: {sorted(set(h['src'].split(' (')[0] for f in fb for h in (f['heals'] or [])))})")
    # v1.12: L3 heroes now hold more cards (cumulative picks), so the Young Dragon can fall in round 1 before any Legendary Action window:
    # if that happens, fight the same L3 battle again (up to 2 more times) instead of reading a battle that never reached a hero's turn end
    la_runs = [fb[1]]
    while len(la_runs) < 3 and not any(x['mode'] == 'auto' for r in la_runs for x in (r['la'] or [])):
        la_runs.append(full_battle(3, party, 'auto', ['Young Dragon'], mapid='MAP-CAVE-02')); all_logs.extend(la_runs[-1]['log'])
    la_all = [x for r in la_runs for x in (r['la'] or [])]
    check(any(x['mode'] == 'auto' for x in la_all), f"Auto DM fires Legendary Actions in a full L3 battle ({[x['name'] for x in la_all][:5]}; {len(la_runs)} battle(s), rounds {[r['round'] for r in la_runs]})")
    table18(3, [['T18Vex', 'Assassin', 'user'], ['T18Bra', 'Warrior', 'user'], ['T18Ald', 'Paladin', 'user']], 'human', ['Troll Chieftain'], mapid='MAP-MTN-01')
    all_logs.extend(play_battle(page, 'human-L3-boss', max_steps=1600))
    hl = J(page, "return [G.laUsed||[], G.unexplained||[]]")
    check(any(x['mode'] == 'human' for x in hl[0]) and not hl[1], f"Human DM full L3 battle: Legendary Action prompts answered at the end of hero turns ({len(hl[0])} used), no unexplained heals")
    # --- DM picker: level filters, Role badges, priced EP ---
    table18(2, [['T18Vex', 'Assassin', 'user'], ['T18Ald', 'Paladin', 'user'], ['T18Wen', 'Druid', 'user']], 'auto', join=False)
    page.click('#dmSetup'); page.wait_for_selector('#lvTabs')
    page.click('[data-lv="2"]'); page.wait_for_timeout(100)
    pk = J(page, "return [document.querySelectorAll('.ctile').length, [...document.querySelectorAll('.ctile')].every(t=>t.dataset.level==='2'&&t.querySelector('.st.role')&&t.querySelector('.st.tac')), document.querySelector('#epBudget').textContent]")
    page.click('[data-lv="1"]'); page.wait_for_timeout(100)
    gp = J(page, "const t=document.querySelector('.ctile[data-kind=\"Goblin\"] .ep');return t?t.textContent:''")
    page.click('[data-lv="3"]'); page.wait_for_timeout(100)
    page.click('[data-plus="Young Dragon"]'); page.wait_for_timeout(100)
    wn = J(page, "return [...document.querySelectorAll('.encwarn')].map(e=>e.textContent).join(' | ')")
    page.screenshot(path=SHOTS + 'v18-dm-picker.png')
    check(pk[0] == 10 and pk[1] and pk[2] == '12', f'DM picker: Level 2 filter shows the 10 L2 NPCs with Role and Tactic badges; budget 3 PCs x (L2 + 2) = 12 ({pk})')
    check(gp.startswith('2 EP'), f"Malcom pricing: a Level 1 Goblin costs 1 + 1 = 2 EP in a Level 2 fight ({gp})")
    check('Above the party' in wn, f'picker warns about an NPC above the party Level ({wn[:90]})')
    page.click('#encClear'); page.wait_for_timeout(80)
    J(page, "A.store.pool='Any creature up to the party level (priced)';localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")
    page.click('#dmBack'); page.wait_for_selector('#dmSetup'); page.click('#dmSetup'); page.wait_for_selector('#encRandom')
    page.click('#encRandom'); page.wait_for_timeout(100)
    rb = J(page, "return [document.querySelector('#epSpent').textContent, A.store.custom.items.map(i=>A.MON[i.kind].level)]")
    check(int(rb[0]) <= 12 and rb[1] and max(rb[1]) <= 2, f'random encounter: up to the party level, priced, within the budget ({rb})')
    J(page, "A.store.characters=A.store.characters.filter(c=>!String(c.id).startsWith('t18'));A.store.seats=[];A.store.custom={items:[],area:'east'};localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));")
    # =====================================================================
    # v1.9 checks (user playtest notes 1-6 + rulebook §16 area spells / casts per turn)
    # =====================================================================
    print('--- v1.9 ---')
    # --- 4. stat growth: +1 Life / Attack / Skill per level above 1 ---
    lb = J(page, "return ['Fighter','Caster','Hybrid'].map(t=>[1,2,3].map(l=>{const b=A.t.levelBase(t,l);return [b.life,b.atk,b.skill,b.speed,b.tough,b.res];}))")
    check(lb[0][0][:3] == [5, 1, 1] and lb[0][2][:3] == [7, 3, 3] and lb[0][2][3:] == lb[0][0][3:] and lb[1][2][:3] == [lb[1][0][0] + 2, 3, 3] and lb[2][1][:3] == [lb[2][0][0] + 1, 2, 2],
          f'stat growth: +1 Life, +1 Attack, +1 Skill per level above 1 (Warrior L1 5/1/1 -> L3 7/3/3; other stats unchanged) ({lb})')
    page.goto(URL); page.wait_for_selector('#create')
    page.click('#create'); page.wait_for_selector('#crNext')
    page.click('[data-type="Fighter"]'); page.click('[data-lvl="3"]'); page.click('[data-style="Warrior"]'); page.click('#crNext')
    fill_step(page, ('WAR-EQP-01',)); fill_step(page, ('WAR-ABL-02',)); fill_step(page, ())
    page.fill('#cname', 'Brakka L3'); page.wait_for_timeout(100)
    sh = J(page, "const g=k=>document.querySelector('#sheetStats [data-stat=\"'+k+'\"] b')?.textContent;return {life:g('life'),atk:g('atk'),skill:g('skill'),note:document.querySelector('#growthNote')?.textContent||'',lines:[...document.querySelectorAll('.atklines.sheet .atkline')].map(e=>e.textContent.replace(/\\s+/g,' ').trim())}")
    page.screenshot(path=SHOTS + 'v19-sheet-l3.png')
    melee = next((x for x in sh['lines'] if 'Melee' in x), '')
    check(int(sh['life']) >= 7 and sh['atk'] == '3' and sh['skill'] == '3' and 'Level 3' in sh['note'], f"character sheet shows the L3 Warrior growth: Life 7+ (cards add more), Attack 3, Skill 3 ({sh['life']}/{sh['atk']}/{sh['skill']}; {sh['note'][:60]})")
    check('Weapon Training +1' in melee and 'Longsword +1' in melee and '+5' in melee, f'the sheet shows the full melee bonus: base 3 + Longsword 1 + Weapon Training 1 = +5 ({melee[:90]})')
    page.goto(URL); page.wait_for_selector('#joinTable')
    # --- 1. Weapon Training (and other passive cards) in the attack roll, the panel chip and Riposte ---
    table18(1, [['T19War', 'Warrior', 'user', {'equipment': ['WAR-EQP-02', 'WAR-EQP-04'], 'abilities': ['WAR-ABL-02']}], ['T19Wiz', 'Wizard', 'user', {'equipment': ['WIZ-EQP-01'], 'abilities': ['WIZ-ABL-01'], 'spells': ['WIZ-SPL-07', 'WIZ-SPL-02', 'WIZ-SPL-06']}]],
            'human', ['Goblin', 'Goblin', 'Goblin', 'Troll'], mapid='goblin-lair')
    begin()
    w = make_turn('T19War'); wz = J(page, "return G.heroes.find(h=>h.name==='T19Wiz').id"); gobs = J(page, "return G.monsters.filter(m=>m.kind==='Goblin').map(m=>m.id)"); trl = J(page, "return G.monsters.find(m=>m.kind==='Troll').id")
    place({w: [10, 8], gobs[0]: [11, 8], wz: [4, 4], gobs[1]: [24, 3], gobs[2]: [24, 5], trl: [25, 14]})
    wt = J(page, "return [document.querySelector('#rollAtk')?.textContent||'', document.querySelector('.aim')?.nextElementSibling?.textContent||'', document.querySelector('.hero-panel[data-unit=\"%s\"] .atkchip')?.dataset.atk]" % w)
    check('1d6 + 2' in wt[0] and 'Base Attack +1' in wt[1] and 'Weapon Training +1' in wt[1] and wt[2] == '2', f'Weapon Training: L1 Warrior with a Great Axe rolls 1d6 + 2 (base 1 + Weapon Training 1); the panel chip shows +2 ({wt[0]} | {wt[1][:70]} | chip {wt[2]})')
    ps = J(page, "const S=A.t.atkSummary;const f=(a,ids,t)=>Object.fromEntries(S(a,ids,t).map(x=>[x.k,x.v]));return [f(1,['WAR-EQP-01','WAR-ABL-02'],'Fighter'),f(1,['ASN-EQP-01','ASN-ABL-02'],'Fighter'),f(1,['ARC-EQP-03','ARC-ABL-01'],'Fighter'),f(1,['WIZ-EQP-01','WIZ-ABL-01'],'Caster'),f(1,['PAL-ABL-01'],'Hybrid')]")
    check(ps[0].get('Melee') == 3 and ps[2].get('Ranged') == 2 and ps[3].get('Spell') == 3 and ps[4].get('Melee') == 2, f'other passive Attack cards are counted (Longsword + Weapon Training 3, Sharpshooter, Arcane Focus + Crystal Staff, Paladin Weapon Training) ({ps})')
    # --- 6. minimum Damage: a hit always deals >= 1 ---
    md = J(page, f"""const T=A.t, mk=k=>T.makeMonster(A.MON[k]||window.MONSTERS_L1.find(m=>m.name===k),300+Math.floor(Math.random()*900),1);
      const tc=mk('Troll Chieftain'); G.monsters.push(tc); tc.c=20;tc.r=12; const t0=tc.life; const d1=T.damage(tc,3,{{byHero:true}}); const d2=T.damage(tc,4,{{byHero:true}}); const d3=T.damage(tc,1,{{byHero:true}});
      const sg=mk('Stone Giant'); G.monsters.push(sg); sg.c=21;sg.r=12; const s1=T.damage(sg,1,{{byHero:true}}); const s2=T.damage(sg,2,{{byHero:true}});
      const dk=mk('Dark Knight'); G.monsters.push(dk); dk.c=22;dk.r=12; dk.life=1; const k1=T.damage(dk,1,{{byHero:true}}); const kl=dk.life;
      const dk2=mk('Dark Knight'); G.monsters.push(dk2); dk2.c=23;dk2.r=12; dk2.life=3; const k2=T.damage(dk2,5,{{byHero:true}});
      G.monsters=G.monsters.filter(m=>![tc,sg,dk,dk2].includes(m)); A.renderTable();
      return [d1,d2,d3,t0-tc.life,tc.ubUsed,s1,s2,k1,kl,k2,dk2.life]""")
    check(md[:5] == [1, 1, 1, 3, 2] and md[5:7] == [1, 1] and md[7:9] == [1, 0] and md[9:] == [2, 1],
          f'min Damage: Unbreakable reduces a 3+ hit to 1 (was 0); Hardened 2 -> 1 and never below 1; Unyielding only saves from 2+ Life ({md})')
    # a hero hit can't be adjusted below 1 Damage
    g0 = J(page, f"const g=A.byId('{gobs[0]}');g.life=g.maxLife=5;A.renderTable();return g.life")
    page.select_option('#atkTarget', gobs[0]); J(page, "window.__rnd=Math.random;Math.random=()=>0.999;"); page.click('#rollAtk'); J(page, "Math.random=window.__rnd;")
    while answer_modals(page): page.wait_for_timeout(50)
    for _ in range(6):
        if page.query_selector('#dmgMinus:not([disabled])') or page.query_selector('[data-adj="-1"]'): page.click('#dmgMinus' if page.query_selector('#dmgMinus') else '[data-adj="-1"]')
    J(page, "G.atk.adjust=-9;A.t.evalAttack();A.renderTable();")
    a0 = J(page, "return G.atk.dmg")
    page.click('#applyDmg'); page.wait_for_timeout(150)
    while answer_modals(page): page.wait_for_timeout(50)
    g1 = J(page, f"return A.byId('{gobs[0]}').life")
    check(a0 == 1 and g1 == g0 - 1, f'a hero hit adjusted down still deals 1 Damage ({a0}; {g0} -> {g1})')
    # NPC hit vs Plate Armor: still at least 1
    pl = J(page, f"""const h=A.byId('{w}'); h.cards.equipment=['WAR-EQP-10']; h.plateUsed=false; window.__tg=h.stats.tough; h.stats.tough=2; h.life=h.maxLife; h.hand=[]; const l0=h.life; window.__pl=l0; return l0""")
    J(page, f"window.__pd=false;const r=Math.random;Math.random=()=>0.8;A.t.monsterAttack(A.byId('{gobs[0]}'),A.byId('{w}'),'main').finally(()=>{{Math.random=r;window.__pd=true;}});")
    wait_flag()
    pl2 = J(page, f"const h=A.byId('{w}');return [window.__pl-h.life, G.log.slice(0,6).map(l=>l.msg).join(' | ')]")
    check(pl2[0] >= 1, f'Plate Armor can no longer turn a 1-Damage hit into 0 ({pl2[0]} taken; {pl2[1][:120]})')
    J(page, f"const h=A.byId('{w}'); h.cards.equipment=['WAR-EQP-02','WAR-EQP-04']; h.stats.tough=window.__tg; h.life=h.maxLife; A.renderTable();")
    # --- 2. Misty Step: the human player picks the hex ---
    def misty(control):
        J(page, f"""const h=A.byId('{wz}'), g=A.byId('{gobs[1]}'); h.control='{control}'; h.spellDown.clear(); h.life=h.maxLife; h.hand=[]; h.c=12; h.r=8; g.c=15; g.r=8; G.heroes.filter(x=>x!==h).forEach((x,i)=>{{x.c=2+i*2;x.r=2;}});
          G.monsters.filter(m=>m!==g).forEach((m,i)=>{{m.c=20+i;m.r=16;}}); G.order=['{gobs[1]}',...G.order.filter(i=>i!=='{gobs[1]}')]; G.turn=0; G.dmMode='human'; G.busy=false; A.renderTable();
          const prev={{c:g.c,r:g.r}}; g.c=13; g.r=8; window.__pd=false; A.t.monsterMoved(g,prev).finally(()=>window.__pd=true);""")
    misty('user')
    bar = False
    for _ in range(80):
        page.wait_for_timeout(50)
        if page.query_selector('.modal.ask'): page.click('.modal.ask button[data-i="0"]'); continue
        if page.query_selector('#reactBar'): bar = True; break
        if J(page, 'return window.__pd'): break
    ms0 = J(page, f"const h=A.byId('{wz}');return [h.c,h.r,document.querySelectorAll('.overlay polygon.react').length, A.t.PICK.react?A.t.PICK.react.cells.length:0, (A.t.PICK.react?A.t.PICK.react.cells:[]).sort((a,b)=>b.cost-a.cost||a.c-b.c)[0]]")
    page.mouse.move(5, 300); page.screenshot(path=SHOTS + 'v19-misty-step.png')
    check(bar and ms0[:2] == [12, 8] and ms0[2] == ms0[3] > 0, f'Misty Step: the human player gets highlighted hexes and the Wizard is NOT moved automatically ({ms0[:4]})')
    tgt = ms0[4]
    if tgt: drag_unit(page, wz, tgt['c'], tgt['r'])
    wait_flag()
    ms1 = J(page, f"const h=A.byId('{wz}');return [h.c,h.r,!!A.t.PICK.react,G.log.slice(0,3).map(l=>l.msg).join(' | ')]")
    check(tgt and ms1[:2] == [tgt['c'], tgt['r']] and not ms1[2] and 'Teleports' in ms1[3], f'Misty Step: dragging to a highlighted hex teleports the Wizard there ({ms1})')
    misty('npc')
    wait_flag()
    ms2 = J(page, f"const h=A.byId('{wz}');return [h.c,h.r,!!document.querySelector('#reactBar')]")
    check(ms2[:2] != [12, 8] and not ms2[2], f'a computer-played Wizard still auto-places its Misty Step ({ms2})')
    J(page, f"A.byId('{wz}').control='user';")
    # --- 5. extra attacks: Fighter L3 = 3 attacks; undo restores them ---
    table18(3, [['T19War', 'Warrior', 'user', {'equipment': ['WAR-EQP-01', 'WAR-EQP-04'], 'abilities': ['WAR-ABL-02', 'WAR-ABL-03']}], ['T19Pal', 'Paladin', 'user'], ['T19Wiz', 'Wizard', 'user', {'spells': ['WIZ-SPL-02', 'WIZ-SPL-06', 'WIZ-SPL-14', 'WIZ-SPL-16', 'WIZ-SPL-18', 'WIZ-SPL-20']}]],
            'human', ['Goblin', 'Goblin', 'Goblin', 'Bandit'], mapid='goblin-lair')
    begin()
    w = make_turn('T19War'); pal = J(page, "return G.heroes.find(h=>h.name==='T19Pal').id"); wz = J(page, "return G.heroes.find(h=>h.name==='T19Wiz').id"); mons = J(page, "return G.monsters.map(m=>m.id)")
    place({w: [10, 8], mons[0]: [11, 8], mons[1]: [9, 8], mons[2]: [10, 7], pal: [4, 4], wz: [4, 6], mons[3]: [25, 14]})
    J(page, "G.monsters.forEach(m=>{m.life=m.maxLife=20;});A.renderTable();")
    n3 = J(page, f"return A.byId('{w}').attacks.filter(t=>t.kind==='normal').length")
    st = J(page, f"const h=A.byId('{w}');return [h.stats.life,h.stats.atk,h.stats.skill,h.maxLife]")
    def atk_once(t):
        page.select_option('#atkTarget', t); J(page, "window.__rnd=Math.random;Math.random=()=>0.6;"); page.click('#rollAtk'); J(page, "Math.random=window.__rnd;")
        while answer_modals(page): page.wait_for_timeout(50)
        if page.query_selector('#applyDmg'): page.click('#applyDmg')
        elif page.query_selector('#missOk'): page.click('#missOk')
        for _ in range(10):
            page.wait_for_timeout(40)
            if not answer_modals(page): break
    atk_once(mons[0])
    n2 = J(page, f"return [A.byId('{w}').attacks.filter(t=>t.kind==='normal').length, document.querySelector('#atkLeft')?.textContent||'']")
    page.mouse.move(5, 300); page.screenshot(path=SHOTS + 'v19-fighter-multiattack.png')
    check(n3 == 3 and n2[0] == 2 and 'weapon attack + a weapon attack' in n2[1], f'Fighter L3 makes 3 attacks: 3 at the start of the turn, 2 left after the first ({n3}, {n2})')
    check(st[1] >= 3 and st[2] == 3, f'L3 Warrior at the table: Attack 3+ and Skill 3 from leveling ({st})')
    for _ in range(4):
        page.click('#undo'); page.wait_for_timeout(150)
        if J(page, f"const h=A.byId('{w}');return !(G.atk&&G.atk.d6!=null)&&!(h.acts||[]).length"): break
    nu = J(page, f"const h=A.byId('{w}');return [h.attacks.filter(t=>t.kind==='normal').length,(h.acts||[]).length]")
    check(nu == [3, 0], f'Undo gives the attack back (3 attacks, no actions used) ({nu})')
    atk_once(mons[0]); atk_once(mons[1]); atk_once(mons[2])
    n0 = J(page, f"return [A.byId('{w}').attacks.filter(t=>t.kind==='normal').length, G.log.filter(l=>/^T19War attacks /.test(l.msg)).length]")
    check(n0 == [0, 3], f'after 3 attacks the Fighter has none left ({n0})')
    # Hybrid / Caster action combinations (unit level, from CONFIG.turnActions)
    combos = J(page, f"""const T=A.t, H=A.byId('{pal}'), Z=A.byId('{wz}'), r={{}};
      const at=(h,l,acts)=>{{const lv=h.level;h.level=l;h.acts=acts;const o=[T.wLeft(h),T.spellSlotOK(h,1),T.spellSlotOK(h,2),T.spellSlotOK(h,3)];h.level=lv;h.acts=[];return o;}};
      r.h2=at(H,2,[]); r.h2w=at(H,2,['W']); r.h2s=at(H,2,['S1']); r.h3w=at(H,3,['W']); r.h3s=at(H,3,['S2']); r.h3ws=at(H,3,['W','S1']);
      r.c1=at(Z,1,[]); r.c1s=at(Z,1,['S1']); r.c2=at(Z,2,[]); r.c2w=at(Z,2,['W']); r.c2s1=at(Z,2,['S1']); r.c2s2=at(Z,2,['S2']);
      r.c3=at(Z,3,[]); r.c3s1=at(Z,3,['S1']); r.c3w=at(Z,3,['W']); r.c3s12=at(Z,3,['S1','S2']); r.f2=at(A.byId('{w}'),2,['W']); return r;""")
    check(combos['h2'][:2] == [2, True] and combos['h2w'] == [1, False, False, False] and combos['h2s'][0] == 0 and combos['h3w'] == [1, True, True, True] and combos['h3s'][0] == 1 and combos['h3ws'] == [0, False, False, False],
          f"Hybrid: L2 = 2 weapon attacks OR 1 spell; L3 = 2 weapon attacks OR 1 weapon attack + 1 spell ({combos['h2']},{combos['h2w']},{combos['h2s']},{combos['h3w']},{combos['h3s']},{combos['h3ws']})")
    check(combos['c1'][:2] == [1, True] and combos['c1s'] == [0, False, False, False] and combos['c2'] == [1, True, True, False] and combos['c2w'] == [0, True, False, False]
          and combos['c2s1'] == [1, False, False, False] and combos['c2s2'] == [0, False, False, False] and combos['c3s1'] == [1, False, True, True] and combos['c3w'][1:] == [True, True, True] and combos['c3w'][0] == 0 and combos['c3s12'] == [0, False, False, False] and combos['f2'][0] == 1,
          f"full casters: L1 one spell (or a weapon attack); L2 weapon attack + L1 spell or one L2 spell; L3 two spells of different levels ({combos})")
    # Wizard L3 at the table: cast an L1 spell, then the same spell is refused and a second L1 spell too; an L3 spell is allowed
    z = make_turn('T19Wiz'); place({wz: [10, 8], mons[0]: [12, 8], mons[1]: [13, 9], mons[2]: [12, 9], w: [4, 4], pal: [4, 6], mons[3]: [25, 14]})
    J(page, "G.monsters.forEach(m=>{m.life=m.maxLife=20;});A.renderTable();")
    page.click('[data-cast="WIZ-SPL-06"]'); page.wait_for_timeout(200)
    while answer_modals(page): page.wait_for_timeout(50)
    cz = J(page, f"const h=A.byId('{wz}'),T=A.t;return [T.canCast(h,'WIZ-SPL-06')||'', T.canCast(h,'WIZ-SPL-02')||'', T.canCast(h,'WIZ-SPL-20'), h.attacks.filter(t=>t.kind==='normal').length]")
    check('Face down' in cz[0] and 'Not with this turn' in cz[1] and cz[2] is None and cz[3] == 1, f'Wizard L3: after Mage Armor (L1) the same spell and another L1 spell are refused; an L3 spell is still allowed ({cz})')
    # --- area spells (rulebook §16): place, confirm, saves vs DC 3 + Skill ---
    z = make_turn('T19Wiz'); place({wz: [8, 8], mons[0]: [12, 8], mons[1]: [13, 8], mons[2]: [12, 9], w: [4, 4], pal: [11, 9], mons[3]: [25, 14]})
    J(page, "G.monsters.forEach(m=>{m.life=m.maxLife=6;});G.heroes.forEach(h=>{h.life=h.maxLife;});A.renderTable();")
    page.click('[data-cast="WIZ-SPL-14"]'); page.wait_for_selector('#areaBar')
    x, y = hex_screen(page, 12, 8); page.mouse.click(x, y); page.wait_for_timeout(150)
    ab = J(page, "return [document.querySelector('#areaWho')?.textContent||'', document.querySelectorAll('.overlay polygon.area').length, document.querySelector('#areaBar').textContent.replace(/\\s+/g,' ')]")
    page.mouse.move(5, 300); page.screenshot(path=SHOTS + 'v19-area-spell.png')
    dc = J(page, f"return 3 + A.byId('{wz}').stats.skill")
    check(ab[1] == 7 and 'Goblin 1' in ab[0] and '(ally!)' in ab[0] and f'DC {dc}' in ab[2], f'Fireball: the human places the area (7 hexes highlighted), sees who is inside (allies flagged) and the save DC 3 + Skill = {dc} ({ab[0]})')
    page.click('#areaCancel'); page.wait_for_timeout(100)
    cn = J(page, f"const h=A.byId('{wz}');return [h.spellDown.has('WIZ-SPL-14'), (h.acts||[]).length, !!document.querySelector('#areaBar')]")
    check(cn == [False, 0, False], f'cancelling the area costs nothing (spell still face up, no action used) ({cn})')
    lives0 = J(page, f"return Object.fromEntries([...G.monsters,...G.heroes].map(u=>[u.name,u.life]))")
    page.click('[data-cast="WIZ-SPL-14"]'); page.wait_for_selector('#areaBar')
    x, y = hex_screen(page, 12, 8); page.mouse.click(x, y); page.wait_for_timeout(150)
    J(page, "window.__rnd=Math.random;Math.random=()=>0.0;")
    page.click('#areaOk')
    for _ in range(40):
        page.wait_for_timeout(60)
        if not J(page, 'return G.busy'): break
    J(page, "Math.random=window.__rnd;")
    sv = J(page, "return [G.areaSaves.map(s=>[s.who,s.d,s.ok,s.dmg]), G.log.filter(l=>/Fireball II save/.test(l.msg)).length, Object.fromEntries([...G.monsters,...G.heroes].map(u=>[u.name,u.life]))]")
    inside = [s[0] for s in sv[0]]
    check(len(inside) == sv[1] >= 4 and all(not s[2] and s[3] == 2 for s in sv[0]) and all(sv[2][n] == lives0[n] - 2 for n in inside if n in lives0),
          f'Fireball II: every creature in the area rolls a save (logged); a failed save takes the full 2 Damage — allies too ({sv[0]})')
    # successful saves: half of 1 = 0 Damage (no minimum on saves)
    J(page, f"const h=A.byId('{wz}');h.spellDown.clear();h.spellSpent.clear();h.acts=[];G.areaSaves=[];G.monsters.forEach(m=>{{m.stats.res=Math.max(m.stats.res||0,1);}});A.renderTable();")
    lives1 = J(page, f"return Object.fromEntries([...G.monsters,...G.heroes].map(u=>[u.name,u.life]))")
    res = run_js(f"const T=A.t,h=A.byId('{wz}');const r=Math.random;Math.random=()=>0.999;const a={{at:{{c:12,r:8}},shape:T.areaShape(h,'WIZ-SPL-14L')}};a.cells=T.areaCellsAt(h,a.shape,a.at);await T.resolveAreaSave(h,'WIZ-SPL-14L',a);Math.random=r;return G.areaSaves.map(s=>[s.who,s.ok,s.dmg])")   # v1.10.2: the old 1-Damage Fireball (scroll-only WIZ-SPL-14L)
    lives2 = J(page, f"return Object.fromEntries([...G.monsters,...G.heroes].map(u=>[u.name,u.life]))")
    check(res and all(s[1] and s[2] == 0 for s in res) and lives2 == lives1, f'a successful save halves the Damage rounded down: 1 -> 0 (the minimum-1 rule is only for hits; Goblins given Resilience 1 so a 6 saves) ({res})')
    # Sunbeam line + auto placement avoids allies
    ln = J(page, f"""const T=A.t,h=A.byId('{wz}');const sh={{kind:'line',len:5}};const cells=T.areaCellsAt(h,sh,{{c:h.c+3,r:h.r}});
      const sb=T.areaShape(h,'DRU-SPL-20'); const iv=T.areaShape(h,'RNG-SPL-10'); return [cells.length, cells.every(p=>p.r===h.r), sb.kind, sb.len, iv.kind, iv.radius, T.isAreaSave('WIZ-SPL-14'), T.isAreaSave('WIZ-SPL-02')]""")
    check(ln == [5, True, 'line', 5, 'self', 2, True, False], f'area shapes: Sunbeam = a 5-space line from the caster, Grasping Vines = everyone within 2; only Level 2+ area spells use saves ({ln})')
    au = J(page, f"""const T=A.t,h=A.byId('{wz}'); h.c=8; h.r=8; const far=()=>G.heroes.filter(x=>x!==h).forEach((x,i)=>{{x.c=3+i*2;x.r=16;}});
      G.monsters.forEach((m,i)=>{{m.c=20+i;m.r=3;}}); far(); const M0=A.byId('{mons[0]}'), M1=A.byId('{mons[1]}'), P=A.byId('{pal}');
      M0.c=11; M0.r=8; M1.c=12; M1.r=8; const a1=T.autoArea(h,'WIZ-SPL-14'); const c1=a1?T.areaCreatures(h,a1.cells):null;
      P.c=11; P.r=7; M1.c=10; M1.r=7; const a2=T.autoArea(h,'WIZ-SPL-14'); const c2=a2?T.areaCreatures(h,a2.cells):null; far();
      return [c1?c1.foes.length:0, c1?c1.allies.length:-1, c2?c2.allies.length:0, c2?c2.foes.length:0]""")
    check(au[0] == 2 and au[1] == 0 and au[2] == 0 and au[3] >= 1, f'computer-played casters place the area on the most enemies and keep allies out of it ({au})')
    # --- 3. slower NPC animation (CONFIG) ---
    an = J(page, """const n0=window.__TEST_PACE; window.__TEST_PACE='normal'; const a=A.t.walkStepMs(); window.__TEST_PACE='slow'; const b=A.t.walkStepMs(); window.__TEST_PACE='fast'; const c=A.t.walkStepMs(); window.__TEST_PACE=n0;
      return [CONFIG.anim.hurtMs, CONFIG.anim.missMs, CONFIG.anim.npcStepMs, CONFIG.anim.npcPaceFactor, a, b, c, getComputedStyle(document.documentElement).getPropertyValue('--hurt-ms').trim()]""")
    check(an[0] >= 1500 and an[1] >= 1400 and an[4] == an[2] and an[5] > an[4] > an[6] > 0 and an[3] > 1 and an[7] == f'{an[0]}ms', f'slower NPC animations from CONFIG.anim: red flash {an[0]} ms (was 1000), miss wobble {an[1]} ms (was 950), {an[4]} ms per hex walked at Normal pace, Auto DM beats x{an[3]} ({an})')
    J(page, f"""const g=A.byId('{mons[0]}'); G.heroes.forEach((x,i)=>{{x.c=3+i;x.r=3;}}); g.c=12; g.r=8; g.moveLeft=0; G.order=['{mons[0]}',...G.order.filter(i=>i!=='{mons[0]}')]; G.turn=0; G.dmMode='auto'; G.busy=false; A.t.npcTurnStart(g); g.moveLeft=A.t.effSpeed(g); window.__w0=A.ANIM.walks.length; window.__pd=false; A.autoMonsterTurn(g).finally(()=>window.__pd=true);""")
    wait_flag()
    wk = J(page, "return [A.ANIM.walks.length-window.__w0, (A.ANIM.walks[window.__w0]||{}).steps||0]")
    check(wk[0] >= 1 and wk[1] >= 1, f'an Auto DM move is played back hex by hex ({wk})')
    J(page, "G.dmMode='human';G.busy=false;A.renderTable();")
    # --- auto-play heroes use the extra attacks, casts and area spells ---
    party19 = [['T19Bra', 'Warrior', 'npc'], ['T19Arc', 'Archer', 'npc'], ['T19Ald', 'Paladin', 'npc'], ['T19Mer', 'Wizard', 'npc', {'spells': ['WIZ-SPL-02', 'WIZ-SPL-06', 'WIZ-SPL-14', 'WIZ-SPL-16', 'WIZ-SPL-18', 'WIZ-SPL-20']}]]
    fb19 = full_battle(3, party19, 'auto', ['Troll Chieftain', 'Goblin', 'Goblin', 'Goblin', 'Bandit'], mapid='goblin-lair')
    all_logs.extend(fb19['log'])
    lg = list(reversed(fb19['log'])); per = {}; cur = None; casts = {}
    for l in lg:
        mt = re.match(r"^(T19\w+)'s turn", l)
        if mt: cur = mt.group(1); per.setdefault(cur, []).append(0); casts.setdefault(cur, []).append(0); continue
        if cur and re.match(rf"^{cur} attacks ", l): per[cur][-1] += 1
        if cur and re.match(rf"^{cur} casts ", l) and '(reaction)' not in l and 'on the hit' not in l: casts[cur][-1] += 1
    mx = {k: max(v) for k, v in per.items()}; mc = {k: max(v) for k, v in casts.items()}
    check(fb19['over'] in ('win', 'lose') and mx.get('T19Bra', 0) >= 2 or mx.get('T19Arc', 0) >= 2, f'Auto-play L3 Fighters make 2-3 attacks in a turn (most per turn: {mx}); battle {fb19["over"]} in {fb19["round"]} rounds')
    check(max([mx.get('T19Bra', 0), mx.get('T19Arc', 0)]) <= 3 + 2 and mc.get('T19Mer', 0) <= 2 and mc.get('T19Ald', 0) <= 1, f'Auto-play never goes over its actions (Wizard L3 at most 2 casts, Paladin at most 1 spell per turn: casts {mc})')
    check(not fb19['unexplained'], 'no unexplained heals in the v1.9 L3 battle')
    # ================= v1.10 =================
    print('--- v1.10 ---')
    # --- 1. range rule: Range 5 for every ranged weapon / spell attack, Longbow exactly 10 and the longest ---
    rg = J(page, r"""const C=CONFIG,F=window.CARD_FX,T=A.t,out={};
      out.cfg=[C.range.default,C.range.longestTotal,C.range.capOthers,('cantripRange' in C.spells)?'cantrips still in CONFIG':'none'];
      out.w=Object.entries(F).filter(([id,f])=>f.weapon&&f.weapon.kind==='ranged').map(([id,f])=>[id,f.weapon.range]);
      out.thr=Object.entries(F).filter(([id,f])=>f.weapon&&f.weapon.throwRange).map(([id,f])=>f.weapon.throwRange);
      out.sp=Object.entries(F).filter(([id,f])=>f.spell&&f.spell.kind==='attack'&&f.spell.range!=null&&!f.spell.ownRange).map(([id,f])=>f.spell.range);   // v1.10.2: the Wizard L2/L3 spells print their own Range 7-8 (checked in the v1.10.2 section)
      out.modes=Object.entries(F).flatMap(([id,f])=>[...(f.do||[]),...(f.activate?.do||[])].filter(o=>o[0]==='attackMode'&&o[1]?.kind==='ranged'&&o[1].range).map(o=>o[1].range));
      out.cap=[A.capRange(14,"ARC-EQP-01"),A.capRange(12,"ARC-EQP-02"),A.capRange(12),A.capRange(8),A.capRange(10,"ARC-EQP-01|x")];
      return out;""")
    check(rg['cfg'] == [5, 10, 9, 'none'], f"range rule in CONFIG: default 5, Longbow total 10, everything else capped at 9; no cantrip range (v1.13: cantrips removed) ({rg['cfg']})")
    wr = dict(rg['w'])
    check(wr.get('ARC-EQP-01') == 10 and all(v == 5 for k, v in wr.items() if k != 'ARC-EQP-01') and all(v == 5 for v in rg['thr']) and all(v == 5 for v in rg['sp']) and all(v == 5 for v in rg['modes']),
          f"card data: Longbow Range 10; every other ranged weapon, thrown weapon, spell attack and ranged attack power-up Range 5 ({rg['w']}, thrown {rg['thr']}, spells {sorted(set(rg['sp']))}, modes {rg['modes']})")
    check(rg['cap'] == [10, 9, 9, 8, 10], f"range boosts never take the Longbow past 10, and nothing else reaches 10 (cap 9) ({rg['cap']})")
    # every hero/NPC at a table: no one but the Longbow reaches 10
    table18(3, [['T110Arc', 'Archer', 'user', {'equipment': ['ARC-EQP-01', 'ARC-EQP-02', 'ARC-EQP-03', 'ARC-EQP-10'], 'abilities': ['ARC-ABL-09', 'ARC-ABL-01', 'ARC-ABL-02', 'ARC-ABL-03']}],
                ['T110Wiz', 'Wizard', 'user', {'abilities': ['WIZ-ABL-06', 'WIZ-ABL-01', 'WIZ-ABL-02'], 'spells': ['WIZ-SPL-02', 'WIZ-SPL-14', 'WIZ-SPL-18', 'WIZ-SPL-20']}]],
            'human', ['Goblin', 'Goblin Mage', 'Hob-Goblin', 'Bandit'], mapid='goblin-lair')
    begin()
    arc = make_turn('T110Arc'); wiz = J(page, "return G.heroes.find(h=>h.name==='T110Wiz').id")
    place({arc: [3, 9], wiz: [3, 11]})
    lr = J(page, f"""const h=A.byId('{arc}'),T=A.t; G.atk=T.newAttack(h); const r={{}};
      for (const w of ['ARC-EQP-01','ARC-EQP-02','ARC-EQP-03','ARC-EQP-10']) {{ G.atk.weapon=w; G.atk.kind='ranged'; r[w]=T.attackRange(h,G.atk); }}
      G.atk.weapon='ARC-EQP-01'; G.atk.mods.range=2; r.aimed=T.attackRange(h,G.atk); G.atk.weapon='ARC-EQP-02'; r.aimedShort=T.attackRange(h,G.atk); G.atk.mods.range=0;
      const z=A.byId('{wiz}'); z.attacks=[{{uid:'tw',kind:'special',label:'Spell Attack',mode:{{spell:true,range:5,kind:'ranged'}}}}]; const W=T.newAttack(z); W.kind='ranged'; r.cantrip=T.attackRange(z,W); W.mods.range=3; r.cantripBoost=T.attackRange(z,W);
      r.npc=G.monsters.map(m=>[m.kind, ...A.npcModes(m).filter(x=>!x.melee).map(x=>A.t.modeRangeOf?0:x.range)]);
      G.atk.weapon='ARC-EQP-01'; G.atk.kind='ranged'; A.renderTable(); return r;""")
    check(lr['ARC-EQP-01'] == 10 and lr['aimed'] == 10, f"Archer with the Longbow (+ Ranged Range +2 ability): Range 10, and Aimed Shot (+2) keeps it at 10 ({lr['ARC-EQP-01']}, {lr['aimed']})")
    check(lr['ARC-EQP-02'] == 7 and lr['ARC-EQP-03'] == 7 and lr['ARC-EQP-10'] == 7 and lr['aimedShort'] == 9, f"other bows: Range 5 (+2 ability = 7); Aimed Shot on top = 9, below the Longbow ({lr})")
    check(lr['cantrip'] == 6 and lr['cantripBoost'] == 9, f"Wizard Range 5 Spell Attack: +1 (Far Caster) = 6; a +3 boost stops at 9 ({lr['cantrip']}, {lr['cantripBoost']})")
    check(all(all(v == 5 for v in x[1:]) for x in lr['npc']) and any(len(x) > 1 for x in lr['npc']), f"NPC ranged and spell attacks: Range 5 too (user rule: all) ({lr['npc']})")
    rh = J(page, "return [document.querySelectorAll('.overlay polygon.rg').length, document.querySelectorAll('.overlay polygon.rg.edge').length, document.querySelector('#atkWeapon')?.selectedOptions[0]?.textContent||'', document.querySelector('.atk-tag')?.textContent||'']")
    page.mouse.move(5, 400); J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v110-longbow-range.png')
    check(rh[0] > 150 and 'range 10' in rh[3] and 'Longbow' in rh[2], f"the map shows the Longbow's Range 10 (red hexes) and the dock says range 10 ({rh[0]} hexes, {rh[3][-40:]})")
    # --- 2. point of view: hero view / DM view, initiative tracker ---
    table18(1, [['T110War', 'Warrior', 'user'], ['T110Wiz', 'Wizard', 'user'], ['T110Arc', 'Archer', 'user', {'owner': 'Sam'}]], 'human', ['Goblin', 'Goblin', 'Hob-Goblin', 'Goblin Mage'], mapid='goblin-lair')
    begin()
    J(page, "A.setView('follow')")
    war = make_turn('T110War'); wiz = J(page, "return G.heroes.find(h=>h.name==='T110Wiz').id"); arc = J(page, "return G.heroes.find(h=>h.name==='T110Arc').id"); mons = J(page, "return G.monsters.map(m=>m.id)")
    place({war: [10, 8], wiz: [8, 9], arc: [7, 7], mons[0]: [11, 8], mons[1]: [14, 6], mons[2]: [15, 10], mons[3]: [17, 8]})
    hvw = J(page, r"""const g=document.querySelector('.table-grid');
      const ap=document.querySelector('.hero-panel.active');
      const trk=document.querySelector('.side>.trk');
      return {view:g.dataset.view, panels:[...document.querySelectorAll('#heroList .hero-panel')].map(p=>p.dataset.unit), dm:!!document.querySelector('aside.dm'), enemies:document.querySelectorAll('#enemyList .enemy').length,
        elife:[...document.querySelectorAll('#enemyList .elife')].map(e=>e.textContent), tcard:document.querySelectorAll('.token.npc .tcard').length, ttitle:[...document.querySelectorAll('.token.npc')].map(t=>t.title).join('|'),
        abil:document.querySelectorAll('#enemyList .st.ab, #enemyList .st.la, #enemyList .st.spell, #enemyList .st.ranged').length, otherHands:document.querySelectorAll('[data-hand]:not([data-hand^="'+A.G.heroes.find(h=>h.name==='T110War').id+'|"])').length,
        now:ap?.dataset.unit, whose:(document.querySelector('#whose')||{}).textContent||'', mine:[...document.querySelectorAll('.hero-panel.mine')].map(p=>p.dataset.unit),
        n:A.G.order.length, order:A.G.order.length, tracker:!!(trk && getComputedStyle(trk).display!=='none'),
        heroLife:[...document.querySelectorAll('.token.pc .tlife')].length, sel:document.querySelector('#viewSel')?.value}""")
    page.mouse.move(5, 400); J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v110-hero-view.png')
    check(hvw['view'] == 'hero:' + war and hvw['panels'] == [war] and not hvw['dm'] and hvw['sel'] == 'follow', f"hero view (follows the turn): only the Warrior's own panel, no DM area ({hvw['view']}, panels {hvw['panels']}, dm {hvw['dm']})")
    check(hvw['enemies'] == 4 and all('/' in x for x in hvw['elife']) and hvw['heroLife'] == 3, f"hero view shows monster Life numbers and every hero's Life on the tokens ({hvw['elife']})")
    check(hvw['tcard'] == 0 and hvw['abil'] == 0 and 'Hit:' not in hvw['ttitle'] and hvw['otherHands'] == 0, f"hero view hides monster stat cards/abilities and other heroes' hands ({hvw['tcard']}, {hvw['abil']}, {hvw['otherHands']})")
    check(hvw['n'] == hvw['order'] and hvw['n'] >= 4 and hvw['now'] == war and 'T110War' in hvw['whose'] and not hvw['tracker'],
          f"turn order still runs; whose turn is in #whose and the Character area (active panel); no Initiative list ({hvw['n']}/{hvw['order']}, now {hvw['now']}, whose {hvw['whose']!r})")
    own = J(page, r"""A.setView('dm-follow');
      const fw=Object.fromEntries([...document.querySelectorAll('#heroList .hero-panel')].map(p=>{
        const b=p.querySelector('.hp-title b');
        return [p.dataset.unit, {w:+getComputedStyle(b).fontWeight, owned:p.classList.contains('owned')}];
      }));
      A.setView('follow');
      return fw;""")
    check(own.get(war,{}).get('owned') and own.get(wiz,{}).get('owned') and not own.get(arc,{}).get('owned')
          and int(own.get(war,{}).get('w') or 0) >= 700 and int(own.get(wiz,{}).get('w') or 0) >= 700 and int(own.get(arc,{}).get('w') or 0) < 700,
          f"Character area: that player's heroes (Warrior + Wizard, same player) are bold; another player's Archer is not ({own})")
    # the big card overlay (Equip row), arrow keys, ‹ ›, thumbnails, Esc
    eq_n = J(page, f"const h=A.byId('{war}');return 1+h.cards.equipment.length")
    page.click(f'.hero-panel[data-unit="{war}"] .hp-row[data-cat="equip"] .lbl'); page.wait_for_selector('.modal.gallery')
    g1 = J(page, "const m=document.querySelector('.modal.gallery'),i=m.querySelector('.gal-card');return [document.querySelectorAll('.gal-th').length, m.parentElement.dataset.index||m.closest('.modal-back').dataset.index, i?Math.round(i.getBoundingClientRect().height):0, m.getBoundingClientRect().width/innerWidth, m.querySelector('#galPos').textContent]")
    page.mouse.move(5, 5); J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v110-equip-overlay.png')
    page.keyboard.press('ArrowRight'); g2 = J(page, "return document.querySelector('#galPos').textContent")
    page.click('#galNext'); g3 = J(page, "return document.querySelector('#galPos').textContent")
    page.click('#galPrev'); page.keyboard.press('ArrowLeft'); g4 = J(page, "return document.querySelector('#galPos').textContent")
    page.click('.gal-th[data-gi="2"]'); g5 = J(page, "return [document.querySelector('#galPos').textContent, document.querySelector('.gal-th.on')?.dataset.gi]")
    page.keyboard.press('Escape'); page.wait_for_timeout(80); g6 = page.query_selector('.modal.gallery') is None
    check(g1[0] == eq_n and g1[2] >= 450 and g1[3] >= 0.85 and g1[4] == f'1 / {eq_n}', f"clicking the Equip row opens a large overlay with all {eq_n} equipment cards (class card + equipment), card {g1[2]} px tall, {round(g1[3]*100)}% wide")
    check(g2 == f'2 / {eq_n}' and g3 == f'3 / {eq_n}' and g4 == f'1 / {eq_n}' and g5 == [f'3 / {eq_n}', '2'] and g6, f"overlay browsing: → / ‹ › / ← / thumbnail strip / Esc closes ({g2}, {g3}, {g4}, {g5}, closed {g6})")
    cats = {}
    for cat in ['abil', 'hand', 'deck', 'discard']:
        sel = f'.hero-panel[data-unit="{war}"] [data-cat="{cat}"]'
        if not page.query_selector(sel): cats[cat] = 'missing'; continue
        J(page, f"const h=A.byId('{war}'); if(!h.discard.length) h.discard.push(h.deck[0]); A.renderTable();")
        page.click(sel); page.wait_for_timeout(80)
        cats[cat] = J(page, "const m=document.querySelector('.modal.gallery');return m?[document.querySelectorAll('.gal-th').length, m.querySelector('h3').textContent]:null")
        page.keyboard.press('Escape'); page.wait_for_timeout(50)
    want = J(page, f"const h=A.byId('{war}');return {{abil:h.cards.abilities.length, hand:h.hand.length, deck:h.deck.length, discard:h.discard.length}}")
    check(all(cats[k] and cats[k][0] == want[k] for k in want if want[k]) and 'order stays hidden' in (cats['deck'] or [0, ''])[1], f"Abilities, Power-ups (hand), Deck (A–Z, order hidden) and Discard open the same overlay ({ {k: (v[0] if v else v) for k, v in cats.items()} } vs {want})")
    pv = J(page, f"A.t.openHeroCategory? 0:0; const a=A.openHeroCategory('{wiz}','equip'); const b=A.openNpcCategory('{mons[0]}'); const n=document.querySelectorAll('.modal.gallery').length; return [n, document.querySelector('.toast')?.textContent||'']")
    check(pv[0] == 0 and 'Hidden' in pv[1], f"in the Warrior's hero view the Wizard's cards and the NPC stat blocks can't be opened ({pv})")
    # the hand card opens with its Play button (own turn)
    if J(page, f"return A.byId('{war}').hand.length"):
        page.click(f'.hero-panel[data-unit="{war}"] .hand-mini'); page.wait_for_selector('.modal.gallery')
        hb = J(page, "return [document.querySelectorAll('.gal-info button[data-ga]').length, document.querySelector('.modal.gallery h3').textContent]")
        page.keyboard.press('Escape')
        check(hb[0] >= 1 and 'Power-ups' in hb[1], f"clicking the hand opens the power-ups overlay, with a Play button on the current card ({hb})")
    # follow: the Wizard's turn switches the view; the Archer (another player) gets their own view
    make_turn('T110Wiz'); fw = J(page, "return document.querySelector('.table-grid').dataset.view")
    J(page, f"A.setView('{arc}')"); fa = J(page, "return [document.querySelector('.table-grid').dataset.view, [...document.querySelectorAll('.hero-panel.mine')].map(s=>s.dataset.unit), document.querySelector('.dock').textContent]")
    check(fw == 'hero:' + wiz and fa[0] == 'hero:' + arc and fa[1] == [arc] and "T110Wiz's turn" in fa[2], f"follow mode switches to the Wizard on its turn; pinning the Archer shows the Archer's view (bold: only the Archer) and the dock just says whose turn it is ({fw}, {fa[0]}, {fa[1]})")
    J(page, "A.setView('follow')")
    # an NPC turn in Human DM = DM view; in Auto DM the last hero's view stays
    J(page, f"G.turn=G.order.indexOf('{mons[0]}');A.t.npcTurnStart(A.byId('{mons[0]}'));A.byId('{mons[0]}').moveLeft=A.t.effSpeed(A.byId('{mons[0]}'));A.renderTable();")
    nv = J(page, "return document.querySelector('.table-grid').dataset.view")
    J(page, "G.dmMode='auto'; A.renderTable();"); av = J(page, "return document.querySelector('.table-grid').dataset.view"); J(page, "G.dmMode='human'; A.renderTable();")
    check(nv == 'dm' and av == 'hero:' + wiz, f"follow mode: a Human-DM NPC turn shows the DM view; under Auto DM the last hero's view stays ({nv}, {av})")
    # DM view: everything, NPCs bold, NPC stat-block overlay
    J(page, "A.setView('dm-follow')")
    dv = J(page, r"""const mons=[...document.querySelectorAll('aside.dm .mon')];
      const act=document.querySelector('.mon.active, #enemyList .enemy.active');
      const trk=document.querySelector('.side>.trk');
      return {view:document.querySelector('.table-grid').dataset.view, panels:document.querySelectorAll('#heroList .hero-panel').length, dm:!!document.querySelector('aside.dm'),
        mine:mons.filter(p=>p.classList.contains('mine')).map(p=>p.dataset.unit),
        now:act?.dataset.unit, whose:(document.querySelector('#whose')||{}).textContent||'',
        fw:Object.fromEntries(mons.map(p=>[p.dataset.unit, +getComputedStyle((p.querySelector('b')||p)).fontWeight])),
        tracker:!!(trk && getComputedStyle(trk).display!=='none')}""")
    page.mouse.move(5, 400); J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v110-dm-view.png')
    check(dv['view'] == 'dm' and dv['panels'] == 3 and dv['dm'] and set(dv['mine']) == set(mons) and dv['now'] == mons[0]
          and all(int(dv['fw'].get(i) or 0) >= 700 for i in mons) and not dv['tracker'] and dv['whose'],
          f"DM view: every hero panel and the DM area; the DM's NPCs are bold in the Character/DM area and the acting NPC is highlighted, with #whose; no Initiative list ({dv})")
    page.click(f'.mon[data-unit="{mons[2]}"] .npcthumb'); page.wait_for_selector('.modal.gallery')
    nc = J(page, "return [document.querySelectorAll('.gal-th').length, document.querySelector('#galPos').textContent, document.querySelector('.gal-info').textContent]")
    page.keyboard.press('Escape')
    check(nc[0] == 4 and nc[1] == '3 / 4' and 'Attacks' in nc[2] and 'Range 5' in nc[2], f"DM view: clicking an NPC's card opens all NPC stat blocks and abilities large, starting at that NPC ({nc[0]}, {nc[1]})")
    # a hero's reaction prompt is shown from that hero's view; a DM prompt from the DM view
    J(page, "A.setView('follow')"); make_turn('T110War')
    J(page, f"window.__askv=null; A.t.askAs(A.byId('{arc}'), ()=>A.t.ask('Test','A question for the Archer',[{{label:'OK',value:1}}])).then(v=>window.__askv=v)")
    page.wait_for_selector('.modal.ask'); q1 = J(page, "return document.querySelector('.table-grid').dataset.view"); page.click('.modal.ask button[data-i="0"]'); page.wait_for_timeout(60)
    q1b = J(page, "return [document.querySelector('.table-grid').dataset.view, window.__askv]")
    J(page, "window.__askv=null; A.t.askAs('dm', ()=>A.t.ask('Test','A DM question',[{label:'OK',value:2}])).then(v=>window.__askv=v)")
    page.wait_for_selector('.modal.ask'); q2 = J(page, "return document.querySelector('.table-grid').dataset.view"); page.click('.modal.ask button[data-i="0"]'); page.wait_for_timeout(60)
    check(q1 == 'hero:' + arc and q1b == ['hero:' + war, 1] and q2 == 'dm', f"prompts switch the screen to whoever must answer: the Archer's reaction from the Archer's view, a DM prompt from the DM view, then back ({q1}, {q1b}, {q2})")
    # --- 3. full DM control (Human DM) ---
    g = mons[0]
    J(page, f"""const g=A.byId('{g}'); G.heroes.forEach(h=>h.life=h.maxLife); G.turn=G.order.indexOf(g.id); A.t.npcTurnStart(g); g.attacked=false; g.attacksLeft=1; g.attacksMade=0; g.dashed=false; g.moved=false; g.moveLeft=A.t.effSpeed(g); G.atk=null; UI_=0; A.UI.dmTarget=null; A.renderTable();""")
    place({war: [10, 8], wiz: [8, 9], arc: [7, 7], g: [13, 8], mons[1]: [20, 3], mons[2]: [21, 14], mons[3]: [23, 8]})
    dc0 = J(page, f"return [document.querySelector('.table-grid').dataset.view, document.querySelectorAll('.overlay polygon.mv').length, A.UNDO.stack.length]")
    x, y = hex_screen(page, 11, 8); page.mouse.click(x, y); page.wait_for_timeout(150)
    dc1 = J(page, f"const g=A.byId('{g}');return [g.c,g.r,A.UNDO.stack.length, g.moveLeft]")
    check(dc0[0] == 'dm' and dc0[1] > 0 and dc1[:2] == [11, 8] and dc1[2] == dc0[2] + 1, f"Human DM: the NPC's move hexes are highlighted and clicking one moves it there (undoable) ({dc0}, {dc1})")
    page.click('#undo'); page.wait_for_timeout(120)
    dc2 = J(page, f"const g=A.byId('{g}');return [g.c,g.r]")
    check(dc2 == [13, 8], f"undo puts the NPC back ({dc2})")
    x, y = hex_screen(page, 11, 8); page.mouse.click(x, y); page.wait_for_timeout(150)
    # pick the target by clicking a hero token; the choice sticks through re-renders
    wpos = J(page, f"const h=A.byId('{wiz}');h.c=10;h.r=9;A.renderTable();return [h.c,h.r]")
    adj = J(page, f"return [A.hexDist(A.byId('{g}'),A.byId('{war}')), A.hexDist(A.byId('{g}'),A.byId('{wiz}'))]")
    tx, ty = hex_screen(page, wpos[0], wpos[1]); page.mouse.click(tx, ty); page.wait_for_timeout(120)
    J(page, "A.renderTable()")
    tg = J(page, "return [document.querySelector('#dmTarget')?.value, A.UI.dmTarget]")
    page.mouse.move(5, 400); J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v110-dm-npc-control.png')
    page.click('#dmAttack'); page.wait_for_timeout(200)
    for _ in range(100):  # answer any hero reaction prompt (e.g. a power-up played when attacked)
        answer_modals(page)
        if not J(page, "return G.busy || !!document.querySelector('.modal-back')"): break
        page.wait_for_timeout(60)
    lm = J(page, "const m=document.querySelector('.modal-back');return m?[m.className,(m.querySelector('.modal')||m).className,m.innerText.slice(0,160)]:null")
    if lm:
        print('NOTE modal left open after the DM attack:', lm)
        J(page, "document.querySelectorAll('.modal-back').forEach(m=>{const b=m.querySelector('[data-close],#galClose,.close');if(b)b.click();else m.remove();})")
    al = J(page, f"return G.log.slice(0,8).map(l=>l.msg).find(m=>/attacks/.test(m))||''")
    check(tg[0] == wiz and 'T110Wiz' in al, f"Human DM: clicking a hero token picks the NPC's target (it sticks) and the attack goes to that hero ({adj}, {tg[0]}, {al[:70]})")
    page.click('#undo'); page.wait_for_timeout(120)
    ua = J(page, f"const g=A.byId('{g}');return [g.attacked||false, g.attacksMade||0]")
    check(ua == [False, 0], f"undo takes the DM's attack back ({ua})")
    dmb = J(page, "return [!!document.querySelector('#dmDash'), !!document.querySelector('#dmEnd'), document.querySelectorAll('[data-dmatk]').length, document.querySelectorAll('.hand-card').length]")
    check(dmb[0] and dmb[1] and dmb[2] >= 1 and dmb[3] == 0, f"the DM picks attack / Dash / End turn from the NPC's own options; the DM has no cards ({dmb})")
    # Legendary Action placed by the human DM (Archmage Blink: Teleport 3 away from melee)
    table18(3, [['T110War', 'Warrior', 'user'], ['T110Wiz', 'Wizard', 'user']], 'human', ['Archmage', 'Goblin'], pool='Any Level 3 creature', mapid='goblin-lair')
    begin()
    war = make_turn('T110War'); am = J(page, "return (G.monsters.find(m=>m.kind==='Archmage')||{}).id")
    if am:
        place({war: [10, 8], am: [11, 8]})
        J(page, "A.setView('follow'); G.laPool=A.t.laPoolSize(); G.laDamaging=0; A.renderTable();")
        J(page, f"window.__lad=false; A.t.legendaryWindow(A.byId('{war}')).then(()=>window.__lad=true)")
        page.wait_for_selector('.modal.ask'); lav = J(page, "return [document.querySelector('.table-grid').dataset.view, document.querySelector('.modal.ask').textContent]")
        page.click('.modal.ask button[data-i="0"]'); page.wait_for_selector('#reactBar')
        cells = J(page, "return A.t.PICK.react.cells.map(p=>[p.c,p.r])")
        pick = cells[-1]; x, y = hex_screen(page, pick[0], pick[1]); page.mouse.click(x, y)
        for _ in range(40):
            page.wait_for_timeout(50)
            if J(page, 'return window.__lad'): break
        lp = J(page, f"const m=A.byId('{am}');return [m.c,m.r, G.log.slice(0,5).map(l=>l.msg).find(x=>/Teleports/.test(x))||'']")
        check(lav[0] == 'dm' and 'Blink' in lav[1] and lp[:2] == pick and 'placed by the DM' in lp[2], f"Human DM Legendary Action: the prompt opens in the DM view and the DM places the Teleport on a highlighted hex ({lav[0]}, {pick}, {lp})")
    else:
        check(False, 'Archmage present for the Legendary Action test')
    J(page, "A.setView('dm-follow')")
    # --- v1.10 USER RULE: Level 1 NPCs +1 to attack rolls when the party level is 2 or 3 (flat, CONFIG.npcScaling) ---
    table18(2, [['T110War', 'Warrior', 'user']], 'human', ['Goblin'], pool='Any Level 3 creature', mapid='goblin-lair')
    begin()
    war = make_turn('T110War'); gb = J(page, "return G.monsters.find(m=>m.kind==='Goblin').id")
    sc = J(page, f"""const g=A.byId('{gb}'), w=A.byId('{war}'), L0=w.level, out={{cfg:CONFIG.npcScaling}};
      out.lvl=[]; for(const L of [1,2,3]){{ w.level=L; out.lvl.push(A.npcScaleAtk(g)); }}
      w.level=3; out.l2npc=A.npcScaleAtk(Object.assign({{}}, g, {{level:2}})); out.l3npc=A.npcScaleAtk(Object.assign({{}}, g, {{level:3}})); out.hero=A.npcScaleAtk(w);
      w.level=L0; return out""")
    check(sc['cfg']['atkBonus'] == 1 and sc['cfg']['partyLevels'] == [2, 3] and sc['lvl'] == [0, 1, 1] and sc['l2npc'] == 0 and sc['l3npc'] == 0 and sc['hero'] == 0,
          f"npc scaling: a Level 1 NPC gets a flat +1 (not per level) at party Level 2 and 3, none at Level 1; L2/L3 NPCs and heroes never ({sc})")
    place({war: [10, 8], gb: [11, 8]})
    J(page, "A.setView('dm'); A.renderTable();")
    chip = J(page, f"return [...document.querySelectorAll('.mon .chips .scaled')].map(e=>e.textContent)")
    page.click(f'.token.npc[data-tok="{gb}"]'); page.wait_for_selector('.modal.gallery')
    gal = page.inner_text('.modal.gallery'); page.keyboard.press('Escape'); page.wait_for_timeout(80)
    check(chip and chip[0] == '+1 scaled' and '+1 scaled' in gal, f"the NPC's stat block (DM area and overlay) shows '+1 scaled' ({chip})")
    lg = page.evaluate(f"""async () => {{ const A=window.__AI, G=A.G, g=A.byId('{gb}'), w=A.byId('{war}'); G.noAudit=true; const rnd=Math.random; Math.random=()=>0.0;
      g.attacked=false; g.attacksLeft=1; await A.monsterAttack(g, w, 'main'); Math.random=rnd;
      return G.log.map(l=>l.msg).find(x=>x.startsWith(g.name+' attacks'))||'' }}""")
    check('+ 1 (scaled)' in lg, f"the attack log shows the +1 (scaled) ({lg})")
    w1 = J(page, f"const w=A.byId('{war}'), L=w.level; w.level=1; A.renderTable(); const n=document.querySelectorAll('.mon .chips .scaled').length; w.level=L; A.renderTable(); return n")
    check(w1 == 0, f'at party Level 1 the stat block shows no scaled bonus ({w1})')
    eb = J(page, "return [CONFIG.epBudget(3,1), CONFIG.epBudget(4,1), CONFIG.epBudget(3,2), CONFIG.epBudget(4,3), CONFIG.epBudget(1,1)]")
    check(eb == [9, 12, 12, 20, 3], f'EP budget = PCs x (Level + 2), user decision 2026-10-21 ({eb})')
    # ================= v1.10.2: Wizard L2/L3 spells (user-approved 2026-10-21) =================
    print('--- v1.10.2 ---')
    W12 = ['WIZ-SPL-14', 'WIZ-SPL-15', 'WIZ-SPL-18', 'WIZ-SPL-20', 'WIZ-SPL-21', 'WIZ-SPL-22', 'WIZ-SPL-23']
    # --- builder: pools 13 / 19 / 23, the old spells are gone, the scroll-only copies never show ---
    for lvl, n in ((1, 13), (2, 19), (3, 23)):
        page.goto(URL); page.wait_for_selector('#create'); page.click('#create'); page.wait_for_selector('#crNext')
        page.click('[data-type="Caster"]'); page.click(f'[data-lvl="{lvl}"]'); page.click('[data-style="Wizard"]'); page.click('#crNext')
        fill_step(page); fill_step(page)
        ids_ = page.eval_on_selector_all('[data-pick]', 'els=>els.map(e=>e.dataset.pick)')
        names = page.eval_on_selector_all('[data-pick] img', 'els=>els.map(e=>e.alt)')
        want = [i for i in W12 if (int(i[-2:]) in (14, 15, 21, 22) and lvl >= 2) or (int(i[-2:]) in (18, 20, 23) and lvl >= 3)]
        check(len(ids_) == n and all(i in ids_ for i in want) and not any(i.endswith('L') for i in ids_) and not any(x in names for x in ('Fireball', 'Frost Nova', 'Chain Lightning', 'Disintegrate')),
              f'Wizard L{lvl} builder: {n} spells to choose from (was {(13, 17, 20)[lvl - 1]}); the II versions replace the old ones; the new spells are in ({len(ids_)})')
        if lvl == 3:
            for x in ['WIZ-SPL-23', 'WIZ-SPL-21', 'WIZ-SPL-18', 'WIZ-SPL-14']: page.click(f'[data-pick="{x}"]')
            page.hover('[data-pick="WIZ-SPL-23"]'); page.wait_for_timeout(150)
            page.screenshot(path=SHOTS + 'v1102-wizard-L3-spell-choice.png')
            check(page.inner_text('#pickCount').startswith('4/4'), f"a L3 Wizard picks 4 spells (Ice Storm, Lightning Bolt, Chain Lightning II, Fireball II) ({page.inner_text('#pickCount')})")
        page.click('#crCancel')
    # --- card data and effects ---
    dd = J(page, """const F=A.FX,T=A.t,C=A.CARD,ids=%s;
      return {nm:ids.map(i=>[C[i].name,C[i].level]), rng:ids.map(i=>F[i].spell.range??null), own:ids.map(i=>!!F[i].spell.ownRange), area:ids.map(i=>T.isAreaSave(i)), once:ids.map(i=>T.isOnce(i)),
        art:ids.map(i=>[C[i].hasArt, C[i].img.split('?')[0], C[i].img.includes('?v='+CONFIG.assetVersion)]), scroll:[F['WIZ-EQP-09'].activate.do[0][1], F['WIZ-EQP-10'].activate.do[0][1], C['WIZ-SPL-14L'].name, C['WIZ-SPL-18L'].name, F['WIZ-SPL-14L'].spell.dmg, F['WIZ-SPL-18L'].spell.count],
        pwr:window.DECKS.Wizard.filter(c=>c.type==='Power-up'&&!(window.DECKS_V03?.newCards||[]).some(n=>n.id===c.id)).length, ver:[CONFIG.version, CONFIG.assetVersion, [...document.scripts].every(s=>!s.src||s.src.includes('v='+CONFIG.assetVersion)), Object.values(window.DECKS).flat().concat(window.NPC_CARDS).filter(c=>c.img).every(c=>c.img.endsWith('?v='+CONFIG.assetVersion))]}""" % json.dumps(W12))
    check(dd['nm'] == [['Fireball II', 2], ['Frost Nova II', 2], ['Chain Lightning II', 3], ['Disintegrate II', 3], ['Lightning Bolt', 2], ['Fire Bolt II', 2], ['Ice Storm', 3]], f"the 7 cards: 4 upgrades keep their IDs, 3 new ones at the right levels ({dd['nm']})")
    check(dd['rng'] == [7, None, 8, 8, 7, 7, 8] and dd['own'] == [True, False, True, True, True, True, True], f"printed ranges 7-8 survive the Range 5 rule (Frost Nova II is self) ({dd['rng']})")
    check(dd['area'] == [True, True, True, False, True, False, True], f"area saves: Fireball II, Frost Nova II, Chain Lightning II, Lightning Bolt, Ice Storm; Disintegrate II and Fire Bolt II are Spell Attacks ({dd['area']})")
    check(dd['once'] == [False, False, False, False, False, False, True], f"Ice Storm is once per fight; Fireball II no longer is ({dd['once']})")
    check(all(a[0] for a in dd['art']) and all(a[1] == f'img/cards/{i}.jpg' and a[2] for a, i in zip(dd['art'], W12)),
          f"Angela's renders for all 7 cards (no text cards); image URLs carry the current ?v= ({dd['art']})")
    check(dd['scroll'] == ['WIZ-SPL-14L', 'WIZ-SPL-18L', 'Fireball', 'Chain Lightning', 1, 3] and dd['pwr'] == 12, f"OPEN items untouched: the scrolls still cast the old Fireball / Chain Lightning; Wizard power-up pool still 12 ({dd['scroll']}, {dd['pwr']})")
    check(dd['ver'][0].startswith('v1.16.0') and dd['ver'][1] == '1.16.0' and dd['ver'][2] and dd['ver'][3], f"cache-busting bumped to 1.16.0 for every script and every deck / NPC card image (v1.10.3: hex-wording re-renders) ({dd['ver']})")
    imgok = page.evaluate("async()=>{const ids=['WIZ-SPL-23','ARC-EQP-01','ASN-ABL-01','DRU-SPL-20','PAL-SPL-07','RNG-SPL-10','WAR-EQP-01'];const r=[];for(const i of ids){const u=window.__AI.CARD[i].img;r.push([i,(await fetch(u)).status]);} r.push(['NPC-01',(await fetch(window.NPC_CARDS[0].img)).status]); return r}")
    check(all(x[1] == 200 for x in imgok), f'card images load with the new ?v= (sample of every deck + an NPC) ({imgok})')
    # --- at the table: a L3 Wizard with every new spell and a Warrior ally ---
    table18(3, [['T112Wiz', 'Wizard', 'user', {'spells': W12 + ['WIZ-SPL-02'], 'abilities': ['WIZ-ABL-01', 'WIZ-ABL-02', 'WIZ-ABL-03'], 'equipment': ['WIZ-EQP-09', 'WIZ-EQP-04', 'WIZ-EQP-06']}], ['T112War', 'Warrior', 'user']],
            'human', ['Goblin', 'Goblin', 'Goblin', 'Bandit'], mapid='goblin-lair')
    begin()
    wz = make_turn('T112Wiz'); war = J(page, "return G.heroes.find(h=>h.name==='T112War').id"); mons = J(page, "return G.monsters.map(m=>m.id)")
    RESET = f"const h=A.byId('{wz}');h.spellDown.clear();h.spellSpent.clear();h.acts=[];h.castThisTurn=false;h.attacks=[{{uid:'t'+Math.random(),kind:'normal',label:'Normal attack'}}];A.t.syncNormals(h);G.areaSaves=[];G.atk=null;G.busy=false;h.usedFight.clear();G.monsters.forEach(m=>{{m.life=m.maxLife=20;m.fx=[];}});G.heroes.forEach(x=>{{x.life=x.maxLife;x.fx=[];}});h.freeMove=0;A.renderTable();"
    LIVES = "return Object.fromEntries([...G.monsters,...G.heroes].map(u=>[u.id,u.life]))"
    dc = J(page, f"return 3 + A.byId('{wz}').stats.skill")
    # ranges: Fire Bolt II 7, Disintegrate II 8; boosts stop at 9 (the Longbow's 10 stays the longest)
    rr = J(page, f"""const h=A.byId('{wz}'),T=A.t; const r=id=>{{const A_=T.newAttack(h); A_.tok={{mode:{{spell:true,range:A.FX[id].spell.range}}}}; A_.kind='ranged'; const a=T.attackRange(h,A_); A_.mods.range=3; return [a,T.attackRange(h,A_)];}};
      return [r('WIZ-SPL-22'), r('WIZ-SPL-20'), r('WIZ-SPL-02'), T.areaShape(h,'WIZ-SPL-14').range, T.areaShape(h,'WIZ-SPL-23').range, T.areaShape(h,'WIZ-SPL-18').range]""")
    check(rr[0] == [7, 9] and rr[1] == [8, 9] and rr[2] == [5, 8] and rr[3:] == [7, 8, 8], f"Fire Bolt II Range 7, Disintegrate II Range 8, L1 Fire Bolt still 5; +3 range boosts stop at 9 (Longbow 10 stays the longest); Fireball II 7, Ice Storm 8, Chain Lightning II 8 ({rr})")
    # Ice Storm through the UI: place the 19-hex Burst 2, see allies flagged, confirm; every creature fails -> 2 Damage and -1 Attack
    J(page, RESET); place({wz: [6, 8], mons[0]: [12, 8], mons[1]: [13, 7], mons[2]: [14, 8], war: [11, 9], mons[3]: [25, 14]})
    page.click('[data-cast="WIZ-SPL-23"]'); page.wait_for_selector('#areaBar')
    x, y = hex_screen(page, 13, 8); page.mouse.click(x, y); page.wait_for_timeout(150)
    ab = J(page, "return [document.querySelector('#areaWho')?.textContent||'', document.querySelectorAll('.overlay polygon.area').length, document.querySelector('#areaBar').textContent.replace(/\\s+/g,' ')]")
    page.mouse.move(5, 300); J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v1102-wizard-ice-storm-area.png')
    check(ab[1] == 19 and all(n in ab[0] for n in ('Goblin 1', 'Goblin 2', 'Goblin 3')) and 'T112War (ally!)' in ab[0] and f'DC {dc}' in ab[2], f'Ice Storm: Burst 2 = 19 hexes on the hex map, 3 Goblins and the ally Warrior inside, DC 3 + Skill = {dc} ({ab[0]}, {ab[1]})')
    l0 = J(page, LIVES)
    J(page, "window.__rnd=Math.random;Math.random=()=>0.0;"); page.click('#areaOk')
    for _ in range(60):
        page.wait_for_timeout(60)
        if not J(page, 'return G.busy'): break
    J(page, "Math.random=window.__rnd;")
    l1 = J(page, LIVES); ist = J(page, f"""const h=A.byId('{wz}'),T=A.t; return [G.areaSaves.map(s=>[s.who,s.ok,s.dmg]), [...G.monsters,...G.heroes].filter(u=>u.fx.some(f=>f.weakened)).map(u=>u.name).sort(), T.canCast(h,'WIZ-SPL-23')||'', h.spellSpent.has('WIZ-SPL-23'), (h.acts||[]).join()]""")
    hitids = [mons[0], mons[1], mons[2], war]
    check(len(ist[0]) == 4 and all(not s[1] and s[2] == 2 for s in ist[0]) and all(l1[i] == l0[i] - 2 for i in hitids) and l1[mons[3]] == l0[mons[3]] and l1[wz] == l0[wz],
          f'Ice Storm: failed saves take the full 2 Damage, the ally too, never the caster or anyone outside ({ist[0]})')
    check(len(ist[1]) == 4 and 'T112War' in ist[1] and 'Once per fight' in ist[2] and ist[3] and ist[4] == 'S3', f'Ice Storm: a failed save also gives -1 Attack; once per fight; it used the L3 spell slot ({ist[1]}, {ist[2]}, {ist[4]})')
    # L3 casts per turn: after the L3 spell an L2 spell is still allowed, a 2nd L3 spell is not; after the L2 spell nothing is left
    ct = J(page, f"""const h=A.byId('{wz}'),T=A.t; return [T.canCast(h,'WIZ-SPL-20')||'', T.canCast(h,'WIZ-SPL-22')||'']""")
    check('Not with this turn' in ct[0] and ct[1] == '', f'L3: Ice Storm (L3) + an L2 spell is fine, two L3 spells are not ({ct})')
    # successful saves: 2 -> 1 Damage (half, rounded down); Fireball II has no once-per-fight
    J(page, RESET); place({wz: [6, 8], mons[0]: [12, 8], mons[1]: [13, 8], war: [3, 3], mons[2]: [22, 3], mons[3]: [25, 14]})
    J(page, "G.monsters.forEach(m=>{m.stats.res=Math.max(m.stats.res||0,2);});")
    l0 = J(page, LIVES)
    res = run_js(f"const T=A.t,h=A.byId('{wz}');const r=Math.random;Math.random=()=>0.999;const a={{at:{{c:12,r:8}},shape:T.areaShape(h,'WIZ-SPL-14')}};a.cells=T.areaCellsAt(h,a.shape,a.at);await T.resolveAreaSave(h,'WIZ-SPL-14',a);Math.random=r;return G.areaSaves.map(s=>[s.who,s.ok,s.dmg])")
    l1 = J(page, LIVES)
    check(res and len(res) == 2 and all(s[1] and s[2] == 1 for s in res) and l1[mons[0]] == l0[mons[0]] - 1, f'Fireball II: a successful save takes half of 2 = 1 Damage ({res})')
    # L2 Wizard: one L2 spell is the whole turn (no weapon attack, no L1 spell after it)
    J(page, RESET + f"A.byId('{wz}').level=2;A.t.syncNormals(A.byId('{wz}'));"); place({wz: [6, 8], mons[0]: [12, 8], mons[1]: [13, 8], war: [3, 3], mons[2]: [22, 3], mons[3]: [25, 14]})
    l2 = run_js(f"const T=A.t,h=A.byId('{wz}');h.control='npc';const ok=await T.asHero(h,()=>T.castSpell(h,'WIZ-SPL-14'));h.control='user';A.renderTable();return [ok, T.canCast(h,'WIZ-SPL-02')||'', T.wLeft(h), T.canCast(h,'WIZ-SPL-14')||'']")
    check(l2[0] is True and 'Not with this turn' in l2[1] and l2[2] == 0 and 'Face down' in l2[3], f'L2 Wizard: Fireball II (L2) uses the whole turn: no L1 spell or weapon attack after it; it flips face down (not once per fight) ({l2})')
    J(page, f"A.byId('{wz}').level=3;")
    # Lightning Bolt: a 7-space line from the caster, hits the ally in the line
    J(page, RESET); place({wz: [6, 8], war: [8, 8], mons[0]: [10, 8], mons[1]: [13, 8], mons[2]: [14, 8], mons[3]: [25, 14]})
    lb = run_js(f"""const T=A.t,h=A.byId('{wz}'); const sh=T.areaShape(h,'WIZ-SPL-21'); const a={{at:{{c:14,r:8}},shape:sh}}; a.cells=T.areaCellsAt(h,sh,a.at);
      const r=Math.random;Math.random=()=>0.0; await T.resolveAreaSave(h,'WIZ-SPL-21',a); Math.random=r; return [sh.kind, sh.len, a.cells.length, a.cells.every(p=>p.r===h.r), G.areaSaves.map(s=>[s.who,s.dmg])]""")
    check(lb[0] == 'line' and lb[1] == 7 and lb[2] == 7 and lb[3] and sorted(s[0] for s in lb[4]) == sorted(['T112War', 'Goblin 1', 'Goblin 2']) and all(s[1] == 2 for s in lb[4]),
          f'Lightning Bolt: Line 7 from the caster (Goblin 3 at 8 spaces is out), the ally in the line is hit, 2 Damage on a fail ({lb})')
    # Frost Nova II: enemies around you only (ally next to you is safe), -1 Attack on a fail, then move 1
    J(page, RESET); place({wz: [10, 8], war: [9, 8], mons[0]: [11, 8], mons[1]: [10, 7], mons[2]: [13, 8], mons[3]: [25, 14]})
    fn = run_js(f"""const T=A.t,h=A.byId('{wz}');h.control='npc';const r=Math.random;Math.random=()=>0.0;const ok=await T.asHero(h,()=>T.castSpell(h,'WIZ-SPL-15'));Math.random=r;h.control='user';
      return [ok, G.areaSaves.map(s=>[s.who,s.dmg]), [...G.monsters,...G.heroes].filter(u=>u.fx.some(f=>f.weakened)).map(u=>u.name).sort(), h.freeMove, T.areaShape(h,'WIZ-SPL-15').enemiesOnly]""")
    check(fn[0] is True and sorted(s[0] for s in fn[1]) == ['Goblin 1', 'Goblin 2'] and all(s[1] == 2 for s in fn[1]) and fn[2] == ['Goblin 1', 'Goblin 2'] and fn[3] == 1 and fn[4] is True,
          f'Frost Nova II: only the adjacent enemies (not the adjacent ally, not the enemy 3 away) save; fail = 2 Damage and -1 Attack; then you may move 1 ({fn})')
    # Chain Lightning II through the UI: click 3 enemies, each within 2 of the last; a 4th, or one too far, is refused
    J(page, RESET); place({wz: [4, 8], war: [12, 9], mons[0]: [10, 8], mons[1]: [12, 8], mons[2]: [14, 8], mons[3]: [18, 8]})
    page.click('[data-cast="WIZ-SPL-18"]'); page.wait_for_selector('#areaBar')
    def chain_click(c, r):
        x, y = hex_screen(page, c, r); page.mouse.click(x, y); page.wait_for_timeout(120)
        return J(page, "return [(A.t.PICK.area.chain||[]).length, document.querySelectorAll('.overlay polygon.area-c').length]")
    c0 = J(page, "return document.querySelectorAll('.overlay polygon.area-c').length")
    c1 = chain_click(10, 8); c1b = chain_click(14, 8); c2 = chain_click(12, 8); c3 = chain_click(14, 8); c4 = chain_click(18, 8)
    page.mouse.move(5, 300); J(page, "document.querySelectorAll('.toast').forEach(t=>t.remove())"); page.screenshot(path=SHOTS + 'v1102-wizard-chain-lightning.png')
    who = J(page, "return document.querySelector('#areaWho')?.textContent||''")
    check(c0 == 2 and c1[0] == 1 and c1b[0] == 1 and c2[0] == 2 and c3 == [3, 0] and c4[0] == 3 and 'ally' not in who,
          f'Chain Lightning II: first enemy within Range 8 (2 options: Goblin 3 at 10 and the Bandit at 14 are out of range), each next one within 2 of the last, max 3, never the ally ({c0},{c1},{c1b},{c2},{c3},{c4}, {who})')
    l0 = J(page, LIVES); J(page, "window.__rnd=Math.random;Math.random=()=>0.0;"); page.click('#areaOk')
    for _ in range(60):
        page.wait_for_timeout(60)
        if not J(page, 'return G.busy'): break
    J(page, "Math.random=window.__rnd;"); l1 = J(page, LIVES)
    cl = J(page, "return G.areaSaves.map(s=>[s.who,s.dmg])")
    check(len(cl) == 3 and all(l1[m] == l0[m] - 2 for m in mons[:3]) and l1[mons[3]] == l0[mons[3]] and l1[war] == l0[war], f'Chain Lightning II: a save each, 2 Damage on a fail; the ally next to the chain is never hit ({cl})')
    au = J(page, f"const T=A.t,h=A.byId('{wz}');const a=T.autoArea(h,'WIZ-SPL-18');return a?a.at.ids.length:0")
    check(au == 3, f'computer-played Wizards build the longest chain ({au})')
    # Fire Scroll still casts the OLD Fireball (Range 5, 1 Damage, the user hasn't decided on the II version)
    J(page, RESET); place({wz: [6, 8], mons[0]: [10, 8], mons[1]: [11, 8], war: [3, 3], mons[2]: [22, 3], mons[3]: [25, 14]})
    sc = run_js(f"""const T=A.t,h=A.byId('{wz}');h.control='npc';const r=Math.random;Math.random=()=>0.0;await T.asHero(h,()=>T.castSpell(h,'WIZ-SPL-14L',{{scroll:true}}));Math.random=r;h.control='user';
      return [G.log.slice(0,12).map(l=>l.msg).find(m=>/casts Fireball \\(from a scroll\\)/.test(m))||'', G.areaSaves.map(s=>s.dmg), T.areaShape(h,'WIZ-SPL-14L').range]""")
    check(sc[0] and sc[1] and all(d == 1 for d in sc[1]) and sc[2] == 5, f'Fire Scroll: unchanged, still the old Fireball (Range 5, 1 Damage) ({sc})')
    # auto-play L3 Wizard battle with the new spells: no errors, never over its actions
    fb = full_battle(3, [['T112Bra', 'Warrior', 'npc'], ['T112Mer', 'Wizard', 'npc', {'spells': ['WIZ-SPL-23', 'WIZ-SPL-21', 'WIZ-SPL-18', 'WIZ-SPL-22']}]], 'auto', ['Goblin', 'Goblin', 'Goblin', 'Bandit', 'Hob-Goblin'], mapid='goblin-lair')
    all_logs.extend(fb['log'])
    lg = list(reversed(fb['log'])); cur = None; casts = []; names = set()
    for l in lg:
        if l.startswith("T112Mer's turn"): cur = 'M'; casts.append(0); continue
        if re.match(r"^T112\w+'s turn", l) or re.match(r"^[A-Z][\w\- ]+'s turn", l): cur = None
        if cur and l.startswith('T112Mer casts '): casts[-1] += 1; names.add(l[len('T112Mer casts '):].split(' (')[0].rstrip('.'))
    check(fb['over'] in ('win', 'lose') and not fb['unexplained'] and max(casts or [0]) <= 2 and names & {'Ice Storm', 'Lightning Bolt', 'Chain Lightning II', 'Fire Bolt II'},
          f'auto-play L3 Wizard uses the new spells, at most 2 casts a turn ({sorted(names)}, most casts {max(casts or [0])}); battle {fb["over"]} in {fb["round"]} rounds')
    # ================= v1.10.2 rulings (Malcom, 2026-10-21): caster never hit by own area spell; save spells are not Spell Attacks =================
    print('--- v1.10.2 rulings ---')
    SAVE5 = ['WIZ-SPL-14', 'WIZ-SPL-15', 'WIZ-SPL-18', 'WIZ-SPL-21', 'WIZ-SPL-23']
    table18(3, [['T113Wiz', 'Wizard', 'user', {'spells': SAVE5 + ['WIZ-SPL-22'], 'equipment': ['WIZ-EQP-01', 'WIZ-EQP-02', 'WIZ-EQP-03'], 'abilities': ['WIZ-ABL-02', 'WIZ-ABL-03', 'WIZ-ABL-09'], 'powerups': ['WIZ-PWR-01', 'WIZ-PWR-07', 'WIZ-PWR-02', 'WIZ-PWR-03', 'WIZ-PWR-04', 'WIZ-PWR-05', 'WIZ-PWR-06', 'WIZ-PWR-08', 'WIZ-PWR-09', 'WIZ-PWR-10', 'WIZ-PWR-11', 'WIZ-PWR-12']}],
                ['T113Zed', 'Wizard', 'user', {'spells': SAVE5, 'equipment': ['WIZ-EQP-01', 'WIZ-EQP-04', 'WIZ-EQP-06'], 'abilities': ['WIZ-ABL-01', 'WIZ-ABL-02', 'WIZ-ABL-10']}],
                ['T113War', 'Warrior', 'user'], ['T113Dru', 'Druid', 'user', {'spells': ['DRU-SPL-20', 'DRU-SPL-19']}]],
            'human', ['Goblin', 'Goblin', 'Goblin', 'Bandit'], mapid='goblin-lair')
    begin()
    wz = make_turn('T113Wiz'); zed = J(page, "return G.heroes.find(h=>h.name==='T113Zed').id"); war = J(page, "return G.heroes.find(h=>h.name==='T113War').id"); dru = J(page, "return G.heroes.find(h=>h.name==='T113Dru').id"); mons = J(page, "return G.monsters.map(m=>m.id)")
    RESET3 = "G.areaSaves=[];G.atk=null;G.busy=false;G.monsters.forEach(m=>{m.life=m.maxLife=20;m.fx=[];m.stats.res=0;});G.heroes.forEach(x=>{x.life=x.maxLife=20;x.fx=[];x.spellDown.clear();x.spellSpent.clear();x.acts=[];x.usedRound.clear();x.usedFight.clear();x.checkBonus=0;});A.renderTable();"
    # --- ruling 1: every area spell, its area laid over the caster: the caster is never inside, an ally in the same spaces is ---
    J(page, RESET3); place({wz: [10, 8], war: [11, 8], dru: [9, 9], mons[0]: [10, 7], mons[1]: [12, 8], mons[2]: [9, 8], zed: [3, 3], mons[3]: [25, 14]})
    r1 = J(page, f"""const T=A.t,out={{}}; const ids={json.dumps(SAVE5 + ['WIZ-SPL-14L'])}.map(i=>['{wz}',i]).concat([['{dru}','DRU-SPL-20'],['{dru}','DRU-SPL-19'],['{dru}','RNG-SPL-10']]);
      for (const [hid,id] of ids) {{ const h=A.byId(hid), sh=T.areaShape(h,id), cells=[]; for(let r=0;r<=18;r++) for(let c=0;c<=28;c++) if(A.hexDist({{c,r}},h)<=2) cells.push({{c,r}});
        const cr=T.areaCreatures(h,cells,sh); out[id]=[cr.all.includes(h), cr.all.some(u=>u.id==='{war}'), !!sh.enemiesOnly]; }}
      return out""")
    check(all(not v[0] for v in r1.values()) and all(v[1] != v[2] for v in r1.values()),
          f'ruling 1: with the area over the caster\'s own space, no area spell (Wizard, Druid, the old scroll Fireball) ever includes the caster; allies inside are still hit unless the spell is enemies-only ({r1})')
    # real casts with every save failing: Fireball II and Ice Storm centred next to the caster, Lightning Bolt through an ally
    l0 = J(page, LIVES)
    rc = run_js(f"""const T=A.t,h=A.byId('{wz}'),out=[]; const r=Math.random; Math.random=()=>0.0;
      for (const [id,at] of [['WIZ-SPL-14',{{c:11,r:8}}],['WIZ-SPL-23',{{c:11,r:8}}],['WIZ-SPL-21',{{c:13,r:8}}]]) {{ G.areaSaves=[]; const a={{at,shape:T.areaShape(h,id)}}; a.cells=T.areaCellsAt(h,a.shape,a.at);
        const inside=a.cells.some(p=>p.c===h.c&&p.r===h.r); await T.resolveAreaSave(h,id,a); out.push([id, inside, G.areaSaves.map(s=>s.who)]); }}
      Math.random=r; return out""")
    l1 = J(page, LIVES)
    check(rc and rc[0][1] and rc[1][1] and all('T113Wiz' not in x[2] and 'T113War' in x[2] for x in rc) and l1[wz] == l0[wz] and l1[war] == l0[war] - 6,
          f"ruling 1: Fireball II and Ice Storm placed over the Wizard's own space and a Lightning Bolt through the ally: the Wizard takes 0 Damage, the ally takes 2 from each ({rc}; Wizard {l0[wz]}->{l1[wz]}, Warrior {l0[war]}->{l1[war]})")
    # the human area preview never lists the caster either
    J(page, RESET3); make_turn('T113Wiz'); J(page, RESET3)
    page.click('[data-cast="WIZ-SPL-14"]'); page.wait_for_selector('#areaBar')
    x, y = hex_screen(page, 11, 8); page.mouse.click(x, y); page.wait_for_timeout(150)
    pv = J(page, "return document.querySelector('#areaWho')?.textContent||''"); page.click('#areaCancel'); page.wait_for_timeout(100)
    check('T113War (ally!)' in pv and 'T113Wiz' not in pv, f'ruling 1: the Fireball II preview over the caster lists the ally but not the caster ({pv})')
    # --- ruling 2: save spells are not Spell Attacks: no Spell Attack boosters; only Skill (Keen Mind) raises the DC ---
    sk = J(page, f"const a=A.byId('{wz}'),b=A.byId('{zed}');return [a.stats.skill,b.stats.skill]")
    r2 = []
    for id_ in SAVE5:
        J(page, RESET3); make_turn('T113Wiz'); J(page, RESET3)
        place({wz: [10, 8], mons[0]: [11, 8], mons[1]: [12, 8], mons[2]: [13, 8], war: [3, 3], dru: [3, 5], zed: [3, 7], mons[3]: [25, 14]})
        r2.append(run_js(f"""const T=A.t,h=A.byId('{wz}'); h.hand=['WIZ-PWR-01','WIZ-PWR-07']; h.checkBonus=2; const n0=G.log.length; h.control='npc'; const r=Math.random; Math.random=()=>0.0;
          const ok=await T.asHero(h,()=>T.castSpell(h,'{id_}')); Math.random=r; h.control='user'; const L=G.log.slice(0,G.log.length-n0).map(l=>l.msg);
          return {{id:'{id_}', ok, dmg:G.areaSaves.map(s=>s.dmg), dc:[...new Set(G.areaSaves.map(s=>s.dc))], boost:L.filter(m=>/Ember Wand|Evocation|Overchannel|Spell Power|Focus|Crystal Staff|Bone Wand|Potent/.test(m)), hand:[...h.hand], atk:!!(G.atk&&G.atk.d6!=null), used:[...h.usedRound,...h.usedFight]}}"""))
    check(all(x['ok'] and x['dmg'] and all(d == 2 for d in x['dmg']) and not x['boost'] and x['hand'] == ['WIZ-PWR-01', 'WIZ-PWR-07'] and not x['atk'] and not x['used'] for x in r2),
          f"ruling 2: Fireball II, Frost Nova II, Chain Lightning II, Lightning Bolt and Ice Storm deal exactly 2 on a failed save with Ember Wand, Crystal Staff, Evocation and Overchannel equipped; Spell Power / Focus are not offered or used ({[(x['id'], x['ok'], x['dmg'], x['boost'], x['used'], x['hand'], x['atk']) for x in r2]})")
    check(sk == [4, 3] and all(x['dc'] == [3 + sk[0]] for x in r2), f"ruling 2: save DC = 3 + Skill only: Keen Mind's +1 Skill counts (Skill {sk[0]} -> DC {3 + sk[0]}); Bone Wand (+1 Spell Checks) and a +2 Spell Check bonus do not ({[x['dc'] for x in r2]})")
    J(page, RESET3); make_turn('T113Zed'); J(page, RESET3); place({zed: [10, 8], mons[0]: [11, 8], mons[1]: [12, 8], war: [3, 3], dru: [3, 5], wz: [3, 7], mons[2]: [22, 3], mons[3]: [25, 14]})
    zd = run_js(f"""const T=A.t,h=A.byId('{zed}'); h.control='npc'; const r=Math.random; Math.random=()=>0.0; await T.asHero(h,()=>T.castSpell(h,'WIZ-SPL-14')); Math.random=r; h.control='user'; return [...new Set(G.areaSaves.map(s=>s.dc))]""")
    check(zd == [3 + sk[1]] and zd[0] == r2[0]['dc'][0] - 1, f"ruling 2: a Wizard without Keen Mind (Arcane Focus +1 Spell Attack instead) has DC {zd} — 1 lower; Spell Attack bonuses don't raise it")
    # ================= v1.11.0 (tests/e2e_v111.py) =================
    sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
    from e2e_v111 import run_v111
    try: run_v111(page, check, SHOTS, URL, answer_modals)
    except Exception as e: import traceback; traceback.print_exc(); check(False, 'v1.11 section crashed: ' + str(e)[:300])
    # ================= v1.11.1 (tests/e2e_v1111.py) =================
    from e2e_v1111 import run_v1111
    try: run_v1111(page, check, SHOTS, URL, answer_modals)
    except Exception as e: import traceback; traceback.print_exc(); check(False, 'v1.11.1 section crashed: ' + str(e)[:300])
    # ================= v1.12.0 (tests/e2e_v112.py) =================
    from e2e_v112 import run_v112
    try: run_v112(page, check, SHOTS, URL, answer_modals)
    except Exception as e: import traceback; traceback.print_exc(); check(False, 'v1.12.0 section crashed: ' + str(e)[:300])
    # ================= v1.13.0 (tests/e2e_v113.py) =================
    from e2e_v113 import run_v113
    try: run_v113(page, check, SHOTS, URL, answer_modals)
    except Exception as e: import traceback; traceback.print_exc(); check(False, 'v1.13.0 section crashed: ' + str(e)[:300])
    # ================= multiplayer M1 (tests/e2e_m1.py) =================
    from e2e_m1 import run_m1
    try: run_m1(page, check, SHOTS, URL, answer_modals)
    except Exception as e: import traceback; traceback.print_exc(); check(False, 'M1 section crashed: ' + str(e)[:300])
    J(page, "A.setView('dm-follow')") if J(page, 'return !!A.G') else None
    ALL = '\n'.join(all_logs)
    check('CRITICAL HIT' in ALL, 'a Critical hit happened')
    check(re.search(r'is Poisoned \d', ALL) is not None, 'Poisoned applied')
    check('poison Damage' in ALL, 'Poison ticks at the start of a turn')
    check('is Hidden.' in ALL and ('no longer Hidden' in ALL or 'Hidden ends' in ALL), 'Hidden starts and ends')
    hidden_violation = J(page, 'return 0')
    print('\n'.join(notes + fails))
    print('Notable log lines:')
    for pat in ['casts', 'on the hit', 'Lay on Hands', 'Wolf', 'Hawk', 'Overgrowth', 'Thorns', 'Snare', 'Marked', 'Spell Check', 'heals', 'Regenerates', 'Blinks', 'Pounce', 'Dirty Blade', 'Brutal', 'Close Quarters', 'CRITICAL', 'Poisoned', 'poison Damage', 'Hidden', 'no target', 'Quick Reflexes', 'Volley', 'Flurry', 'Fan of Knives', 'Quarry', 'Pinned', 'Close Quarters', 'Off Guard', 'picks up', 'lands in']:
        hits = [l for l in ALL.split('\n') if pat in l]
        print(f'  {pat:15s} x{len(hits):3d}  e.g. {hits[0][:110] if hits else "-"}')
    print('Spells cast through the UI:', sorted(set(CASTS)))
    print('ERRORS:', errors or 'none')
    b.close()
    sys.exit(1 if (fails or errors) else 0)
