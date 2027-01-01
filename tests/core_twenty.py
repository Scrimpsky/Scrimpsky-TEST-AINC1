"""Exercise the 12 shared equipment cards and eight abilities in the Studio set."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--no-sandbox'])
    page = browser.new_page(viewport={'width':1440,'height':820})
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(Path('index.html').resolve().as_uri())
    result = page.evaluate("""async()=>{
      window.__TEST_PACE='test';
      const A=__AI,T=A.t,S=A.store;
      S.current='Aslan';
      S.characters=['Warrior','Wizard'].map((style,i)=>({
        id:'hero'+i,style,name:style,owner:S.current,level:1,
        classCard:(i?'WIZ':'WAR')+'-CLS-01',equipment:[],abilities:[],powerups:[],spells:[]
      }));
      S.seats=S.characters.map(c=>c.id);
      A.mp.startTable();
      const g=A.G,[h,ally]=g.heroes,m=g.monsters[0];
      Object.assign(g,{turn:0,order:[h.id,ally.id,m.id],phase:'battle',round:1,monsters:[m],terrain:new Map()});
      Object.assign(h,{r:8,c:10,control:'npc',attacks:[{kind:'normal',uid:'1'}],hand:[],acts:[]});
      Object.assign(ally,{r:8,c:5,hand:[]});
      Object.assign(m,{r:8,c:13,life:50,maxLife:50,fx:[],abilities:[],kind:'Test'});
      m.stats={...m.stats,atk:0,tough:1};
      A.mp.DICE.fn=()=>0.55;
      const failures=[],seen=new Set();
      function check(id,condition,reason){
        seen.add(id);
        if(!condition) failures.push(A.CARD[id].name+' / '+reason);
      }
      const equip=(...ids)=>{
        h.cards={equipment:ids.filter(i=>A.CARD[i].type==='Equipment'),abilities:ids.filter(i=>A.CARD[i].type==='Ability')};
      };
      const create=(...ids)=>{
        equip(...ids);
        return A.t114.makeHero({...S.characters[0],...h.cards},0);
      };
      const base=create();
      for(const [id,stat,n] of [
        ['WAR-EQP-04','tough',1],['WAR-EQP-04','speed',-1],['WAR-EQP-08','speed',2],
        ['WAR-EQP-13','life',1],['WIZ-ABL-05','life',1],['WAR-ABL-03','tough',1],
        ['D2-UNI-ABL-03','speed',1],['D2-UNI-ABL-04','res',1]
      ]){
        const built=create(id);
        check(id,built.stats[stat]===base.stats[stat]+n,stat);
        if(stat==='life')check(id,built.life===built.maxLife&&built.life===base.life+1,'starting health');
        if(stat==='res')check(id,T.resolveSpellSave(null,built,{d6:2,dc:3+base.stats.res}).ok,'save');
      }
      const attack=(weapon='',kind='melee')=>({...T.newAttack(h),weapon,kind,target:m.id});
      const bonus=(a,name)=>T.attackParts(h,a).some(([k,v])=>k===name&&v===1);
      const finish=async a=>{
        g.atk={...a,d6:4}; T.evalAttack();
        if(!g.atk.hit)throw Error('fixture missed');
        await A.mp.MP_ACTIONS.finishAttack(true);
        h.attacks=[{kind:'normal',uid:'next'}];g.atk=null;
      };
      equip('WAR-EQP-01');
      check('WAR-EQP-01',bonus(attack('WAR-EQP-01'),'Longsword')&&!bonus(attack(),'Longsword'),'only sword');
      equip('RNG-EQP-03');
      const axe=attack('RNG-EQP-03|throw','ranged');
      m.c=14;
      check('RNG-EQP-03',T.attackRange(h,axe)===4&&T.attackRange(h,attack('RNG-EQP-03'))===1,'throw and melee');
      await finish(axe);
      check('RNG-EQP-03',!h.thrown['RNG-EQP-03']&&T.weaponChoices(h,h.attacks[0]).some(o=>o.v===axe.weapon),'no pickup');
      equip('ARC-EQP-02');
      const bow=attack('ARC-EQP-02','ranged');
      check('ARC-EQP-02',T.attackRange(h,bow)===5&&bonus(bow,'Shortbow'),'range and open space');
      m.c=11;
      check('ARC-EQP-02',!bonus(bow,'Shortbow'),'engaged');
      equip('D2-UNI-EQP-04');
      const spear=attack('D2-UNI-EQP-04');
      check('D2-UNI-EQP-04',T.attackRange(h,spear)===2&&T.attackRange(h,attack())===1,'reach');
      equip('D2-UNI-ABL-05');
      check('D2-UNI-ABL-05',bonus(attack(),'Sure Strike')&&!bonus(attack('WAR-EQP-01'),'Sure Strike'),'unarmed only');
      await finish(attack());
      check('D2-UNI-ABL-05',!bonus(attack(),'Sure Strike'),'first only');
      equip('D2-UNI-ABL-07');
      check('D2-UNI-ABL-07',!bonus(attack(),'Teamwork'),'alone');
      ally.c=12;
      check('D2-UNI-ABL-07',bonus(attack(),'Teamwork'),'ally adjacent to target');
      ally.c=5;m.c=13;
      equip('D2-UNI-ABL-08');
      g.terrain.set('11,8',{type:'difficult'});
      check('D2-UNI-ABL-08',T.reachable(h,1).get('11,8')===1,'terrain discount');
      equip();
      check('D2-UNI-ABL-08',!T.reachable(h,1).has('11,8'),'normal cost');
      g.terrain.clear();
      equip('WAR-ABL-11');
      T.applyProne(h,m);A.t114.pushUnit(m,h,1,1);
      check('WAR-ABL-11',!T.isProne(h)&&h.c===10,'push and prone');
      await T.pullToward(m,h,1,{auto:true});
      check('WAR-ABL-11',h.c===11,'pull remains legal');h.c=10;
      const quick='D2-UNI-ABL-03',flask='D2-UNI-EQP-12',coin='D2-UNI-EQP-11';
      equip(quick);
      h.moveLeft=T.effSpeed(h);T.applyProne(h,m);
      await T.useActivation(h,quick);
      check(quick,!T.isProne(h)&&h.moveLeft===T.effSpeed(h)&&h.attacks.length===1,'free stand');
      T.applyProne(h,m);
      check(quick,!T.activations(h,'turn').includes(quick),'once');h.fx=[];
      equip(flask);ally.life=1;
      check(flask,!T.activations(h,'turn').includes(flask),'no patient in reach');
      ally.c=11;
      await T.useActivation(h,flask);
      check(flask,ally.life===2&&!T.activations(h,'turn').includes(flask)&&h.attacks.length===1,'adjacent heal once');
      h.usedFight.delete(flask+':act');ally.c=5;h.life--;
      await T.useActivation(h,flask);
      check(flask,h.life===h.maxLife,'self heal');
      equip(coin);
      const save=d6=>T.heroSave(null,h,{dc:h.stats.res+3,d6});
      check(coin,(await save(5)).ok&&!h.usedFight.has(coin),'no reroll on success');
      check(coin,(await save(1)).ok&&!(await save(1)).ok,'one retry');
      const incoming=async(melee,spell=false,d6=3)=>T.resolveNpcAttack(m,h,{name:'Test',melee,spell,dmg:1},{d6});
      h.stats.tough=3;h.life=h.maxLife=10;
      equip('D2-UNI-EQP-06');
      await incoming(false);
      check('D2-UNI-EQP-06',h.life===10,'ranged weapon');
      await incoming(false,true);
      check('D2-UNI-EQP-06',h.life===9,'spell unaffected');
      h.life=0;
      check('D2-UNI-EQP-06',!(await incoming(false)).hit,'armor remains while down');
      h.life=10;
      equip('WAR-EQP-06');m.c=11;h.stats.tough=20;const beforeMiss=m.life;
      T.resetReaction(h);await incoming(true);
      check('WAR-EQP-06',T.canUseReaction(h)&&m.life===beforeMiss,'no riposte on miss');
      h.stats.tough=1;h.life=10;T.resetReaction(h);await incoming(true);
      check('WAR-EQP-06',h.life===10&&!T.canUseReaction(h),'adjacent hit');
      m.c=13;T.resetReaction(h);await incoming(false);
      check('WAR-EQP-06',h.life===9&&T.canUseReaction(h),'no ranged reaction at distance');
      equip('D2-UNI-EQP-07');h.life=1;h.hand=['WAR-PWR-09'];h.playsUsed=0;
      await incoming(false);
      check('D2-UNI-EQP-07',h.life===1&&h.usedFight.has('vest')&&h.hand.length===1,'vest before lethal reactions');
      h.life=5;h.hand=[];
      check('D2-UNI-EQP-07',T.damage(h,2)===2,'once per fight');
      h.usedFight.clear();h.life=5;
      check('D2-UNI-EQP-07',T.damage(h,2)===1&&T.damage(h,1)===1,'direct damage');
      h.usedFight.clear();h.life=5;
      await T.resolveNpcAttack(m,h,{name:'Strong hit',melee:false,dmg:3},{d6:3});
      check('D2-UNI-EQP-07',h.life===3,'no double reduction');
      equip(flask,quick);h.usedFight.clear();h.life=2;ally.life=0;ally.c=11;
      T.applyProne(h,m);
      await T.asHero(h,()=>T.autoFreeCards(h));
      check(flask,ally.life===1&&h.life===2,'AI prioritizes a downed ally');
      check(quick,!T.isProne(h),'AI uses free stand');
      return {failures,count:seen.size};
    }""")
    assert not errors, errors
    assert result['count']==20 and not result['failures'],result
    print('PASS 12 equipment cards and eight abilities')
