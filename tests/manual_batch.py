"""Run from the repository root. Exercise pre-Studio cards on saved heroes."""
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
 failed=ev("""async()=>{
   const failures=[];
   const check=(ok,msg)=>{if(!ok) failures.push(msg)};
   for(const id of ['WAR-PWR-10','WAR-PWR-21','SHF-EQP-02','SHF-ABL-01','SHF-ABL-02',
                    'SHH-ABL-01','BAR-EQP-02','BAR-ABL-03','PAL-ABL-12','CLR-ABL-02']){
     check(A.CARD[id]&&!A.CARD[id].textOnly&&A.FX[id].auto===true,id+' loaded as playable');
   }
   g.monsters=[m];g.turn=1;g.busy=false;g.atk=null;
   const reset=(equipment=[],abilities=[])=>{
     h=g.heroes[1]=A.t114.makeHero({name:'Test',style:'Warrior',level:1,equipment,abilities,powerups:[]},1);
     g.order[1]=h.id;
     Object.assign(h,{control:'npc',c:10,r:8,turnCount:1,acts:[],attacks:[{kind:'normal',uid:'a'}]});
     Object.assign(m,{c:11,r:8,life:50,maxLife:50,size:'Medium',fx:[],abil:{}});
     m.stats.tough=3;g.atk=null;g.over=false;g.busy=false;
     Object.assign(w,{c:8,r:8,life:1,maxLife:5,fx:[]});
     Object.assign(bard,{c:6,r:8,life:1,maxLife:5,fx:[]});
   };
   const play=async id=>{
     h.hand=[id];const p=T.playOptions(h,id)[0];
     if(p.disabled||p.label.includes('hand'))return false;
     await p.fn();return !h.hand.length;
   };
   const roll=(weapon,die=5,spell=false)=>{
     h.attacks=[{kind:'extra',uid:'roll',mode:spell?{spell:true,kind:'ranged',range:5,label:'Test'}:{}}];
     g.atk=T.newAttack(h);
     Object.assign(g.atk,{weapon,kind:spell||weapon.endsWith('|throw')||weapon==='ARC-EQP-01'?'ranged':'melee',d6:die,target:m.id});
     T.evalAttack();return g.atk;
   };
   const finish=()=>A.mp.MP_ACTIONS.finishAttack(g.atk.hit);
   const bonus=(a,id)=>a.parts.some(([k,v])=>k===A.CARD[id].name&&v===1);
   reset();
   check(await play('WAR-PWR-10')&&m.c===13&&m.life===50,'Heavy Lift open lane');
   reset();w.c=13;
   check(await play('WAR-PWR-10')&&m.c===12&&m.life===49,'Heavy Lift collision');
   reset();h.hand=['WAR-PWR-21'];
   check(T.playOptions(h,h.hand[0])[0].disabled,'Shield Wall prerequisite');
   reset(['WAR-EQP-06']);w.c=9;
   const tough=x=>A.t114.effTough(x),before=[h,w,bard].map(tough);
   check(await play('WAR-PWR-21')&&[h,w,bard].every((x,i)=>tough(x)===before[i]+Number(i<2))&&
     h.fx.some(f=>f.immovable&&f.until==='ownerNextTurn')&&!w.fx.some(f=>f.immovable),'Shield Wall allies');
   reset(['WAR-EQP-01'],['SHF-ABL-01']);
   check(roll('WAR-EQP-01').crit&&!roll('').crit&&!roll('',5,true).crit,'Veteran weapon only');
   reset(['WAR-EQP-01','RNG-EQP-03','SHF-EQP-02']);
   const gloves=a=>a.dmgParts.some(([n,v])=>n==='Gauntlets of Might'&&v===1);
   check(!gloves(roll('ARC-EQP-01'))&&gloves(roll('RNG-EQP-03|throw')),'Gauntlets thrown');
   await finish();check(!gloves(roll('WAR-EQP-01')),'Gauntlets used');
   h.usedRound.clear();check(gloves(roll('WAR-EQP-01')),'Gauntlets reset');
   reset(['BAR-EQP-02']);
   if(A.FX['BAR-EQP-02'].weapon){
     check(bonus(roll('BAR-EQP-02'),'BAR-EQP-02'),'Maul attack');
     await finish();check(m.c===12,'Maul push');
   }else failures.push('Worldbreaker Maul');
   reset([],['BAR-ABL-03']);h.life=3;
   T.damage(h,10);check(h.life===1,'Undying Rage');
   T.damage(h,2);check(!h.life,'Undying Rage once');
   reset([],['CLR-ABL-02']);h.life=1;
   const channel='CLR-ABL-02';
   if(T.activations(h,'turn').includes(channel)){
     await T.useActivation(h,channel);
     check(h.life===2&&w.life===2&&bard.life===1&&h.attacks.length===1&&!T.activations(h,'turn').includes(channel),'Channel range and cost');
   }else failures.push('Channel Divinity');
   reset();const res=h.stats.res;
   reset([],['PAL-ABL-12']);T.poison(h,2);
   check(h.stats.res===res+1&&T.poison&&!h.poison,'Divine Health');
   reset(['WAR-EQP-01'],['SHF-ABL-02']);m.stats.tough=40;
   roll('WAR-EQP-01',1);await finish();
   check(bonus(roll('WAR-EQP-01'),'SHF-ABL-02'),'Battle Rhythm after miss');
   await finish();check(!bonus(roll('WAR-EQP-01'),'SHF-ABL-02'),'Battle Rhythm once');
   reset(['WAR-EQP-01'],['SHH-ABL-01']);h.style='Paladin';h.type='Hybrid';h.spells=['PAL-SPL-01'];
   check(await T.castSpell(h,h.spells[0]),'Smite cast');
   check(!bonus(roll('',5,true),'SHH-ABL-01')&&bonus(roll('WAR-EQP-01'),'SHH-ABL-01'),'Warrior-Priest after cast');
   await finish();check(!bonus(roll('WAR-EQP-01'),'SHH-ABL-01'),'Warrior-Priest spent');
   reset(['WAR-EQP-01'],['SHF-ABL-02']);m.stats.tough=40;
   roll('',1);await finish();check(!bonus(roll('WAR-EQP-01'),'SHF-ABL-02'),'unarmed miss does not trigger rhythm');
   reset([],['CLR-ABL-02']);h.life=1;w.life=0;
   await T.useActivation(h,channel);await T.useActivation(h,channel);
   check(w.life===1&&h.life===2,'Channel revives and cannot be replayed');
   reset([],['PAL-ABL-12']);T.poison(w,2);check(w.poison===2,'poison immunity is personal');w.poison=0;
   reset();T.setGrid({wallEdges:[[[11,8],[12,8]]]});
   check(await play('WAR-PWR-10')&&m.c===11&&m.life===49,'Heavy Lift stops at wall edge');
   reset();T.setGrid({walls:[[13,8]]});
   check(await play('WAR-PWR-10')&&m.c===12&&m.life===49,'Heavy Lift stops at wall hex');
   T.setGrid({});
   reset();Object.assign(h,{c:10,r:9});Object.assign(m,{c:11,r:8});
   check(await play('WAR-PWR-10')&&m.c===12&&m.r===6,'Heavy Lift diagonal');
   reset();h.control='user';h.hand=['WAR-PWR-10'];
   return failures;
 }""")
 assert not failed,failed
 assert not errors,errors
 print('PASS ten previously manual cards')
 for label in ['Cancel','1 hex']:
  ev("void(window.pending=T.playOptions(h,'WAR-PWR-10')[0].fn())")
  t.get_by_role('button',name=label,exact=True).last.click()
  ev("pending")
  if label=='Cancel':
   assert ev("h.hand.length===1 && !h.playsUsed && m.c===11")
  else:
   assert ev("!h.hand.length && h.playsUsed===1 && m.c===12 && m.life===50")
 assert not errors,errors
 print('PASS player cancellation and one-hex Heavy Lift')
