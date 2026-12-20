"""v1.16.6: Spell Flip (Flip 0/1/2, countdown, one spell per round, Fire Bolt, Q101) + Silver Flute art.
   python tests/e2e_v1165.py http://127.0.0.1:8794/ [shots-dir]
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

def begin_own_turn(page):
    """Advance to the start of the wizard's next own turn (tick flips + refresh actions)."""
    return J(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      T.heroTurnStart(h);
      h.acts=[]; h.castThisTurn=false; h.extraCasts=0; h.freeCasts=0; h.dashed=false;
      h.attacks=[{uid:'n'+Math.random(),kind:'normal',label:'Normal attack'}];
      T.syncNormals(h);
      G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false; G.over=null;
      h.control='user';
      A.mp.renderTable();
      return {
        down:[...h.spellDown],
        flip:{...h.spellFlip},
        cd:{fb:T.flipCountdown(h,'WIZ-SPL-02'), mm:T.flipCountdown(h,'WIZ-SPL-01'),
            mend:T.flipCountdown(h,'WIZ-SPL-08'), ball:T.flipCountdown(h,'WIZ-SPL-14')},
        why:{fb:T.canCast(h,'WIZ-SPL-02')||'', mm:T.canCast(h,'WIZ-SPL-01')||'',
             mend:T.canCast(h,'WIZ-SPL-08')||'', ball:T.canCast(h,'WIZ-SPL-14')||''},
        logs:G.log.map(l=>l.msg)
      };
    """)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1400, 'height': 900})
    page.add_init_script("window.__TEST_PACE='test';window.__TEST_VIEW='dm';")
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_selector('#join, #create, #joinTable')
    if page.query_selector('#newPlayer'):
        page.fill('#newPlayer', 'V1165')
        page.click('#join')
        page.wait_for_selector('#create, #joinTable')

    meta = J(page, """
      const C=window.CONFIG, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD_BY_ID||window.CARD;
      const fx=window.CARD_FX||{};
      const fb=CARD['WIZ-SPL-02']||{}, sp=fx['WIZ-SPL-02']&&fx['WIZ-SPL-02'].spell||{};
      const mm=CARD['WIZ-SPL-01']||{}, mmsp=fx['WIZ-SPL-01']&&fx['WIZ-SPL-01'].spell||{};
      const tw=CARD['DRU-SPL-01']||{}, twsp=fx['DRU-SPL-01']&&fx['DRU-SPL-01'].spell||{};
      const en=CARD['DRU-SPL-02']||{}, ensp=fx['DRU-SPL-02']&&fx['DRU-SPL-02'].spell||{};
      const flu=CARD['BRD-EQP-01']||{};
      const Ent=window.CONFIG.entangle||{};
      const table=window.SPELL_FLIP_V1165||{};
      const spells=(window.DECKS?Object.values(window.DECKS).flat():[])
        .filter(c=>c&&c.type==='Spell');
      const byId={}; spells.forEach(c=>{ if(c.id) byId[c.id]=c.flip; });
      const missing=Object.keys(byId).filter(id=>byId[id]==null);
      return {
        ver:C.version, asset:C.assetVersion,
        flipEnabled:!!C.spells.flipEnabled,
        flipOff:C.spells.flipCountdownOffset,
        reset:!!C.spells.resetFaceUpAtBattleStart,
        q101:!!(C.openQuestions&&C.openQuestions.resetSpellsFaceUpAtBattleStart),
        vm:C.viciousMockery,
        fb:{name:fb.name,text:fb.text,stats:fb.stats,flip:fb.flip,
            range:sp.range,dmg:sp.dmg,dmgBonus:sp.dmgBonus,atk:sp.atk,fxFlip:sp.flip},
        mm:{name:mm.name,text:mm.text,stats:mm.stats,flip:mm.flip,
            kind:mmsp.kind,range:mmsp.range,do:mmsp.do,fxFlip:mmsp.flip},
        tw:{name:tw.name,text:tw.text,stats:tw.stats,flip:tw.flip,
            kind:twsp.kind,range:twsp.range,ownRange:!!twsp.ownRange,noDamage:!!twsp.noDamage,
            onHit:twsp.onHit,fxFlip:twsp.flip,dmg:twsp.dmg},
        en:{name:en.name,text:en.text,stats:en.stats,flip:en.flip,
            kind:ensp.kind,range:ensp.range,radius:ensp.radius,ownRange:!!ensp.ownRange,
            terrain:ensp.terrain,until:ensp.until,fxFlip:ensp.flip},
        entangleCfg:{until:Ent.until,checkOnEnter:Ent.checkOnEnter,recheck:Ent.recheckAtTurnStart,
            range:Ent.range,radius:Ent.radius},
        flute:{name:flu.name,img:flu.img,r16:!!flu.r16},
        nFlip:Object.keys(table).length, nSpells:Object.keys(byId).length, missing, flips:byId
      };
    """)
    check(str(meta.get('ver') or '').startswith('v1.2') and meta.get('asset')=='1.20.0',
          f"version v1.19 ({meta.get('ver')}, asset {meta.get('asset')})")
    check(meta.get('flipOff')==0,
          f"Flip countdown offset defaults to 0 ({meta.get('flipOff')})")
    vm=meta.get('vm') or {}
    check(vm.get('range')==5 and vm.get('applySpellDmg') is False,
          f"Q104/Q105 FINAL: Mockery range 5, applySpellDmg false ({vm})")
    check(meta.get('flipEnabled') and meta.get('reset') and meta.get('q101'),
          f"Flip enabled and Q101 FINAL: resetFaceUpAtBattleStart default true ({meta.get('flipEnabled')}, {meta.get('reset')}, {meta.get('q101')})")

    fb = meta.get('fb') or {}
    check(fb.get('name')=='Fire Bolt' and fb.get('flip')==0 and fb.get('fxFlip')==0
          and fb.get('range')==5 and fb.get('dmg')==1 and fb.get('dmgBonus')==1 and not fb.get('atk')
          and 'Range 5 Spell Attack: +1 Damage' in (fb.get('text') or '')
          and '+1 Damage' in (fb.get('stats') or '') and 'Flip 0' in (fb.get('stats') or ''),
          f"Fire Bolt is Range 5 Spell Attack: +1 Damage (2 total), Flip 0 ({fb})")
    check(not meta.get('missing') and (meta.get('nSpells') or 0) >= 70,
          f"every spell card has a flip value ({meta.get('nFlip')} table, {meta.get('nSpells')} spells, missing {meta.get('missing')})")
    mm = meta.get('mm') or {}
    check(mm.get('name')=='Magic Missile' and mm.get('flip')==1 and mm.get('fxFlip')==1
          and mm.get('kind')=='enemy' and mm.get('range')==3
          and mm.get('text')=='Range 3. One enemy takes 1 Damage, no roll.'
          and (mm.get('do') or [])==[['autoHit', 1]],
          f"Magic Missile is Range 3 auto-hit 1 Damage, no roll, Flip 1 (ruled) ({mm})")
    tw = meta.get('tw') or {}
    check(tw.get('name')=='Thorn Whip' and tw.get('flip')==1 and tw.get('fxFlip')==1
          and tw.get('range')==6 and tw.get('ownRange') and tw.get('noDamage') and not tw.get('dmg')
          and tw.get('text')=='Range 6 Spell Attack. Hit: pull the target up to 3 spaces toward you.'
          and (tw.get('onHit') or [])==[['pullT', 3, True]],
          f"Thorn Whip is Range 6 no-damage Spell Attack, pull 0-3, Flip 1 (ruled) ({tw})")
    en = meta.get('en') or {}
    cfg = meta.get('entangleCfg') or {}
    check(en.get('name')=='Entangle' and en.get('flip')==2 and en.get('kind')=='entangle'
          and en.get('range')==7 and en.get('radius')==3 and en.get('ownRange')
          and en.get('terrain')=='overgrowth'
          and 'Spell Range 7' in (en.get('text') or '')
          and '3 Space Radius' in (en.get('text') or '')
          and cfg.get('until')=='ownerNextTurn' and cfg.get('checkOnEnter') is True
          and cfg.get('recheck') is True,
          f"Entangle is Range 7, Burst 3 Overgrown + Resilience stick, Flip 2, checkOnEnter on (FINAL) ({en}, {cfg})")

    art = page.evaluate("""async () => {
      const A=window.__AI, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD;
      const c=CARD['BRD-EQP-01']||{};
      const src=c.img||'';
      const dim=await new Promise(res => { const im=new Image(); im.onload=()=>res({w:im.naturalWidth,h:im.naturalHeight,ok:true}); im.onerror=()=>res({w:0,h:0,ok:false}); im.src=src; });
      return {src, r16:!!c.r16, name:c.name, ...dim};
    }""")
    check(art and art.get('ok') and art.get('w')==600 and art.get('h')==840
          and 'r16/caster/BRD-EQP-01' in (art.get('src') or '') and '1.20.0' in (art.get('src') or ''),
          f"Silver Flute r16 re-render loads at 600x840 ({art})")

    J(page, """
      const S=A.store;
      const wiz={id:'v1165Wiz',v03:{t:1},owner:S.current,name:'Wiz',type:'Caster',style:'Wizard',level:2,
        classCard:'WIZ-CLS-01',equipment:[],abilities:[],
        spells:['WIZ-SPL-02','WIZ-SPL-01','WIZ-SPL-08','WIZ-SPL-14'],
        powerups:[],control:'user'};
      const war={id:'v1165War',v03:{t:1},owner:S.current,name:'War',type:'Fighter',style:'Warrior',level:1,
        classCard:'WAR-CLS-01',equipment:['WAR-EQP-02'],abilities:[],spells:[],
        powerups:[],control:'user'};
      S.characters=S.characters.filter(c=>!String(c.id).startsWith('v1165'));
      S.characters.push(wiz,war); S.seats=[wiz.id,war.id];
      S.dmMode='human'; S.encMode='custom';
      S.custom={items:[{kind:'Goblin',label:''}],area:'east'};
      S.mapId='goblin-lair'; localStorage.setItem('adventuresInc.v1',JSON.stringify(S));
    """)
    page.goto(URL)
    page.wait_for_selector('#joinTable'); page.click('#joinTable')
    page.wait_for_selector('#startBattle')
    page.click('#startBattle')
    page.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle' && !window.__AI.G.busy", timeout=20000)

    J(page, """
      const wiz=G.heroes.find(h=>h.name==='Wiz');
      const war=G.heroes.find(h=>h.name==='War');
      const gob=G.monsters[0];
      wiz.c=8; wiz.r=8; wiz.control='user'; wiz.level=2;
      war.c=3; war.r=3; war.control='user';
      if (gob) { gob.c=9; gob.r=8; gob.life=gob.maxLife=20; }
      G.order=G.order.filter(id=>id===wiz.id||id===war.id);
      if (!G.order.includes(wiz.id)) G.order.unshift(wiz.id);
      if (!G.order.includes(war.id)) G.order.push(war.id);
      G.turn=G.order.indexOf(wiz.id);
      G.round=1; G.over=false; G.busy=false; G.aiTurn=null; G.atk=null;
      wiz.acts=[]; wiz.castThisTurn=false; wiz.dashed=false;
      wiz.attacks=[{uid:'n1',kind:'normal',label:'Normal attack'}];
      T.syncNormals(wiz);
      A.mp.renderTable();
    """)

    # --- Flip 0: Fire Bolt stays up, recast blocked same turn, ok next turn ---
    f0 = J(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      const before=T.canCast(h,'WIZ-SPL-02')||'';
      T.flipDown(h,'WIZ-SPL-02');
      const afterFlip=T.canCast(h,'WIZ-SPL-02')||'';
      const down=h.spellDown.has('WIZ-SPL-02');
      h.acts=['S1']; h.castThisTurn=true; T.syncNormals(h);
      const sameTurnFb=T.canCast(h,'WIZ-SPL-02')||'';
      const sameTurnMm=T.canCast(h,'WIZ-SPL-01')||'';
      A.mp.renderTable();
      return {before, afterFlip, down, sameTurnFb, sameTurnMm,
              flip0:T.spellFlipValue('WIZ-SPL-02'),
              badge:[...document.querySelectorAll('.flip-badge')].map(e=>e.textContent).slice(0,8)};
    """)
    check(f0.get('flip0')==0 and not f0.get('down') and f0.get('afterFlip')=='' and f0.get('before')=='',
          f"Flip 0 Fire Bolt does not flip down and stays castable until the action is spent ({f0})")
    check(bool(f0.get('sameTurnFb')) and bool(f0.get('sameTurnMm')),
          f"one spell per round still enforced after a Flip 0 cast ({f0.get('sameTurnFb')!r}, {f0.get('sameTurnMm')!r})")

    t2 = begin_own_turn(page)
    check((t2.get('why') or {}).get('fb')=='' and (t2.get('why') or {}).get('mm')==''
          and 'WIZ-SPL-02' not in (t2.get('down') or []),
          f"Flip 0 Fire Bolt can be recast at the start of the next turn ({t2})")

    # --- Flip 1: Mend down after cast; still down next own turn; up at the start of the one after ---
    f1 = J(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      const n=G.log.length;
      T.flipDown(h,'WIZ-SPL-08');
      A.mp.renderTable();
      const why=T.canCast(h,'WIZ-SPL-08')||'';
      const logs=G.log.map(l=>l.msg);
      const cd=T.flipCountdown(h,'WIZ-SPL-08');
      const ui=[...document.querySelectorAll('.flip-cd')].map(e=>e.textContent.trim());
      const btn=document.querySelector('.spellbtn.down[data-cast=\"WIZ-SPL-08\"]');
      const wrap=document.querySelector('.spellwrap.down');
      return {why, logs, cd, ui, hasBtn:!!btn, hasWrap:!!wrap,
              flipVal:T.spellFlipOf(h,'WIZ-SPL-08'), n:T.spellFlipValue('WIZ-SPL-08')};
    """)
    check(f1.get('n')==1 and f1.get('cd')==1 and f1.get('flipVal')==1
          and 'Flips up in 1 turn' in (f1.get('why') or '')
          and any('Mend flips face down (Flip 1)' in m for m in (f1.get('logs') or []))
          and 'Flips up in 1 turn' in (f1.get('ui') or [])
          and f1.get('hasWrap'),
          f"Flip 1 Mend flips down with countdown and log ({f1})")

    page.screenshot(path=SHOTS + 'v1165-spell-flip-down.png')
    check(os.path.isfile(SHOTS + 'v1165-spell-flip-down.png') and os.path.getsize(SHOTS + 'v1165-spell-flip-down.png')>1000,
          f"screenshot of a face-down spell with countdown saved ({SHOTS + 'v1165-spell-flip-down.png'})")

    t3 = begin_own_turn(page)
    check('WIZ-SPL-08' in (t3.get('down') or [])
          and (t3.get('cd') or {}).get('mend')==1
          and 'Flips up in 1 turn' in ((t3.get('why') or {}).get('mend') or ''),
          f"Flip 1 still unavailable on the next own turn ({t3})")

    t4 = begin_own_turn(page)
    check('WIZ-SPL-08' not in (t4.get('down') or [])
          and (t4.get('why') or {}).get('mend')==''
          and any("Mend flips face up" in m for m in (t4.get('logs') or [])),
          f"Flip 1 Mend is available again at the start of the turn after that ({t4})")

    # --- Flip 2: Fireball down for two of the caster's turns, up on the third start ---
    f2 = J(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      const n=G.log.length;
      T.flipDown(h,'WIZ-SPL-14');
      A.mp.renderTable();
      return {n:T.spellFlipValue('WIZ-SPL-14'), cd:T.flipCountdown(h,'WIZ-SPL-14'),
              why:T.canCast(h,'WIZ-SPL-14')||'', left:T.spellFlipOf(h,'WIZ-SPL-14'),
              logs:G.log.map(l=>l.msg),
              ui:[...document.querySelectorAll('.flip-cd')].map(e=>e.textContent.trim())};
    """)
    check(f2.get('n')==2 and f2.get('cd')==2 and f2.get('left')==2
          and 'Flips up in 2 turns' in (f2.get('why') or '')
          and any('flips face down (Flip 2)' in m for m in (f2.get('logs') or [])),
          f"Flip 2 Fireball starts with a 2-turn countdown ({f2})")

    a = begin_own_turn(page)
    check('WIZ-SPL-14' in (a.get('down') or []) and (a.get('cd') or {}).get('ball')==1
          and 'Flips up in 1 turn' in ((a.get('why') or {}).get('ball') or ''),
          f"Flip 2 still down after one own-turn start, countdown 1 ({a})")
    b2 = begin_own_turn(page)
    check('WIZ-SPL-14' in (b2.get('down') or []) and (b2.get('cd') or {}).get('ball')==1
          and 'Flips up in 1 turn' in ((b2.get('why') or {}).get('ball') or ''),
          f"Flip 2 still down after the second own-turn start ({b2})")
    c2 = begin_own_turn(page)
    check('WIZ-SPL-14' not in (c2.get('down') or [])
          and (c2.get('why') or {}).get('ball')==''
          and any('flips face up' in m and 'Fireball' in m for m in (c2.get('logs') or [])),
          f"Flip 2 Fireball flips up at the start of the following turn ({c2})")

    # --- Q101 FINAL: leftover face-down / spent state clears at battle start ---
    q = J(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      T.flipDown(h,'WIZ-SPL-14');
      h.spellSpent.add('WIZ-SPL-08');
      const mid={down:h.spellDown.has('WIZ-SPL-14'), spent:h.spellSpent.has('WIZ-SPL-08'), left:T.spellFlipOf(h,'WIZ-SPL-14')};
      const flag=CONFIG.spells.resetFaceUpAtBattleStart;
      CONFIG.spells.resetFaceUpAtBattleStart=false;
      T.resetSpellsForBattle(h);
      const off={down:h.spellDown.has('WIZ-SPL-14'), spent:h.spellSpent.has('WIZ-SPL-08'), left:T.spellFlipOf(h,'WIZ-SPL-14')};
      CONFIG.spells.resetFaceUpAtBattleStart=true;
      T.resetSpellsForBattle(h);
      const on={down:[...h.spellDown], spent:[...h.spellSpent], flip:{...h.spellFlip},
                whyBall:T.canCast(h,'WIZ-SPL-14')||'', whyMend:T.canCast(h,'WIZ-SPL-08')||''};
      A.mp.renderTable();
      return {flag, mid, off, on};
    """)
    on = q.get('on') or {}
    check(q.get('flag') is True
          and (q.get('mid') or {}).get('down') and (q.get('mid') or {}).get('spent')
          and (q.get('off') or {}).get('down') and (q.get('off') or {}).get('spent')
          and not (on.get('down') or []) and not (on.get('spent') or []) and not (on.get('flip') or {})
          and on.get('whyBall')=='' and on.get('whyMend')=='',
          f"Q101 FINAL: default on, resets all spells face up at battle start; the flag is still a no-op when turned off ({q})")

    # --- Magic Missile: auto-hit 1 Damage, no roll, Flip 1 ---
    begin_own_turn(page)
    mmc = JA(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      const gob=G.monsters[0];
      gob.c=9; gob.r=8; gob.life=gob.maxLife=20; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[gob.id]=20;
      h.spells=Array.from(new Set([...(h.spells||[]),'WIZ-SPL-01','DRU-SPL-01','DRU-SPL-02']));
      const why=T.canCast(h,'WIZ-SPL-01')||'';
      const ok=await T.castSpell(h,'WIZ-SPL-01');
      return {
        why, ok, life:gob.life, down:h.spellDown.has('WIZ-SPL-01'),
        flip:T.spellFlipOf(h,'WIZ-SPL-01'), flipN:T.spellFlipValue('WIZ-SPL-01'),
        logs:G.log.map(l=>l.msg),
        attackRoll:G.log.some(l=>/d6/.test(l.msg) && /Magic Missile/.test(l.msg) && /vs Toughness/.test(l.msg))
      };
    """)
    logs = mmc.get('logs') or []
    check(mmc.get('ok') is not False and mmc.get('life')==19 and mmc.get('flipN')==1
          and mmc.get('down') and mmc.get('flip')==1
          and any("automatically: 1 Damage (no roll)" in m and 'Magic Missile' in m for m in logs)
          and any('Magic Missile' in m and ('Damage' in m or '1' in m) for m in logs)
          and not mmc.get('attackRoll'),
          f"Magic Missile auto-hits one enemy in Range 3 for 1 Damage with no attack roll, logs it, and flips down (Flip 1) ({ {k:mmc.get(k) for k in ('why','ok','life','down','flip','flipN','attackRoll')} })")
    tmm1 = begin_own_turn(page)
    check('WIZ-SPL-01' in (tmm1.get('down') or []) and 'Flips up in 1 turn' in ((tmm1.get('why') or {}).get('mm') or ''),
          f"Flip 1 Magic Missile is still down on the next own turn ({tmm1})")
    tmm2 = begin_own_turn(page)
    check('WIZ-SPL-01' not in (tmm2.get('down') or []) and (tmm2.get('why') or {}).get('mm')=='',
          f"Flip 1 Magic Missile is available again the turn after that ({tmm2})")

    # --- Thorn Whip pull: 0-3 toward the caster, never into the caster's hex, stop at occupied ---
    twp = JA(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      const war=G.heroes.find(x=>x.name==='War');
      const gob=G.monsters[0];
      h.c=8; h.r=8;
      let spot=null;
      const info=T.gridInfo?T.gridInfo():{cols:28,rows:17};
      for (let r=0;r<=(info.rows||17);r++) for (let c=0;c<=(info.cols||28);c++) {
        const d=T.hexDist(h,{c,r});
        if (d===4 && (!spot || Math.abs(r-8)+Math.abs(c-8) < Math.abs(spot.r-8)+Math.abs(spot.c-8))) spot={c,r};
      }
      gob.c=spot.c; gob.r=spot.r; gob.life=gob.maxLife=20;
      war.c=3; war.r=3;
      const path=T.pullPathToward(h,gob,3);
      const intoCaster=path.some(p=>p.c===h.c && p.r===h.r);
      const start={c:gob.c,r:gob.r,dist:T.hexDist(h,gob)};
      const r2=await T.pullToward(h,gob,3,{dist:2});
      const after2={c:gob.c,r:gob.r,dist:T.hexDist(h,gob),moved:r2&&r2.moved,max:r2&&r2.max};
      gob.c=start.c; gob.r=start.r;
      const r3=await T.pullToward(h,gob,3,{dist:3});
      const after3={c:gob.c,r:gob.r,dist:T.hexDist(h,gob),moved:r3&&r3.moved,max:r3&&r3.max};
      gob.c=start.c; gob.r=start.r;
      const r0=await T.pullToward(h,gob,3,{dist:0});
      const after0={c:gob.c,r:gob.r,moved:r0&&r0.moved};
      let nb=null;
      for (let r=h.r-2;r<=h.r+2;r++) for (let c=h.c-2;c<=h.c+2;c++) if (T.hexDist(h,{c,r})===1) { nb={c,r}; break; }
      if (nb) { gob.c=nb.c; gob.r=nb.r; }
      const adjStart={c:gob.c,r:gob.r,dist:T.hexDist(h,gob)};
      const radj=await T.pullToward(h,gob,3,{dist:3});
      const adj={start:adjStart,moved:radj&&radj.moved,max:radj&&radj.max,end:{c:gob.c,r:gob.r,dist:T.hexDist(h,gob)},into:gob.c===h.c&&gob.r===h.r};
      gob.c=start.c; gob.r=start.r;
      const p0=(T.pullPathToward(h,gob,3)||[])[0];
      if (p0) { war.c=p0.c; war.r=p0.r; }
      const blocked=T.pullPathToward(h,gob,3)||[];
      const steppedOnWar=blocked.some(p=>p.c===war.c && p.r===war.r);
      const rAuto=await T.pullToward(h,gob,3,{auto:true});
      const autoLogs=G.log.map(l=>l.msg);
      war.c=3; war.r=3;
      A.mp.renderTable();
      return {start,pathLen:path.length,intoCaster,after2,after3,after0,adj,blockedLen:blocked.length,steppedOnWar,rAuto,autoLogs,
              range:(window.CARD_FX['DRU-SPL-01'].spell||{}).range};
    """)
    start = twp.get('start') or {}
    after2 = twp.get('after2') or {}
    after3 = twp.get('after3') or {}
    after0 = twp.get('after0') or {}
    adj = twp.get('adj') or {}
    check((twp.get('pathLen') or 0) >= 2 and not twp.get('intoCaster')
          and after2.get('moved')==2 and after2.get('dist')==start.get('dist')-2
          and after3.get('moved')==min(3, (start.get('dist') or 4)-1)
          and (after3.get('dist') or 0) >= 1
          and after0.get('moved')==0 and after0.get('c')==start.get('c')
          and adj.get('moved')==0 and adj.get('max')==0 and not adj.get('into')
          and not twp.get('steppedOnWar')
          and any('auto: maximum legal distance' in m for m in (twp.get('autoLogs') or []))
          and twp.get('range')==6,
          f"Thorn Whip pulls 0-3 along a path toward the caster, stops at occupied hexes, never enters the caster's hex, and auto-pulls max legal when asked ({twp})")

    # --- Entangle: Range 7 burst 3, saves, Speed 0, start-of-turn recheck, flags ---
    ent = JA(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      const war=G.heroes.find(x=>x.name==='War');
      const gob=G.monsters[0];
      h.c=8; h.r=8; h.control='user'; h.level=2;
      war.c=3; war.r=3;
      gob.c=9; gob.r=8; gob.life=gob.maxLife=20;
      gob.fx=(gob.fx||[]).filter(f=>!f.entangleStuck && !f.speedZero);
      G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false;
      h.acts=[]; h.castThisTurn=false; T.syncNormals(h);
      if (!h.spells.includes('DRU-SPL-02')) h.spells.push('DRU-SPL-02');
      const why=T.canCast(h,'DRU-SPL-02')||'';
      const area=await T.pickEntangle(h,'DRU-SPL-02',{at:{c:8,r:8}});
      await T.resolveEntangle(h,'DRU-SPL-02',area,{d6:1,dc:99});
      const cells=[...G.terrain.entries()].filter(([k,v])=>v.entangle && v.type==='overgrowth');
      const has= (c,r)=>cells.some(([k])=>{const p=k.split(',').map(Number);return p[0]===c&&p[1]===r;});
      const logs=G.log.map(l=>l.msg);
      return {
        why, nCells:area.cells.length, tagged:cells.length,
        inArea:has(gob.c,gob.r), warIn:has(war.c,war.r), midCell:has(10,8),
        stuck:!!(gob.fx||[]).some(f=>f.entangleStuck && f.speedZero),
        spd:T.effSpeed(gob), logs
      };
    """)
    check((ent.get('nCells') or 0)==(ent.get('tagged') or -1) and (ent.get('nCells') or 0)>=19
          and ent.get('inArea') and ent.get('midCell') and not ent.get('warIn')
          and ent.get('stuck') and ent.get('spd')==0
          and any('become Overgrown' in m and 'Entangle' in m for m in (ent.get('logs') or []))
          and any('FAILED' in m and 'Entangle' in m for m in (ent.get('logs') or []))
          and any('is entangled' in m for m in (ent.get('logs') or [])),
          f"Entangle paints a 3-space Overgrown burst (shown on the map) and a failed Resilience check sticks the target at Speed 0 ({ent})")

    rec = J(page, """
      const gob=G.monsters[0];
      const fail=T.entangleRecheck(gob,{d6:1});
      const still=!!(gob.fx||[]).some(f=>f.entangleStuck);
      const logsFail=G.log.map(l=>l.msg);
      const pass=T.entangleRecheck(gob,{d6:6});
      const released=!(gob.fx||[]).some(f=>f.entangleStuck);
      const logsPass=G.log.map(l=>l.msg);
      const spd=T.effSpeed(gob);
      return {failOk:fail&&fail.ok, still, logsFail, passOk:pass&&pass.ok, released, logsPass, spd};
    """)
    check(rec.get('still') and rec.get('failOk') is False
          and any('still entangled' in m for m in (rec.get('logsFail') or []))
          and rec.get('released') and rec.get('passOk')
          and (rec.get('spd') or 0)>0
          and any('can move again' in m for m in (rec.get('logsPass') or [])),
          f"Stuck creatures re-roll Resilience at the start of their turn: fail stays stuck, pass releases and is logged ({rec})")

    flags = J(page, """
      const h=G.heroes.find(x=>x.name==='Wiz');
      const war=G.heroes.find(x=>x.name==='War');
      const gob=G.monsters[0];
      gob.fx=(gob.fx||[]).filter(f=>!f.entangleStuck);
      const n0=G.log.length;
      const from={c:war.c,r:war.r};
      let dest=null;
      for (const [k,v] of G.terrain) if (v.entangle) { const [c,r]=k.split(',').map(Number); dest={c,r}; break; }
      if (dest) { war.c=dest.c; war.r=dest.r; T.maybeEntangleEnter(war, from, {d6:1, dc:99}); }
      const enterLogs=G.log.slice(0, Math.max(0, G.log.length-n0)).map(l=>l.msg);
      const warStuck=!!(war.fx||[]).some(f=>f.entangleStuck);
      gob.c=9; gob.r=8;
      T.entangleStick(h,gob);
      const cfg=CONFIG.entangle;
      cfg.recheckAtTurnStart=false;
      for (const [k,t] of [...G.terrain]) if (t.owner===h.id && t.until==='ownerNextTurn') G.terrain.delete(k);
      const stuck=G.heroes.concat(G.monsters).filter(u=>(u.fx||[]).some(f=>f.entangleStuck && f.owner===h.id));
      stuck.forEach(u=>T.entangleRelease(u, u.name+' is no longer entangled ('+h.name+"'s Overgrowth ended)."));
      cfg.recheckAtTurnStart=true;
      const after=!(gob.fx||[]).some(f=>f.entangleStuck);
      const endLogs=G.log.map(l=>l.msg);
      return {dest, enterLogs, warStuck, after, endLogs, checkOnEnter:cfg.checkOnEnter};
    """)
    check(flags.get('checkOnEnter') is True and flags.get('warStuck')
          and any('FAILED' in m or 'Entangle' in m for m in (flags.get('enterLogs') or []))
          and flags.get('after')
          and any('Overgrowth ended' in m for m in (flags.get('endLogs') or [])),
          f"Entering later checks (checkOnEnter FINAL); when start-of-turn recheck is off, stuck ends with the Overgrowth ({flags})")


    b.close()

print()
n_fail = sum(1 for r in res if r.startswith('FAIL '))
n_pass = sum(1 for r in res if r.startswith('PASS '))
print(f'{n_pass} passed, {n_fail} failed, {len(errors)} page errors')
if errors:
    for e in errors[:8]:
        print('PAGEERROR', e[:400])
sys.exit(1 if n_fail or errors else 0)
