// Isolated combat scenarios. Each test starts from a fresh encounter and actual saved IDs.
const cases=new Map();
window.caseIDs={};
function scenario(batch,id,fn){
  if(cases.has(id)||!CARD[id])throw Error('Bad test ID '+id);
  cases.set(id,fn); (window.caseIDs[batch]??=[]).push(id);
}
window.__TEST_PACE='test';
window.checkCard=async id=>{
  let timer;
  try {
    const c=CARD[id],f=FX[id];
    const roles=['Warrior','Wizard','Bard','Ranger'];
    store.current='Test';
    store.characters=roles.map((style,i)=>({style,name:style,owner:'Test',id:'char'+i,level:1,
      classCard:classCardOf(style).id,equipment:[],abilities:[],spells:[],powerups:[]}));
    const ch=store.characters[0], group=groupOfType(c.type);
    ch[group]=[id];
    if(c.type==='Spell'||['L1X-009','L1X-005','L1X-004','DRU-EQP-02'].includes(id)){ch.style='Wizard';ch.classCard='WIZ-CLS-01'}
    if(id==='DRU-ABL-01'){ch.style='Druid';ch.classCard='DRU-CLS-01'}
    store.seats=store.characters.map(x=>x.id);
    DICE.seed(348);startTable();
    const [h,a,b,d]=G.heroes,m=G.monsters[0],g=G;
    // Exercise the actual prompt and select a printed distance, including zero.
    async function distanceChoice(fn,n) {
      const old=AI_ACTOR;
      h.control='user';AI_ACTOR=null;
      const work=fn();
      try {
        for(let i=0;i<20;i++){
          const button=[...document.querySelectorAll('.ask button')].find(x=>parseInt(x.textContent)===n);
          if(button){button.click();await work;return}
          await new Promise(r=>setTimeout(r,5));
        }
        throw Error('No human choice for '+n+' hexes');
      }finally{AI_ACTOR=old;h.control='npc'}
    }
    const wolf=compOf(h,'wolf'),placed=wolf&&dist(h,wolf);
    const ref=makeHero({...ch,equipment:[],abilities:[]},9);
    const pos=(u,x,y=8)=>Object.assign(u,{c:x,r:y});
    const foe=(x,y=8)=>{const o={...m,id:'other'+g.monsters.length,fx:[],stats:{...m.stats}};g.monsters.push(o);return pos(o,x,y)};
    Object.assign(g,{phase:'battle',turn:0,round:1,monsters:[m],order:[h.id,a.id,b.id,d.id,m.id],
      dmMode:'human',terrain:new Map(),atk:null,over:false,busy:false});
    Object.assign(m,{kind:'Test',life:40,maxLife:40,fx:[],abilities:[],la:null,stats:{...m.stats,tough:1,atk:0,res:0}});
    pos(m,11);pos(h,10);pos(a,5);pos(b,4);pos(d,3);
    for(const u of g.heroes)Object.assign(u,{control:'npc',hand:[],attacks:[{kind:'normal',uid:'n'}],acts:[],
      turnCount:1,steps:0,playsUsed:0,reactionUsed:false,moveLeft:effSpeed(u),freeMove:0,fx:[]});
    if(c.type==='Power-up')h.hand=[id];
    DICE.fn=()=>.52;
    const pet=(x=10,y=7)=>{const s=makeComp(h,'stag',g.comps.length);g.comps.push(s);return pos(s,x,y)};
    let assertions=0;
    function ok(v,msg='unexpected state'){assertions++;if(!v)throw Error(c.name+' '+msg)}
    const eq=(v,w,msg='')=>ok(v===w,msg+' got '+v+' expected '+w);
    const sword='WAR-EQP-01',bow='ARC-EQP-02';
    const gear=(...items)=>h.cards.equipment.push(...items);
    function rollAt(weapon='',face=4,mode={},target=m){
      const tok={kind:'normal',uid:'n',mode};
      h.attacks=[tok];g.atk=null;
      const A=g.atk={...newAttack(h),tok,weapon,kind:attackKind(tok,weapon),spell:!!mode.spell,target:target.id,d6:face};
      evalAttack();return A;
    }
    const magic=(card='D2-UNI-SPL-01',face=4)=>rollAt('',face,{...FX[card].spell,card,spell:true,kind:'ranged',dmg:1});
    const bonus=(A,label=c.name)=>A.parts.filter(([k])=>k.includes(label)).reduce((s,p)=>s+p[1],0);
    const finish=()=>finishAttack(g.atk.hit);
    const incoming=(melee=true,face=4,opts={},target=h)=>resolveNpcAttack(m,target,{melee,spell:false,dmg:1,name:'Probe',...opts},{d6:face});
    const res=u=>spellSaveResParts(u).reduce((s,p)=>s+p[1],0)-u.stats.res;
    const cast=async(key=id)=>{
      const done=await castSpell(h,key);
      if(key===id){
        ok(done,'cast failed');
        eq(h.spellDown.has(id),c.flip>0,'flip state');
        if(c.flip)eq(h.spellFlip[id],c.flip,'flip duration');
        ok(h.castThisTurn,'spell not counted');
      }
      return done;
    };
    const shot=(target=m,face=4)=>{
      const A=g.atk=newAttack(h);
      Object.assign(A,{target:target.id,d6:face});
      evalAttack();return A;
    };
    const option=()=>playOptions(h,id)[0];
    const play=async()=>{const o=option();ok(o&&!o.disabled,'unplayable '+o?.disabled);await o.fn()};
    const start=async()=>{h.control='user';g.turn=-1;await nextTurn();h.control='npc'};
    const checks=cases.get(id);
    const run=()=>checks({distanceChoice,shot,h,a,b,d,m,g,id,c,f,ref,wolf,placed,pos,foe,pet,ok,eq,sword,bow,gear,rollAt,magic,bonus,finish,incoming,res,cast,option,play,start});
    await Promise.race([asHero(h,run),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('timeout')),4200)})]);
    ok(assertions>0,'no assertions');
    return '';
  } catch(e){return e.stack||String(e)} finally{clearTimeout(timer);AI_ACTOR=null;DICE.unseed()}
};
// Batch 3 — Ability cards
// Opportunist
scenario(3,'ASN-ABL-11',async ({a,pos,eq,sword,rollAt})=>{
  eq(rollAt(sword).dmg,1);
  pos(a,12);
  eq(rollAt(sword).dmg,2)
});
// Animal Companion
scenario(3,'DRU-ABL-01',async ({h,wolf,placed,ok,start})=>{
  ok(wolf&&placed<=3&&compOf(h,'stag'),'Wolf and Stag');
  await start();
  ok(h.attacks.some(x=>x.kind==='wolf')&&h.attacks.some(x=>x.kind==='normal'))
});
// Toughened
scenario(3,'WAR-ABL-01',async ({h,ref,eq})=>{
  eq(h.maxLife,ref.maxLife+1);
  eq(h.life,h.maxLife)
});
// Keen Mind
scenario(3,'WIZ-ABL-03',async ({h,ref,eq})=>{
  eq(h.stats.skill,ref.stats.skill+1)
});
// Arcane Ward
scenario(3,'WIZ-ABL-04',async ({h,ref,eq})=>{
  eq(effTough(h),effTough(ref)+1)
});
// Mage Sight
scenario(3,'WIZ-ABL-11',async ({h,a,m,ok})=>{
  for(const key of ['invisible','hidden']){m.fx=[{[key]:true}];
  ok(canSee(h,m)&&!canSee(a,m))}
});
// Guardian
scenario(3,'WAR-ABL-04',async ({h,a,pos,ok,eq,incoming})=>{
  pos(a,9);
  a.stats.tough=1;
  const v=h.life;
  await incoming(false,4,{},a);
  eq(h.life,v-1);
  eq(a.life,a.maxLife);
  ok(h.reactionUsed)
});
// Weapon Training
scenario(3,'WAR-ABL-02',async ({eq,sword,bow,rollAt,bonus})=>{
  eq(bonus(rollAt(sword)),1);
  eq(bonus(rollAt()),0);
  eq(bonus(rollAt(bow)),0)
});
// Shield Wall
scenario(3,'D2-WAR-ABL-03',async ({h,a,pos,eq})=>{
  eq(effTough(h),h.stats.tough);
  pos(a,9);
  eq(effTough(h),h.stats.tough+1)
});
// Cleave
scenario(3,'D2-BAR-ABL-01',async ({h,m,foe,eq,sword,rollAt})=>{
  const x=foe(12),y=foe(11,7),z=foe(16);
  await studioHit(h,rollAt(sword),m,5);
  eq(x.life,38);
  eq(y.life,38);
  eq(z.life,40)
});
// Thick Skull
scenario(3,'D2-BAR-ABL-02',async ({h,eq})=>{
  eq(damage(h,2,{crit:true}),1);
  eq(damage(h,1,{crit:true}),0);
  eq(damage(h,1),1)
});
// Bloodlust
scenario(3,'D2-BAR-ABL-03',async ({h,m,g,ok,eq,sword,rollAt})=>{
  m.life=0;
  await studioHit(h,rollAt(sword),m,1);
  ok(h.steps>0&&h.steps<=2);
  const n=h.steps;
  await studioHit(h,g.atk,m,1);
  eq(h.steps,n)
});
// Focused Aim
scenario(3,'ARC-ABL-01',async ({h,ok,bow,rollAt})=>{
  const shot=rollAt('ARC-EQP-01');
  ok(!shot.parts.some(([k])=>k.includes('Close Quarters')));
  h.cards.abilities=[];
  ok(rollAt('ARC-EQP-01').atkTotal<shot.atkTotal)
});
// Hunter's Instinct
scenario(3,'ARC-ABL-03',async ({m,pos,foe,eq,bow,rollAt,magic})=>{
  pos(m,13);
  eq(rollAt(bow).dmg,2);
  eq(magic().dmg,1);
  foe(14);
  eq(rollAt(bow).dmg,1)
});
// Quick Draw
scenario(3,'D2-ARC-ABL-03',async ({h,m,pos,eq,bow,rollAt,finish})=>{
  pos(m,13);
  m.stats.tough=30;
  rollAt(bow);
  await finish();
  eq(h.steps,1);
  rollAt(bow);
  await finish();
  eq(h.steps,1)
});
// Dodge
scenario(3,'ASN-ABL-03',async ({h,eq,incoming})=>{
  h.stats.tough=3;
  await incoming(true,3);
  eq(h.life,h.maxLife);
  await incoming(true,4);
  eq(h.life,h.maxLife-1)
});
// Ambush
scenario(3,'D2-ASN-ABL-02',async ({eq,sword,rollAt,bonus,finish})=>{
  eq(bonus(rollAt(sword)),2);
  await finish();
  eq(bonus(rollAt(sword)),0)
});
// Shadow Walk
scenario(3,'D2-ASN-ABL-03',async ({h,ok,eq})=>{
  const path=reachable(h,2);
  ok(!path.has('11,8'));
  eq(path.get('12,8'),2)
});
// Arcane Focus
scenario(3,'WIZ-ABL-01',async ({h,ref,eq})=>{
  eq(h.stats.skill,ref.stats.skill+1)
});
// Battle Mage
scenario(3,'WIZ-ABL-12',async ({h,m,pos,eq})=>{
  eq(effTough(h),h.stats.tough+1);
  pos(m,14);
  eq(effTough(h),h.stats.tough)
});
// Spell Blaster
scenario(3,'WIZ-ABL-02',async ({eq,magic,finish})=>{
  eq(magic().dmg,2);
  await finish();
  eq(magic().dmg,1)
});
// Pack Tactics
scenario(3,'D2-DRU-ABL-01',async ({pet,eq,sword,rollAt,bonus})=>{
  eq(bonus(rollAt(sword)),0);
  pet(12,8);
  eq(bonus(rollAt(sword)),1)
});

// Batch 4 — Ability cards
// Wild Roots
scenario(4,'D2-DRU-ABL-02',async ({h,pos,pet,eq,res})=>{
  const s=pet();
  eq(res(h),1);
  eq(res(s),1);
  pos(s,15);
  eq(res(h),0)
});
// Shared Life
scenario(4,'D2-DRU-ABL-03',async ({h,a,pet,eq})=>{
  const s=pet();
  s.life=1;
  h.life=1;
  await studioHeal(a,h,1,'DRU-SPL-03');
  eq(s.life,2);
  await studioHeal(a,h,1,'D2-UNI-EQP-12',false);
  eq(s.life,2)
});
// Countercharm
scenario(4,'BRD-ABL-01',async ({h,a,pos,eq,res})=>{
  eq(res(h),1);
  pos(a,8);
  eq(res(a),1);
  pos(a,7);
  eq(res(a),0)
});
// Encore
scenario(4,'D2-BRD-ABL-02',async ({h,a,m,id,eq,sword,rollAt,bonus,finish})=>{
  a.cards.abilities=[id];
  inspire(a,h);
  m.stats.tough=30;
  rollAt(sword);
  await finish();
  eq(bonus(rollAt(sword),'Inspiration'),1);
  await finish();
  eq(bonus(rollAt(sword),'Inspiration'),0)
});
// Dance Partner
scenario(4,'D2-BRD-ABL-03',async ({h,a,id,pos,ok,eq})=>{
  pos(a,9);
  ok(!activations(h,'turn').includes(id));
  h.steps=1;
  await useActivation(h,id);
  eq(a.steps,1);
  ok(!activations(h,'turn').includes(id))
});
// Aura of Vitality
scenario(4,'PAL-ABL-05',async ({a,b,pos,eq,start})=>{
  a.life=b.life=1;
  pos(a,9);
  await start();
  eq(a.life,2);
  eq(b.life,1)
});
// Steadfast
scenario(4,'D2-PAL-ABL-02',async ({h,a,m,pos,ok,eq})=>{
  pos(a,9);
  pushUnit(m,h,1,1);
  applyProne(h,m);
  ok(!isProne(h));
  pos(m,13);
  await pullToward(m,h,1,{auto:true});
  eq(h.c,11,'can still be pulled')
});
// Mount
scenario(4,'D2-PAL-ABL-03',async ({h,ref,eq,sword,rollAt,bonus,finish})=>{
  eq(h.stats.speed,ref.stats.speed+2);
  h.steps=2;
  eq(bonus(rollAt(sword)),0);
  h.steps=3;
  eq(bonus(rollAt(sword)),1);
  await finish();
  eq(bonus(rollAt(sword)),0)
});
// Healer's Touch
scenario(4,'DRU-ABL-08',async ({h,a,b,eq})=>{
  a.life=b.life=1;
  await studioHeal(h,a,1,'DRU-SPL-03');
  eq(effTough(a),a.stats.tough+1);
  await studioHeal(h,b,1,'DRU-SPL-03');
  eq(effTough(b),b.stats.tough)
});
// Last Rites
scenario(4,'D2-CLR-ABL-02',async ({h,a,b,eq})=>{
  a.life=b.life=0;
  await studioHeal(h,a,2,'D2-CLR-SPL-04');
  eq(a.life,3);
  await studioHeal(h,b,2,'D2-CLR-SPL-04');
  eq(b.life,2)
});
// Faithful
scenario(4,'D2-CLR-ABL-03',async ({h,a,b,d,pos,eq,res})=>{
  eq(res(h),0);
  pos(a,9);
  pos(b,10,7);
  pos(d,10,9);
  eq(res(h),2)
});
// Fleet-Footed
scenario(4,'ARC-ABL-07',async ({h,m,g,ok,eq,sword,rollAt})=>{
  h.quarry=m.id;
  await studioHit(h,rollAt(sword),m,1);
  ok(h.steps>0&&h.steps<=2);
  const n=h.steps;
  await studioHit(h,g.atk,m,1);
  eq(h.steps,n)
});
// Pathfinder
scenario(4,'D2-RNG-ABL-02',async ({h,a,g,pos,ok})=>{
  pos(a,9);
  g.terrain.set('9,7',{type:'difficult'});
  ok(reachable(a,1).has('9,7'));
  pos(h,14);
  ok(!reachable(a,1).has('9,7'))
});
// Close Quarters
scenario(4,'D2-RNG-ABL-03',async ({h,m,eq,sword,bow,rollAt})=>{
  h.quarry=m.id;
  eq(rollAt(sword).dmg,2);
  eq(rollAt(bow).dmg,1)
});
// Field Medic
scenario(4,'L1X-007',async ({h,a,id,pos,ok,eq})=>{
  a.life=0;
  ok(!activations(h,'turn').includes(id),'unavailable without patient');
  pos(a,9);
  await useActivation(h,id);
  eq(a.life,2);
  ok(!h.attacks.some(t=>t.kind==='normal'))
});
// Survival Instinct
scenario(4,'L1X-008',async ({h,eq})=>{
  h.life=2;
  eq(effTough(h),h.stats.tough+1);
  h.life=3;
  eq(effTough(h),h.stats.tough)
});
// Arcane Reservoir
scenario(4,'L1X-009',async ({h,ok,cast})=>{
  h.spells=['L1X-028'];
  await cast('L1X-028');
  ok(h.usedFight.has('reservoir')&&!h.spellDown.size);
  ok(canCast(h,'L1X-028'),'no extra cast')
});
// Protective Aura
scenario(4,'L1X-010',async ({h,a,b,id,pos,eq,res})=>{
  pos(a,9);
  pos(b,9,7);
  b.cards.abilities=[id];
  eq(res(a),1);
  pos(h,15);
  eq(res(a),1)
});
// Spellweaver
scenario(4,'L1X-011',async ({eq,magic,bonus,finish,sword,rollAt,h})=>{
  rollAt(sword);
  await finish();
  eq(bonus(magic()),1);
  await finish();
  eq(bonus(magic()),0);
  h.usedRound.clear();
  rollAt(sword);
  await finish();
  eq(consumeCheckBonus(h),1);
  eq(consumeCheckBonus(h),0)
});
// Planted Stance
scenario(4,'L1X-012',async ({h,a,c,pos,ok})=>{
  a.control='user';
  await endTurn();
  ok(h.fx.some(x=>x.planted));
  const from={c:h.c,r:h.r};
  pos(h,9);
  afterMove(h,from);
  ok(!h.fx.some(x=>x.planted))
});
// Anvil of Faith
scenario(4,'L1X-014',async ({h,a,id,eq})=>{
  a.life=0;
  await studioHeal(h,a,1,'D2-CLR-SPL-04');
  eq(effTough(a),a.stats.tough+1);
  eq(a.fx.find(x=>x.studio===id).until,'ownerNextTurn')
});

// Batch 5 — Equipment cards
// Boots of Flight
scenario(5,'DRU-EQP-05',async ({h,ref,ok,eq})=>{
  eq(effSpeed(h),ref.stats.speed+2);
  ok(isFlying(h));
  ok(reachable(h,2).has('12,8'))
});
// Ruby Ring
scenario(5,'WIZ-EQP-04',async ({h,ref,eq})=>{
  eq(h.maxLife,ref.maxLife+2);
  eq(h.life,h.maxLife)
});
// Warded Cape
scenario(5,'WIZ-EQP-06',async ({h,ref,eq})=>{
  eq(effTough(h),ref.stats.tough+2)
});
// Mana Charm
scenario(5,'WIZ-EQP-11',async ({h,m,ok,eq})=>{
  const parts=[];
  await offerManaCharm(m,parts);
  eq(parts[0][1],-1);
  ok(!h.reactionUsed,'printed passive');
  await offerManaCharm(m,parts);
  eq(parts.length,2)
});
// Glaive
scenario(5,'WAR-EQP-14',async ({h,m,id,pos,eq,rollAt,bonus})=>{
  eq(bonus(rollAt(id)),0);
  pos(m,12);
  const x=rollAt(id);
  eq(attackRange(h,x),2);
  eq(bonus(x),1)
});
// Kite Shield
scenario(5,'WAR-EQP-05',async ({h,a,pos,eq})=>{
  pos(a,9);
  eq(effTough(a),a.stats.tough+1);
  eq(effTough(h),h.stats.tough);
  pos(a,7);
  eq(effTough(a),a.stats.tough)
});
// War Hammer
scenario(5,'D2-WAR-EQP-03',async ({m,id,eq,rollAt,finish})=>{
  rollAt(id);
  await finish();
  eq(m.c,12)
});
// Battle Axe
scenario(5,'WAR-EQP-02',async ({h,id,eq,rollAt})=>{
  h.steps=1;
  eq(rollAt(id).dmg,1);
  h.steps=2;
  eq(rollAt(id).dmg,2)
});
// Hide Armor
scenario(5,'D2-BAR-EQP-02',async ({h,ref,eq,res})=>{
  eq(res(h),0);
  h.life--;
  eq(res(h),1);
  eq(effSpeed(h),ref.stats.speed+1)
});
// Throwing Hammer
scenario(5,'D2-BAR-EQP-03',async ({h,m,id,ok,eq,rollAt,finish})=>{
  eq(attackRange(h,rollAt(id)),4);
  await finish();
  eq(m.c,12);
  ok(!h.thrown[id])
});
// Longbow
scenario(5,'ARC-EQP-01',async ({h,m,g,id,pos,eq,rollAt})=>{
  eq(attackRange(h,rollAt(id)),10);
  const close=g.atk.atkTotal;
  pos(m,15);
  eq(rollAt(id).atkTotal,close+1)
});
// Crossbow
scenario(5,'D2-ARC-EQP-02',async ({h,id,ok,eq,rollAt,finish})=>{
  const x=rollAt(id);
  eq(attackRange(h,x),5);
  eq(x.dmg,2);
  await finish();
  ok(!usableW(h,id))
});
// Flickerguard Bracers
scenario(5,'WAR-EQP-15',async ({m,pos,eq,bow,rollAt,magic})=>{
  pos(m,12);
  eq(rollAt(bow).dmg,1);
  pos(m,13);
  eq(rollAt(bow).dmg,2);
  eq(magic().dmg,1)
});
// Twin Daggers
scenario(5,'ASN-EQP-01',async ({h,id,ok,eq,rollAt,finish})=>{
  rollAt(id);
  await finish();
  const t=h.attacks.find(x=>x.weaponOnly===id);
  ok(t&&t.mode.atk===-1);
  eq(weaponChoices(h,t)[0].v,id);
  eq(h.attacks.filter(x=>x.weaponOnly===id).length,1)
});
// Throwing Knives
scenario(5,'ASN-EQP-03',async ({h,id,ok,eq,rollAt,finish})=>{
  eq(attackRange(h,rollAt(id)),5);
  await finish();
  const t=h.attacks.find(x=>x.weaponOnly===id);
  ok(t&&t.mode.atk===-1&&!h.thrown[id]);
  eq(attackKind(t,id),'ranged')
});
// Smoke Cloak
scenario(5,'D2-ASN-EQP-03',async ({h,eq,incoming})=>{
  h.stats.tough=1;
  await incoming();
  eq(h.steps,1);
  await incoming();
  eq(h.steps,1)
});
// Crystal Staff
scenario(5,'WIZ-EQP-01',async ({eq,sword,rollAt,magic,bonus})=>{
  eq(bonus(magic()),1);
  eq(bonus(rollAt(sword)),0)
});
// Ember Wand
scenario(5,'WIZ-EQP-02',async ({m,eq,magic,finish})=>{
  eq(magic().dmg,1);
  m.life--;
  eq(magic().dmg,2);
  await finish();
  eq(magic().dmg,1)
});
// Bone Wand
scenario(5,'WIZ-EQP-03',async ({h,a,m,eq})=>{
  eq(resolveSpellSave(h,m,{d6:3}).res,m.stats.res-1);
  eq(resolveSpellSave(a,m,{d6:3}).res,m.stats.res)
});
// Mistletoe Sprig
scenario(5,'DRU-EQP-02',async ({h,a,b,eq})=>{
  h.casts=1;
  a.life=b.life=1;
  await studioHeal(h,a,1,'D2-CLR-SPL-02');
  await studioHeal(h,b,1,'D2-CLR-SPL-02');
  eq(a.life,3);
  eq(b.life,2)
});

// Batch 6 — Equipment cards
// Thorn Staff
scenario(6,'D2-DRU-EQP-02',async ({h,m,id,pos,eq,rollAt,finish})=>{
  pos(m,12);
  eq(attackRange(h,rollAt(id)),2);
  await finish();
  eq(m.c,11)
});
// Bark Armor
scenario(6,'D2-DRU-EQP-03',async ({h,pos,pet,eq})=>{
  const s=pet();
  eq(effTough(h),h.stats.tough+1);
  pos(s,15);
  eq(effTough(h),h.stats.tough)
});
// Silver Flute
scenario(6,'BRD-EQP-01',async ({h,g,ok,eq})=>{
  h.control='user';
  const cells=fluteCells(h);
  ok(cells.every(t=>dist(h,t)<=5));
  const dest=cells.find(x=>x.cost===5);
  const pending=useSilverFlute(h);
  await Promise.resolve();
  endPick('react',dest);
  await pending;
  eq(h.c,dest.c);
  eq(h.r,dest.r);
  g.round++;
  ok(fluteOnCooldown(h))
});
// War Drum
scenario(6,'D2-BRD-EQP-02',async ({h,a,b,pos,ok,start})=>{
  h.style='Bard';
  pos(a,5);
  pos(b,4);
  await start();
  ok(a.fx.some(x=>x.inspired));
  ok(!b.fx.some(x=>x.inspired))
});
// Fiddle Bow
scenario(6,'D2-BRD-EQP-03',async ({a,id,pos,eq,rollAt,finish})=>{
  pos(a,9);
  rollAt(id);
  await finish();
  eq(a.steps,1)
});
// Shield of Protection
scenario(6,'PAL-EQP-14',async ({h,a,pos,eq,incoming})=>{
  h.stats.tough=30;
  pos(a,9);
  a.life=1;
  await incoming();
  eq(a.life,2);
  await incoming();
  eq(a.life,2)
});
// Sunblade
scenario(6,'D2-PAL-EQP-02',async ({a,id,pos,eq,rollAt})=>{
  eq(rollAt(id).dmg,1);
  pos(a,12);
  a.life=1;
  eq(rollAt(id).dmg,2)
});
// Cavalry Lance
scenario(6,'D2-PAL-EQP-03',async ({h,g,id,eq,rollAt,bonus})=>{
  eq(attackRange(h,rollAt(id)),2);
  eq(bonus(g.atk),0);
  h.steps=2;
  eq(bonus(rollAt(id)),1)
});
// Temple Mace
scenario(6,'D2-CLR-EQP-01',async ({a,id,pos,eq,rollAt,bonus})=>{
  pos(a,9);
  eq(bonus(rollAt(id)),0);
  a.life=1;
  eq(bonus(rollAt(id)),1)
});
// Lifeward Pendant
scenario(6,'WIZ-EQP-08',async ({h,a,pos,ok,eq})=>{
  a.life=1;
  pos(a,6);
  await offerLifeward(a,1);
  eq(a.life,1);
  pos(a,7);
  await offerLifeward(a,1);
  eq(a.life,2);
  ok(h.reactionUsed)
});
// Censer
scenario(6,'D2-CLR-EQP-03',async ({h,eq})=>{
  eq(healingRange(h,'D2-CLR-SPL-01'),7);
  eq(healingRange(h,'D2-CLR-SPL-02'),2)
});
// Tracking Arrows
scenario(6,'RNG-EQP-11',async ({h,m,id,ok,eq,rollAt,finish})=>{
  eq(attackRange(h,rollAt(id)),6);
  await finish();
  hide(m);
  ok(!isHidden(m),'prevents hiding');
  m.fx.push({invisible:true});
  ok(!canSee(h,m),'not true sight')
});
// Javelin
scenario(6,'WAR-EQP-11',async ({h,m,id,ok,eq,rollAt,finish})=>{
  eq(attackRange(h,rollAt(id)),5);
  await finish();
  ok(isProne(m));
  m.fx=[];
  DICE.fn=()=>.35;
  rollAt(id);
  await finish();
  ok(!isProne(m))
});
// Trail Coat
scenario(6,'D2-RNG-EQP-03',async ({h,m,pos,eq,incoming})=>{
  h.stats.tough=3;
  pos(m,13);
  await incoming(false,3);
  eq(h.life,h.maxLife);
  pos(m,12);
  await incoming(false,3);
  eq(h.life,h.maxLife-1)
});
// Adventurer’s Satchel
scenario(6,'L1X-001',async ({h,ref,eq})=>{
  eq(h.picks.slots,ref.picks.slots+1);
  h.deck=Array(8).fill('FTR-PWR-02');
  refillPU(h);
  eq(h.hand.length,ref.picks.slots);
  draw(h,1);
  eq(h.hand.length,h.picks.slots)
});
// Cloak of Deflection
scenario(6,'L1X-002',async ({h,m,pos,eq,incoming})=>{
  pos(m,13);
  h.stats.tough=3;
  await incoming(false,3);
  eq(h.life,h.maxLife);
  await incoming(false,3,{spell:true});
  eq(h.life,h.maxLife-1)
});
// Sapphire Brooch
scenario(6,'L1X-003',async ({h,ref,eq})=>{
  eq(h.stats.res,ref.stats.res+1);
  eq(h.maxLife,ref.maxLife+1)
});
// Spellbound Quill
scenario(6,'L1X-004',async ({h,eq,magic})=>{
  eq(spellRangeOf(h,'WIZ-SPL-02'),7);
  eq(spellRangeOf(h,'PAL-SPL-03'),2);
  eq(attackRange(h,magic('WIZ-SPL-02')),7)
});
// Runestone Blade
scenario(6,'L1X-005',async ({h,id,eq,rollAt,bonus,finish,cast})=>{
  h.spells=['D2-UNI-SPL-01'];
  await cast(h.spells[0]);
  eq(bonus(rollAt(id)),1);
  await finish();
  eq(bonus(rollAt(id)),0)
});
// Dawn Censer
scenario(6,'L1X-006',async ({h,a,pos,eq})=>{
  a.life=1;
  pos(a,7);
  await studioHeal(h,a,1,'D2-CLR-SPL-01');
  eq(dist(a,h),2);
  eq(h.steps,1)
});

// Batch 7 — Power-up cards
// Hold the Line
scenario(7,'FTR-PWR-11',async ({h,m,c,ok,eq})=>{
  h.style='Archer';
  m.moveLeft=4;
  await resolveMoveReactions(m,{c:12,r:8});
  eq(m.moveLeft,0);
  ok(h.reactionUsed&&m.heldTheLine&&!m.attacked)
});
// Crucial Strike
scenario(7,'WAR-PWR-04',async ({h,g,eq,sword,gear,play})=>{
  gear(sword);
  g.atk=newAttack(h);
  await play();
  eq(g.atk.mods.atk,2);
  eq(newAttack(h).mods.atk,undefined)
});
// Power Hit
scenario(7,'FTR-PWR-02',async ({g,ok,eq,sword,rollAt,option,play})=>{
  ok(option().disabled);
  const v=rollAt(sword).dmg;
  await play();
  eq(g.atk.dmg,v+1)
});
// Brace
scenario(7,'FTR-PWR-08',async ({h,ok,eq,incoming})=>{
  h.stats.tough=1;
  await incoming();
  eq(h.life,h.maxLife);
  ok(h.reactionUsed)
});
// Speed Boost
scenario(7,'ARC-PWR-06',async ({h,eq,play})=>{
  const n=moveBudget(h);
  await play();
  eq(moveBudget(h),n+3);
  eq(effSpeed(h),h.stats.speed)
});
// Shove
scenario(7,'FTR-PWR-04',async ({h,m,pos,ok,eq,option,play,distanceChoice,id})=>{
  pos(m,12);
  ok(option().disabled);
  pos(m,11);
  await play();
  eq(m.c,13);
  pos(m,11);
  await distanceChoice(()=>studioPower(h,id,null,m),1);
  eq(m.c,12)
});
// Endurance
scenario(7,'WAR-PWR-09',async ({h,ok,eq,incoming})=>{
  h.life=1;
  h.stats.tough=1;
  await incoming();
  eq(h.life,1);
  ok(h.reactionUsed)
});
// Second Wind
scenario(7,'D2-UNI-PWR-07',async ({h,eq,play})=>{
  h.life=1;
  await play();
  eq(h.life,2)
});
// Cover Me
scenario(7,'D2-UNI-PWR-08',async ({h,a,pos,ok,eq,incoming})=>{
  pos(a,9);
  a.stats.tough=1;
  await incoming(false,4,{},a);
  eq(a.life,a.maxLife);
  ok(h.reactionUsed)
});
// Regroup
scenario(7,'D2-UNI-PWR-09',async ({a,pos,ok,option,play})=>{
  ok(option().disabled);
  pos(a,7);
  await play();
  ok(a.steps>0&&a.steps<=2)
});
// Try Again
scenario(7,'D2-UNI-PWR-10',async ({m,g,ok,eq,sword,rollAt,option,play})=>{
  ok(option().disabled);
  m.stats.tough=5;
  rollAt(sword,1);
  ok(!g.atk.hit);
  await play();
  eq(g.atk.d6,4);
  ok(g.atk.hit)
});
// Stand Up
scenario(7,'D2-UNI-PWR-11',async ({h,m,ok,eq,option,play})=>{
  ok(option().disabled);
  applyProne(h,m);
  await play();
  ok(!isProne(h));
  eq(h.steps,1);
  eq(h.moveLeft,effSpeed(h),'free stand restores speed')
});
// Trade Places
scenario(7,'D2-UNI-PWR-12',async ({h,a,pos,eq,play})=>{
  pos(a,9);
  await play();
  eq(h.c,9);
  eq(a.c,10)
});
// Taunt
scenario(7,'FTR-PWR-05',async ({h,a,m,pos,ok,eq,option,play})=>{
  pos(m,14);
  ok(option().disabled);
  pos(m,13);
  await play();
  eq(tauntTarget(m,[a,h]),h);
  m.turnCount++;
  expireEndOfTurn(m);
  ok(!tauntTarget(m,[a,h]))
});
// Shield Up
scenario(7,'FTR-PWR-03',async ({h,ok,eq,gear,incoming})=>{
  h.stats.tough=3;
  await incoming(true,3);
  eq(h.life,h.maxLife-1);
  gear('WAR-EQP-06');
  await incoming(true,4);
  eq(h.life,h.maxLife-1);
  ok(h.reactionUsed)
});
// Battle Cry
scenario(7,'FTR-PWR-09',async ({h,a,b,pos,ok,eq,play})=>{
  pos(a,7);
  await play();
  eq(fxSum(a,'atk'),1);
  eq(fxSum(b,'atk'),0);
  eq(fxSum(h,'atk'),1);
  ok(h.fx.some(x=>x.until==='endRound'))
});
// Second Strike
scenario(7,'FTR-PWR-10',async ({h,ok,eq,option,play})=>{
  ok(option().disabled);
  h.meleeThisTurn=true;
  await play();
  eq(h.attacks[0].mode.kind,'melee');
  eq(h.attacks.length,2)
});
// Sweeping Strike
scenario(7,'WAR-PWR-15',async ({h,foe,ok,eq,sword,gear,play})=>{
  gear(sword);
  foe(10,7);
  foe(9);
  foe(10,9);
  await play();
  eq(h.attacks.length,3);
  ok(h.attacks.every(t=>t.mode.distinct&&t.adjacentOnly))
});
// Charge
scenario(7,'WAR-PWR-16',async ({h,m,pos,eq,sword,gear,play})=>{
  pos(m,14);
  gear(sword);
  await play();
  eq(dist(h,m),1);
  eq(h.attacks[0].onlyTarget,m.id);
  eq(h.steps,3)
});
// Iron Grip
scenario(7,'WAR-PWR-07',async ({h,m,pos,ok,eq,play})=>{
  await play();
  eq(effSpeed(m),0);
  pos(h,8);
  releaseGrabs();
  ok(!m.fx.some(x=>x.grabbedBy))
});
// Reckless Blow
scenario(7,'D2-BAR-PWR-03',async ({h,m,g,eq,sword,gear,play})=>{
  gear(sword);
  g.atk=newAttack(h);
  await play();
  eq(g.atk.mods.atk,-1);
  Object.assign(g.atk,{target:m.id,d6:4});
  evalAttack();
  eq(g.atk.dmg,3)
});
// Finish the Job
scenario(7,'D2-BAR-PWR-04',async ({h,ok,option,play})=>{
  ok(option().disabled);
  h.meleeKill=true;
  await play();
  ok(h.attacks[0].mode.adjacentOnly&&!h.meleeKill)
});
// War Stomp
scenario(7,'D2-BAR-PWR-05',async ({m,foe,eq,play})=>{
  const x=foe(9),y=foe(15);
  await play();
  eq(m.c,12);
  eq(x.c,8);
  eq(y.c,15)
});
// Ranged Flurry
scenario(7,'ARC-PWR-01',async ({h,m,foe,ok,eq,bow,gear,option,play})=>{
  gear(bow);
  ok(option().disabled);
  h.rangedThisTurn=true;
  h.lastRangedTarget=m.id;
  foe(13);
  await play();
  eq(h.attacks[0].exclude[0],m.id);
  eq(h.attacks[0].mode.kind,'ranged')
});

// Batch 8 — Power-up cards
// Aimed Shot
scenario(8,'ARC-PWR-02',async ({h,g,eq,bow,gear,play})=>{
  gear(bow);
  g.atk=newAttack(h);
  await play();
  eq(g.atk.mods.atk,1);
  eq(attackRange(h,g.atk),7)
});
// Split Arrow
scenario(8,'D2-ARC-PWR-04',async ({m,foe,eq,bow,rollAt,finish,play})=>{
  const x=foe(12);
  rollAt(bow);
  await play();
  await finish();
  eq(x.life,39);
  eq(m.life,39)
});
// Backpedal
scenario(8,'D2-ARC-PWR-05',async ({h,m,pos,ok,option,play})=>{
  pos(m,12);
  ok(option().disabled);
  pos(m,11);
  await play();
  ok(h.steps>0&&h.steps<=2&&dist(m,h)>1)
});
// Vanish
scenario(8,'ASN-PWR-05',async ({h,ok,eq,option,play})=>{
  ok(option().disabled);
  h.attackedThisTurn=true;
  await play();
  ok(isHidden(h));
  eq(h.freeMove,2)
});
// An Opening
scenario(8,'ASN-PWR-04',async ({h,a,m,pos,ok,gear})=>{
  gear('WAR-EQP-14');
  pos(m,12);
  await offerAnOpeningReactions(m,a,true);
  ok(!h.reactionUsed,'adjacent only');
  pos(m,11);
  await offerAnOpeningReactions(m,a,true);
  ok(h.reactionUsed&&m.life<40)
});
// Sidestep
scenario(8,'FTR-PWR-06',async ({h,ok,eq,incoming})=>{
  h.stats.tough=1;
  await incoming();
  eq(h.life,h.maxLife);
  eq(h.steps,1);
  ok(h.reactionUsed)
});
// Expose Weakness
scenario(8,'D2-ASN-PWR-04',async ({m,eq,play})=>{
  await play();
  eq(effTough(m),m.stats.tough-1);
  eq(m.fx[0].until,'ownerNextTurn')
});
// Execute
scenario(8,'D2-ASN-PWR-05',async ({m,g,ok,eq,sword,rollAt,option,play})=>{
  rollAt(sword);
  ok(option().disabled);
  m.life=2;
  rollAt(sword);
  await play();
  eq(g.atk.dmg,2)
});
// Spell Power
scenario(8,'WIZ-PWR-01',async ({g,ok,eq,sword,rollAt,magic,option,play})=>{
  rollAt(sword);
  ok(option().disabled);
  magic();
  await play();
  eq(g.atk.dmg,3)
});
// Arcane Shield
scenario(8,'WIZ-PWR-04',async ({h,ok,eq,incoming})=>{
  h.stats.tough=1;
  await incoming(true,6);
  eq(h.life,h.maxLife);
  ok(h.reactionUsed)
});
// Focus
scenario(8,'WIZ-PWR-07',async ({h,eq,magic,bonus,play})=>{
  await play();
  const shot=magic();
  eq(bonus(shot,'Focus'),2);
  eq(attackRange(h,shot),6)
});
// Spell Recall
scenario(8,'WIZ-PWR-14',async ({h,ok,eq,option,play})=>{
  ok(option().disabled);
  h.spells=['L1X-028'];
  flipDown(h,h.spells[0]);
  h.castThisTurn=true;
  await play();
  eq(h.spellDown.size,0);
  ok(h.castThisTurn)
});
// Widen Spell
scenario(8,'D2-WIZ-PWR-05',async ({h,eq,play})=>{
  await play();
  eq(h.widen,'range');
  eq(spellRangeOf(h,'WIZ-SPL-02'),7)
});
// Nature's Blessing
scenario(8,'DRU-PWR-05',async ({h,a,b,pos,eq,play,pet,option,ok})=>{
  const stag=pet(12,8);
  const far=pet(13,8), fallen=pet(10,7);
  far.life=1;fallen.life=0;
  ok(option().disabled,'no wounds in range');
  stag.life=1;
  ok(!option().disabled,'Stag is the only wounded ally in range');
  h.life=a.life=b.life=1;
  pos(a,8);
  pos(b,7);
  await play();
  eq(h.life,2);
  eq(a.life,2);
  eq(b.life,1);eq(stag.life,2);eq(far.life,1);eq(fallen.life,0)
});
// Ironbark
scenario(8,'DRU-PWR-08',async ({h,a,pos,ok,eq,incoming})=>{
  a.stats.tough=1;
  pos(a,7);
  await incoming(false,4,{dmg:2},a);
  eq(a.life,a.maxLife);
  ok(h.reactionUsed)
});
// Natural Movement
scenario(8,'DRU-PWR-14',async ({h,id,ok,play})=>{
  ok(powerCells(h,id).some(x=>x.c===12&&x.r===8));
  ok(!powerCells(h,id).some(x=>x.c===11&&x.r===8));
  await play();
  ok(h.steps>0&&h.steps<=4)
});
// Sic ’Em
scenario(8,'D2-DRU-PWR-04',async ({m,pet,ok,eq,option,play})=>{
  ok(option().disabled);
  pet(12,8);
  await play();
  eq(m.life,39)
});
// Regrow
scenario(8,'D2-DRU-PWR-05',async ({h,pet,ok,eq,play})=>{
  const s=pet();
  s.life=0;
  s.dead=true;
  await play();
  eq(s.life,1);
  ok(!s.dead&&adjacent(h,s))
});
// Cutting Words
scenario(8,'BRD-PWR-01',async ({h,a,m,pos,ok,eq})=>{
  pos(m,15);
  const parts=[];
  await offerCuttingWords(m,parts,{target:a});
  eq(parts[0][1],-2);
  ok(h.reactionUsed)
});
// Encouraging Verse
scenario(8,'BRD-PWR-03',async ({a,pos,eq,play})=>{
  pos(a,6);
  a.life=1;
  await play();
  eq(a.life,2);
  eq(effTough(a),a.stats.tough+1)
});
// Change Tempo
scenario(8,'D2-BRD-PWR-03',async ({a,b,pos,ok,eq,option,play})=>{
  ok(option().disabled);
  pos(a,7);
  pos(b,6);
  await play();
  eq(a.c,6);
  eq(b.c,7)
});
// Rousing Chorus
scenario(8,'D2-BRD-PWR-04',async ({a,b,pos,ok,play})=>{
  pos(a,7);
  pos(b,6);
  await play();
  ok(a.fx.some(x=>x.inspired));
  ok(!b.fx.some(x=>x.inspired))
});
// Perfect Timing
scenario(8,'D2-BRD-PWR-05',async ({h,a,m,g,id,pos,ok,sword,gear})=>{
  a.hand=[id];
  h.hand=[];
  pos(a,6);
  gear(sword);
  m.stats.tough=6;
  g.atk=newAttack(h);
  g.atk.target=m.id;
  let rolls=[0,.9];
  DICE.fn=()=>rolls.shift()??.9;
  await rollHeroAttack();
  ok(a.reactionUsed&&g.atk.hit)
});
// Lay on Hands
scenario(8,'D2-PAL-PWR-01',async ({h,a,pos,eq,play})=>{
  pos(a,9);
  a.life=1;
  await play();
  eq(a.life,3);
  eq(h.life,h.maxLife)
});

// Batch 9 — Power-up cards
// Challenge
scenario(9,'D2-PAL-PWR-02',async ({h,a,eq,incoming,play})=>{
  await play();
  a.stats.tough=h.stats.tough=3;
  await incoming(true,4,{},a);
  eq(a.life,a.maxLife);
  await incoming(true,3);
  eq(h.life,h.maxLife-1)
});
// Last Light
scenario(9,'D2-PAL-PWR-03',async ({h,a,pos,ok,eq,incoming})=>{
  pos(a,9);
  a.stats.tough=1;
  a.life=1;
  await incoming(false,4,{},a);
  eq(a.life,1);
  ok(h.reactionUsed)
});
// Shield Rush
scenario(9,'D2-PAL-PWR-04',async ({h,m,pos,eq,play})=>{
  pos(m,13);
  await play();
  eq(h.steps,2);
  eq(m.c,15)
});
// Judgment
scenario(9,'D2-PAL-PWR-05',async ({h,a,m,pos,ok,eq,incoming})=>{
  pos(a,9);
  a.stats.tough=1;
  await incoming(false,4,{},a);
  eq(m.life,39);
  ok(h.reactionUsed)
});
// Triage
scenario(9,'D2-CLR-PWR-01',async ({h,a,pos,eq,play})=>{
  pos(a,6);
  a.life=1;
  await play();
  eq(h.steps,3);
  eq(a.life,2)
});
// Absolve
scenario(9,'D2-CLR-PWR-02',async ({id,ok,a,pos,eq,play,h})=>{
  pos(a,6);
  a.fx=[{prone:true},{speed:-2},{tough:1}];
  await play();
  eq(a.fx.length,1);
  eq(effSpeed(a),a.stats.speed);
  h.moveLeft=effSpeed(h);
  applyProne(h,a);
  const prior=h.moveLeft;
  await studioPower(h,id,null,h);
  ok(h.moveLeft>prior,"restore remaining movement")
});
// Shared Burden
scenario(9,'D2-CLR-PWR-03',async ({h,a,pos,eq,play})=>{
  h.life=2;
  pos(a,6);
  a.life=1;
  await play();
  eq(h.life,1);
  eq(a.life,2)
});
// Divine Favor
scenario(9,'D2-CLR-PWR-04',async ({h,a,pos,ok})=>{
  pos(a,6);
  const save=await heroSave(null,a,{dc:a.stats.res+3,d6:1});
  ok(save.ok&&h.reactionUsed)
});
// Reprieve
scenario(9,'D2-CLR-PWR-05',async ({h,a,pos,ok,eq,incoming})=>{
  pos(a,7);
  await incoming(false,6,{},a);
  eq(a.life,a.maxLife);
  ok(h.reactionUsed)
});
// Pursuit
scenario(9,'D2-RNG-PWR-01',async ({h,m,pos,eq,play})=>{
  h.quarry=m.id;
  pos(m,16);
  await play();
  eq(h.steps,4);
  eq(dist(h,m),2)
});
// Snare
scenario(9,'D2-RNG-PWR-02',async ({h,m,pos,ok,eq,option,play})=>{
  h.quarry=m.id;
  pos(m,15);
  ok(option().disabled);
  pos(m,14);
  await play();
  eq(effSpeed(m),0);
  eq(m.fx[0].until,'bearerEndNextTurn')
});
// Call the Hunt
scenario(9,'D2-RNG-PWR-03',async ({h,a,m,ok,play})=>{
  h.quarry=m.id;
  await play();
  ok(a.fx.some(x=>x.huntTarget===m.id));
  ok(!h.fx.some(x=>x.huntTarget))
});
// Parting Shot
scenario(9,'D2-RNG-PWR-04',async ({h,m,eq,bow,gear,play})=>{
  gear(bow);
  h.quarry=m.id;
  await play();
  eq(h.steps,2);
  eq(dist(h,m),3);
  eq(h.attacks[0].onlyTarget,m.id);
  eq(h.attacks[0].mode.kind,'ranged')
});
// Switch Prey
scenario(9,'D2-RNG-PWR-05',async ({h,m,ok,eq,sword,gear,option,play})=>{
  h.quarryKill=true;
  ok(option().disabled,'needs weapon');
  gear(sword);
  await play();
  eq(h.quarry,m.id);
  eq(h.attacks[0].onlyTarget,m.id)
});
// Fortune’s Favor
scenario(9,'L1X-015',async ({g,ok,eq,sword,rollAt,option,play})=>{
  rollAt('',1);
  ok(option().disabled,'no unarmed reroll');
  rollAt(sword,1);
  await play();
  eq(g.atk.d6,4)
});
// Catch Your Breath
scenario(9,'L1X-016',async ({h,eq,play})=>{
  h.life=1;
  h.deck=['FTR-PWR-02'];
  await play();
  eq(h.life,2);
  eq(h.hand[0],'FTR-PWR-02')
});
// Reposition
scenario(9,'L1X-017',async ({h,ok,eq,play})=>{
  const v=h.moveLeft;
  await play();
  eq(h.moveLeft,v);
  ok(h.steps>0&&h.steps<=3)
});
// Arcane Surge
scenario(9,'L1X-018',async ({h,eq,play})=>{
  await play();
  eq(spellRangeOf(h,'WIZ-SPL-02'),8);
  eq(spellRangeOf(h,'PAL-SPL-03'),2)
});
// Mana Barrier
scenario(9,'L1X-019',async ({h,ok,eq,incoming})=>{
  h.stats.tough=1;
  await incoming();
  eq(h.life,h.maxLife);
  ok(h.reactionUsed)
});
// Spell Echo
scenario(9,'L1X-020',async ({h,ok,eq,option,play})=>{
  h.deck=['FTR-PWR-02','ARC-PWR-02'];
  ok(option().disabled);
  h.castThisTurn=true;
  await play();
  eq(h.hand.length,1);
  eq(h.discard.length,2);
  eq(h.deck.length,0)
});
// Force Pulse
scenario(9,'L1X-021',async ({pos,m,foe,eq,play,distanceChoice,h,id})=>{
  const block=foe(12);
  await play();
  eq(m.c,11);
  eq(m.r,8);
  eq(block.c,12);
  pos(block,17);
  await distanceChoice(()=>studioPower(h,id),1);
  eq(m.c,12)
});
// One More Verse
scenario(9,'L1X-023',async ({a,pos,eq,play})=>{
  pos(a,6);
  a.hand=['FTR-PWR-02'];
  a.deck=['FTR-PWR-08','ARC-PWR-02'];
  await play();
  eq(a.hand.length,2);
  eq(a.discard[0],'FTR-PWR-02')
});
// Crow Council
scenario(9,'L1X-025',async ({h,m,g,ok,play})=>{
  m.la={};
  g.laPool=1;
  ok(laAvailable(m));
  await play();
  ok(!laAvailable(m));
  expireEndOfTurn(h);
  ok(laAvailable(m))
});
// Bell of Mercy
scenario(9,'L1X-026',async ({h,a,pos,eq,play})=>{
  a.life=0;
  pos(a,6);
  await play();
  eq(h.steps,3);
  eq(a.life,1)
});

// Batch 10 — Spell cards
// Arcane Bolt
scenario(10,'WIZ-SPL-24',async ({shot,h,m,pos,eq,cast,gear,id})=>{
  pos(m,15);
  await cast();
  const x=shot();
  eq(attackRange(h,x),5);
  eq(x.dmg,2);
  eq(x.atkTotal,h.stats.atk+1);
  gear("L1X-004");
  h.surge=true;
  eq(spellRangeOf(h,id),9,"spell range cap");
  x.tok.mode.surge=3;
  h.surge=false;
  eq(attackRange(h,x),9)
});
// Spark
scenario(10,'D2-UNI-SPL-01',async ({shot,h,m,id,pos,ok,eq,finish,cast})=>{
  pos(m,15);
  ok(canCast(h,id));
  pos(m,14);
  await cast();
  eq(shot().dmg,1);
  await finish();
  eq(m.life,39)
});
// Lantern
scenario(10,'D2-UNI-SPL-02',async ({a,m,pos,foe,ok,cast,start})=>{
  pos(m,13);
  const x=foe(14);
  m.fx=[{hidden:true}];
  x.fx=[{invisible:true}];
  await cast();
  ok(canSee(a,m)&&!canSee(a,x));
  await start();
  ok(!canSee(a,m))
});
// Feather Step
scenario(10,'D2-UNI-SPL-03',async ({h,ok,cast})=>{
  await cast();
  ok(h.steps>0&&h.steps<=2);
  ok(!h.reactionUsed)
});
// Ward
scenario(10,'D2-UNI-SPL-04',async ({a,pos,eq,cast,start})=>{
  pos(a,7);
  a.life=1;
  await cast();
  eq(effTough(a),a.stats.tough+1);
  await start();
  eq(effTough(a),a.stats.tough)
});
// Magic Missile
scenario(10,'WIZ-SPL-01',async ({m,g,pos,ok,eq,cast})=>{
  pos(m,13);
  m.stats.tough=90;
  await cast();
  eq(m.life,39);
  ok(!g.atk)
});
// Fire Bolt
scenario(10,'WIZ-SPL-02',async ({shot,m,pos,eq,finish,cast})=>{
  pos(m,15);
  await cast();
  eq(shot().dmg,2);
  await finish();
  eq(m.life,38)
});
// Fireball
scenario(10,'D2-WIZ-SPL-03',async ({a,b,m,pos,eq,cast})=>{
  pos(m,13);
  pos(a,14);
  pos(b,16);
  await cast();
  eq(m.life,38);
  eq(a.life,a.maxLife-2);
  eq(b.life,b.maxLife)
});
// Misty Step
scenario(10,'WIZ-SPL-07',async ({h,f,ok,eq,cast})=>{
  await cast();
  ok(h.steps>0&&h.steps<=4);
  eq(f.spell.on,'adjacent')
});
// Thorn Whip
scenario(10,'DRU-SPL-01',async ({shot,m,pos,eq,finish,cast,distanceChoice,h})=>{
  pos(m,16);
  await cast();
  eq(shot().dmg,0);
  await finish();
  eq(m.c,13);
  eq(m.life,40);
  pos(m,14);
  await distanceChoice(()=>studioHit(h,{tok:{mode:{card:'DRU-SPL-01'}},dmgParts:[]},m,0),1);
  eq(m.c,13)
});
// Entangle
scenario(10,'DRU-SPL-02',async ({m,pos,foe,ok,eq,cast})=>{
  pos(m,13);
  m.stats.res=-20;
  const x=foe(14);
  x.stats.res=20;
  await cast();
  eq(effSpeed(m),0);
  ok(effSpeed(x)>0)
});
// Cure Wounds
scenario(10,'DRU-SPL-03',async ({h,a,pos,eq,cast})=>{
  pos(a,9);
  a.life=1;
  h.life=h.maxLife;
  await cast();
  eq(a.life,3)
});
// Floating Mote
scenario(10,'DRU-SPL-21',async ({shot,h,m,pos,eq,cast})=>{
  pos(m,15);
  await cast();
  const x=shot();
  eq(x.atkTotal,h.stats.atk+1);
  eq(x.dmg,1)
});
// Vicious Mockery
scenario(10,'BRD-SPL-01',async ({m,eq,incoming,cast})=>{
  m.stats.res=-20;
  await cast();
  eq(m.life,39);
  eq(fxSum(m,'atk'),-1);
  await incoming();
  eq(fxSum(m,'atk'),0)
});
// Daze
scenario(10,'WIZ-SPL-09',async ({h,m,ok,eq,cast})=>{
  m.stats.res=-20;
  await cast();
  ok(m.skipNextAttack);
  const life=h.life;
  await monsterAttack(m,h,{melee:true,dmg:2,name:'Hit'});
  eq(h.life,life);
  ok(!m.skipNextAttack)
});
// Piper’s Call
scenario(10,'D2-BRD-SPL-03',async ({h,id,distanceChoice,m,pos,eq,cast})=>{
  pos(m,14);
  m.stats.res=-20;
  await cast();
  eq(m.c,12);
  pos(m,14);
  const again=await studioPlan(h,id);
  await distanceChoice(again,1);
  eq(m.c,13)
});
// Lullaby
scenario(10,'D2-BRD-SPL-04',async ({m,foe,ok,cast,start})=>{
  m.stats.res=-20;
  const x=foe(12);
  await cast();
  ok(m.fx.some(t=>t.silenced)&&!x.fx.some(t=>t.silenced));
  await start();
  ok(!m.fx.some(t=>t.silenced))
});
// Divine Smite
scenario(10,'PAL-SPL-01',async ({eq,sword,rollAt,finish,cast})=>{
  await cast();
  eq(rollAt(sword).dmg,3);
  await finish();
  eq(rollAt(sword).dmg,1)
});
// Bless
scenario(10,'PAL-SPL-03',async ({h,a,b,pos,eq,cast,start})=>{
  pos(a,8);
  pos(b,7);
  await cast();
  eq(fxSum(h,'atk'),1);
  eq(fxSum(a,'atk'),1);
  eq(fxSum(b,'atk'),0);
  await start();
  eq(fxSum(a,'atk'),0)
});
// Sanctuary
scenario(10,'D2-PAL-SPL-03',async ({h,a,pos,eq,cast})=>{
  pos(a,9);
  await cast();
  eq(effTough(a),a.stats.tough+2);
  eq(effTough(h),h.stats.tough)
});
// Dawn Burst
scenario(10,'D2-PAL-SPL-04',async ({m,foe,eq,cast})=>{
  m.stats.res=-20;
  const x=foe(9);
  x.stats.res=30;
  await cast();
  eq(m.life,39);
  eq(x.life,40)
});

// Batch 11 — Spell cards
// Healing Word
scenario(11,'D2-CLR-SPL-01',async ({a,pos,eq,cast})=>{
  pos(a,5);
  a.life=1;
  await cast();
  eq(a.life,2)
});
// Mass Healing
scenario(11,'D2-CLR-SPL-02',async ({h,a,b,pos,eq,cast})=>{
  h.life=a.life=b.life=1;
  pos(a,8);
  pos(b,7);
  await cast();
  eq(h.life,2);
  eq(a.life,2);
  eq(b.life,1)
});
// Restore
scenario(11,'D2-CLR-SPL-04',async ({a,pos,ok,eq,cast})=>{
  pos(a,7);
  a.life=0;
  await cast();
  eq(a.life,2);
  ok(!isDownHero(a))
});
// Hunter's Mark
scenario(11,'RNG-SPL-01',async ({h,m,eq,bow,rollAt,finish,cast})=>{
  h.quarry=m.id;
  await cast();
  eq(rollAt().dmg,1);
  eq(rollAt(bow).dmg,3);
  await finish();
  eq(rollAt(bow).dmg,1)
});
// Archer's Step
scenario(11,'RNG-SPL-11',async ({shot,h,id,ok,eq,bow,gear,cast})=>{
  ok(canCast(h,id));
  gear(bow);
  await cast();
  ok(h.steps>0&&h.steps<=3);
  const x=shot();
  eq(x.kind,'ranged');
  eq(x.weapon,bow)
});
// Briar Trap
scenario(11,'D2-RNG-SPL-03',async ({m,foe,eq,cast})=>{
  m.stats.res=-20;
  const y=foe(12);
  y.stats.res=20;
  await cast();
  eq(m.life,39);
  eq(y.life,40)
});
// Hawk Eye
scenario(11,'D2-RNG-SPL-04',async ({a,m,pos,ok,eq,bow,rollAt,bonus,finish,cast})=>{
  m.fx=[{hidden:true}];
  pos(m,15);
  await cast();
  ok(canSee(a,m));
  eq(bonus(rollAt(bow)),2);
  await finish();
  eq(bonus(rollAt(bow)),0)
});
// Briar Ring
scenario(11,'L1X-029',async ({h,m,pos,foe,ok,eq,cast})=>{
  pos(m,14);
  await cast();
  const z=h.fx.find(x=>x.zone).zone;
  ok(!occupied(z.c,z.r));
  const [p,q]=neighbors(z.c,z.r).filter(t=>!occupied(t.c,t.r));
  walkNpc(m,[p,q]);
  eq(m.life,39);
  const other=foe(17);
  other.life=40;
  walkNpc(other,[p]);
  eq(other.life,39)
});
// Hart of the Glade
scenario(11,'L1X-030',async ({h,a,pos,ok,eq,cast})=>{
  pos(a,7);
  a.life=1;
  await cast();
  ok(a.steps>0&&a.steps<=2);
  eq(dist(a,h),1);
  eq(a.life,2)
});
// Piper’s March
scenario(11,'L1X-031',async ({a,b,d,pos,eq,cast})=>{
  pos(a,7);
  pos(b,6);
  pos(d,9);
  await cast();
  eq([a,b,d].filter(t=>t.steps>0&&t.steps<=2).length,2)
});
// Stinging Refrain
scenario(11,'L1X-032',async ({m,ok,eq,cast,start})=>{
  m.stats.res=-20;
  m.stats.tough=5;
  await cast();
  eq(effTough(m),4);
  ok(m.fx.some(x=>x.silenced));
  await start();
  eq(effTough(m),5)
});
// Song of Home
scenario(11,'L1X-034',async ({a,m,g,c,pos,ok,eq,cast})=>{
  pos(a,7);
  a.life=1;
  await cast();
  eq(a.life,2);
  ok(a.fx.some(x=>x.song&&x.until==='bearerEndNextTurn'));
  g.turn=1;
  const x=newAttack(a);
  x.target=m.id;
  ok(attackParts(a,x).some(([k,v])=>k===c.name&&v===1))
});
// Sunward Guard
scenario(11,'L1X-035',async ({h,a,id,pos,ok,eq,incoming,m})=>{
  pos(a,9);
  a.stats.tough=1;
  const v=h.life;
  await incoming(false,4,{dmg:2},a);
  eq(h.life,v-1);
  eq(a.life,a.maxLife);
  ok(h.reactionUsed&&h.spellDown.has(id));
  ok(!h.attacks.some(x=>x.kind==="extra"))
});
// Oathchain
scenario(11,'L1X-036',async ({a,m,pos,eq,cast,distanceChoice,h,id})=>{
  pos(m,14);
  pos(a,12);
  m.stats.res=-20;
  await cast();
  eq(m.c,13);
  eq(m.r,8);
  pos(a,6);
  pos(m,14);
  const again=await studioPlan(h,id);
  await distanceChoice(again,1);
  eq(m.c,13)
});
// Banner of Dawn
scenario(11,'L1X-037',async ({h,a,m,pos,eq,cast})=>{
  pos(a,8);
  await cast();
  pushUnit(m,a,2,1);
  eq(a.c,8);
  pos(m,15);
  pushUnit(m,h,2,-1);
  eq(h.c,10)
});
// Bramble Snare
scenario(11,'L1X-038',async ({h,m,c,pos,ok,eq,cast})=>{
  pos(m,14);
  await cast();
  const z=h.fx.find(x=>x.zone).zone;
  ok(!occupied(z.c,z.r));
  m.moveLeft=4;
  walkNpc(m,[z,{c:16,r:8}]);
  eq(m.life,39);
  eq(m.moveLeft,0);
  eq(m.c,z.c);
  ok(!h.fx.some(x=>x.zone));
  eq(walkNpc(m,[{c:17,r:8}]),0)
});
// Read the Trail
scenario(11,'L1X-040',async ({h,m,pos,eq,bow,rollAt,bonus,finish,cast})=>{
  pos(m,16);
  await cast();
  eq(dist(m,h),3);
  eq(bonus(rollAt(bow)),1);
  await finish();
  eq(bonus(rollAt(bow)),0)
});
// Split Volley
scenario(11,'L1X-041',async ({shot,h,m,id,foe,ok,eq,bow,gear,finish,cast})=>{
  gear(bow);
  ok(canCast(h,id));
  const x=foe(13);
  await cast();
  eq(h.attacks.length,2);
  eq(shot(m,6).dmg,1);
  await finish();
  const next=newAttack(h);
  ok(targetCheck(h,next,m));
  ok(!targetCheck(h,next,x));
  eq(shot(x).dmg,1);
  await finish();
  eq(x.life,39)
});
// Ember of Life
scenario(11,'L1X-042',async ({h,a,id,pos,eq,cast})=>{
  pos(a,7);
  a.life=0;
  await cast();
  eq(a.life,1);
  const apply=await studioPlan(h,id);
  await apply();
  eq(a.life,3)
});
// Break the Bonds
scenario(11,'L1X-043',async ({h,a,id,pos,ok,eq,cast,b})=>{
  pos(a,7);
  ok(!await studioPlan(h,id),'requires a removable effect');
  a.fx=[{speedZero:true},{tough:1}];
  await cast();
  eq(a.fx.length,1);
  eq(a.steps,1);
  pos(b,8);
  b.fx=[{speedZero:true},{prone:true}];
  const again=await studioPlan(h,id);
  await again();
  eq(b.fx.length,1)
});
// Last Vigil
scenario(11,'L1X-045',async ({h,ok,eq,cast})=>{
  h.life=1;
  await cast();
  eq(damage(h,2),0);
  eq(h.life,1);
  ok(!h.fx.some(x=>x.vigil));
  eq(damage(h,1),1)
});

// Combined effects exercise the same paths as individual cards.
window.checkInteractions = () => {
  cases.clear();
  window.caseIDs={};
  scenario('combos','WAR-PWR-09',async ({h,a,incoming,ok,eq,id})=>{
    h.life=h.stats.tough=1;
    studioBuff(a,h,'L1X-045',{vigil:true});
    await incoming();
    eq(h.life,1);
    ok(!h.reactionUsed && h.hand.includes(id),'spent Endurance before Last Vigil');
    ok(!h.fx.some(x=>x.vigil));
    await incoming();
    ok(h.reactionUsed && h.life===1);
  });
  scenario('combos','L1X-028',({h,a,id,eq,g,ok})=>{
    h.stats.speed=6;
    h.moveLeft=effSpeed(h)-1;
    const before=h.moveLeft;
    for(let i=0;i<2;i++){
      studioBuff(a,h,id,{speed:-2},'bearerEndNextTurn');
      eq(h.moveLeft,before-2,'slow refresh');
    }
    ok(g.log.some(l=>l.b?.includes(h.name)&&l.b.includes(CARD[id].name)));
  });
  scenario('combos','D2-UNI-EQP-07',({h,a,eq,ok,g})=>{
    h.life=2;
    studioBuff(a,h,'L1X-045',{vigil:true});
    damage(h,2,{crit:true});
    eq(h.life,1);
    ok(h.fx.some(f=>f.vigil));
    ok(g.log[0].b.includes('1 damage') && g.log[0].msg.includes('Padded Vest'));
    damage(h,1);
    eq(h.life,1);
    ok(!h.fx.some(f=>f.vigil));
  });
  scenario('combos','D2-CLR-ABL-02',async ({h,a,b,eq})=>{
    h.style='Cleric';
    h.cards.abilities.push('L1X-014');
    a.life=b.life=0;
    await studioHeal(h,a,1,'D2-UNI-EQP-12',false);
    eq(a.life,2);
    eq(effTough(a),a.stats.tough+1);
    await studioHeal(h,b,1,'D2-CLR-SPL-02');
    eq(b.life,1);
    eq(effTough(b),b.stats.tough);
  });
  scenario('combos','L1X-045',async ({h,a,eq,incoming,ok})=>{
    h.life=2;
    h.stats.tough=1;
    h.cards.equipment.push('D2-UNI-EQP-07');
    studioBuff(a,h,'L1X-045',{vigil:true});
    await incoming(true,4,{dmg:2});
    eq(h.life,1);
    ok(h.fx.some(x=>x.vigil));
    await incoming();
    eq(h.life,1);
    ok(!h.fx.some(x=>x.vigil));
  });
};
