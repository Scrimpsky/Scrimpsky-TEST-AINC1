import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
 t=b.new_page(viewport=dict(width=1440,height=820))
 errors=[];t.on('pageerror',lambda e:errors.append(str(e)))
 import pathlib
 t.goto(pathlib.Path("index.html").resolve().as_uri())
 ev=t.evaluate
 t.set_default_timeout(2100)
 ev("window.a=__AI;a.store.current='Aslan';a.mp.showLobby()")
 t.set_default_timeout(5000)
 ev("""()=>{window.__TEST_PACE='test';window.A=__AI;let S=A.store;S.characters=['Wizard','Warrior','Bard'].map((s,i)=>({id:'H'+i,style:s,name:s,owner:'Aslan',classCard:['WIZ','WAR','BRD'][i]+'-CLS-01',level:1,equipment:i===1?['WAR-EQP-01']:[],abilities:[],powerups:[],spells:i?[]:['WIZ-SPL-07']}));S.seats=S.characters.map(x=>x.id);A.mp.startTable();window.g=A.G;window.T=A.t;g.phase='battle';g.round=1;g.order=[...g.heroes,...g.monsters].map(u=>u.id);g.turn=0;window.w=g.heroes[0];window.h=g.heroes[1];window.bard=g.heroes[2];window.m=g.monsters[0];for(let u of g.heroes){u.control='human';u.acts=[];u.attacks=[{kind:'normal',uid:'n'}];u.playsUsed=0;u.reactionUsed=false}A.renderTable()}""")
 ev("""()=>{Object.assign(m,{c:10,r:8,atks:T.npcAttackOptions('Young Dragon',NPC_CARDS.find(x=>x.id==='NPC-22'))});Object.assign(h,{c:11,r:8});Object.assign(w,{c:12,r:8});Object.assign(bard,{c:9,r:8})}""")
 assert ev("T.areaTargets(m,m.atks[1],h).map(t=>t.name)") == ['Wizard','Warrior']
 ev("w.c=14")
 assert ev("T.areaTargets(m,m.atks[1],h).length===1")
 ev("w.c=12;w.life=0")
 assert ev("T.areaTargets(m,m.atks[1],h).length===1")
 ev("w.life=5; bard.hand=['BRD-PWR-01']; window.parts=[]; void (window.cut=T.offerCuttingWords(m,parts,{target:h}))")
 t.get_by_role('button',name='Play Cutting Words',exact=True).click()
 assert ev("cut")=='BRD-PWR-01'
 assert ev("parts[0][1]===-2 && bard.playsUsed===1 && bard.reactionUsed && bard.hand.length===0")
 ev("m.attacksLeft=2;w.stats.tough=h.stats.tough=20;w.life=h.life=10; A.monsterAttack(m,h,'alt')")
 assert ev("m.flipLeft.alt===4 && !T.modeReady(m,m.atks[1]) && A.npcModeFor(m,h).name==='Claw'")
 assert ev("A.monsterAttack(m,h,'alt')") is False
 assert ev("m.attacksLeft===1")
 for i in range(4):
  assert ev("T.npcTurnStart(m);!T.modeReady(m,m.atks[1])")
 assert ev("T.npcTurnStart(m);T.modeReady(m,m.atks[1])")
 ev("A.openHeroCategory(w.id,'spells')")
 t.get_by_text('Teleport now • action',exact=True).click()
 t.locator('#reactCancel').click()
 assert ev("!w.spellDown.size && !w.acts.length")
 ev("void (window.step=T.castSpell(w,'WIZ-SPL-07'))")
 t.wait_for_function('T.PICK.react')
 ev("window.dest=T.PICK.react.cells.find(x=>x.cost===4);T.endPick('react',dest)")
 ev("step")
 assert ev("w.c===dest.c && w.r===dest.r && w.spellDown.has('WIZ-SPL-07') && !w.reactionUsed && w.castThisTurn")
 ev("""()=>{g.turn=1;h.hand=['WAR-PWR-15'];g.atk=null;g.monsters.slice(1,3).forEach((v,i)=>Object.assign(v,{c:11,r:7+2*i}));}""")
 assert ev("!T.playOptions(h,h.hand[0])[0].disabled")
 ev("T.playOptions(h,h.hand[0])[0].fn()")
 assert ev("h.attacks.length===3 && h.attacks.every(t=>t.adjacentOnly && t.mode.distinct) && !h.hand.length")
 assert ev("window.at=T.newAttack(h);!T.targetCheck(h,at,m)")
 assert ev("g.groups[at.tok.group].push(m.id);!!T.targetCheck(h,at,m)")
 # Same IDs work in older saves. The gallery and table must share the same face.
 assert ev("""STUDIO_CARDS.length===218 && STUDIO_CARDS.every(([code,id])=>
   CREATOR_POOLS.cards.some(row=>row.id===id) && A.CARD[id].studio===code &&
   A.CARD[id].img.split('?')[0]===STUDIO_FACES[id] && A.CARD[id].imgFull===A.CARD[id].img)""")
 assert ev("""CREATOR_POOLS.cards.filter(r=>r.level===1).every(r=>STUDIO_FACES[r.id])""")
 assert ev("""A.CARD['WAR-EQP-08'].name==='Boots of Speed' &&
    A.CARD['WAR-EQP-08'].img.includes('D2-UNI-EQP-09') &&
    A.CARD['ARC-ABL-07'].img.includes('D2-RNG-ABL-01') &&
    CREATOR_POOLS.cards.filter(r=>r.id==='ARC-ABL-07').every(r=>r.style==='Ranger')""")
 ev("""()=>{
   window.mk=(equipment,abilities)=>A.t114.makeHero({id:'r1',name:'Reed',type:'Hybrid',style:'Ranger',level:1,equipment,abilities,powerups:[]},1);
   window.r=g.heroes[1]=mk(['WAR-EQP-08','ARC-EQP-01'],['ARC-ABL-07']);
   Object.assign(r,{c:10,r:8,control:'user',quarry:m.id,turnCount:1,moveLeft:3});
   Object.assign(m,{c:13,r:8,life:40,maxLife:40});
   g.atk=null;g.busy=false;g.turn=1;g.over=false;g.monsters=[m];
   window.attackTest=(roll=6)=>{
     r.attacks=[{kind:'normal',uid:'shot'}];r.acts=[];
     g.atk=T.newAttack(r);Object.assign(g.atk,{target:m.id,weapon:'ARC-EQP-01',kind:'ranged',d6:roll});
     T.evalAttack();window.resolved=A.mp.MP_ACTIONS.finishAttack(g.atk.hit);
   };
   A.renderTable()
 }""")
 assert ev("A.t114.effSpeed(r)===A.t114.effSpeed(mk([],[]))+2")
 assert ev("!document.querySelector('[data-fleet-act]') && document.querySelector('img[src*=\"D2-RNG-ABL-01\"]')")
 ev("attackTest()")
 t.wait_for_function("!!T.PICK.react")
 assert ev("T.PICK.react.n===2 && T.PICK.react.cells.every(x=>x.cost<=2)")
 ev("T.endPick('react',T.PICK.react.cells[0])")
 ev("resolved")
 assert ev("r.moveLeft===3 && r.fleetTurn===1")
 ev("attackTest()")
 ev("resolved")
 assert ev("!T.PICK.react && r.moveLeft===3")
 ev("r.turnCount++;r.quarry=null;attackTest()")
 ev("resolved")
 assert ev("!T.PICK.react && r.fleetTurn===1")
 print('PASS Fleet-Footed on first Quarry hit only, saved boots, normal movement preserved')
 ev("""()=>{
   g.turn=0;g.atk=null;w.control='npc';w.life=3;w.maxLife=3;
   Object.assign(w,{c:10,r:8});Object.assign(r,{c:11,r:8,life:1,maxLife:5});
   window.castTest=async id=>{
     w.spells=[id];w.spellDown.clear();w.acts=[];w.attacks=[{kind:'normal',uid:'cast'}];
     w.castThisTurn=false;w.studioRider=false;
     return await T.castSpell(w,id);
   }
 }""")
 assert ev("castTest('DRU-SPL-03')")
 assert ev("r.life===3")
 assert ev("castTest('L1X-042')")
 assert ev("r.life===5")
 ev("r.life=0")
 assert ev("castTest('D2-CLR-SPL-04')")
 assert ev("r.life===2")
 assert ev("castTest('L1X-027')")
 assert ev("w.attacks.some(a=>a.mode?.card==='L1X-027')")
 assert ev("A.FX['L1X-042'].spell.range===4 && A.FX['L1X-038'].spell.range===5")
 print('PASS spell targeting, healing, revival and expansion ranges')
 # Exercise the loaded combat engine, including older save IDs.
 failed=ev("""async()=>{
   const failed=[];
   const check=(ok,label)=>{if(!ok)failed.push(label)};
   g.heroes=[w,h,bard];g.monsters=[m];g.turn=0;g.over=false;g.busy=false;g.atk=null;
   Object.assign(w,{c:10,r:8,control:'npc',life:4,maxLife:4,acts:[],attacks:[{kind:'normal',uid:'n'}],
     cards:{equipment:['D2-CLR-EQP-03'],abilities:[]},castThisTurn:false,studioRider:false,playsUsed:0});
   w.spellDown.clear();
   Object.assign(h,{c:15,r:8,life:0,dead:false,maxLife:5});
   Object.assign(bard,{c:9,r:8,life:2,maxLife:4});
   Object.assign(m,{c:13,r:8,life:50,maxLife:50,fx:[],attacked:false,moveLeft:0});
   w.spells=['D2-CLR-SPL-01','D2-CLR-SPL-04'];
   check(T.spellRangeOf(w,'D2-CLR-SPL-04')===5,'Restore overlay with Censer');
   check(T.aiPickSpell(w)==='D2-CLR-SPL-04','prefer two-Life Restore at distance five');
   h.c=16;w.spells=['D2-CLR-SPL-04'];
   check(!T.aiPickSpell(w),'Restore out of range');
   h.c=13;w.spells=['DRU-SPL-03'];bard.life=4;
   check(T.spellRangeOf(w,'DRU-SPL-03')===3 && T.aiPickSpell(w)==='DRU-SPL-03','Censer extends Cure Wounds');
   w.cards.equipment=['L1X-004'];w.spells=['D2-CLR-SPL-02'];
   check(!T.aiPickSpell(w) && T.spellRangeOf(w,'D2-CLR-SPL-02')===2,'Mass Healing radius is not casting range');
   h.life=2;w.spells=['L1X-034'];w.cards.equipment=[];
   check(T.aiPickSpell(w)==='L1X-034','Song of Home heals at two Life');
   h.life=0;check(!T.aiPickSpell(w),'Song of Home requires standing ally');
   h.c=11;m.c=10;w.c=21;bard.c=22;
   m.atks=[{key:'main',name:'Claw',melee:true,range:1,dmg:1}];
   check(T.legalMonsterTargets(m).includes(h),'manual DM still sees downed hero');
   check(T.pickTarget(m)!==h,'pursue a standing target');
   check(!T.attackableNow(m,h),'do not finish downed hero while others stand');
   w.c=9;check(T.attackableNow(m,h)===w,'attack nearby standing hero');
   h.hand=['FTR-PWR-03'];h.cards.equipment=['WAR-EQP-01'];h.life=4;
   check(!T.reactionCardIds(h,'reactTargeted').includes('FTR-PWR-03'),'no shield equipped');
   for(const id of ['WAR-EQP-05','WAR-EQP-06','PAL-EQP-14']){
     h.cards.equipment=[id];
     check(T.reactionCardIds(h,'reactTargeted').includes('FTR-PWR-03'),'Shield Up with '+id);
   }
   h.cards.equipment=[];h.cards.abilities=['WAR-ABL-02'];
   const trained=()=>A.t114.attackParts(h,T.newAttack(h)).some(([name])=>name==='Weapon Training');
   check(!trained(),'no Weapon Training on basic attack');
   h.cards.equipment=['WAR-EQP-01'];check(trained(),'Weapon Training with sword');
   m.c=13;h.c=5;w.c=10;w.cards.abilities=['ARC-ABL-03'];w.hand=['ARC-PWR-02'];
   w.spells=['WIZ-SPL-02'];await T.castSpell(w,w.spells[0]);
   g.atk=T.newAttack(w);
   check(g.atk.spell && T.playOptions(w,'ARC-PWR-02')[0].disabled,'Aimed Shot excludes spells');
   Object.assign(g.atk,{target:m.id,d6:4});T.evalAttack();
   check(!g.atk.dmgParts.some(([name])=>name.includes("Hunter's Instinct")),'Hunter’s Instinct excludes spells');
   await A.mp.MP_ACTIONS.finishAttack(g.atk.hit);
   check(!w.rangedThisTurn,'Fire Bolt cannot unlock Ranged Flurry');
   Object.assign(w,{acts:[],attacks:[{kind:'normal',uid:'next'}],castThisTurn:false,studioRider:false,
     cards:{equipment:['L1X-004'],abilities:[]},spells:['PAL-SPL-03'],fx:[],surge:true});
   g.atk=null;h.c=13;m.c=15;
   check(T.spellRangeOf(w,'PAL-SPL-03')===2,'Bless radius ignores range bonuses');
   await T.castSpell(w,'PAL-SPL-03');
   check(w.fx.some(f=>f.label==='Bless')&&!h.fx.some(f=>f.label==='Bless'),'Bless stays within two');
   w.acts=[];w.castThisTurn=false;w.attacks=[{kind:'normal',uid:'ready'}];w.cards.equipment=[];
   w.spells=['BRD-SPL-01'];
   check(T.aiPickSpell(w)==='BRD-SPL-01','NPC uses Vicious Mockery');
   m.c=14;w.spells=['WIZ-SPL-09'];
   check(T.aiPickSpell(w)==='WIZ-SPL-09','NPC uses Daze');
   m.c=16;check(!T.aiPickSpell(w),'Daze out of range');
   w.spells=['L1X-041'];w.cards.equipment=['ARC-EQP-01'];m.c=14;
   check(!!T.canCast(w,'L1X-041'),'Split Volley needs two targets');
   const other={...m,id:'other',c:15,fx:[]};g.monsters.push(other);
   check(!T.canCast(w,'L1X-041'),'Split Volley has two targets');
   w.cards.equipment=['D2-ARC-EQP-02'];w.crossbowUsed=true;
   check(!!T.canCast(w,'L1X-041'),'spent crossbow cannot fire volley');
   w.rangedThisTurn=true;w.lastRangedTarget=m.id;w.hand=['ARC-PWR-01'];
   check(T.playOptions(w,'ARC-PWR-01')[0].disabled,'no flurry from spent crossbow');
   w.cards.equipment=['ARC-EQP-01'];g.monsters=[m];
   check(T.playOptions(w,'ARC-PWR-01')[0].disabled,'no flurry without a different target');
   g.monsters.push(other);g.atk=T.newAttack(w);g.atk.target=other.id;
   await T.playOptions(w,'ARC-PWR-01')[0].fn();
   const shot=T.newAttack(w);
   check(shot.tok.exclude?.includes(m.id)&&!T.targetCheck(w,shot,other),'flurry excludes actual previous target');
   g.atk=null;w.hand=[];w.spells=[];h.c=20;bard.c=22;
   Object.assign(m,{c:12,r:8,moveLeft:3,tactic:'Skirmisher',abil:{},fx:[]});
   m.atks.push({key:'alt',name:'Shot',melee:false,range:5,dmg:1});
   const plan=T.tacticPlan(m,w);
   check(plan.move&&!plan.ranged,'prefer reachable melee');
   m.moveLeft=0;check(!T.tacticPlan(m,w).move,'stay in range when melee is unreachable');
   g.monsters=[m];g.atk=null;w.control='npc';w.cards.equipment=['WAR-EQP-01'];
   const resetPower=(id,x)=>{
     Object.assign(w,{c:10,r:8,fx:[],attacks:[{kind:'normal',uid:'basic'}],hand:[id],acts:[],
       playsUsed:0,attackedThisTurn:false,freeMove:0,moveLeft:2});
     Object.assign(m,{c:x,r:8,fx:[],size:'Medium'});
     return T.playOptions(w,id)[0];
   };
   await resetPower('WAR-PWR-07',11).fn();
   check(m.fx.some(f=>f.grabbedBy===w.id)&&w.attacks.length===1,'Iron Grip restrains without a bonus attack');
   check(resetPower('WAR-PWR-16',16).disabled,'Charge rejects unreachable enemy');
   await resetPower('WAR-PWR-16',14).fn();
   check(T.hexDist(w,m)===1&&w.moveLeft===2&&w.attacks.length===2&&
     w.attacks[0].onlyTarget===m.id&&!w.attacks[0].mode.atk,'Charge moves three and attacks only its target');
   await resetPower('DRU-PWR-14',11).fn();
   check(w.attacks.length===1&&!w.freeMove&&w.moveLeft===2&&T.hexDist(w,{c:10,r:8})<=4,'Natural Movement has no attack or banked movement');
   w.spellDown.clear();
   check(resetPower('WIZ-PWR-14',11).disabled,'Spell Recall requires a spent spell');
   w.spells=['WIZ-SPL-02','D2-CLR-SPL-01'];w.cards.equipment=[];w.spellDown.add('WIZ-SPL-02');
   check(T.heroReach(w).n===1,'ignore healing and unavailable spells for attack movement');
   w.spellDown.clear();check(T.heroReach(w).n===5,'ready attack spell informs movement');
   w.spells=[];w.cards.equipment=['RNG-EQP-03'];
   check(T.heroReach(w).n===4,'plan a throw with Hand Axe');
   w.moveLeft=6;T.aiStepAway(w);
   check(T.hexDist(w,m)<=4,'stay within throwing distance');
   Object.assign(w,{c:10,r:8,reactionUsed:false,control:'npc',cards:{equipment:['WIZ-EQP-08'],abilities:[]}});
   Object.assign(h,{c:14,r:8,life:1,maxLife:5});
   await T.offerLifeward(h,1,{auto:true});
   check(h.life===1&&!w.reactionUsed,'Lifeward out of range at four');
   h.c=13;await T.offerLifeward(h,1,{auto:true});
   check(h.life===2&&w.reactionUsed,'Lifeward heals once at three');
   await T.offerLifeward(h,1,{auto:true});check(h.life===2,'Lifeward respects reaction');
   w.cards={equipment:['D2-CLR-EQP-03'],abilities:[]};h.life=0;h.c=15;
   w.spells=['D2-CLR-SPL-04'];w.acts=[];w.spellDown.clear();w.castThisTurn=false;
   check(await T.castSpell(w,w.spells[0])&&h.life===2&&w.spellDown.has(w.spells[0]),'Restore resolves and flips at five');
   w.cards={equipment:[],abilities:['BRD-ABL-01']};h.c=12;
   check(T.countercharmResBonus(h)===1,'Countercharm at two');
   h.c=13;check(!T.countercharmResBonus(h),'Countercharm stops at two');
   w.cards={equipment:['WIZ-EQP-03'],abilities:[]};
   check(T.resolveSpellSave(w,m,{d6:3}).res===m.stats.res-1,'Bone Wand reduces enemy save');
   m.c=11;m.attacksLeft=2;m.attacksMade=0;m.attacked=false;m.skipNextAttack=true;
   const life=w.life;
   await A.monsterAttack(m,w);
   check(w.life===life&&m.attacksLeft===1&&!m.skipNextAttack&&!m.attacked,'Daze skips only one attack');
   return failed;
 }""")
 assert not failed,failed
 print('PASS Auto DM target priority, healing ranges, gear requirements and weapon-only bonuses')
 assert not errors,errors
 # A human may cancel before spending Natural Movement or choose an empty hex
 # four spaces away through an enemy standing in the direct path.
 ev("""()=>{
   g.turn=0;g.busy=false;g.over=false;g.atk=null;
   Object.assign(w,{control:'user',hand:['DRU-PWR-14'],playsUsed:0,c:10,r:8,moveLeft:2,freeMove:0,fx:[]});
   h.c=17;m.c=11;window.startMove=()=>{window.moving=T.playOptions(w,w.hand[0])[0].fn()};
   startMove();
 }""")
 t.wait_for_function("!!T.PICK.react")
 assert ev("T.PICK.react.cells.every(p=>p.cost<=4&&!(p.c===11&&p.r===8))")
 ev("T.endPick('react',null);moving")
 assert ev("w.hand.length===1&&!w.playsUsed&&w.c===10")
 ev("startMove()")
 t.wait_for_function("!!T.PICK.react")
 assert ev("window.to=T.PICK.react.cells.find(p=>p.c===14&&p.r===8);!!to")
 ev("T.endPick('react',to);moving")
 assert ev("w.c===14&&w.r===8&&w.moveLeft===2&&!w.hand.length&&w.playsUsed===1")
 assert not errors,errors
 print('PASS Natural Movement through occupied hexes and cancellation')
 ev("""async()=>{
   window.npcRound=async (power,weapon,targetX)=>{
     g.turn=0;g.acted=new Set();g.over=false;g.atk=null;g.busy=false;
     Object.assign(w,{type:'Fighter',style:'Warrior',control:'npc',c:10,r:8,moveLeft:0,freeMove:0,
       acts:[],attacks:[{kind:'normal',uid:'ai'}],cards:{equipment:[weapon],abilities:[]},
       hand:[power],spells:[],fx:[],playsUsed:0,meleeThisTurn:false,rangedThisTurn:false,attackedThisTurn:false});
     Object.assign(m,{c:targetX,r:8,life:50,maxLife:50,fx:[],la:null,abil:{}});
     g.monsters=[m,{...m,id:'second',c:14,r:8,fx:[]}];
     g.order=[w.id,h.id,bard.id,...g.monsters.map(x=>x.id)];
     h.control='user';h.drawStarted=false;
     g.log=[];await T.autoHeroTurn(w);
     const attacks=g.log.filter(e=>e.msg.includes("attacks "));
     return attacks.length===2&&(power!=="ARC-PWR-01"||g.lastTarget==="second")&&w.hand.length===0 && w.playsUsed===1 && g.turn===1;
   }
 }""")
 assert ev("npcRound('ARC-PWR-01','ARC-EQP-01',13)"),'NPC Ranged Flurry'
 assert ev("npcRound('FTR-PWR-10','WAR-EQP-01',11)"),'NPC Second Strike'
 assert not errors,errors
 print('PASS NPC weapon follow-up turns')
