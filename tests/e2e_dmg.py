"""v1.13.6 / v1.16.0: Apply-button Damage matches the Damage actually dealt; +N Damage bonuses stack;
   Game Log damage math; PC Critical +1; Crucial Strike +2 Attack before the roll; Bloodlust without a Rage toggle;
   Prone (half Speed, melee Advantage); Traveler's Boots / Dash / Speed Boost each double Speed (no cap);
   Charge +2 Speed and extra melee +1 after moving 2+ toward an enemy;
   An Opening (reaction melee when an enemy in your melee range misses you or another hero); Power-Ups discarded after one use.
   python tests/e2e_dmg.py http://127.0.0.1:8793/ [shots-dir]
"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8793/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else '/tmp/e2e_dmg') + '/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []

def check(c, m):
    res.append(('PASS ' if c else 'FAIL ') + m)
    print(res[-1][:400], flush=True)

def J(page, js):
    return page.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G;{js}}})()")

def setup(page):
    page.add_init_script("window.__TEST_PACE='test';window.__TEST_VIEW='dm';")
    page.goto(URL)
    page.wait_for_selector('#join, #create, #joinTable')
    if page.query_selector('#newPlayer'):
        page.fill('#newPlayer', 'DmgTest')
        page.click('#join')
        page.wait_for_selector('#create, #joinTable')
    J(page, """
      const S=A.store;
      const w={id:'dmgWar',v03:{t:1},owner:S.current,name:'War',type:'Fighter',style:'Warrior',level:2,
        classCard:'WAR-CLS-01',equipment:['WAR-EQP-02'],abilities:[],spells:[],powerups:['WAR-PWR-01','ASN-PWR-07'],control:'user'};
      const z={id:'dmgWiz',v03:{t:1},owner:S.current,name:'Wiz',type:'Caster',style:'Wizard',level:2,
        classCard:'WIZ-CLS-01',equipment:[],abilities:['WIZ-ABL-02','WIZ-ABL-09'],spells:['WIZ-SPL-02'],
        powerups:['WIZ-PWR-01'],control:'user'};
      const b={id:'dmgBar',v03:{t:1},owner:S.current,name:'Bar',type:'Fighter',style:'Barbarian',level:2,
        classCard:'BAR-CLS-01',equipment:[],abilities:[],spells:[],powerups:['BAR-PWR-04'],control:'user'};
      S.characters=S.characters.filter(c=>!String(c.id).startsWith('dmg'));
      S.characters.push(w,z,b); S.seats=[w.id,z.id,b.id];
      S.dmMode='human'; S.encMode='custom';
      S.custom={items:[{kind:'Goblin',label:''},{kind:'Lich',label:''}],area:'east'};
      S.mapId='goblin-lair'; localStorage.setItem('adventuresInc.v1',JSON.stringify(S));
    """)
    page.goto(URL)
    page.wait_for_selector('#joinTable'); page.click('#joinTable')
    page.wait_for_selector('#startBattle'); page.click('#startBattle')
    page.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle' && !window.__AI.G.busy", timeout=20000)

def force(page, name):
    J(page, f"""
      const h=G.heroes.find(x=>x.name==='{name}');
      G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false; G.aiTurn=null; G.over=null;
      h.control='user'; h.moveLeft=6;
      h.attacks=[{{uid:'t'+Math.random(),kind:'normal',label:'Normal attack'}}];
      h.acts=[]; h.castThisTurn=false; h.dashed=false; h.playsUsed=0; h.attackedThisTurn=false;
      h.usedRound=new Set(); h.usedFight=new Set();
      A.UI.sel={{}}; A.UI.armed={{}}; A.mp.renderTable();
    """)

def strike(page, *, hero, mon, hand, play, weapon='WAR-EQP-02', kind='melee', abil=None, spell=False, shot=None, d6=6, d6b=None, life=None):
    force(page, hero)
    r = page.evaluate("""async (opt) => {
      const A=window.__AI, G=A.G, FX=window.CARD_FX;
      const h=G.heroes.find(x=>x.name===opt.hero);
      const m=G.monsters.find(x=>x.kind===opt.mon || x.name===opt.mon);
      if (!m) return {err:'no mon', names:G.monsters.map(x=>x.kind)};
      m.life=m.maxLife=20; m.ubUsed=0;
      if (opt.abil) m.abil=opt.abil;
      else if (opt.mon==='Goblin') m.abil={};
      G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[m.id]=20;
      h.c=5;h.r=5; m.c=6;m.r=5;
      h.hand=opt.hand.slice(); h.playsUsed=0; h.picks={...h.picks, play:5, slots:5};
      h.usedFight=new Set(); h.usedRound=new Set();
      let tok=h.attacks[0];
      if (opt.spell) {
        const sp=FX['WIZ-SPL-02'].spell;
        tok={uid:'s1',kind:'special',label:'Fire Bolt',mode:{label:'Fire Bolt',card:'WIZ-SPL-02',spell:true,kind:'ranged',range:sp.range,atk:sp.atk,dmg:sp.dmg,dmgBonus:sp.dmgBonus,school:'Fire'}};
        h.attacks=[tok]; h.cards.abilities=['WIZ-ABL-02','WIZ-ABL-09'];
      }
      if (opt.life != null) { const h2=G.heroes.find(x=>x.name===opt.hero); const lv = opt.life === 'hurt' ? Math.max(1, h2.maxLife - 1) : opt.life; h2.life=lv; G.lifeSeen[h2.id]=lv; }
      G.atk={tok, weapon:opt.spell?'':opt.weapon, target:m.id, mods:{}, extraDmg:[], adjust:0, critical:false, played:[], onHitOps:[], locked:false, kind:opt.kind};
      Object.defineProperty(G.atk, 'spell', { get: () => !!(G.atk.tok && G.atk.tok.mode && G.atk.tok.mode.spell), enumerable: false });
      A.mp.renderTable();
      for (const id of opt.play) if (FX[id]?.when === 'beforeRoll') await A.mp.MP_ACTIONS.playFromHand(h, id);
      A.t.rollAttackDice(G.atk, m, {d6:opt.d6, d6b:opt.d6b});
      A.t.evalAttack();
      A.mp.renderTable();
      for (const id of opt.play) if (FX[id]?.when !== 'beforeRoll') await A.mp.MP_ACTIONS.playFromHand(h, id);
      A.t.evalAttack(); A.mp.renderTable();
      const preview=G.atk.dmg, dealtPreview=G.atk.dmgDealt, parts=G.atk.dmgParts, mit=G.atk.mitigations, btn=document.querySelector('#applyDmg') && document.querySelector('#applyDmg').textContent, life0=m.life;
      const atkNote=A.t.formatAtkMathNote(G.atk), atkTotal=G.atk.atkTotal, atkParts=G.atk.parts, crit=!!G.atk.crit, face=G.atk.face, atkLine=A.t.formatAttackRoll(G.atk), advantage=G.atk.advantage||null, d6s=G.atk.d6s||null;
      const b=document.querySelector('#applyDmg'); if (!b) return {err:'no button', preview, parts, atkTotal, atkParts, crit, face, atkNote, atkLine};
      b.click();
      await new Promise(r=>setTimeout(r, 400));
      const logs=(G.log||[]).filter(x=>x.msg && /Damage:|Unbreakable|Hardened|plays|Evocation|Spell Blaster|Overchannel|Spell|Critical|Bloodlust|Raging|Increased|Crucial|Prone|Advantage/.test(x.msg)).slice(0,12).map(x=>x.msg);
      const hero=G.heroes.find(x=>x.name===opt.hero);
      return {preview, dealtPreview, parts, mit, btn, life0, life1:m.life, dealt:life0-m.life, logs, ubUsed:m.ubUsed, raging:!!(hero&&(hero.raging||(hero.fx||[]).some(f=>f.raging))), heroLife:hero&&hero.life, heroMax:hero&&hero.maxLife, math:(G.log||[]).map(x=>x.msg).filter(m=>m && /^Damage:/.test(m))[0]||'', atkTotal, atkParts, crit, face, atkNote, atkLine, advantage, d6s};
    }""", {'hero':hero,'mon':mon,'hand':hand,'play':play,'weapon':weapon,'kind':kind,'abil':abil,'spell':spell,'d6':d6,'d6b':d6b,'life':life})
    if shot:
        page.screenshot(path=SHOTS + shot)
    if r and not r.get('math'):
        logs = r.get('logs') or []
        r['math'] = next((x for x in logs if str(x).startswith('Damage:')), '')
    return r

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width':1400,'height':900})
    page.on('pageerror', lambda e: errors.append(str(e)))
    setup(page)

    a = strike(page, hero='War', mon='Goblin', hand=['WAR-PWR-01','ASN-PWR-07'], play=['WAR-PWR-01','ASN-PWR-07'], shot='dmg-goblin-stack.png')
    check(a.get('preview') == 7 and a.get('dealt') == 7 and a.get('dealtPreview') == 7 and 'Apply 7 Damage' in (a.get('btn') or ''),
          f"bonuses stack and the Apply button matches the Damage dealt on a Goblin (Hit 1 + Crit 1 + Axe 1 + two +2 = 7) ({a})")

    b2 = strike(page, hero='War', mon='Goblin', hand=['WAR-PWR-01'], play=['WAR-PWR-01'], abil={'Unbreakable': {'unbreakable': 3, 'badge': 'Unbreakable 3'}}, shot='dmg-lich-unbreakable.png')
    mit_names = [p[0] if isinstance(p, list) else p for p in (b2.get('mit') or [])]
    check(b2.get('preview') == 5 and b2.get('dealtPreview') == 1 and b2.get('dealt') == 1 and 'Apply 1 Damage' in (b2.get('btn') or '') and any('Unbreakable' in str(x) for x in mit_names),
          f"Unbreakable: the button shows 1 (not the pre-reduction 5) and the monster takes 1 ({b2})")

    hard = {'Hardened': {'hardened': True, 'badge': 'Hardened'}}
    c = strike(page, hero='War', mon='Goblin', hand=['WAR-PWR-01'], play=['WAR-PWR-01'], abil=hard)
    check(c.get('preview') == 5 and c.get('dealtPreview') == 4 and c.get('dealt') == 4 and 'Apply 4 Damage' in (c.get('btn') or ''),
          f"Hardened: a 5-Damage hit is previewed and applied as 4 ({c})")

    both = {'Hardened': {'hardened': True, 'badge': 'Hardened'}, 'Unbreakable': {'unbreakable': 2, 'badge': 'Unbreakable 2'}}
    d = strike(page, hero='War', mon='Goblin', hand=['WAR-PWR-01'], play=['WAR-PWR-01'], abil=both)
    check(d.get('preview') == 5 and d.get('dealtPreview') == 1 and d.get('dealt') == 1 and 'Apply 1 Damage' in (d.get('btn') or ''),
          f"Hardened then Unbreakable: 5 becomes 4, then Unbreakable reduces it to 1, and the button says 1 ({d})")

    e = strike(page, hero='Wiz', mon='Goblin', hand=['WIZ-PWR-01'], play=['WIZ-PWR-01'], kind='ranged', spell=True, shot='dmg-wizard-spell.png')
    names = [p[0] for p in (e.get('parts') or [])]
    check(e.get('preview') == e.get('dealt') == e.get('dealtPreview') and e.get('dealt') == 8
          and 'Spell Blaster' in names and 'Overchannel' in names and 'Spell Power' in names
          and f"Apply {e.get('dealt')} Damage" in (e.get('btn') or ''),
          f"spell path: Fire Bolt 1 + Fire Bolt +1 + Crit 1 + Spell Blaster +1 + Overchannel +2 + Spell Power +2 = 8, button matches ({e})")

    # --- already-3 + Increased Damage = 5; Unbreakable then 5 -> 1; math in the Game Log ---
    t3 = strike(page, hero='War', mon='Goblin', hand=[], play=[], shot='dmg-crit-plus1.png')
    math3 = t3.get('math') or ''
    check(t3.get('preview') == 3 and t3.get('dealt') == 3 and 'Critical +1' in math3 and '= 3' in math3,
          f"PC Critical +1 is applied: Hit 1 + Critical +1 + Battle Axe 1 = 3, and the Game Log shows Critical +1 ({t3})")

    t5 = strike(page, hero='War', mon='Goblin', hand=['WAR-PWR-01'], play=['WAR-PWR-01'], shot='dmg-increased-on-3.png')
    math5 = t5.get('math') or ''
    check(t5.get('preview') == 5 and t5.get('dealt') == 5 and t5.get('dealtPreview') == 5
          and 'Increased Damage' in math5 and '= 5' in math5 and 'Critical +1' in math5,
          f"a 3-Damage hit + Increased Damage 2 = 5 on a monster with no mitigation; Game Log shows the math ({t5})")

    t1 = strike(page, hero='War', mon='Goblin', hand=['WAR-PWR-01'], play=['WAR-PWR-01'],
                abil={'Unbreakable': {'unbreakable': 3, 'badge': 'Unbreakable 3'}}, shot='dmg-unbreakable-math.png')
    math1 = t1.get('math') or ''
    check(t1.get('preview') == 5 and t1.get('dealtPreview') == 1 and t1.get('dealt') == 1
          and 'Unbreakable' in math1 and '1 dealt' in math1 and 'Critical +1' in math1,
          f"same 5-Damage hit vs Unbreakable is reduced to 1, and the Game Log shows Unbreakable -> 1 dealt ({t1})")

    # Crucial Strike: play before the roll for +2 Attack; does not force a Critical
    cs = strike(page, hero='War', mon='Goblin', hand=['WAR-PWR-04'], play=['WAR-PWR-04'], d6=4, shot='dmg-crucial-strike.png')
    atk_names = [p[0] for p in (cs.get('atkParts') or [])]
    dmg_names = [p[0] for p in (cs.get('parts') or [])]
    check(cs.get('face') == 4 and not cs.get('crit') and 'Crucial Strike' in atk_names
          and cs.get('atkTotal') is not None and cs.get('atkNote') and '+2 Crucial Strike' in (cs.get('atkNote') or '') + (cs.get('atkLine') or '')
          and cs.get('preview') == 2 and cs.get('dealt') == 2 and 'Critical' not in dmg_names,
          f"Crucial Strike is +2 Attack before the roll, not an auto-crit: d6 4 is not a Critical, damage is Hit 1 + Axe 1 = 2, attack math shows +2 Crucial Strike ({cs})")

    cs6 = strike(page, hero='War', mon='Goblin', hand=['WAR-PWR-04'], play=['WAR-PWR-04'], d6=6, shot='dmg-crucial-nat6.png')
    check(cs6.get('crit') and cs6.get('preview') == 3 and cs6.get('dealt') == 3
          and 'Critical +1' in (cs6.get('math') or '') and '+2 Crucial Strike' in (cs6.get('atkNote') or '') + (cs6.get('atkLine') or ''),
          f"a natural 6 still gets Critical +1 Damage when Crucial Strike was also played ({cs6})")

    # Bloodlust / always-on Rage
    rage = J(page, "const h=G.heroes.find(x=>x.name==='Bar'); return {raging:A.t.isRaging(h), style:h.style, life:h.life, max:h.maxLife, toggle:!!document.querySelector('[data-rage], #rageToggle, button.rage')};")
    check((not rage.get('raging')) and not rage.get('toggle'),
          f"v1.18 (user 12/6, Rage line removed from the Barbarian class card 'for now'): Barbarian is NOT Raging at battle start, no Rage toggle ({rage})")

    br = strike(page, hero='Bar', mon='Goblin', hand=[], play=[], weapon='', shot='dmg-barb-rage.png')
    bnames = [p[0] for p in (br.get('parts') or [])]
    check(br.get('preview') == 2 and br.get('dealt') == 2 and 'Raging' not in bnames and 'Critical' in bnames,
          f"v1.18 Barbarian melee hit, no Rage: Hit 1 + Critical +1 = 2 ({br})")

    bl = strike(page, hero='Bar', mon='Goblin', hand=['BAR-PWR-04'], play=['BAR-PWR-04'], weapon='', life='hurt', shot='dmg-bloodlust.png')
    lnames = [p[0] for p in (bl.get('parts') or [])]
    lmath = bl.get('math') or ''
    healed = bl.get('heroLife') == bl.get('heroMax') or (bl.get('heroLife') is not None and bl.get('heroLife') >= 6)
    check(bl.get('preview') == 3 and bl.get('dealt') == 3 and 'Bloodlust' in lnames and 'Raging' not in lnames
          and healed and 'Bloodlust' in (lmath or ''.join(bl.get('logs') or [])),
          f"Bloodlust works on a hit with no Rage toggle: +1 Damage and heal 1, total 3 (no Rage in v1.18) ({bl})")

    # Prone: half Speed (round down), melee attacks have Advantage until end of the target's next turn
    pr = J(page, """
      const m=G.monsters.find(x=>x.kind==='Goblin')||G.monsters[0];
      m.fx=(m.fx||[]).filter(f=>!f.prone);
      const flat=A.t.flatSpeed(m);
      A.t.applyProne(m);
      const logs=(G.log||[]).map(x=>x.msg).filter(Boolean);
      return {flat, half:A.t.effSpeed(m), prone:A.t.isProne(m), zero:m.fx.some(f=>f.speedZero), want:Math.floor(flat/2),
        line:logs.find(x=>/is Prone:/.test(x))||''};
    """)
    check(pr.get('prone') and not pr.get('zero') and pr.get('half') == pr.get('want')
          and 'Advantage' in (pr.get('line') or '') and '+1 Attack' not in (pr.get('line') or ''),
          f"Prone halves Speed (round down) and is not Speed 0 ({pr})")

    prm = strike(page, hero='War', mon='Goblin', hand=[], play=[], d6=4, d6b=2, shot='dmg-prone-melee.png')
    line=(prm.get('atkLine') or '') + ' ' + (prm.get('atkNote') or '')
    check(not prm.get('crit') and prm.get('advantage')=='Prone' and prm.get('d6s')==[4,2] and prm.get('face')==4
          and 'Advantage (Prone)' in line and 'd6 4, 2' in line and 'keep 4' in line
          and '+1 Prone' not in line and not any(p[0]=='Prone' for p in (prm.get('atkParts') or [])),
          f"melee vs Prone has Advantage (both dice in the log, no +1 Prone) ({prm})")

    prc = strike(page, hero='War', mon='Goblin', hand=[], play=[], d6=3, d6b=6, shot='dmg-prone-adv-crit.png')
    cline=prc.get('atkLine') or ''
    check(prc.get('crit') and prc.get('advantage')=='Prone' and prc.get('d6s')==[3,6] and prc.get('face')==6
          and 'Advantage (Prone)' in cline and 'keep 6' in cline,
          f"a natural 6 on the kept Advantage die is a crit ({prc})")

    prr = strike(page, hero='War', mon='Goblin', hand=[], play=[], d6=4, kind='ranged', weapon='', shot='dmg-prone-ranged.png')
    rline=prr.get('atkLine') or ''
    check(not prr.get('advantage') and not any(p[0]=='Prone' for p in (prr.get('atkParts') or []))
          and 'Advantage' not in rline and '+1 Prone' not in rline,
          f"ranged attacks do not get Advantage vs Prone ({prr})")

    # leave the goblin standing, not Prone, for later tests
    J(page, "const m=G.monsters.find(x=>x.kind==='Goblin')||G.monsters[0]; m.fx=(m.fx||[]).filter(f=>!f.prone);")

    # Traveler's Boots / Dash / Speed Boost: flat bonuses first, then every doubling, no cap
    # Exact numbers: base 3, Boots 6, Dash 12, Speed Boost 24; and 3+2=5 then Boots 10
    sp = page.evaluate("""async () => {
      const A=window.__AI, G=A.G, FX=window.CARD_FX||{}, CARD=window.CARD||A.mp.CARD||{};
      const h=G.heroes.find(x=>x.name==='War');
      const m=G.monsters.find(x=>x.kind==='Goblin')||G.monsters[0];
      const axe=(h.cards.equipment||[]).filter(id=>id!=='WAR-EQP-08');
      h.cards.equipment=[...axe,'WAR-EQP-08'];
      h.fx=(h.fx||[]).filter(f=>!f.speedBoost && !f.charge && !f.charge114 && !(typeof f.speed==='number' && f.speed));
      h.dashed=false; h.stats.speed=3;
      G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false;
      h.control='user'; h.attackedThisTurn=false; h.castThisTurn=false;
      h.attacks=[{uid:'t',kind:'normal',label:'Normal attack'}];
      h.moveLeft=A.t.effSpeed(h);
      const boots=A.t.flatSpeed(h), withBoots=A.t.effSpeed(h);
      const why=A.t.dashBlock(h);
      A.t.doDash(h);
      const withDash=A.t.effSpeed(h);
      h.hand=['ARC-PWR-06']; h.playsUsed=0; h.picks={...h.picks, play:5};
      const opt=A.t.playOptions(h,'ARC-PWR-06');
      const disabled=opt && opt[0] && opt[0].disabled;
      if (!disabled) await A.mp.MP_ACTIONS.playFromHand(h,'ARC-PWR-06');
      const withBoost=A.t.effSpeed(h);
      // 3+2 flat, boots only (clear dash + boost)
      h.dashed=false; h.fx=h.fx.filter(f=>!f.speedBoost);
      h.stats.speed=5;
      const plus2={flat:A.t.flatSpeed(h), eff:A.t.effSpeed(h)};
      h.stats.speed=3;
      const bootsCard=CARD['WAR-EQP-08']||{};
      const bootsFx=FX['WAR-EQP-08']||{};
      return {boots, withBoots, why, withDash, disabled, withBoost, plus2,
        gear:A.t.hasDoubleSpeedGear(h), doubles:A.t.speedDoubleCount(h),
        text:bootsCard.text, stats:bootsCard.stats, fxStats:bootsFx.stats||null,
        fxSpeed:bootsFx.stats && bootsFx.stats.speed};
    }""")
    check(sp.get('gear') and sp.get('boots') == 3 and sp.get('withBoots') == 6
          and not sp.get('why') and sp.get('withDash') == 12 and not sp.get('disabled') and sp.get('withBoost') == 24
          and sp.get('plus2',{}).get('flat') == 5 and sp.get('plus2',{}).get('eff') == 10
          and 'Double' in (sp.get('text') or '')
          and not sp.get('fxSpeed'),
          f"flat first, then each doubling: 3, Boots 6, Dash 12, Speed Boost 24; 3+2=5 then Boots 10 ({sp})")

    # Charge: +2 Speed; extra melee +1 only after moving 2+ spaces toward that enemy; log shows +1
    ch = page.evaluate("""async () => {
      const A=window.__AI, G=A.G, FX=window.CARD_FX||{}, CARD=window.CARD||A.mp.CARD||{};
      const h=G.heroes.find(x=>x.name==='War');
      const m=G.monsters.find(x=>x.kind==='Goblin')||G.monsters[0];
      h.cards.equipment=['WAR-EQP-02'];
      h.fx=(h.fx||[]).filter(f=>!f.speedBoost && !f.charge && !f.charge114 && !(typeof f.speed==='number' && f.speed));
      m.fx=(m.fx||[]).filter(f=>!f.prone);
      h.dashed=false; h.stats.speed=3;
      G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false;
      h.control='user'; h.attackedThisTurn=false; h.castThisTurn=false;
      h.attacks=[{uid:'n',kind:'normal',label:'Normal attack'}];
      h.c=2; h.r=5; m.c=6; m.r=5; m.life=m.maxLife=20;
      const spd0=A.t.effSpeed(h);
      h.hand=['WAR-PWR-16']; h.playsUsed=0; h.picks={...h.picks, play:5};
      const opt=A.t.playOptions(h,'WAR-PWR-16');
      const playDisabled=opt && opt[0] && opt[0].disabled;
      if (!playDisabled) await A.mp.MP_ACTIONS.playFromHand(h,'WAR-PWR-16');
      const spd1=A.t.effSpeed(h);
      const kinds0=h.attacks.map(a=>a.kind);
      const text=(CARD['WAR-PWR-16']||{}).text;
      h.c=3; h.r=5; A.t.afterMove(h);
      const after1=h.attacks.map(a=>a.kind);
      h.c=5; h.r=5; A.t.afterMove(h);
      const kinds=h.attacks.map(a=>a.kind);
      const extra=h.attacks.find(a=>a.kind==='extra' || (a.mode && a.mode.label==='Charge'));
      const normals=h.attacks.filter(a=>a.kind==='normal');
      let atkNote='', atkParts=[], atkLine='', atkTotal=null;
      if (extra) {
        G.atk={tok:extra, weapon:'WAR-EQP-02', target:m.id, d6:4, mods:{}, extraDmg:[], adjust:0, critical:false, played:[], onHitOps:[], locked:false, kind:'melee'};
        A.t.evalAttack();
        atkNote=A.t.formatAtkMathNote(G.atk);
        atkParts=G.atk.parts;
        atkTotal=G.atk.atkTotal;
        atkLine=`d6 ${G.atk.d6} + ${G.atk.atkTotal} = ${G.atk.d6 + G.atk.atkTotal}${atkNote}`;
      }
      return {spd0, spd1, playDisabled, kinds0, after1, kinds, hasExtra:!!extra, extraAtk:extra && extra.mode && extra.mode.atk,
        normalKept:normals.length>=1, atkNote, atkParts, atkLine, atkTotal, text,
        chargeFx:!!(h.fx||[]).some(f=>f.charge||f.charge114)};
    }""")
    check(ch.get('spd1') == (ch.get('spd0') or 0) + 2 and ch.get('chargeFx') and 'extra' not in (ch.get('kinds0') or [])
          and 'extra' not in (ch.get('after1') or [])
          and ch.get('hasExtra') and ch.get('extraAtk') == 1 and ch.get('normalKept')
          and '+1 Charge' in (ch.get('atkNote') or '') + (ch.get('atkLine') or '')
          and '+2 Speed' in (ch.get('text') or ''),
          f"Charge: +2 Speed, extra melee +1 only after moving 2+ toward the enemy, on top of the normal attack, log shows +1 Charge ({ch})")

    # An Opening (ASN-PWR-04): melee miss against you or another hero; holder must be in melee range (weapon reach or adjacent); discarded; Game Log says An Opening
    op = page.evaluate("""async () => {
      const A=window.__AI, G=A.G, FX=window.CARD_FX||{}, CARD=window.CARD||A.mp.CARD||{}, C=window.CONFIG||{};
      const war=G.heroes.find(x=>x.name==='War');
      const bar=G.heroes.find(x=>x.name==='Bar');
      const wiz=G.heroes.find(x=>x.name==='Wiz');
      const m=G.monsters.find(x=>x.kind==='Goblin')||G.monsters[0];
      const seat=[...G.heroes].filter(x=>!x.comp).map(x=>x.name);
      const TEXT='When an enemy within your melee range misses a melee attack against you or another hero, make a melee attack against that enemy.';
      function resetHolders() {
        for (const h of [war,bar,wiz]) {
          h.fx=(h.fx||[]).filter(f=>!f.charge && !f.charge114 && !f.speedBoost);
          h.dashed=false; h.control='user';
          h.discard=(h.discard||[]).filter(id=>id!=='ASN-PWR-04');
          h.hand=(h.hand||[]).filter(id=>id!=='ASN-PWR-04');
          h.playsUsed=0; h.picks={...h.picks, play:5};
          h.life=Math.max(h.life||1, 8);
          h.reactionUsed=null; h.glaiveUsed=false; h.riposteUsed=0;
        }
        G.turn=G.order.indexOf(war.id); G.atk=null; G.busy=false;
        m.life=m.maxLife=20; G.lifeSeen=G.lifeSeen||{}; G.lifeSeen[m.id]=20;
        m.c=6; m.r=5;
        war.cards.equipment=['WAR-EQP-02'];
        war.attacks=[{uid:'n',kind:'normal',label:'Normal attack'}];
      }
      function give(h){ h.hand=['ASN-PWR-04']; h.discard=(h.discard||[]).filter(id=>id!=='ASN-PWR-04'); h.playsUsed=0; h.control='npc'; }

      resetHolders();
      war.c=5; war.r=5; bar.c=7; bar.r=5; wiz.c=8; wiz.r=8;
      const card={name:(CARD['ASN-PWR-04']||{}).name, text:(CARD['ASN-PWR-04']||{}).text, when:(FX['ASN-PWR-04']||{}).when, anyHeroMissed:!!(FX['ASN-PWR-04']||{}).anyHeroMissed, adjacentOnly:!!(FX['ASN-PWR-04']||{}).adjacentOnly};
      const range=A.t.heroMeleeRange(war);
      const inRange=A.t.anOpeningInRange(war,m);
      const selfYes=A.t.reactionApplies(war,'ASN-PWR-04',{melee:true, attacker:m, target:war});
      const allyYes=A.t.reactionApplies(war,'ASN-PWR-04',{melee:true, attacker:m, target:bar});
      const rangedNo=A.t.reactionApplies(war,'ASN-PWR-04',{melee:false, attacker:m, target:bar});
      const far={c:war.c+3,r:war.r};
      const farNo=A.t.reactionApplies(war,'ASN-PWR-04',{melee:true, attacker:far});
      war.cards.equipment=['WAR-EQP-03'];
      const spearRange=A.t.heroMeleeRange(war);
      const spearAt2=A.t.anOpeningInRange(war,{c:war.c+2,r:war.r});
      war.cards.equipment=['WAR-EQP-02'];
      const axeAt2=A.t.anOpeningInRange(war,{c:war.c+2,r:war.r});

      const life0=m.life, normals0=war.attacks.filter(a=>a.kind==='normal').length;
      war.hand=['ASN-PWR-04'];
      const atk=await A.t.resolveAnOpening(war,m,{d6:4});
      const logs=(G.log||[]).map(x=>x.msg).filter(Boolean);
      const line=logs.find(x=>/An Opening/.test(x))||'';
      const normals1=war.attacks.filter(a=>a.kind==='normal').length;

      // 1. ally is missed and the holder is in range
      resetHolders(); war.c=5; war.r=5; bar.c=7; bar.r=5;
      give(war);
      const allyIn=await A.t.offerAnOpeningReactions(m, bar, true);
      const allyInAfter={played:allyIn, hand:war.hand.slice(), discard:war.discard.slice()};

      // 2. ally is missed and the holder is out of range
      resetHolders(); war.c=2; war.r=5; bar.c=7; bar.r=5;
      give(war);
      const allyOutInRange=A.t.anOpeningInRange(war,m);
      const allyOut=await A.t.offerAnOpeningReactions(m, bar, true);
      const allyOutAfter={played:allyOut, hand:war.hand.slice(), inRange:allyOutInRange};

      // 3. the holder is the one missed
      resetHolders(); war.c=5; war.r=5;
      give(war);
      const selfMiss=await A.t.offerAnOpeningReactions(m, war, true);
      const selfAfter={played:selfMiss, hand:war.hand.slice(), discard:war.discard.slice()};

      // generic reactMissed offer (Exploit Opening path) must not play An Opening
      resetHolders(); war.c=5; war.r=5;
      give(war);
      const generic=await A.t.offerReaction(war,'reactMissed','missed','',{melee:true, attacker:m});
      const genericStill=war.hand.slice();

      // 4. a ranged miss does not trigger it
      resetHolders(); war.c=5; war.r=5; bar.c=7; bar.r=5;
      give(war);
      const rangedPlay=await A.t.offerAnOpeningReactions(m, bar, false);
      const rangedAfter={played:rangedPlay, hand:war.hand.slice()};

      // several holders: offer in seat order; more than one may react
      resetHolders(); war.c=5; war.r=5; bar.c=7; bar.r=5;
      give(war); give(bar);
      const both=await A.t.offerAnOpeningReactions(m, wiz, true);
      const bothAfter={played:both, warHand:war.hand.slice(), barHand:bar.hand.slice(), warDisc:war.discard.slice(), barDisc:bar.discard.slice()};

      return {
        card, range, inRange, selfYes, allyYes, rangedNo, farNo, spearRange, spearAt2, axeAt2,
        atk, line, life0, life1:m.life, normals0, normals1,
        allyInAfter, allyOutAfter, selfAfter, generic, genericStill, rangedAfter, bothAfter, seat, TEXT,
        cfg: C.anOpening || null, requiresAdjacent: !!(C.anOpening && C.anOpening.requiresAdjacent)
      };
    }""")
    card=op.get('card') or {}
    both=op.get('bothAfter') or {}
    played=both.get('played') or []
    seat=op.get('seat') or []
    expected=[n for n in seat if n in ('War','Bar')]
    check(card.get('name')=='An Opening' and card.get('when')=='reactMissed' and card.get('anyHeroMissed') and not card.get('adjacentOnly')
          and card.get('text')==op.get('TEXT')
          and not op.get('requiresAdjacent') and (op.get('cfg') or {}).get('range')=='melee'
          and op.get('range')==1 and op.get('inRange') and op.get('selfYes') and op.get('allyYes')
          and not op.get('rangedNo') and not op.get('farNo')
          and op.get('spearRange')==2 and op.get('spearAt2') and not op.get('axeAt2')
          and op.get('atk') and 'An Opening' in (op.get('line') or '')
          and op.get('atk',{}).get('d6')==4 and not op.get('atk',{}).get('crit')
          and op.get('normals1')==op.get('normals0')
          and (op.get('allyInAfter') or {}).get('played')==['War']
          and 'ASN-PWR-04' not in ((op.get('allyInAfter') or {}).get('hand') or [])
          and 'ASN-PWR-04' in ((op.get('allyInAfter') or {}).get('discard') or [])
          and not (op.get('allyOutAfter') or {}).get('played')
          and 'ASN-PWR-04' in ((op.get('allyOutAfter') or {}).get('hand') or [])
          and (op.get('allyOutAfter') or {}).get('inRange') is False
          and (op.get('selfAfter') or {}).get('played')==['War']
          and 'ASN-PWR-04' not in ((op.get('selfAfter') or {}).get('hand') or [])
          and 'ASN-PWR-04' in ((op.get('selfAfter') or {}).get('discard') or [])
          and not op.get('generic') and 'ASN-PWR-04' in (op.get('genericStill') or [])
          and not (op.get('rangedAfter') or {}).get('played')
          and 'ASN-PWR-04' in ((op.get('rangedAfter') or {}).get('hand') or [])
          and played==expected and 'ASN-PWR-04' not in (both.get('warHand') or []) and 'ASN-PWR-04' not in (both.get('barHand') or [])
          and 'ASN-PWR-04' in (both.get('warDisc') or []) and 'ASN-PWR-04' in (both.get('barDisc') or []),
          f"An Opening triggers on a melee miss against you or another hero when the holder is in melee range, is discarded after play, Game Log says An Opening, normal attack kept ({op})")


    # Power-Up single-use audit: every PU is discarded on play (turn / manual / reaction); none has a reusable activate
    au = page.evaluate("""async () => {
      const A=window.__AI, G=A.G, FX=window.CARD_FX||{}, CARD=window.CARD||A.mp.CARD||{};
      const h=G.heroes.find(x=>x.name==='War');
      G.turn=G.order.indexOf(h.id); G.atk=null; G.busy=false;
      h.control='user'; h.dashed=false; h.attackedThisTurn=false; h.playsUsed=0; h.picks={...h.picks, play:8};
      const reusable=[], noWhen=[];
      for (const [id,fx] of Object.entries(FX)) {
        const c=CARD[id]; if (!c || c.type!=='Power-up') continue;
        if (fx && fx.activate) reusable.push(id);
        if (fx && !fx.when) noWhen.push(id);
      }
      const results={};
      async function playOne(id) {
        h.hand=[id]; h.discard=(h.discard||[]).filter(x=>x!==id); const used0=h.playsUsed;
        await A.mp.MP_ACTIONS.playFromHand(h,id);
        results[id]={inHand:h.hand.includes(id), inDiscard:h.discard.includes(id), plays:h.playsUsed-used0};
      }
      await playOne('WAR-PWR-11'); // heal, when:turn
      await playOne('WAR-PWR-10'); // manual, no do
      return {reusable, noWhen, results, openingWhen:(FX['ASN-PWR-04']||{}).when};
    }""")
    r11=au.get('results',{}).get('WAR-PWR-11') or {}
    r10=au.get('results',{}).get('WAR-PWR-10') or {}
    check(not au.get('reusable') and r11.get('inDiscard') and not r11.get('inHand') and r11.get('plays')==1
          and r10.get('inDiscard') and not r10.get('inHand') and r10.get('plays')==1
          and au.get('openingWhen')=='reactMissed',
          f"Power-Ups are discarded after one use (turn and manual included); none are reusable activates ({au})")

    b.close()

print('ERRORS:', errors[:6] or 'none')
print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
sys.exit(1 if any(r.startswith('FAIL') for r in res) or errors else 0)
