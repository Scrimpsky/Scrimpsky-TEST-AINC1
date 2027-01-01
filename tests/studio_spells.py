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
 ev("""()=>{
  window.smoke=async id=>{
    g.turn=0;g.over=false;g.atk=null;g.busy=false;g.monsters=[m];g.heroes=[w,h,bard];
    Object.assign(m,{life:50,maxLife:50,c:11,r:8,fx:[]});
    if(id==='L1X-041')g.monsters.push({...m,id:'volleyTarget',c:12,fx:[]});
    Object.assign(h,{control:'npc',life:id==='D2-CLR-SPL-04'?0:1,maxLife:10,c:9,r:8,fx:[]});
    Object.assign(bard,{c:19,r:10,control:'npc'});
    Object.assign(w,{c:10,r:8,control:'npc',cards:{equipment:['ARC-EQP-01'],abilities:[]},quarry:m.id,
      life:4,maxLife:10,attacks:[{kind:'normal',uid:'norm'}],fx:[],spells:[id],acts:[],castThisTurn:false,studioRider:false});
    if(id==='L1X-043') h.fx.push({speedZero:true,label:'Snared'});
    w.spellDown.clear();w.spellSpent.clear();
    const why=T.canCast(w,id);
    if(why)return why;
    return T.castSpell(w,id);
  }
 }""")
 ids=ev("STUDIO_CARDS.filter(r=>r[3]==='Spell'&&r[1]!=='L1X-035').map(r=>r[1])")
 for i in ids:
  result=ev("id=>Promise.race([smoke(id),new Promise(ok=>setTimeout(()=>ok('timeout'),2000))])",i)
  assert result is True,(i,result)
 assert len(ids)==46 and not errors,errors
 print('PASS',len(ids),'action spell casts')
