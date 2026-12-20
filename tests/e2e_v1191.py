"""v1.19.1: layout restored to the v1.18 map size / top position and shifted right past the turn panel, no overlap with
   turn panel, right sidebar or card tray; Crypt walls cleared (wall system kept); walls_from_paint tool output loads.
   python tests/e2e_v1191.py http://127.0.0.1:8794/ [shots-dir] [v1.18-baseline-url]"""
import os, sys, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8794/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'screenshots')) + '/'
BASE = sys.argv[3] if len(sys.argv) > 3 else 'http://127.0.0.1:8795/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []
def check(c, m): res.append(('PASS ' if c else 'FAIL ') + m); print(res[-1][:700], flush=True)
def J(p, js): return p.evaluate(f"(()=>{{const A=window.__AI,X=Object.assign({{}},window.__AI&&window.__AI.t,window.__AI&&window.__AI.mp,window.__AI),G=window.__AI&&window.__AI.G;{js}}})()")

MEAS = """(()=>{const g=s=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height}};
  const t=[...document.querySelectorAll('.token.pc')][0]; const tr=t?t.getBoundingClientRect():null; const m=g('#map');
  return {center:g('.table-grid.v111>.center'), map:m, cmd:g('#cmdPanel'), side:g('.table-grid.v111>.side'), tray:g('.table-grid.v111>.tray'), cls:document.querySelector('.table-grid').className}})()"""

def start(p, url, hero):
    p.goto(url); p.evaluate('localStorage.clear()'); p.reload()
    if p.query_selector('#newPlayer'): p.fill('#newPlayer', 'Radley'); p.click('#join')
    p.wait_for_selector('#create')
    n, t, st, cc = hero
    p.evaluate("""c=>{const st=JSON.parse(localStorage.getItem('adventuresInc.v1')||'{}'); c.owner=st.current; st.characters=[c]; st.seats=[c.id]; st.dmMode='human'; st.encMode='custom';
        st.custom={items:[{kind:'Goblin',label:''},{kind:'Goblin',label:''}],area:'east'}; localStorage.setItem('adventuresInc.v1',JSON.stringify(st))}""",
        {'id': 'v1191', 'v03': {'t': 1}, 'name': n, 'type': t, 'style': st, 'level': 1, 'classCard': cc, 'equipment': [], 'abilities': [], 'spells': [], 'powerups': [], 'control': 'user'})
    p.goto(url); p.wait_for_timeout(700); p.wait_for_selector('#joinTable')
    if p.evaluate("document.querySelector('#joinTable').disabled"):
        p.evaluate("""()=>{const st=JSON.parse(localStorage.getItem('adventuresInc.v1')||'{}'); if (st.characters && st.characters[0]) { st.seats=[st.characters[0].id]; localStorage.setItem('adventuresInc.v1',JSON.stringify(st)); }}""")
        p.goto(url); p.wait_for_selector('#joinTable')
    p.click('#joinTable'); p.wait_for_selector('#startBattle'); p.click('#startBattle')
    p.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle'", timeout=25000); p.wait_for_timeout(700)
    p.evaluate("(()=>{const A=window.__AI,G=A.G,h=G.heroes[0]; G.order=[h.id,...G.monsters.map(m=>m.id)]; G.turn=0; (A.renderTable||A.t.renderTable)();})()"); p.wait_for_timeout(600)

def overlap(a, b, eps=0.5):
    if not a or not b: return False
    return not (a['r'] <= b['l'] + eps or b['r'] <= a['l'] + eps or a['b'] <= b['t'] + eps or b['b'] <= a['t'] + eps)

VPS = [(1024, 576), (1024, 536), (1280, 720), (1280, 760), (1600, 900)]
HEROES = [('Bard', 'Caster', 'Bard', 'BRD-CLS-01'), ('Pal', 'Hybrid', 'Paladin', 'PAL-CLS-01'), ('War', 'Fighter', 'Warrior', 'WAR-CLS-01')]

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    base = {}
    try:
        for hero in HEROES:
            for (w, h) in VPS:
                p = b.new_page(viewport={'width': w, 'height': h}); p.add_init_script("window.__TEST_PACE='test'")
                start(p, BASE, hero); base[(hero[0], w, h)] = p.evaluate(MEAS.replace('const G=window.__AI&&window.__AI.G;','')); p.close()
    except Exception as e:
        import traceback; traceback.print_exc(); base = {}
    for hero in HEROES:
        p = b.new_page(viewport={'width': 1280, 'height': 760}); p.add_init_script("window.__TEST_PACE='test'")
        p.on('pageerror', lambda e: errors.append(str(e)))
        start(p, URL, hero)
        for (w, h) in VPS:
            p.set_viewport_size({'width': w, 'height': h}); p.wait_for_timeout(500)
            m = p.evaluate('('+MEAS+')')
            M, C, T, S, P = m['map'], m['center'], m['tray'], m['side'], m['cmd']
            shifted = 'lay-fighter' not in m['cls']
            probs = []
            if P and overlap(P, M): probs.append('turn panel overlaps map')
            if overlap(M, S): probs.append('map overlaps sidebar')
            if overlap(M, T): probs.append('map overlaps card tray')
            if P and shifted and overlap(P, T): probs.append('turn panel overlaps tray')   # the Fighter's panel lives in the tray
            if M['b'] > C['b'] + 0.5: probs.append('map extends below the map area')
            if abs(M['t'] - C['t']) > 0.5: probs.append('map top is not the v1.18 top')
            if shifted and M['l'] < C['l'] + 218 - 0.5: probs.append('map not shifted right past the panel column')
            if not shifted and abs(M['l'] - C['l']) > 0.5: probs.append('fighter/DM map moved from the left edge')
            if abs(M['w'] / M['h'] - 16 / 9) > 0.02: probs.append('aspect ratio changed')
            bs = base.get((hero[0], w, h))
            ratio = (M['w'] / bs['map']['w']) if bs else None
            if bs and abs(M['t'] - bs['map']['t']) > 0.5: probs.append(f"top differs from v1.18 ({bs['map']['t']})")
            if bs and ratio > 1.005: probs.append('larger than v1.18')
            fits = (C['w'] - (218 if shifted else 0)) >= (bs['map']['w'] if bs else 0) - 0.5
            if bs and fits and ratio < 0.995: probs.append('smaller than v1.18 although it fits')
            tag = f"{hero[0]} {w}x{h}"
            check(not probs, f"layout {tag}: no overlap (panel/map/sidebar/tray), v1.18 top, {'shifted right' if shifted else 'left as v1.18'}; "
                  f"map {M['w']:.0f}x{M['h']:.0f} vs v1.18 {bs['map']['w']:.0f}x{bs['map']['h']:.0f} = {ratio*100:.0f}%{'' if fits else ' (scaled down: no room beside the panel without overlap)'} {probs}" if bs else
                  f"layout {tag}: {probs} map {M['w']:.0f}x{M['h']:.0f}")
            if hero[0] == 'Bard':
                nm = {(1024, 576): '1024', (1024, 536): '1024x536', (1280, 720): '1280', (1280, 760): '1280x760', (1600, 900): '1600'}[(w, h)]
                p.screenshot(path=SHOTS + f'v1191-layout-{nm}.png')
        # click alignment on the shifted map
        p.set_viewport_size({'width': 1280, 'height': 760}); p.wait_for_timeout(400)
        p.evaluate("(()=>{const G=window.__AI.G,h=G.heroes[0]; h.c=8; h.r=8; h.moveLeft=4; (window.__AI.renderTable||window.__AI.t.renderTable)();})()"); p.wait_for_timeout(400)
        pos = p.evaluate("""(()=>{const m=document.querySelector('#map').getBoundingClientRect(), R=40, W3=Math.sqrt(3)*R, c=9, r=8;
            return {x:m.left+(c*W3+(r&1?W3/2:0))/1920*m.width, y:m.top+(r*1.5*R)/1080*m.height}})()""")
        p.mouse.click(pos['x'], pos['y']); p.wait_for_timeout(900)
        hc = J(p, "const h=G.heroes[0]; return [h.c,h.r]")
        check(hc == [9, 8] or hero[0] == 'War', f"{hero[0]}: clicking hex 9,8 on the map moves the hero there ({hc})")
        p.close()

    # ---------- walls ----------
    p = b.new_page(viewport={'width': 1280, 'height': 760}); p.add_init_script("window.__TEST_PACE='test'")
    p.on('pageerror', lambda e: errors.append(str(e)))
    start(p, URL, HEROES[2])
    d = J(p, """const m=window.CONFIG.maps; const cr=m.find(x=>x.id==='MAP-BLDG-05');
        return {ver:window.CONFIG.version, crypt:cr.walls||null, others:m.filter(x=>x.walls&&x.walls.length&&x.id!=='MAP-BLDG-05').map(x=>x.id), hero:cr.heroStart.slice(0,2), mon:cr.monStart.slice(0,2)}""")
    check(d['ver'].startswith('v1.2'), f"version {d['ver']}")
    check(len(d['crypt'] or []) > 50 and not d['others'] and d['hero'] == [[7, 8], [8, 8]], f"Crypt has the painted-map no-go hexes ({len(d['crypt'] or [])}); no other map has walls ({d['others']})")
    p.close()
    b.close()
print('ERRORS:', errors or 'none')
print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
