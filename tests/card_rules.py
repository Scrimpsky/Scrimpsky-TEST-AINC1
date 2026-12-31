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
 assert not errors,errors
