"""v1.19.0 multiplayer: Arcane Shield played from a remote player's device cancels the hit.
   cd worker && npx wrangler dev --port 8787 ; python tests/e2e_mp119.py http://127.0.0.1:8787/"""
import json, os, re, sys, time
from playwright.sync_api import sync_playwright
URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8787/'
res, errors = [], []
def check(c, m): res.append(('PASS ' if c else 'FAIL ') + m); print(res[-1][:700], flush=True)
def J(p, js): return p.evaluate(f"(()=>{{const A=window.__AI,X=Object.assign({{}},A&&A.t,A&&A.mp,A&&A.t114,A),G=A&&A.G;{js}}})()")
def wait(p, js, ms=15000, step=100):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if J(p, js): return True
        except Exception: pass
        p.wait_for_timeout(step)
    return False
HERO = r"""const C=window.CONFIG;
  const S=A.store; const c={id:'mpAnn',v03:{t:1},owner:A.store.current,name:'Annika',type:'Caster',style:'Wizard',level:1,classCard:'WIZ-CLS-01',equipment:[],abilities:[],spells:[],powerups:['WIZ-PWR-04','WIZ-PWR-01','WIZ-PWR-01'],control:'user'};
  S.characters=S.characters.filter(x=>x.id!==c.id); S.characters.push(c); S.seats=[c.id]; A.mp.save(); A.mp.showLobby(); return c.id;"""
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = {n: b.new_context(viewport={'width': 1280, 'height': 800}) for n in ('dm', 'ann')}
    pages = {}
    def newpage(n, url):
        p = ctx[n].new_page(); p.add_init_script("window.__TEST_PACE='test'")
        p.on('pageerror', lambda e, n=n: errors.append(f'{n}: {e}')); p.on('dialog', lambda d: d.accept())
        p.goto(url); pages[n] = p; return p
    dm = newpage('dm', URL); dm.fill('#newPlayer', 'Radley'); dm.click('#join'); dm.wait_for_selector('#create')
    wait(dm, "return !!document.querySelector('#mpHost')", 8000); dm.click('#mpHost'); dm.wait_for_selector('#mpRoom .mpcode', timeout=15000)
    link = J(dm, "return document.querySelector('#mpLink').value")
    an = newpage('ann', link); an.wait_for_selector('#mpNick'); an.fill('#mpNick', 'Ann'); an.click('#mpJoin'); an.wait_for_selector('#mpRoom', timeout=15000)
    J(an, HERO)
    wait(dm, "return /Annika/.test(document.querySelector('#mpMembers')?.textContent||'')", 10000)
    J(dm, "const S=A.store;S.encMode='custom';S.custom={items:[{kind:'Goblin',label:''}],area:'east'};S.dmMode='human';S.mapId='goblin-lair';A.mp.save();A.mp.showLobby();")
    wait(dm, "return !document.querySelector('#joinTable').disabled"); dm.click('#joinTable'); dm.wait_for_selector('#startBattle'); dm.click('#startBattle')
    for _ in range(100):
        dm.wait_for_timeout(100)
        b_ = dm.query_selector('.modal-back button')
        if b_: b_.click(); continue
        if J(dm, "return G.phase==='battle'&&!G.busy&&!G.aiTurn"): break
    J(dm, """const h=G.heroes.find(x=>x.owner==='Ann'), m=G.monsters[0]; h.hand=['WIZ-PWR-04']; h.stats.tough=0; h.maxLife=h.life=5; h.reactionUsed=null; h.playsUsed=0; m.c=h.c+1; m.r=h.r; m.attacked=false; m.attacksLeft=1;
      window.__pd=false; X.monsterAttack(m,h).finally(()=>{window.__pd=true});""")
    got = False
    for _ in range(150):
        an.wait_for_timeout(100)
        bt = an.query_selector('.modal-back button:has-text("Play")')
        if bt: bt.click(); got = True; break
    done = wait(dm, "return window.__pd===true", 15000)
    an.wait_for_timeout(800)
    r = J(dm, "const h=G.heroes.find(x=>x.owner==='Ann'); return {life:h.life, log:G.log.map(l=>l.msg).filter(x=>/Arcane Shield|attacks Annika|Damage:/.test(x)).slice(0,6), fx:(h.fx||[]).map(f=>f.label)}")
    seen = J(an, "const h=A.G.heroes.find(x=>x.owner==='Ann'); return [h.life, (h.fx||[]).map(f=>f.label)]")
    check(got and done and r['life'] == 5 and 'Arcane Shield' in r['fx'] and seen[0] == 5,
          f"multiplayer: the prompt reaches Ann's device, she plays Arcane Shield, the hit deals NO Damage on the DM and on her screen, +2 Toughness is on ({r}, her screen {seen})")
    b.close()
print('ERRORS:', errors[:6] or 'none')
print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
