"""Multiplayer M1 checks (engine split for the DM-authority rooms): one dice function, the game state as plain JSON,
player actions through named entry points that a joined device sends to the DM, and questions routed to a seat.
   python tests/e2e_m1.py http://127.0.0.1:8771/"""
import json, os, sys
from e2e_v111 import J
from e2e_v113 import MK13, MT13


def run_m1(page, check, SHOTS, URL, answer_modals=None):
    def answer():
        if answer_modals: return answer_modals(page)
        b = page.query_selector('.modal-back button')
        if b: b.click(); return True
        return False
    def table(level, heroes, items=('Goblin',)):
        J(page, MK13 % (level, json.dumps(heroes), json.dumps([{'kind': k, 'label': ''} for k in items])))
        page.goto(URL); page.wait_for_selector('#joinTable'); page.click('#joinTable'); page.wait_for_selector('#startBattle'); page.click('#startBattle')
        for _ in range(150):
            page.wait_for_timeout(80)
            if answer(): continue
            if J(page, "return G.phase==='battle'&&!G.busy&&!G.aiTurn"): break
    J(page, "localStorage.setItem('adventuresInc.legacyPool','0')")
    # ---- one dice function, seedable ----
    d = J(page, """const D=A.mp.DICE; D.seed(1234); const a=[...Array(12)].map(()=>A.mp.roll(6)); D.seed(1234); const b=[...Array(12)].map(()=>A.mp.roll(6));
      D.unseed(); const r=Math.random; Math.random=()=>0.99; const c=A.mp.roll(6); Math.random=r; return [a,b,c,true]""")
    check(d[3] and d[0] == d[1] and all(1 <= x <= 6 for x in d[0]) and len(set(d[0])) > 1 and d[2] == 6,
          f"M1 dice: one roll() for the whole game; a seed replays the same rolls ({d[0]}); unseeded it still uses Math.random (so hot-seat and the old tests are unchanged)")
    # ---- plain JSON state ----
    table(1, [['Ann', 'Warrior', 'user'], ['Bo', 'Wizard', 'user', {'spells': ['WIZ-SPL-02']}]], ['Goblin', 'Goblin'])
    ann = J(page, MT13 % 'Ann')
    J(page, f"const h=A.byId('{ann}'),m=G.monsters[0];h.c=6;h.r=8;m.c=7;m.r=8;h.spellDown=new Set(['x']);A.renderTable();")
    page.click('.tray [data-sel^="weapon|"]', position={'x': 10, 'y': 30}) if J(page, "return !!document.querySelector('.tray [data-sel^=\"weapon|\"]')") else None
    J(page, f"const h=A.byId('{ann}');if(!G.atk)G.atk=A.t.newAttack(h);G.atk.target=G.monsters[0].id;A.renderTable();")
    rt = J(page, f"""const M=A.mp, s1=M.snapshotGame(), txt=JSON.stringify(s1), s2=JSON.parse(txt), old=M.getG();
      const g=M.restoreGame(s2), h=A.byId('{ann}');
      return {{len:txt.length, same:JSON.stringify(M.encodeState(g))===JSON.stringify(s1.state), notSame:g!==old, tok:!!g.atk&&g.atk.tok===h.attacks[0],
        sets:[g.acted instanceof Set, h.usedFight instanceof Set, h.spellDown instanceof Set && h.spellDown.has('x'), g.terrain instanceof Map], spellGetter:!!Object.getOwnPropertyDescriptor(g.atk,'spell'), v:s1.v, dv:s1.dataVersion}}""")
    check(rt['same'] and rt['notSame'] and rt['tok'] and all(rt['sets']) and rt['spellGetter'] and rt['v'] == 1,
          f"M1 state: the whole game saves to JSON ({rt['len']} chars) and restores to an identical game: Sets/Maps kept, shared objects stay shared (the attack token), the attack's spell flag rebuilt ({rt})")
    page.click('#attackBtn') if J(page, "return !!document.querySelector('#attackBtn:not([disabled])')") else None
    J(page, "Math.__r=Math.random; Math.random=()=>0.99")
    page.click('#rollAtk') if J(page, "return !!document.querySelector('#rollAtk')") else J(page, "A.t.rollHeroAttack&&A.t.rollHeroAttack()")
    J(page, "Math.random=Math.__r"); page.wait_for_timeout(150)
    for _ in range(20):
        if not answer(): break
    if J(page, "return !!document.querySelector('#applyDmg')"): page.click('#applyDmg')
    page.wait_for_timeout(200)
    after = J(page, "return [G.log.slice(0,8).map(l=>l.msg).filter(m=>/attacks Goblin/.test(m)).length, G.monsters[0].life<G.monsters[0].maxLife||G.monsters[0].life<=0]")
    check(after[0] >= 1 and after[1], f"M1 state: the restored game plays on (attack rolled and Damage applied after the restore) ({after})")
    # ---- player actions as named entry points: a joined device sends them, the DM's device runs them ----
    bo = J(page, MT13 % 'Bo')
    J(page, f"const h=A.byId('{bo}');h.c=4;h.r=4;A.renderTable();")
    J(page, "window.__sent=[]; const M=A.mp.MP; M.remote=true; M.send=(n,a)=>{window.__sent.push([n,a.map(x=>x&&x.id?x.id:x),M.lastLabel||''])}")
    before = J(page, f"const h=A.byId('{bo}');return [h.c,h.r,G.turn,G.log.length]")
    J(page, f"const h=A.byId('{bo}'); A.tryMove(h,{{c:5,r:4}});")
    page.click('.tray [data-sel="spell|WIZ-SPL-02"]', position={'x': 10, 'y': 30}) if J(page, "return !!document.querySelector('.tray [data-sel=\"spell|WIZ-SPL-02\"]')") else None
    page.click('#endTurn') if J(page, "return !!document.querySelector('#endTurn')") else None
    sent = J(page, f"const h=A.byId('{bo}');return {{sent:window.__sent, now:[h.c,h.r,G.turn,G.log.length]}}")
    names = [x[0] for x in sent['sent']]
    check(sent['now'] == before and 'tryMove' in names and 'endTurn' in names and 'selectFor' in names,
          f"M1 actions: on a joined device a move, a spell selection and End turn are sent as named actions and do not change the local copy ({sent['sent']})")
    J(page, "A.mp.MP.remote=false; A.mp.MP.send=null;")
    J(page, f"const h=A.byId('{bo}'); A.mp.MP_ACTIONS.tryMove(h,{{c:5,r:4}});")
    moved = J(page, f"const h=A.byId('{bo}');return [h.c,h.r]")
    check(moved == [5, 4], f"M1 actions: the DM's device runs the same named action (Bo moved to {moved})")
    # ---- questions go to a seat ----
    q = page.evaluate("""(async()=>{const A=window.__AI,M=A.mp.MP; let seen=null; M.routeAsk=(who,title,body,btns)=>{seen=[who&&who.id||who,title,btns.map(b=>b.label)];return Promise.resolve(btns[1].value)};
      const v=await A.mp.ask('Test question','body',[{label:'Yes',value:true},{label:'No',value:false}]); M.routeAsk=null; return [v,seen,!!document.querySelector('.modal-back')]})()""")
    check(q[0] is False and q[1] and q[1][1] == 'Test question' and not q[2], f"M1 pending choice: a question can be answered by another device (routed answer {q})")
    J(page, "A.store.characters=A.store.characters.filter(c=>!String(c.id).startsWith('t113'));A.store.seats=[];localStorage.setItem('adventuresInc.v1',JSON.stringify(A.store));localStorage.removeItem('adventuresInc.legacyPool');")


if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8771/'
    SH = sys.argv[2] if len(sys.argv) > 2 else '/tmp/m1/'
    os.makedirs(SH, exist_ok=True)
    res, errors = [], []
    def check(c, m): res.append(('PASS ' if c else 'FAIL ') + m)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        page = b.new_page(viewport={'width': 1280, 'height': 800})
        page.add_init_script("window.__FULLSCOPE=1;window.__TEST_PACE='test';window.__TEST_VIEW='dm'")
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('dialog', lambda d: d.accept())
        page.goto(URL); page.evaluate('localStorage.clear()'); page.reload(); page.fill('#newPlayer', 'Radley'); page.click('#join'); page.wait_for_selector('#create')
        try: run_m1(page, check, SH, URL)
        except Exception as e: check(False, 'exception ' + str(e)[:400])
        b.close()
    for r in res: print(r[:600])
    print('ERRORS:', errors[:5] or 'none')
    print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
