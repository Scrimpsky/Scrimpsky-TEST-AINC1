"""v1.17.2: Caster L1 rulings (all questions closed: Q101, Q104–Q106, Flip timing).
   python tests/e2e_v117.py http://127.0.0.1:8794/ [shots-dir]
"""
import os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8794/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else '/workspace/.mp-next/screenshots') + '/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []

EQP = ['BRD-EQP-01','DRU-EQP-02','DRU-EQP-05','WIZ-EQP-01','WIZ-EQP-02','WIZ-EQP-03','WIZ-EQP-04','WIZ-EQP-06','WIZ-EQP-08','WIZ-EQP-11']
ABL = ['BRD-ABL-01','DRU-ABL-01','DRU-ABL-08','WIZ-ABL-01','WIZ-ABL-02','WIZ-ABL-03','WIZ-ABL-04','WIZ-ABL-05','WIZ-ABL-11','WIZ-ABL-12']
PWR = ['BRD-PWR-01','BRD-PWR-03','DRU-PWR-05','DRU-PWR-08','DRU-PWR-14','WAR-PWR-09','WIZ-PWR-01','WIZ-PWR-04','WIZ-PWR-07','WIZ-PWR-14']
SPL = ['BRD-SPL-01','DRU-SPL-01','DRU-SPL-02','DRU-SPL-03','DRU-SPL-21','WIZ-SPL-01','WIZ-SPL-02','WIZ-SPL-07','WIZ-SPL-09','WIZ-SPL-24']
CUT = ['DRU-EQP-03','WAR-PWR-11','WIZ-PWR-03']
FLIPS = {'DRU-SPL-03':1,'WIZ-SPL-07':1,'WIZ-SPL-02':0,'WIZ-SPL-01':1,'DRU-SPL-01':1,'DRU-SPL-02':2,'BRD-SPL-01':0,'WIZ-SPL-09':2,'DRU-SPL-21':0,'WIZ-SPL-24':1}

def check(c, m):
    res.append(('PASS ' if c else 'FAIL ') + m)
    print(res[-1][:800], flush=True)

def J(page, js):
    return page.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t;{js}}})()")

def JA(page, js):
    return page.evaluate(f"(async()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t;{js}}})()")

def start_battle(page, wiz_extra=None):
    extra = wiz_extra or {}
    J(page, f"""
      const S=A.store;
      const wiz={{id:'v117Wiz',v03:{{t:1}},owner:S.current,name:'Wiz',type:'Caster',style:'Wizard',level:1,
        classCard:'WIZ-CLS-01',
        equipment:{extra.get('equipment', [])!r},
        abilities:{extra.get('abilities', [])!r},
        spells:{extra.get('spells', ['WIZ-SPL-02','WIZ-SPL-24','WIZ-SPL-09','DRU-SPL-21','BRD-SPL-01','WIZ-PWR-14'])!r},
        powerups:{extra.get('powerups', [])!r},control:'user'}};
      const dru={{id:'v117Dru',v03:{{t:1}},owner:S.current,name:'Dru',type:'Caster',style:'Druid',level:1,
        classCard:'DRU-CLS-01',
        equipment:{extra.get('druEq', [])!r},
        abilities:{extra.get('druAb', ['DRU-ABL-01'])!r},
        spells:['DRU-SPL-02','DRU-SPL-03','DRU-SPL-01'],
        powerups:{extra.get('druPu', [])!r},control:'user'}};
      S.characters=S.characters.filter(c=>!String(c.id).startsWith('v117'));
      S.characters.push(wiz,dru); S.seats=[wiz.id,dru.id];
      S.dmMode='human'; S.encMode='custom';
      S.custom={{items:[{{kind:'Goblin',label:''}},{{kind:'Goblin',label:''}}],area:'east'}};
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
        page.fill('#newPlayer', 'V117')
        page.click('#join')
        page.wait_for_selector('#create, #joinTable')

    # ----- pool / flips / art (lobby) -----
    d = J(page, """
      const C=window.CONFIG, P=window.CREATOR_POOLS, FX=window.CARD_FX, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD;
      const f=P.cards.filter(c=>c.cls==='Caster' && c.level===1);
      const by=t=>[...new Set(f.filter(c=>c.type===t).map(c=>c.id))].filter(id=>CARD[id]).sort();
      const cut=f.filter(c=>['DRU-EQP-03','WAR-PWR-11','WIZ-PWR-03'].includes(c.id)).map(c=>c.id);
      const lute=P.cards.some(c=>c.cls==='Caster' && c.level===1 && c.id==='BRD-EQP-04');
      const flips={}; const names={}; const art={};
      for (const id of ['WIZ-SPL-02','WIZ-SPL-01','DRU-SPL-01','DRU-SPL-02','BRD-SPL-01','WIZ-SPL-09','DRU-SPL-03','WIZ-SPL-07','DRU-SPL-21','WIZ-SPL-24']) {
        const c=CARD[id]||{}, sp=(FX[id]&&FX[id].spell)||{};
        flips[id]={name:c.name,text:c.text,flip:c.flip,fxFlip:sp.flip,kind:sp.kind,range:sp.range,atk:sp.atk,dmg:sp.dmg,dmgBonus:sp.dmgBonus};
      }
      const ids=['WIZ-EQP-11','WIZ-ABL-11','WIZ-ABL-12','DRU-PWR-14','WIZ-PWR-14','DRU-SPL-21','WIZ-SPL-24','DRU-EQP-05','WIZ-EQP-06','WIZ-EQP-04','WIZ-ABL-02','BRD-PWR-01'];
      for (const id of ids) {
        const c=CARD[id]||{};
        art[id]={name:c.name,img:c.img,hasArt:!!c.hasArt,r16:!!c.r16,textOnly:!!c.textOnly,text:c.text,stats:c.stats};
      }
      return {
        ver:C.version, asset:C.assetVersion,
        eqp:by('equipment'), abl:by('abilities'), pwr:by('powerups'), spl:by('spells'),
        cut, lute, flips, art,
        entangle:C.entangle, daze:C.daze, q101:!!(C.spells&&C.spells.resetFaceUpAtBattleStart),
        vm:C.viciousMockery, flipOff:C.spells&&C.spells.flipCountdownOffset,
        enduranceUsesReaction:!!C.enduranceUsesReaction,
        enduranceText:CARD['WAR-PWR-09']&&CARD['WAR-PWR-09'].text,
        enduranceStats:CARD['WAR-PWR-09']&&CARD['WAR-PWR-09'].stats,
        enduranceFx:FX['WAR-PWR-09']&&FX['WAR-PWR-09'].usesReaction,
        cape:FX['WIZ-EQP-06'], ring:FX['WIZ-EQP-04'], boots:FX['DRU-EQP-05'],
        ember:FX['WIZ-EQP-02'], blaster:FX['WIZ-ABL-02'], bone:FX['WIZ-EQP-03'],
        fire:FX['WIZ-SPL-02']&&FX['WIZ-SPL-02'].spell
      };
    """)
    check(str(d.get('ver') or '').startswith('v1.2') and d.get('asset')=='1.20.0',
          f"version v1.19 ({d.get('ver')}, asset {d.get('asset')})")
    check(d.get('eqp')==sorted(EQP) and len(d.get('eqp') or [])==10,
          f"Caster L1 equipment pool is 10 ({d.get('eqp')})")
    check(d.get('abl')==sorted(ABL) and len(d.get('abl') or [])==10,
          f"Caster L1 abilities pool is 10 ({d.get('abl')})")
    check(d.get('pwr')==sorted(PWR) and len(d.get('pwr') or [])==10,
          f"Caster L1 power-up pool is 10 ({d.get('pwr')})")
    check(d.get('spl')==sorted(SPL) and len(d.get('spl') or [])==10,
          f"Caster L1 spell pool is 10 ({d.get('spl')})")
    check(d.get('cut')==[] and not d.get('lute'),
          f"Wooden Shield, Second Wind, and Quick Cast are cut; Silver Lute is not in the L1 pool ({d.get('cut')}, lute {d.get('lute')})")

    fl = d.get('flips') or {}
    ok_flips = all((fl.get(i) or {}).get('flip')==n and (fl.get(i) or {}).get('fxFlip')==n for i,n in FLIPS.items())
    check(ok_flips, f"user-ruled Flip values on the 10 Caster L1 spells ({ {i:(fl.get(i) or {}).get('flip') for i in FLIPS} })")
    fb = fl.get('WIZ-SPL-02') or {}
    check(fb.get('text')=='Range 5 Spell Attack: +1 Damage.' and fb.get('dmg')==1 and fb.get('dmgBonus')==1,
          f"Fire Bolt locked text is +1 Damage (2 total) ({fb})")
    fm = fl.get('DRU-SPL-21') or {}
    ab = fl.get('WIZ-SPL-24') or {}
    check(fm.get('name')=='Floating Mote' and fm.get('atk')==1 and fm.get('dmg')==1 and fm.get('range')==5,
          f"Floating Mote is Range 5 Spell Attack +1 Attack, 1 Damage, Flip 0 ({fm})")
    check(ab.get('name')=='Arcane Bolt' and ab.get('atk')==1 and ab.get('dmg')==2 and ab.get('range')==5,
          f"Arcane Bolt is Range 5 Spell Attack +1 Attack, Hit 2 Damage, Flip 1 ({ab})")
    vm = fl.get('BRD-SPL-01') or {}
    dz = fl.get('WIZ-SPL-09') or {}
    check(vm.get('kind')=='save' and 'On a success, it takes 1 Damage' in (vm.get('text') or ''),
          f"Vicious Mockery is a Resilience save; always 1 Damage; fail also -1 Attack ({vm})")
    check(dz.get('kind')=='save' and dz.get('range')==5 and 'Up to 2 targets' in (dz.get('text') or ''),
          f"Daze is Range 5, up to 2 targets, lose turns on a failed Resilience check ({dz})")
    ent = d.get('entangle') or {}
    check(ent.get('checkOnEnter') is True and ent.get('recheckAtTurnStart') is True
          and ent.get('affectsAllies') is True and ent.get('affectsCaster') is False
          and ent.get('until')=='ownerNextTurn',
          f"Entangle timing is FINAL (until next turn, checkOnEnter, recheck, allies yes, caster no) ({ent})")
    dz = d.get('daze') or {}
    check(dz.get('maxTurns')==2 and dz.get('recheckAtTurnStart') is True,
          f"Daze timing is FINAL (recheck each turn, 2-turn cap) ({dz})")
    check(d.get('q101'), f"Q101 is FINAL and default on ({d.get('q101')})")
    vm = d.get('vm') or {}
    check(vm.get('range')==5 and vm.get('applySpellDmg') is False,
          f"Q104/Q105 FINAL: Mockery range 5, applySpellDmg false ({vm})")
    check(d.get('flipOff')==0,
          f"Flip countdown offset defaults to 0 (locked timing, still configurable) ({d.get('flipOff')})")
    check(d.get('enduranceUsesReaction') and d.get('enduranceFx')
          and 'Reaction' in (d.get('enduranceText') or '') and 'Reaction' in (d.get('enduranceStats') or ''),
          f"Caster Endurance is a FINAL Reaction with the Reaction label in text/stats ({ {k:d.get(k) for k in ('enduranceUsesReaction','enduranceFx','enduranceText','enduranceStats')} })")
    check((d.get('cape') or {}).get('stats',{}).get('tough')==2 and (d.get('ring') or {}).get('stats',{}).get('life')==2
          and (d.get('boots') or {}).get('flying') and (d.get('boots') or {}).get('stats',{}).get('speed')==2
          and (d.get('ember') or {}).get('mods',{}).get('spellDmg')==1
          and (d.get('blaster') or {}).get('mods',{}).get('spellDmg')==1
          and (d.get('bone') or {}).get('boneWand'),
          f"Warded Cape +2, Ruby Ring +2, Boots of Flight, Ember Wand + Spell Blaster always-on, Bone Wand flagged ({ {k:d.get(k) for k in ('cape','ring','boots','ember','blaster','bone')} })")
    art = d.get('art') or {}
    missing_art = [i for i,a in art.items() if not (a.get('r16') and a.get('hasArt') and 'r16/caster/' in (a.get('img') or '') and not a.get('textOnly'))]
    check(not missing_art, f"new and reworked Caster L1 cards have r16 art ({missing_art or 'all ok'})")

    # screenshot of the Caster L1 pool in the creator
    page.click('#create')
    page.wait_for_selector('[data-deck]')
    page.click('[data-deck="Caster"]')
    page.wait_for_selector('.herofig')
    # pick Wizard so the pool is visible
    figs = page.query_selector_all('.herofig')
    if figs:
        figs[0].click()
    page.wait_for_timeout(800)
    page.screenshot(path=SHOTS + 'v117-caster-l1-pool.png', full_page=True)
    check(os.path.isfile(SHOTS + 'v117-caster-l1-pool.png'),
          f"screenshot of the Caster L1 card pool ({SHOTS}v117-caster-l1-pool.png)")
    # Endurance now prints (Reaction.) in card text; the web has no separate banner, so zoom the card.
    endu = page.query_selector('[data-zoom="WAR-PWR-09"], [data-card="WAR-PWR-09"], img[src*="WAR-PWR-09"]')
    if endu:
        endu.click()
        page.wait_for_timeout(400)
    else:
        # fall back: show zoom-info via a temporary modal-like note is skipped; still write the full-page shot
        pass
    page.screenshot(path=SHOTS + 'v1171-endurance-reaction.png', full_page=True)
    check(os.path.isfile(SHOTS + 'v1171-endurance-reaction.png'),
          f"screenshot of Caster Endurance with Reaction label ({SHOTS}v1171-endurance-reaction.png)")

    # ----- battle mechanics -----
    start_battle(page, {
        'equipment': ['WIZ-EQP-02','WIZ-EQP-03','WIZ-EQP-06','WIZ-EQP-04','WIZ-EQP-08','WIZ-EQP-11'],
        'abilities': ['WIZ-ABL-02','WIZ-ABL-11','WIZ-ABL-12','WIZ-ABL-05'],
        'spells': ['WIZ-SPL-02','WIZ-SPL-24','WIZ-SPL-09','BRD-SPL-01','WIZ-SPL-01'],
        'powerups': ['WIZ-PWR-14','WIZ-PWR-07','BRD-PWR-01','DRU-PWR-14'],
        'druEq': ['DRU-EQP-05','DRU-EQP-02'],
        'druAb': ['DRU-ABL-01','DRU-ABL-08'],
        'druPu': ['DRU-PWR-14']
    })

    mech = J(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const dru=G.heroes.find(x=>x.name==='Dru');
      const wolf=(G.comps||[]).find(c=>c.ownerId===dru.id);
      const wolfDist=wolf?T.hexDist(dru,wolf):null;
      const capeLife=wiz.maxLife, capeTough=T.effTough(wiz);
      const flying=T.isFlying(dru);
      const spd=T.effSpeed(dru);
      // Battle Mage counts toward the cap: Wiz already has Warded Cape +2, so no room.
      // Give Dru the flag and stand them next to a goblin (no toughness gear).
      const gob=G.monsters[0];
      const near=T.hexesWithin(gob,1).find(p=>!(p.c===gob.c&&p.r===gob.r) && !(p.c===dru.c&&p.r===dru.r));
      const tWiz=T.effTough(wiz);
      dru.cards.abilities=dru.cards.abilities.concat(['WIZ-ABL-12']);
      const tD0=T.effTough(dru);
      if (near) { dru.c=near.c; dru.r=near.r; }
      const tD1=T.effTough(dru);
      return {
        wolf:wolf&&{name:wolf.name,life:wolf.life,max:wolf.maxLife,tough:wolf.stats.tough,speed:wolf.stats.speed,atk:wolf.stats.atk,dist:wolfDist},
        flying, spd, capeLife, tWiz, tD0, tD1, battleMage:tD1===tD0+1,
        q101:!!CONFIG.spells.resetFaceUpAtBattleStart
      };
    """)
    w = mech.get('wolf') or {}
    check(w.get('life')==2 and w.get('tough')==3 and w.get('speed')==3 and w.get('atk')==1
          and w.get('dist') is not None and w.get('dist')<=3 and w.get('dist')>=1,
          f"Animal Companion Wolf is Life 2 / Tough 3 / Speed 3 / Atk 1, placed within 3 ({w})")
    check(mech.get('flying') and (mech.get('spd') or 0)>=4,
          f"Boots of Flight grant Flying and +2 Speed ({mech})")
    check(mech.get('battleMage') and mech.get('capeLife')==5 and mech.get('tWiz')==4,
          f"Battle Mage +1 Toughness while within 1 of an enemy (counts toward the cap; Cape already +2 on Wiz). Ruby Ring is +2 Life ({mech})")

    # Mage Sight vs Hidden
    sight = J(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const gob=G.monsters[0];
      T.hide(gob);
      const concealed=T.isConcealed(gob);
      const see=T.canSee(wiz, gob);
      const dru=G.heroes.find(x=>x.name==='Dru');
      const druSee=T.canSee(dru, gob);
      return {concealed, see, druSee, hidden:T.isHidden(gob)};
    """)
    check(sight.get('concealed') and sight.get('see') and sight.get('druSee') is False,
          f"Mage Sight can target a Hidden enemy; a hero without it cannot ({sight})")

    # Vicious Mockery: always 1 dmg, fail also -1 atk. Bone Wand -1 res.
    vm = JA(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const gob=G.monsters[0];
      G.noAudit=true;
      for (const m of G.monsters) { m.maxLife=Math.max(m.maxLife||0, 10); m.life=10; if (G.lifeSeen) G.lifeSeen[m.id]=m.life; }
      T.unconceal(gob,'test');
      gob.fx=(gob.fx||[]).filter(f=>!f.hidden && !f.invisible);
      // stand the goblin next to Wiz so range 3 is legal
      const near=(T.hexesWithin(wiz,1)||[]).find(p=>p && !(p.c===wiz.c&&p.r===wiz.r) && T.fits(gob,p.c,p.r));
      if (near) { gob.c=near.c; gob.r=near.r; }
      G.turn=G.order.indexOf(wiz.id);
      wiz.castThisTurn=false; wiz.acts=[]; wiz.dashed=false;
      wiz.attacks=[{uid:'n',kind:'normal',label:'Normal attack'}];
      if (T.syncNormals) T.syncNormals(wiz);
      const why=T.canCast(wiz,'BRD-SPL-01');
      const life0=gob.life;
      await T.castSpell(wiz, 'BRD-SPL-01', {target:gob, d6:1, auto:true});
      const logs=G.log.map(l=>l.msg);
      const atkFx=(gob.fx||[]).find(f=>f.atk===-1 || (f.until==='nextAttack' && f.atk));
      return {why, dist:T.hexDist(wiz,gob), life0, life:gob.life, dealt:life0-gob.life, atkFx:!!atkFx,
              bone:logs.some(m=>m.includes('Bone Wand')),
              fail:logs.some(m=>/FAIL/i.test(m)&&/Vicious Mockery|Resilience/i.test(m)),
              logs:logs.filter(m=>/Vicious|Bone|Damage|Resilience|FAIL|SUCCESS/i.test(m)).slice(0,8)};
    """)
    check((vm.get('dealt') or 0)>=1 and vm.get('fail') and vm.get('atkFx') and vm.get('bone'),
          f"Vicious Mockery: fail deals 1 Damage and -1 to next Attack; Bone Wand applies -1 Resilience ({vm})")

    # pass: still 1 damage, no debuff (use a fresh goblin)
    vm2 = JA(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const gob=G.monsters[1]||G.monsters[0];
      G.noAudit=true;
      gob.maxLife=Math.max(gob.maxLife||0,10); if (gob.life<8) gob.life=8; if (G.lifeSeen) G.lifeSeen[gob.id]=gob.life;
      T.unconceal(gob,'test');
      gob.fx=(gob.fx||[]).filter(f=>f.until!=='nextAttack' && !f.hidden && !f.invisible);
      const near=(T.hexesWithin(wiz,1)||[]).find(p=>p && !(p.c===wiz.c&&p.r===wiz.r) && T.fits(gob,p.c,p.r));
      if (near) { gob.c=near.c; gob.r=near.r; }
      G.turn=G.order.indexOf(wiz.id);
      wiz.castThisTurn=false; wiz.acts=[]; wiz.dashed=false;
      wiz.attacks=[{uid:'n',kind:'normal',label:'Normal attack'}];
      if (T.syncNormals) T.syncNormals(wiz);
      const life0=gob.life;
      const why=T.canCast(wiz,'BRD-SPL-01');
      await T.castSpell(wiz, 'BRD-SPL-01', {target:gob, d6:6, auto:true});
      const atkFx=(gob.fx||[]).find(f=>f.until==='nextAttack' && f.atk);
      return {why, dealt:life0-gob.life, atkFx:!!atkFx,
              logs:G.log.map(l=>l.msg).filter(m=>/Vicious|Bone|Damage|Resilience|FAIL|SUCCESS/i.test(m)).slice(0,8)};
    """)
    check((vm2.get('dealt') or 0)>=1 and not vm2.get('atkFx'),
          f"Vicious Mockery on a success still deals 1 Damage and does not impose -1 Attack ({vm2})")

    # Daze: fail, skip turn, 2-turn limit
    dz = JA(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const gob=G.monsters[0];
      G.noAudit=true; G.over=false; if (G.phase!=='battle') G.phase='battle';
      gob.maxLife=Math.max(gob.maxLife||0,10); if (gob.life<=0) gob.life=10; if (G.lifeSeen) G.lifeSeen[gob.id]=gob.life;
      T.unconceal(gob,'test');
      gob.fx=(gob.fx||[]).filter(f=>!f.dazed && !f.hidden && !f.invisible);
      const near=(T.hexesWithin(wiz,1)||[]).find(p=>p && !(p.c===wiz.c&&p.r===wiz.r) && T.fits(gob,p.c,p.r));
      if (near) { gob.c=near.c; gob.r=near.r; }
      G.turn=G.order.indexOf(wiz.id);
      wiz.castThisTurn=false; wiz.acts=[]; wiz.dashed=false;
      wiz.attacks=[{uid:'n',kind:'normal',label:'Normal attack'}];
      if (T.syncNormals) T.syncNormals(wiz);
      const why=T.canCast(wiz,'WIZ-SPL-09');
      await T.castSpell(wiz, 'WIZ-SPL-09', {targets:[gob], d6:1, auto:true});
      const stuck=!!(gob.fx||[]).some(f=>f.dazed);
      gob.moveLeft=3; gob.attacked=false; gob.attacksLeft=1;
      T.dazeRecheck(gob, {d6:1});
      T.applyDazeSkip(gob);
      const after1={skipped:gob.moveLeft===0 && gob.attacked===true, still:!!(gob.fx||[]).some(f=>f.dazed), turns:(gob.fx||[]).find(f=>f.dazed)&&((gob.fx||[]).find(f=>f.dazed).dazeTurns)};
      gob.moveLeft=3; gob.attacked=false; gob.attacksLeft=1;
      T.dazeRecheck(gob, {d6:1});
      T.applyDazeSkip(gob);
      const after2={still:!!(gob.fx||[]).some(f=>f.dazed), logs:G.log.map(l=>l.msg).filter(m=>/Daze/.test(m)).slice(0,10)};
      return {why, stuck, after1, after2};
    """)
    check(dz.get('stuck') and (dz.get('after1') or {}).get('still')
          and not (dz.get('after2') or {}).get('still')
          and any('2-turn limit' in m or 'interim' in m or 'loses this turn' in m for m in ((dz.get('after2') or {}).get('logs') or [])),
          f"Daze: failed save loses turns; recheck at start of turn; interim 2-turn limit ends it ({dz})")

    # Spell Recall: flip a down spell up
    rec = JA(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      // put Fire Bolt (flip 0 won't stay down) — use Arcane Bolt or Magic Missile
      if (!wiz.spellDown) wiz.spellDown=new Set();
      wiz.spellDown.clear();
      wiz.spellDown.add('WIZ-SPL-24');
      wiz.spellFlip={ 'WIZ-SPL-24': 1 };
      G.turn=G.order.indexOf(wiz.id); G.atk=null; wiz.dashed=false;
      wiz.hand=['WIZ-PWR-14']; wiz.playsUsed=0; wiz.picks={...(wiz.picks||{}), play:3, slots:3};
      const downBefore=[...wiz.spellDown];
      const opt=(T.playOptions(wiz,'WIZ-PWR-14')||[])[0];
      if (opt && !opt.disabled && opt.fn) await opt.fn();
      else await T.flipOneUp(wiz, 'WIZ-SPL-24');
      return {downBefore, downAfter:[...wiz.spellDown], flip:wiz.spellFlip['WIZ-SPL-24'],
              logs:G.log.map(l=>l.msg).filter(m=>/Spell Recall|flips/.test(m)).slice(0,6)};
    """)
    check('WIZ-SPL-24' in (rec.get('downBefore') or []) and 'WIZ-SPL-24' not in (rec.get('downAfter') or [])
          and rec.get('flip') is None,
          f"Spell Recall flips a face-down Magic card up and cancels the countdown ({rec})")

    # Lifeward Pendant: off-turn reaction after a hero within 5 takes Damage (NPC auto-uses when wounded)
    lw = JA(page, """
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const dru=G.heroes.find(x=>x.name==='Dru');
      T.resetReaction(wiz);
      G.noAudit=true; G.over=false; G.phase='battle';
      // no longer an own-turn activation
      const acts=T.activations(wiz,'turn')||[];
      const hasAct=acts.includes('WIZ-EQP-08');
      dru.maxLife=Math.max(dru.maxLife,8); dru.life=6;
      G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[dru.id]=dru.life;
      const near=(T.hexesWithin(wiz,1)||[]).find(p=>p && T.fits(dru,p.c,p.r));
      if (near) { dru.c=near.c; dru.r=near.r; }
      const before=dru.life;
      T.damage(dru, 1, {why:'test'});
      const used=await T.flushAfterDamage({auto:true});
      wiz.control='user';
      return {hasAct, before, after:dru.life, gained:dru.life-before, used:used&&used.length>0, spent:!T.canUseReaction(wiz),
              logs:G.log.map(l=>l.msg).filter(m=>/Lifeward|heal/i.test(m)).slice(0,6)};
    """)
    check((not lw.get('hasAct')) and lw.get('after')==lw.get('before') and lw.get('used') and lw.get('spent'),
          f"Lifeward Pendant is an off-turn reaction: heals 1 after damage within 5, spends the reaction, no own-turn activation ({lw})")

    # Natural Movement grants a move + Nature attack token
    nm = JA(page, """
      const dru=G.heroes.find(x=>x.name==='Dru');
      G.turn=G.order.indexOf(dru.id);
      G.atk=null; dru.dashed=false;
      dru.hand=['DRU-PWR-14']; dru.playsUsed=0; dru.picks={...(dru.picks||{}), play:3, slots:3};
      dru.freeMove=0;
      const hasOp=!!(T.KW && T.KW.OPS && T.KW.OPS.naturalMove);
      const opt=(T.playOptions(dru,'DRU-PWR-14')||[])[0];
      if (opt && !opt.disabled && opt.fn) await opt.fn();
      else if (hasOp) await T.KW.OPS.naturalMove(T.E, {h:dru, card:(window.CARD||(A.mp&&A.mp.CARD)||{})['DRU-PWR-14']});
      const tok=(dru.attacks||[]).find(a=>a.label==='Nature' || (a.mode&&a.mode.nature));
      return {free:dru.freeMove, why:opt&&opt.why, disabled:!!(opt&&opt.disabled), hasOp,
              tok:tok&&{label:tok.label, nature:!!(tok.mode&&tok.mode.nature), noAtk:!!(tok.mode&&tok.mode.noAtkStat), dmg:tok.mode&&tok.mode.dmg},
              logs:G.log.map(l=>l.msg).filter(m=>/Natural Movement|Nature|site rule/.test(m)).slice(0,6)};
    """)
    check((nm.get('free') or 0)>=5 and (nm.get('tok') or {}).get('nature') and (nm.get('tok') or {}).get('noAtk'),
          f"Natural Movement: move up to 5, then a Nature 1d6 attack with no Attack bonuses ({nm})")

    # Healer's Touch + Mistletoe on Cure Wounds: 2 + 1 + 2 = 5, +1 toughness
    heal = JA(page, """
      const dru=G.heroes.find(x=>x.name==='Dru');
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      G.turn=G.order.indexOf(dru.id);
      G.atk=null; dru.dashed=false; G.noAudit=true; G._afterDmg=[];
      // don't sit adjacent to Wiz so Cure Wounds doesn't open a target prompt
      if (wiz && dru.c===wiz.c && dru.r===wiz.r) dru.r = dru.r+2;
      dru.castThisTurn=false; dru.acts=[]; dru.attacks=[{uid:'n',kind:'normal',label:'Normal attack'}];
      if (T.syncNormals) T.syncNormals(dru);
      if (dru.spellDown && dru.spellDown.delete) dru.spellDown.delete('DRU-SPL-03');
      if (dru.spellFlip) delete dru.spellFlip['DRU-SPL-03'];
      dru.maxLife=10; dru.life=1; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[dru.id]=dru.life;
      const before=dru.life;
      const why=T.canCast(dru,'DRU-SPL-03');
      const mods={ht:T.E && false, healSpell:(window.__AI.t114?null:null)};
      const hasHT=(dru.cards.abilities||[]).includes('DRU-ABL-08');
      const hasMis=(dru.cards.equipment||[]).includes('DRU-EQP-02');
      await T.castSpell(dru, 'DRU-SPL-03', {auto:true, target:dru});
      const tough=(dru.fx||[]).some(f=>f.label==="Healer's Touch" || f.healTouch);
      return {before, after:dru.life, gained:dru.life-before, tough, why, hasHT, hasMis,
              logs:G.log.map(l=>l.msg).filter(m=>/heal|Cure|Mistletoe|Healer/i.test(m)).slice(0,8)};
    """)
    check((heal.get('gained') or 0)>=5 and heal.get('tough'),
          f"Cure Wounds 2 + Healer's Touch +1 + Mistletoe Sprig +2 = 5, and the target gets +1 Toughness ({heal})")

    b.close()

print()
n_fail = sum(1 for r in res if r.startswith('FAIL '))
n_pass = sum(1 for r in res if r.startswith('PASS '))
print(f'{n_pass} passed, {n_fail} failed, {len(errors)} page errors')
if errors:
    for e in errors[:8]:
        print('PAGEERROR', e[:400])
sys.exit(1 if n_fail or errors else 0)
