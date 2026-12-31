"""Pass a local game URL as the argument (e.g. http://127.0.0.1:8133)."""
import os, sys
from playwright.sync_api import sync_playwright
URL=sys.argv[1]
def setup_party(p, chars, mons, dm_mode='human', map_id=None):
    p.goto(URL, wait_until='domcontentloaded')
    p.wait_for_selector('#joinTable, #newPlayer', timeout=20000)
    if p.query_selector('#newPlayer'):
        p.fill('#newPlayer', 'John')
        p.click('#join')
    p.wait_for_selector('#create', timeout=15000)
    p.evaluate("""([chars, mons, dmMode, mapId]) => {
      const st = JSON.parse(localStorage.getItem('adventuresInc.v1') || '{}');
      chars.forEach(c => { c.owner = st.current || 'John'; c.v03 = { t: 1 }; c.control = 'user'; });
      st.characters = chars;
      st.seats = chars.map(c => c.id);
      st.dmMode = dmMode;
      st.encMode = 'custom';
      st.custom = { items: mons, area: 'east' };
      if (mapId) st.map = mapId;
      localStorage.setItem('adventuresInc.v1', JSON.stringify(st));
    }""", [chars, mons, dm_mode, map_id])
    p.goto(URL, wait_until='domcontentloaded')
    p.wait_for_selector('#joinTable', timeout=15000)
    p.click('#joinTable')
    p.wait_for_selector('#startBattle', timeout=15000)

def start_battle(p):
    p.click('#startBattle')
    p.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase === 'battle'", timeout=25000)
    p.wait_for_timeout(500)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--no-sandbox','--disable-gpu'])
    p=b.new_page(viewport={'width':1400,'height':900})
    p.set_default_timeout(5000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.add_init_script('window.__TEST_PACE="test"')
    party = [
        {'id': 'h1', 'name': 'Warrick', 'type': 'Fighter', 'style': 'Warrior', 'level': 1, 'classCard': 'WAR-CLS-01',
         'equipment': ['WAR-EQP-01'], 'abilities': ['WAR-ABL-01'], 'spells': [], 'powerups': ['FTR-PWR-02', 'WAR-PWR-15']},
        {'id': 'h2', 'name': 'Sylva', 'type': 'Caster', 'style': 'Druid', 'level': 1, 'classCard': 'DRU-CLS-01',
         'equipment': ['DRU-EQP-01'], 'abilities': ['DRU-ABL-01'], 'spells': ['WIZ-SPL-07', 'DRU-SPL-01'], 'powerups': ['BRD-PWR-01']},
        {'id': 'h3', 'name': 'Strider', 'type': 'Hybrid', 'style': 'Ranger', 'level': 1, 'classCard': 'RNG-CLS-01',
         'equipment': ['WAR-EQP-08', 'ARC-EQP-01'], 'abilities': ['ARC-ABL-07'], 'spells': ['RNG-SPL-11'], 'powerups': ['ARC-PWR-01']},
    ]
    setup_party(p,party,[{'kind':'Young Dragon','label':''}])
    start_battle(p)
    p.evaluate("""() => {
      const A=__AI, G=A.G, [w,c,r]=G.heroes, m=G.monsters[0], [claw,fire]=m.atks;
      const pos=(u,x,y)=>Object.assign(u,{c:x,r:y});
      const turn=u=>{G.turn=G.order.indexOf(u.id);G.atk=null;G.busy=false;u.acts=[];u.playsUsed=0;u.attacks=[{kind:'normal',uid:'initial'}];A.renderTable()};
      Object.assign(window,{A,G,w,c,r,m,claw,fire,pos,turn,T:A.t});
      pos(m,10,10);pos(w,12,10);pos(c,13,11);pos(r,8,10);turn(m);
      T.npcTurnStart(m);T.resetReaction(c);c.hand=['BRD-PWR-01'];
      window.events=[];
      new MutationObserver(ms=>ms.forEach(mu=>mu.addedNodes.forEach(n=>{
        if(n.classList?.contains('fx-breath')) events.push('cone');
        if(n.classList?.contains('fx-proj')) events.push('projectile');
      }))).observe(document.body,{subtree:true,childList:true});
      A.mp.DICE.fn=()=>{events.push('dice');return 0};
    }""")
    assert p.evaluate("claw.name==='Claw' && fire.range===3 && m.size==='Giant'")
    assert p.evaluate("T.areaTargets(m,fire,w).map(x=>x.name)")==['Warrick','Sylva']
    assert p.evaluate("A.npcModeFor(m,w)===fire")
    p.evaluate("window.attack=A.monsterAttack(m,w);void 0")
    p.get_by_text('Play Cutting Words',exact=True).wait_for()
    assert p.evaluate("events")==['cone'],p.evaluate("events")
    p.get_by_text('Play Cutting Words',exact=True).click()
    p.evaluate("attack")
    assert p.evaluate("events")==['cone','dice','dice'],p.evaluate("events")
    assert p.evaluate("!c.hand.length&&!T.canUseReaction(c)&&G.log.some(x=>x.msg.includes('Cutting Words') && x.msg.includes('2'))"),p.evaluate('G.log.slice(0,6)')
    assert p.evaluate("A.npcModeFor(m,w)===claw&&!T.modeReady(m,fire)")
    assert p.evaluate("Array.from({length:5},()=>{T.npcTurnStart(m);return T.modeReady(m,fire)})")==[False]*4+[True]
    print('PASS Dragon cone, single visual, pre-roll Cutting Words, Flip 4 and Claw')
    p.evaluate("""() => {
      turn(c);c.spells=['WIZ-SPL-07'];c.spellDown.clear();c.castThisTurn=false;T.resetReaction(c);
      A.renderTable();window.cast=T.castSpell(c,'WIZ-SPL-07');
    }""")
    p.wait_for_function("!!T.PICK.react")
    assert p.evaluate("T.PICK.react.n===4")
    p.evaluate("window.dest=T.PICK.react.cells.find(x=>A.hexDist(x,c)===4);T.endPick('react',dest)")
    p.evaluate("cast")
    assert p.evaluate("c.c===dest.c&&c.r===dest.r&&c.spellDown.has('WIZ-SPL-07')&&T.canUseReaction(c)")
    p.evaluate('''() => {
      T.tickSpellFlips(c);T.tickSpellFlips(c);turn(m);
      pos(c,12,10);pos(w,15,10);pos(r,5,10);
      window.react=T.monsterMoved(m,{c:7,r:10});
    }''')
    p.get_by_text('Cast Misty Step',exact=True).click()
    p.wait_for_function("!!T.PICK.react")
    assert p.evaluate("T.PICK.react.n===4")
    p.evaluate("window.dest=T.PICK.react.cells.find(x=>A.hexDist(x,c)===4);T.endPick('react',dest)")
    p.evaluate("react")
    assert p.evaluate("c.c===dest.c&&c.r===dest.r&&c.spellDown.has('WIZ-SPL-07')&&!T.canUseReaction(c)")
    print('PASS Misty Step 4-hex action and reaction, Flip 1')
    p.evaluate("""() => {
      pos(w,10,10);pos(m,15,10);
      [[9,10],[11,10],[10,9],[10,11]].forEach(([x,y],i)=>G.monsters.push(pos({...m,id:'dummy'+i,size:'Medium'},x,y)));
      turn(w);w.hand=['WAR-PWR-15'];
    }""")
    assert not p.evaluate("T.playOptions(w,'WAR-PWR-15')[0].why")
    p.evaluate("T.playOptions(w,'WAR-PWR-15')[0].fn()")
    assert p.evaluate("w.attacks.length===3 && w.attacks.every(x=>x.mode?.distinct&&x.mode?.kind==='melee')")
    assert p.evaluate("(()=>{const a=T.newAttack(w);G.groups[a.tok.group].push('dummy0');return !!T.targetCheck(w,a,G.monsters[1])&&!T.targetCheck(w,a,G.monsters[2])&&!!T.targetCheck(w,a,m)})()")
    print('PASS Sweeping Strike: normal action replaced, capped at three, distinct adjacent enemies')
    p.evaluate("""async () => {
      const ok=(v,k)=>{if(!v)throw new Error(k)};
      const mk=(equipment,abilities=[])=>A.t114.makeHero({id:'tmp',name:'test',type:'Fighter',style:'Warrior',level:1,equipment,abilities,powerups:[]},9);
      const base=mk([]), mail=mk(['WAR-EQP-04']), kite=mk(['WAR-EQP-05']), focus=mk([],['WIZ-ABL-01']);
      ok(mail.stats.tough===base.stats.tough+1&&mail.stats.speed===base.stats.speed-1,'Chainmail');
      ok(focus.stats.skill===base.stats.skill+1,'Arcane Focus');
      ok(kite.stats.tough===base.stats.tough,'Kite Shield self');
      pos(kite,11,10); G.heroes.push(kite);
      const shielded=A.t114.effTough(w); pos(kite,18,10);
      ok(A.t114.effTough(w)===shielded-1,'Kite Shield ally');
      const bonus=(id,aim=false)=>{
        const shooter=mk([id],aim?['ARC-ABL-01']:[]);pos(shooter,10,10);
        return A.t114.attackParts(shooter,{tok:{},weapon:id,kind:'ranged',mods:{},played:[]}).slice(1).reduce((v,p)=>v+p[1],0);
      };
      ok(bonus('ARC-EQP-01')===-1&&bonus('ARC-EQP-01',true)===0,'Longbow and Focused Aim');
      ok(bonus('ARC-EQP-02')===0,'Shortbow engaged');
      G.monsters.splice(1);ok(bonus('ARC-EQP-02')===1,'Shortbow clear');
      let healed=0,buff=null;const env={hide:x=>x.hidden=true,log:()=>{},pickAlly:async()=>c,healBy:(s,t,n)=>healed+=n,addFx:(x,f)=>buff=f};
      let R={hit:true};const h=mk([]);for(const id of ['ASN-PWR-05','WIZ-PWR-04','BRD-PWR-03']){
        for(const op of CARD_FX[id].do) await KW.run(env,{h,card:{name:id},R},op);
      }
      ok(h.hidden&&h.freeMove===2&&!R.hit&&healed===1&&buff.tough===1,'Power-Up effects');
    }""")
    print('PASS bow modifiers, Focused Aim, Chainmail, Kite Shield, Arcane Focus and three Power-Up operations')
    assert not errors,errors
    b.close()
