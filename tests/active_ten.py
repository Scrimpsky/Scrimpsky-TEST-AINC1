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
 t.set_default_timeout(5000)
 ev("""async()=>{
   const failures=[], check=(v,key)=>{if(!v) failures.push(key)};
   const extra={...m,id:'other',life:30,maxLife:30,c:14,r:8,fx:[]};
   g.monsters=[m,extra];
   Object.assign(m,{life:40,maxLife:40,r:8,c:13,fx:[]});
   Object.assign(m.stats,{tough:1,speed:3});
   Object.assign(w,{r:8,c:10,control:'npc'});h.c=6;bard.c=4;
   w.cards.equipment=['ARC-EQP-02'];
   const roll=async(id,pu)=>{
     Object.assign(w,{attacks:[{kind:'normal',uid:'x'}],playsUsed:0,hand:pu?[pu]:[],
       acts:[],spells:id?[id]:[],castThisTurn:false,spellDown:new Set(),spellFlip:{},fx:[]});
     g.atk=null;
     if(id)await T.castSpell(w,id);
     g.atk=T.newAttack(w);
     Object.assign(g.atk,{target:m.id,d6:4});
     T.evalAttack();
     if(!g.atk.hit)throw Error('expected hit '+id);
     return g.atk;
   };
   const finish=()=>A.mp.MP_ACTIONS.finishAttack(true);
   const play=async id=>{
     const opt=T.playOptions(w,id)[0];
     if(opt.disabled)throw Error(id+' disabled '+opt.disabled);
     await opt.fn();
   };
   await roll('D2-CLR-SPL-03');await finish();
   const bonus=(a,name)=>a.parts.some(([k,v])=>k===name&&v===1);
   check(bonus(await roll('L1X-028'),'Guiding Light'),'Guiding Light carry');
   await finish();
   check(T.effSpeed(m)===1,'Winter speed');
   m.stats.speed=1;check(!T.effSpeed(m),'Winter floor');m.stats.speed=3;
   m.turnCount++;T.expireEndOfTurn(m);check(T.effSpeed(m)===3,'Winter expiry');
   check(!bonus(await roll('L1X-027'),'Guiding Light'),'Guiding Light consumed');
   check(T.playOptions(w,'L1X-024')[0].disabled,'Prism excludes Storm Fork');
   await finish();check(extra.life===29,'Storm Fork splash');
   await roll('L1X-044','L1X-024');await play('L1X-024');
   const life=m.life;await finish();
   check(extra.life===28&&m.life===life-1,'Prism secondary, Hammer base');
   Object.assign(h,{c:13,r:7,life:h.maxLife-1});
   await roll('L1X-044');await finish();check(m.life===life-3,'Hammer wounded');
   w.cards.abilities=['L1X-013'];
   const shot=await roll(null,'L1X-022');
   check(bonus(shot,'Blindside'),'Blindside first');
   const wid=shot.weapon,base=shot.dmg;
   shot.weapon='mount';check(T.playOptions(w,'L1X-022')[0].disabled,'Enchanted Strike companion');
   shot.weapon=wid;await play('L1X-022');check(shot.dmg===base+1,'Enchanted Strike bonus');await finish();
   m.fx=[];check(!bonus(await roll(null,'D2-ARC-PWR-03'),'Blindside'),'Blindside spent');
   await play('D2-ARC-PWR-03');await finish();check(T.effSpeed(m)===0,'Pinning Shot');
   m.turnCount++;T.expireEndOfTurn(m);check(T.effSpeed(m)===3,'Pin expiry');
   m.fx=[];h.c=6;
   for(const [id,n] of [['L1X-033',2],['L1X-039',1]]){
     m.c=13;m.r=8;extra.c=14;
     await roll(id);await finish();check(m.c===13&&m.r===8,id+' blocked');
     m.c=13;m.r=8;extra.c=17;
     await roll(id);await finish();check(m.c===13+n&&m.r===8,id+' push');
   }
   if(failures.length)throw Error(failures.join(', '));
 }""")
 assert not errors,errors
 print('PASS ten active cards')
