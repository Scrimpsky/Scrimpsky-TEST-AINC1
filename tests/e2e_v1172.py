"""v1.17.2: Q101 FINAL, Q104–Q106 FINAL, Flip timing 0–3 locked.
   python tests/e2e_v1172.py http://127.0.0.1:8794/ [shots-dir]
"""
import os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8794/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else '/workspace/.mp-next/screenshots') + '/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []

def check(c, m):
    res.append(('PASS ' if c else 'FAIL ') + m)
    print(res[-1][:800], flush=True)

def J(page, js):
    return page.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t;{js}}})()")

def JA(page, js):
    return page.evaluate(f"(async()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t;{js}}})()")

def start_battle(page, extra=None):
    extra = extra or {}
    J(page, f"""
      const S=A.store;
      const wiz={{id:'v1172Wiz',v03:{{t:1}},owner:S.current,name:'Wiz',type:'Caster',style:'Wizard',level:1,
        classCard:'WIZ-CLS-01',
        equipment:{extra.get('equipment', ['WIZ-EQP-08','WIZ-EQP-02','WIZ-EQP-03'])!r},
        abilities:{extra.get('abilities', ['WIZ-ABL-02'])!r},
        spells:{extra.get('spells', ['WIZ-SPL-02','WIZ-SPL-24','WIZ-SPL-09','BRD-SPL-01','WIZ-SPL-01','WIZ-SPL-08'])!r},
        powerups:{extra.get('powerups', [])!r},control:'user'}};
      const dru={{id:'v1172Dru',v03:{{t:1}},owner:S.current,name:'Dru',type:'Caster',style:'Druid',level:1,
        classCard:'DRU-CLS-01',
        equipment:{extra.get('druEq', [])!r},
        abilities:{extra.get('druAb', [])!r},
        spells:['DRU-SPL-03'],
        powerups:[],control:'user'}};
      S.characters=S.characters.filter(c=>!String(c.id).startsWith('v1172'));
      S.characters.push(wiz,dru); S.seats=[wiz.id,dru.id];
      S.dmMode='human'; S.encMode='custom';
      S.custom={{items:[{{kind:'Goblin',label:''}}],area:'east'}};
      S.mapId='goblin-lair'; localStorage.setItem('adventuresInc.v1',JSON.stringify(S));
    """)
    page.goto(URL)
    page.wait_for_selector('#joinTable'); page.click('#joinTable')
    page.wait_for_selector('#startBattle')
    page.click('#startBattle')
    page.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle' && !window.__AI.G.busy", timeout=20000)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1400, 'height': 900})
    page.add_init_script("window.__TEST_PACE='test';window.__TEST_VIEW='dm';")
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_selector('#join, #create, #joinTable')
    if page.query_selector('#newPlayer'):
        page.fill('#newPlayer', 'V1172')
        page.click('#join')
        page.wait_for_selector('#create, #joinTable')

    d = J(page, """
      const C=window.CONFIG, FX=window.CARD_FX, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD;
      return {
        ver:C.version, asset:C.assetVersion,
        q101:!!(C.spells&&C.spells.resetFaceUpAtBattleStart),
        flipOff:C.spells&&C.spells.flipCountdownOffset,
        flipMax:C.spells&&C.spells.flipMax,
        vm:C.viciousMockery,
        lw:C.lifeward,
        lwFx:FX['WIZ-EQP-08'],
        mockeryRange:FX['BRD-SPL-01']&&FX['BRD-SPL-01'].spell&&FX['BRD-SPL-01'].spell.range
      };
    """)
    check(str(d.get('ver') or '').startswith('v1.2') and d.get('asset')=='1.20.0',
          f"version v1.19 ({d.get('ver')}, asset {d.get('asset')})")
    check(d.get('q101') is True, f"Q101 FINAL: reset face up at battle start is the confirmed default ({d.get('q101')})")
    check(d.get('flipOff')==0 and d.get('flipMax')==3,
          f"Flip timing locked: offset 0, max 3 ({d.get('flipOff')}, {d.get('flipMax')})")
    vm=d.get('vm') or {}
    check(vm.get('range')==5 and vm.get('applySpellDmg') is False and d.get('mockeryRange')==5,
          f"Q104/Q105 FINAL: Mockery range 5, applySpellDmg off ({vm}, fx {d.get('mockeryRange')})")
    lw=d.get('lwFx') or {}
    check(lw.get('reactWhen')=='reactAfterDamage' and not (lw.get('activate')),
          f"Q106: Lifeward is a damage reaction, not an own-turn activation ({lw})")

    start_battle(page)

    # --- Flip 0–3 countdown (no engine timing change; verify the locked default) ---
    flips = JA(page, """
      const CARD=A.CARD||A.mp.CARD||window.CARD, FX=window.CARD_FX||A.FX;
      const h=G.heroes.find(x=>x.name==='Wiz');
      G.turn=G.order.indexOf(h.id); G.atk=null; G.noAudit=true;
      const rec={};
      // Flip 0: Fire Bolt never flips
      if (h.spellDown) { h.spellDown.clear(); } else h.spellDown=new Set();
      h.spellFlip={}; h.spellSpent=new Set();
      T.flipDown(h,'WIZ-SPL-02');
      rec.f0={down:h.spellDown.has('WIZ-SPL-02'), cd:T.flipCountdown(h,'WIZ-SPL-02'), val:T.spellFlipValue('WIZ-SPL-02')};
      // helper: start N, tick own turns, record down/cd after each
      function run(id, n) {
        const prev=CARD[id].flip;
        CARD[id].flip=n; if (FX[id]&&FX[id].spell) FX[id].spell.flip=n;
        h.spellDown=new Set(); h.spellFlip={}; h.spellSpent=new Set();
        T.flipDown(h,id);
        const afterCast={down:h.spellDown.has(id), cd:T.flipCountdown(h,id), stored:h.spellFlip[id], val:T.spellFlipValue(id)};
        const ticks=[];
        for (let i=1;i<=n+1;i++) {
          T.tickSpellFlips(h);
          ticks.push({i, down:h.spellDown.has(id), cd:T.flipCountdown(h,id), stored:h.spellFlip[id]});
        }
        CARD[id].flip=prev; if (FX[id]&&FX[id].spell) FX[id].spell.flip=prev;
        return {afterCast, ticks};
      }
      rec.f1=run('WIZ-SPL-24',1);
      rec.f2=run('WIZ-SPL-09',2);
      rec.f3=run('WIZ-SPL-08',3);
      return rec;
    """)
    f0=flips.get('f0') or {}
    check(f0.get('val')==0 and f0.get('down') is False,
          f"Flip 0 never flips face down ({f0})")
    f1=flips.get('f1') or {}
    t1=f1.get('ticks') or []
    check((f1.get('afterCast') or {}).get('down') and (f1.get('afterCast') or {}).get('stored')==1
          and len(t1)>=2 and t1[0].get('down') is True and t1[0].get('stored')==0
          and t1[1].get('down') is False,
          f"Flip 1: cast T1, unavailable T2, playable T3 ({f1})")
    f2=flips.get('f2') or {}
    t2=f2.get('ticks') or []
    check((f2.get('afterCast') or {}).get('stored')==2
          and len(t2)>=3 and t2[0].get('down') and t2[1].get('down') and t2[2].get('down') is False,
          f"Flip 2 sits out 2 of the caster's turns, then flips up ({f2})")
    f3=flips.get('f3') or {}
    t3=f3.get('ticks') or []
    check((f3.get('afterCast') or {}).get('stored')==3
          and len(t3)>=4 and t3[0].get('down') and t3[1].get('down') and t3[2].get('down') and t3[3].get('down') is False,
          f"Flip 3 sits out 3 of the caster's turns, then flips up ({f3})")

    # --- Q101 battle-start reset ---
    q101 = J(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      T.flipDown(h,'WIZ-SPL-24');
      const before=h.spellDown.has('WIZ-SPL-24');
      T.resetSpellsForBattle(h);
      return {before, after:h.spellDown.has('WIZ-SPL-24'), flag:!!CONFIG.spells.resetFaceUpAtBattleStart};
    """)
    check(q101.get('flag') and q101.get('before') and q101.get('after') is False,
          f"Q101 FINAL: leftover face-down spells reset at battle start ({q101})")

    # --- Mockery flat 1 even with Ember Wand + Spell Blaster ---
    vm = JA(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const gob=G.monsters[0];
      T.unconceal && T.unconceal(gob,'test');
      gob.fx=(gob.fx||[]).filter(f=>!f.hidden && !f.invisible);
      const near=(T.hexesWithin(wiz,1)||[]).find(p=>p && !(p.c===wiz.c&&p.r===wiz.r) && T.fits(gob,p.c,p.r));
      if (near) { gob.c=near.c; gob.r=near.r; }
      G.turn=G.order.indexOf(wiz.id); G.atk=null; G.noAudit=true; G.over=false; G.phase='battle';
      wiz.castThisTurn=false; wiz.acts=[]; wiz.dashed=false;
      wiz.attacks=[{uid:'n',kind:'normal',label:'Normal attack'}];
      if (T.syncNormals) T.syncNormals(wiz);
      gob.maxLife=10; gob.life=10; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[gob.id]=10;
      const bonus=T.spellDmgBonus(wiz);
      const why=T.canCast(wiz,'BRD-SPL-01');
      await T.castSpell(wiz,'BRD-SPL-01',{target:gob,d6:1,auto:true});
      return {why, bonus, dealt:10-gob.life, range:CONFIG.viciousMockery.range, apply:CONFIG.viciousMockery.applySpellDmg,
              logs:G.log.map(l=>l.msg).filter(m=>/Vicious|Damage/.test(m)).slice(0,6)};
    """)
    check(vm.get('range')==5 and vm.get('apply') is False and vm.get('bonus')>=2 and vm.get('dealt')==2,
          f"v1.19: Mockery = 1 + Spell Blaster's bonus only; Ember Wand does not count (Wand+Blaster bonus {vm.get('bonus')}) -> 2 ({vm})")

    # --- Lifeward NPC auto-use when wounded, range 5, no own-turn activation ---
    lw = JA(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const dru=G.heroes.find(x=>x.name==='Dru');
      G.noAudit=true; G.over=false; G.phase='battle';
      T.resetReaction(wiz);
      const acts=(T.activations(wiz,'turn')||[]).includes('WIZ-EQP-08');
      dru.maxLife=8; dru.life=6; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[dru.id]=6;
      // place dru within 5
      dru.c=wiz.c; dru.r=wiz.r;
      const near=(T.hexesWithin(wiz,1)||[]).find(p=>p && T.fits(dru,p.c,p.r));
      if (near) { dru.c=near.c; dru.r=near.r; }
      const dist=T.hexDist(wiz,dru);
      const before=dru.life;
      T.damage(dru,1,{why:'test hit'});
      const used=await T.flushAfterDamage({auto:true});
      return {acts, dist, before, after:dru.life, gained:dru.life-before, used:!!(used&&used.length), spent:!T.canUseReaction(wiz),
              logs:G.log.map(l=>l.msg).filter(m=>/Lifeward|heal/i.test(m)).slice(0,6)};
    """)
    check((not lw.get('acts')) and (lw.get('dist') or 99)<=5 and lw.get('after')==lw.get('before') and lw.get('used') and lw.get('spent'),
          f"Lifeward auto-heals 1 after damage (net 0: took 1, healed 1), spends the reaction, no own-turn activation ({lw})")

    # --- Lifeward out of range does not fire ---
    far = JA(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const dru=G.heroes.find(x=>x.name==='Dru');
      T.resetReaction(wiz);
      G.noAudit=true;
      dru.maxLife=8; dru.life=6; G.lifeSeen[dru.id]=6;
      // shove dru far away if the map allows
      let dest=null;
      for (let r=1;r<20 && !dest;r++) for (let c=0;c<20 && !dest;c++) {
        if (T.inMap && !T.inMap(c,r)) continue;
        if (T.hexDist(wiz,{c,r})>5 && T.fits(dru,c,r)) dest={c,r};
      }
      if (dest) { dru.c=dest.c; dru.r=dest.r; }
      const dist=T.hexDist(wiz,dru);
      const before=dru.life;
      T.damage(dru,1,{why:'far hit'});
      const used=await T.flushAfterDamage({auto:true});
      return {dist, before, after:dru.life, gained:dru.life-before, used:!!(used&&used.length), spent:!T.canUseReaction(wiz)};
    """)
    check((far.get('dist') or 0)>5 and far.get('after')==far.get('before')-1 and not far.get('used') and far.get('spent') is False,
          f"Lifeward does not fire beyond range 5 ({far})")

    # --- Screenshot the human Lifeward prompt ---
    J(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const dru=G.heroes.find(x=>x.name==='Dru');
      T.resetReaction(wiz);
      wiz.control='user';
      G.noAudit=true; G.over=false; G.phase='battle';
      dru.maxLife=8; dru.life=6; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[dru.id]=6;
      const near=(T.hexesWithin(wiz,1)||[]).find(p=>p && T.fits(dru,p.c,p.r));
      if (near) { dru.c=near.c; dru.r=near.r; }
      T.damage(dru,1,{why:'prompt hit'});
      // kick off the prompt without awaiting it in this eval
      window.__lwPrompt = T.flushAfterDamage();
      return true;
    """)
    page.wait_for_selector('.modal-back, .modal', timeout=8000)
    shot = SHOTS + 'v1172-lifeward-reaction.png'
    page.screenshot(path=shot, full_page=True)
    title = page.locator('.modal-back h3, .modal h3').first.inner_text() if page.query_selector('.modal-back, .modal') else ''
    check(os.path.isfile(shot) and 'Lifeward' in title,
          f"screenshot of the Lifeward reaction prompt ({shot}, title={title!r})")
    # dismiss so the page can close cleanly
    btn = page.query_selector('button:has-text("Use Lifeward Pendant")') or page.query_selector('.modal-back button, .modal button')
    if btn: btn.click()
    try:
        page.wait_for_function("!document.querySelector('.modal-back')", timeout=3000)
    except Exception:
        pass

    b.close()

print()
n_fail = sum(1 for r in res if r.startswith('FAIL '))
n_pass = sum(1 for r in res if r.startswith('PASS '))
print(f'{n_pass} passed, {n_fail} failed, {len(errors)} page errors')
if errors:
    for e in errors[:8]:
        print('PAGEERROR', e[:400])
sys.exit(1 if n_fail or errors else 0)
